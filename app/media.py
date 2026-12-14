
import asyncio
import subprocess
from pathlib import Path

import edge_tts


VOICE = "fa-IR-DilaraNeural"
OUTPUT_DIR = Path("output")


def timestamp(seconds):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    milliseconds = int((seconds - int(seconds)) * 1000)

    return (
        f"{hours:02}:{minutes:02}:"
        f"{secs:02},{milliseconds:03}"
    )


async def create_audio(text, filename):
    communicate = edge_tts.Communicate(
        text=text,
        voice=VOICE,
        rate="-5%",
        volume="+0%"
    )

    await communicate.save(str(filename))


def get_duration(filename):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(filename)
        ],
        capture_output=True,
        text=True,
        check=True
    )

    return float(result.stdout.strip())


async def generate_media(story):
    OUTPUT_DIR.mkdir(exist_ok=True)

    audio_files = []
    subtitle_entries = []
    current_time = 0.0

    scenes = story.get("scenes", [])

    if not scenes:
        raise RuntimeError("داستان هیچ صحنه‌ای ندارد.")

    for index, scene in enumerate(scenes, 1):
        narration = scene.get("narration", "").strip()
        dialogue = scene.get("dialogue", "").strip()

        text = narration

        if dialogue:
            text += "\n" + dialogue

        if not text.strip():
            raise RuntimeError(
                f"متن صحنه {index} خالی است."
            )

        audio_path = OUTPUT_DIR / f"scene_{index}.mp3"

        print(f"در حال ساخت صدای صحنه {index}...")

        await create_audio(text, audio_path)

        duration = get_duration(audio_path)

        subtitle_entries.append(
            f"{index}\n"
            f"{timestamp(current_time)} --> "
            f"{timestamp(current_time + duration)}\n"
            f"{narration}\n{dialogue}\n"
        )

        current_time += duration
        audio_files.append(audio_path)

    concat_file = OUTPUT_DIR / "audio_list.txt"

    with concat_file.open("w", encoding="utf-8") as file:
        for audio in audio_files:
            file.write(f"file '{audio.resolve()}'\n")

    final_audio = OUTPUT_DIR / "story_audio.mp3"

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c:a", "libmp3lame",
            "-q:a", "3",
            str(final_audio)
        ],
        check=True
    )

    subtitle_path = OUTPUT_DIR / "story_subtitles.srt"

    subtitle_path.write_text(
        "\n".join(subtitle_entries),
        encoding="utf-8-sig"
    )

    print("صدای داستان ساخته شد:", final_audio)
    print("زیرنویس فارسی ساخته شد:", subtitle_path)
    print("مدت صدا:", round(current_time, 2), "ثانیه")

    return final_audio, subtitle_path


if __name__ == "__main__":
    print(
        "این فایل باید از طریق main.py "
        "با اطلاعات داستان اجرا شود."
    )
