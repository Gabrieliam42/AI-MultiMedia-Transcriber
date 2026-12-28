# Script Developer: Gabriel Mihai Sandu
# GitHub Profile: https://github.com/Gabrieliam42

import os
import glob
import re

def convert_to_srt(input_file, output_file):
    try:
        with open(input_file, 'r', encoding='utf-8') as infile, open(output_file, 'w', encoding='utf-8') as outfile:
            content = infile.readlines()
            process_content(content, outfile)

    except UnicodeDecodeError:
        try:
            with open(input_file, 'rb') as infile:
                content_bytes = infile.read()

            content = content_bytes.decode('latin-1').splitlines()
        except UnicodeDecodeError:
            try:
                content = content_bytes.decode('latin-2').splitlines()
            except UnicodeDecodeError:
                raise ValueError("Failed to decode the file with UTF-8, Latin-1, and Latin-2 encodings.")

        print("UTF-8 encoding failed, retrying with 'latin-1' or 'latin-2' encoding...")
        try:
            with open(output_file, 'w', encoding='utf-8') as outfile:
                process_content(content, outfile)
        except Exception as e:
            print(f"Failed to process content: {e}")

def process_content(content, outfile):
    srt_content = []
    index = 1

    repeat_count = 0
    last_text = None

    for line in content:
        if 's -> ' in line:
            parts = line.split('s -> ')
            start_time = float(parts[0].strip('[').strip('s'))
            end_time, text = parts[1].split('s]')
            end_time = float(end_time.strip())
            text = text.strip()

            if text == last_text:
                repeat_count += 1
            else:
                repeat_count = 1
                last_text = text

            if repeat_count > 3:
                text = ""

            start_time_str = format_time(start_time)
            end_time_str = format_time(end_time)

            srt_content.append(f"{index}\n{start_time_str} --> {end_time_str}\n{text}\n")
            index += 1

    outfile.write('\n'.join(srt_content))

def convert_vtt_to_srt(input_file, output_file):
    try:
        with open(input_file, 'r', encoding='utf-8') as infile:
            content = infile.read()
    except UnicodeDecodeError:
        try:
            with open(input_file, 'r', encoding='latin-1') as infile:
                content = infile.read()
            print("UTF-8 encoding failed, retried with 'latin-1' encoding...")
        except UnicodeDecodeError:
            try:
                with open(input_file, 'r', encoding='latin-2') as infile:
                    content = infile.read()
                print("UTF-8 encoding failed, retried with 'latin-2' encoding...")
            except UnicodeDecodeError:
                raise ValueError("Failed to decode the file with UTF-8, Latin-1, and Latin-2 encodings.")

    srt_content = convert_vtt_content_to_srt(content)

    with open(output_file, 'w', encoding='utf-8') as outfile:
        outfile.write(srt_content)

def convert_vtt_content_to_srt(vtt_content):
    lines = vtt_content.split('\n')
    srt_entries = []
    i = 0

    while i < len(lines):
        line = lines[i].strip()

        if line.startswith('WEBVTT') or line.startswith('Kind:') or line.startswith('Language:') or line.startswith('NOTE') or not line:
            i += 1
            continue

        if '-->' in line:
            timestamp_match = re.match(r'(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})', line)

            if timestamp_match:
                start_time = timestamp_match.group(1)
                end_time = timestamp_match.group(2)
                start_time_srt = start_time.replace('.', ',')
                end_time_srt = end_time.replace('.', ',')

                subtitle_lines = []
                i += 1
                while i < len(lines) and lines[i].strip() and '-->' not in lines[i]:
                    text_line = lines[i].strip()
                    text_line = re.sub(r'<\d{2}:\d{2}:\d{2}\.\d{3}>', '', text_line)
                    text_line = re.sub(r'<c>|</c>|</?c\..*?>', '', text_line)
                    if text_line:
                        subtitle_lines.append(text_line)
                    i += 1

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

    filtered_entries = []
    prev_text = None

    for entry in srt_entries:
        start_parts = entry['start'].split(':')
        end_parts = entry['end'].split(':')
        start_seconds = int(start_parts[0]) * 3600 + int(start_parts[1]) * 60 + float(start_parts[2].replace(',', '.'))
        end_seconds = int(end_parts[0]) * 3600 + int(end_parts[1]) * 60 + float(end_parts[2].replace(',', '.'))
        duration = end_seconds - start_seconds

        if duration < 0.1:
            continue

        if entry['text'] == prev_text:
            continue

        filtered_entries.append(entry)
        prev_text = entry['text']

    srt_lines = []
    for idx, entry in enumerate(filtered_entries, 1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{entry['start']} --> {entry['end']}")
        srt_lines.append(entry['text'])
        srt_lines.append('')

    return '\n'.join(srt_lines)

def format_time(seconds):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    seconds = seconds % 60
    milliseconds = int((seconds % 1) * 1000)
    return f"{hours:02}:{minutes:02}:{int(seconds):02},{milliseconds:03}"

if __name__ == "__main__":
    wav_files = glob.glob(os.path.join(os.getcwd(), "*.wav"))
    for wav_file in wav_files:
        print(f"Found WAV file: {wav_file}")
        try:
            os.remove(wav_file)
            print(f"Deleted WAV file: {wav_file}")
        except Exception as e:
            print(f"Failed to delete WAV file: {e}")

    txt_files = [
        file for file in glob.glob(os.path.join(os.getcwd(), '*.txt'))
        if os.path.basename(file).lower() != 'requirements.txt'
    ]

    if not txt_files:
        print("No valid .txt file found in the current directory!")
    else:
        input_file = txt_files[0]
        output_file = os.path.splitext(input_file)[0] + '.srt'
        
        print(f"Detected input file: {input_file}")
        print(f"Generating output file: {output_file}")

        convert_to_srt(input_file, output_file)
        print(f"The subtitle file '{output_file}' has been generated!")

        try:
            os.remove(input_file)
            print(f"Deleted the input file: {input_file}")
        except Exception as e:
            print(f"Failed to delete the input file: {e}")

    vtt_files = glob.glob(os.path.join(os.getcwd(), "*.vtt"))

    if not vtt_files:
        print("No .vtt files found in the current directory!")
    else:
        for vtt_file in vtt_files:
            output_file = os.path.splitext(vtt_file)[0] + '.srt'

            print(f"Converting: {os.path.basename(vtt_file)}")

            try:
                convert_vtt_to_srt(vtt_file, output_file)
                print(f"  -> Generated: {os.path.basename(output_file)}")
            except Exception as e:
                print(f"  -> Failed to convert {os.path.basename(vtt_file)}: {e}")
