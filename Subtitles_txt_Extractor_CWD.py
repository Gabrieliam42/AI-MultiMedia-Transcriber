import ctypes
import os
import re
import sys
from typing import List

def is_user_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False

def quote_arg(arg: str) -> str:
    if not arg or any(c in arg for c in ' \t"'):
        arg = '"' + arg.replace('"', r'\"') + '"'
    return arg

def relaunch_as_admin():
    shell32 = ctypes.windll.shell32
    exe = sys.executable
    script = os.path.abspath(sys.argv[0])
    args = ' '.join(['"{}"'.format(script)] + [quote_arg(a) for a in sys.argv[1:]])
    cwd = os.getcwd()
    ret = shell32.ShellExecuteW(None, "runas", exe, args, cwd, 1)
    if ret <= 32:
        sys.stderr.write(f"Elevation failed or canceled. Code: {ret}\n")
        sys.exit(1)
    os._exit(0)

TIMELINE_RE = re.compile(r"^\s*\d{2}:\d{2}:\d{2}[,.:]\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}[,.:]\d{3}.*$")
SENTENCE_RE = re.compile(r"[^.!?]+[.!?]+|[^.!?]+$")

def load_text_with_common_encodings(path: str) -> str:
    encodings = ["utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "cp1252"]
    for enc in encodings:
        try:
            with open(path, "r", encoding=enc, errors="strict") as f:
                return f.read()
        except Exception:
            pass
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()

def join_and_trim(lines: List[str]) -> List[str]:
    out = []
    for line in lines:
        text = line.strip()
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"^\s*\[[^\]]+\]\s*", "", text)
        text = re.sub(r"^\s*\([^)]+\)\s*", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        out.append(text)
    return out

def merge_by_word_overlap(prev: str, cur: str) -> str:
    prev_words = prev.split()
    cur_words = cur.split()
    max_overlap = min(len(prev_words), len(cur_words))
    overlap = 0
    for k in range(1, max_overlap + 1):
        if prev_words[-k:] == cur_words[:k]:
            overlap = k
    if overlap == 0:
        return ""
    merged = prev_words + cur_words[overlap:]
    return " ".join(merged)

def merge_overlapping_lines(lines: List[str]) -> List[str]:
    merged: List[str] = []
    for line in lines:
        if not line:
            continue
        if not merged:
            merged.append(line)
            continue
        prev = merged[-1]
        if line == prev or line in prev:
            continue
        if prev in line:
            merged[-1] = line
            continue
        merged_line = merge_by_word_overlap(prev, line)
        if merged_line:
            merged[-1] = merged_line
        else:
            merged.append(line)
    return merged

def split_sentences(text: str) -> List[str]:
    parts = [p.strip() for p in SENTENCE_RE.findall(text)]
    return [p for p in parts if p]

def strip_srt_text(s: str) -> str:
    lines = s.splitlines()
    out: List[str] = []
    buf: List[str] = []

    def flush():
        nonlocal buf
        if buf:
            text = " ".join(join_and_trim(buf)).strip()
            if text:
                out.append(text)
            buf = []

    for raw in lines:
        line = raw.strip("\ufeff")
        if line.upper().startswith("WEBVTT"):
            continue
        if line.upper().startswith("NOTE"):
            continue
        if line.isdigit():
            continue
        if TIMELINE_RE.match(line):
            continue
        if line.strip() == "":
            flush()
            continue
        buf.append(line.strip())
    flush()
    merged = merge_overlapping_lines(out)
    sentences: List[str] = []
    for text in merged:
        sentences.extend(split_sentences(text))
    return ("\n\n".join(sentences) + "\n") if sentences else ""

def convert_vtt_to_srt(vtt_path: str) -> str:
    """Convert VTT file to SRT format and save as .srt file."""
    content = load_text_with_common_encodings(vtt_path)
    lines = content.splitlines()

    srt_entries = []
    i = 0

    while i < len(lines):
        line = lines[i].strip()

        # Skip WEBVTT header, metadata, and empty lines
        if line.upper().startswith('WEBVTT') or line.upper().startswith('KIND:') or line.upper().startswith('LANGUAGE:') or line.upper().startswith('NOTE') or not line:
            i += 1
            continue

        # Check for timestamp line
        if '-->' in line:
            # Extract timestamps and remove cue settings
            timestamp_match = re.match(r'(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})', line)

            if timestamp_match:
                start_time = timestamp_match.group(1)
                end_time = timestamp_match.group(2)

                # Convert to SRT format (. to ,)
                start_time_srt = start_time.replace('.', ',')
                end_time_srt = end_time.replace('.', ',')

                # Collect subtitle text lines
                subtitle_lines = []
                i += 1
                while i < len(lines) and lines[i].strip() and '-->' not in lines[i]:
                    text_line = lines[i].strip()
                    # Remove word-level timing tags
                    text_line = re.sub(r'<\d{2}:\d{2}:\d{2}\.\d{3}>', '', text_line)
                    text_line = re.sub(r'<c>|</c>|</?c\..*?>', '', text_line)
                    # Remove HTML entities
                    text_line = text_line.replace("&nbsp;", " ")
                    text_line = text_line.replace("&nbsp", " ")
                    text_line = re.sub(r"&[a-zA-Z]+;", " ", text_line)
                    text_line = re.sub(r"&[a-zA-Z]+", " ", text_line)
                    # Clean up multiple spaces
                    text_line = re.sub(r"\s+", " ", text_line).strip()
                    if text_line:
                        subtitle_lines.append(text_line)
                    i += 1

                # Only add if there's actual text
                if subtitle_lines:
                    clean_text = ' '.join(subtitle_lines)
                    srt_entries.append({
                        'start': start_time_srt,
                        'end': end_time_srt,
                        'text': clean_text
                    })
            else:
                i += 1
        else:
            i += 1

    # Remove duplicates and very short entries (karaoke effect)
    filtered_entries = []
    prev_text = None

    for entry in srt_entries:
        # Calculate duration
        start_parts = entry['start'].split(':')
        end_parts = entry['end'].split(':')
        start_seconds = int(start_parts[0]) * 3600 + int(start_parts[1]) * 60 + float(start_parts[2].replace(',', '.'))
        end_seconds = int(end_parts[0]) * 3600 + int(end_parts[1]) * 60 + float(end_parts[2].replace(',', '.'))
        duration = end_seconds - start_seconds

        # Skip very short entries (< 0.1 seconds) which are karaoke timing
        if duration < 0.1:
            continue

        # Skip if same text as previous entry
        if entry['text'] == prev_text:
            continue

        filtered_entries.append(entry)
        prev_text = entry['text']

    # Build final SRT output
    srt_lines = []
    for idx, entry in enumerate(filtered_entries, 1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{entry['start']} --> {entry['end']}")
        srt_lines.append(entry['text'])
        srt_lines.append('')

    # Write SRT file
    srt_path = os.path.splitext(vtt_path)[0] + ".srt"
    srt_norm = os.path.normpath(srt_path)
    if len(srt_norm) >= 240 and not srt_norm.startswith("\\\\?\\"):
        srt_norm = "\\\\?\\" + os.path.abspath(srt_norm)

    with open(srt_norm, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(srt_lines))

    return srt_path

def find_srt_files(root: str) -> List[str]:
    srts: List[str] = []
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith(".srt"):
                srts.append(os.path.join(dirpath, fn))
    return srts

def find_vtt_files(root: str) -> List[str]:
    vtts: List[str] = []
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith(".vtt"):
                vtts.append(os.path.join(dirpath, fn))
    return vtts

def write_txt_sibling(srt_path: str, text: str) -> str:
    base, _ = os.path.splitext(srt_path)
    out_path = base + ".txt"
    out_norm = os.path.normpath(out_path)
    if len(out_norm) >= 240 and not out_norm.startswith("\\\\?\\"):
        out_norm = "\\\\?\\" + os.path.abspath(out_norm)
    with open(out_norm, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return out_path

def main():
    if not is_user_admin():
        relaunch_as_admin()
    cwd = os.getcwd()

    # Convert VTT files to SRT
    vtt_files = find_vtt_files(cwd)
    converted = 0
    if vtt_files:
        print(f"Found {len(vtt_files)} .vtt file(s). Converting to .srt...")
        for vtt_path in vtt_files:
            try:
                srt_path = convert_vtt_to_srt(vtt_path)
                converted += 1
                print(f"[CONVERTED] {os.path.basename(vtt_path)} -> {os.path.basename(srt_path)}")
            except Exception as e:
                print(f"[CONVERSION ERR] {vtt_path}: {e}")
        print(f"Converted {converted} .vtt file(s) to .srt\n")

    # Process all SRT files (including converted ones)
    srt_files = find_srt_files(cwd)
    if not srt_files:
        print("No .srt files found under:", cwd)
        os.system("cmd /k")
        return

    print(f"Processing {len(srt_files)} .srt file(s)...\n")
    processed = 0
    for path in srt_files:
        try:
            stripped = strip_srt_text(load_text_with_common_encodings(path))
            write_txt_sibling(path, stripped)
            processed += 1
            print(f"[OK] {os.path.basename(path)}")
        except Exception as e:
            print(f"[ERR] {path}: {e}")
    print(f"\nDone. Processed {processed} .srt file(s) to .txt")
    os.system("cmd /k")

if __name__ == "__main__":
    main()
