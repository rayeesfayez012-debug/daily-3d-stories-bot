
import os
import sys
import json
import math
import asyncio
import subprocess
from pathlib import Path

import requests

# =========================================
# PROJECT PATHS
# =========================================

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.story_generator import generate_story
from app.media import generate_media, get_duration


# =========================================
# CONFIGURATION
# =========================================

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")

REFERENCE_IMAGE = ROOT_DIR / "assets" / "duha_reference.png"

OUTPUT_DIR = ROOT_DIR / "output"
VIDEO_FILE = ROOT_DIR / "daily_story.mp4"

VIDEO_WIDTH = 1280
VIDEO_HEIGHT = 720
FPS = 24


# =========================================
# CONFIGURATION CHECK
# =========================================

def check_configuration():

    missing = []

    if not BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")

    if not CHAT_ID:
        missing.append("TELEGRAM_CHAT_ID")

    if not OPENAI_KEY:
        missing.append("OPENAI_API_KEY")

    if not REFERENCE_IMAGE.exists():
        missing.append("assets/duha_reference.png")

    if missing:
        raise RuntimeError(
            "Missing configuration: " + ", ".join(missing)
        )

    for command in ("ffmpeg", "ffprobe"):
        try:
            subprocess.run(
                [command, "-version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True
            )
        except Exception:
            raise RuntimeError(f"{command} is not installed.")


# =========================================
# TELEGRAM
# =========================================

def telegram_request(method, **kwargs):

    url = (
        f"https://api.telegram.org/"
        f"bot{BOT_TOKEN}/{method}"
    )

    response = requests.post(
        url,
        timeout=300,
        **kwargs
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(
            f"Telegram error: {result}"
        )

    return result


def send_message(message):

    telegram_request(
        "sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": message
        }
    )


def send_video(path, caption):

    print("Sending final video to Telegram...")

    with open(path, "rb") as video:

        telegram_request(
            "sendVideo",
            data={
                "chat_id": CHAT_ID,
                "caption": caption
            },
            files={
                "video": (
                    "daily_story.mp4",
                    video,
                    "video/mp4"
                )
            }
        )

    print("Video successfully sent to Telegram.")


# =========================================
# SAVE STORY
# =========================================

def save_story(story):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    story_path = OUTPUT_DIR / "story.json"

    story_path.write_text(
        json.dumps(
            story,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("Story saved:", story_path)


# =========================================
# FFMPEG
# =========================================

def run_ffmpeg(command):

    print("Running FFmpeg...")

    subprocess.run(
        command,
        check=True
    )


# =========================================
# CREATE CINEMATIC SCENE
# =========================================

def create_scene_video(
    image_path,
    duration,
    output_path,
    scene_number
):

    duration = max(float(duration), 1.0)

    total_frames = max(
        1,
        math.ceil(duration * FPS)
    )

    # Different camera framing for each scene.
    camera_positions = [
        ("0.50", "0.50"),
        ("0.25", "0.50"),
        ("0.75", "0.50"),
        ("0.50", "0.25"),
        ("0.50", "0.75"),
        ("0.35", "0.40")
    ]

    x_position, y_position = camera_positions[
        (scene_number - 1) % len(camera_positions)
    ]

    zoom_filter = (
        f"scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={VIDEO_WIDTH}:{VIDEO_HEIGHT},"
        "zoompan="
        f"z='min(1.0+on/{total_frames}*0.10,1.10)':"
        f"x='(iw-iw/zoom)*{x_position}':"
        f"y='(ih-ih/zoom)*{y_position}':"
        f"d=1:"
        f"s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:"
        f"fps={FPS},"
        "setsar=1,"
        "format=yuv420p"
    )

    print(
        f"Creating cinematic scene "
        f"{scene_number}: {duration:.2f} seconds"
    )

    run_ffmpeg([
        "ffmpeg",
        "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-t", str(duration),
        "-vf", zoom_filter,
        "-an",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "27",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-movflags", "+faststart",
        str(output_path)
    ])


# =========================================
# COMBINE SCENES
# =========================================

def combine_scenes(scene_count):

    list_file = OUTPUT_DIR / "video_list.txt"

    with list_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        for index in range(1, scene_count + 1):

            segment = OUTPUT_DIR / f"segment_{index}.mp4"

            if not segment.exists():
                raise RuntimeError(
                    f"Missing video segment: {segment}"
                )

            file.write(
                f"file '{segment.resolve()}'\n"
            )

    combined_video = OUTPUT_DIR / "combined_video.mp4"

    run_ffmpeg([
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        "-movflags", "+faststart",
        str(combined_video)
    ])

    return combined_video


# =========================================
# ADD VOICE AND PERSIAN SUBTITLES
# =========================================

def create_final_video(combined_video):

    audio_file = OUTPUT_DIR / "story_audio.mp3"
    subtitle_file = OUTPUT_DIR / "story_subtitles.srt"

    if not audio_file.exists():
        raise RuntimeError("Persian audio file is missing.")

    if not subtitle_file.exists():
        raise RuntimeError("Persian subtitle file is missing.")

    subtitle_path = str(
        subtitle_file.resolve()
    ).replace("\\", "/").replace(":", "\\:")

    subtitle_style = (
        "FontName=Noto Naskh Arabic,"
        "FontSize=24,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "BorderStyle=1,"
        "Outline=2,"
        "Shadow=1,"
        "Alignment=2,"
        "MarginV=35"
    )

    subtitle_filter = (
        f"subtitles='{subtitle_path}':"
        f"force_style='{subtitle_style}'"
    )

    print("Adding Persian voice and subtitles...")

    run_ffmpeg([
        "ffmpeg",
        "-y",
        "-i", str(combined_video),
        "-i", str(audio_file),
        "-vf", subtitle_filter,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "27",
        "-c:a", "aac",
        "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        "-movflags", "+faststart",
        str(VIDEO_FILE)
    ])

    if not VIDEO_FILE.exists():
        raise RuntimeError("Final video was not created.")

    if VIDEO_FILE.stat().st_size == 0:
        raise RuntimeError("Final video is empty.")

    print(
        "Final video ready:",
        VIDEO_FILE,
        "Size:",
        round(VIDEO_FILE.stat().st_size / 1024 / 1024, 2),
        "MB"
    )


# =========================================
# MAIN
# =========================================

def main():

    check_configuration()

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("\nGenerating a new Duha story...")

    story = generate_story()

    scenes = story.get("scenes", [])

    if len(scenes) != 6:
        raise RuntimeError(
            "The story must contain exactly 6 scenes."
        )

    save_story(story)

    print("Story generated:", story["title"])

    send_message(
        "✨ داستان تازهٔ ضحی آماده شد!\n"
        "اکنون در حال ساخت ویدیوی سه‌بعدی هستیم.\n"
        "پس از تکمیل، ویدیوی کامل ارسال خواهد شد."
    )

    print("\nGenerating Persian voice and subtitles...")

    audio_path, subtitle_path = asyncio.run(
        generate_media(story)
    )

    print("Audio and subtitles completed.")

    audio_duration = get_duration(audio_path)

    print(
        "Complete story audio duration:",
        round(audio_duration, 2),
        "seconds"
    )

    # Create six cinematic video scenes.
    for index, scene in enumerate(scenes, 1):

        print(
            f"\n========== SCENE {index}/6 =========="
        )

        scene_audio = OUTPUT_DIR / f"scene_{index}.mp3"

        if not scene_audio.exists():
            raise RuntimeError(
                f"Audio for scene {index} is missing."
            )

        scene_duration = get_duration(scene_audio)

        segment_path = (
            OUTPUT_DIR / f"segment_{index}.mp4"
        )

        create_scene_video(
            REFERENCE_IMAGE,
            scene_duration,
            segment_path,
            index
        )

    # Combine all six scenes.
    combined_video = combine_scenes(
        len(scenes)
    )

    # Add Persian narration and subtitles.
    create_final_video(combined_video)

    # Send completed story information.
    send_message(
        "🎬 ویدیوی داستان ضحی آماده شد!\n\n"
        f"📖 {story['title']}\n"
        f"❤️ پیام داستان: {story['moral']}\n"
        f"⏱ مدت: {round(audio_duration, 1)} ثانیه"
    )

    # Send final video.
    send_video(
        VIDEO_FILE,
        "🌸 داستان سه‌بعدی ضحی\n"
        "🎙 صدای فارسی\n"
        "💬 زیرنویس فارسی\n"
        "✨ همراه با حرکت سینمایی تصاویر"
    )

    print("\nALL TASKS COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
