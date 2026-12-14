\
import os
import sys
import time
import base64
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
KLING_KEY = os.getenv("KLING_API_KEY")

REFERENCE_IMAGE = ROOT_DIR / "assets" / "duha_reference.png"

OUTPUT_DIR = ROOT_DIR / "output"
VIDEO_FILE = ROOT_DIR / "daily_story.mp4"

KLING_URL = "https://api-singapore.klingai.com"

VIDEO_DURATION = 5
POLL_INTERVAL = 5
MAX_POLLS = 60


# =========================================
# ERRORS
# =========================================

class ProviderError(Exception):
    pass


def check_configuration():

    missing = []

    if not BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")

    if not CHAT_ID:
        missing.append("TELEGRAM_CHAT_ID")

    if not KLING_KEY:
        missing.append("KLING_API_KEY")

    if not os.getenv("OPENAI_API_KEY"):
        missing.append("OPENAI_API_KEY")

    if not REFERENCE_IMAGE.exists():
        missing.append("assets/duha_reference.png")

    if missing:
        raise RuntimeError(
            "Missing configuration: "
            + ", ".join(missing)
        )

    if REFERENCE_IMAGE.stat().st_size > 50 * 1024 * 1024:
        raise RuntimeError("Duha reference image exceeds 50 MB.")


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
# IMAGE REFERENCE
# =========================================

def image_to_base64():

    with open(REFERENCE_IMAGE, "rb") as image:
        encoded = base64.b64encode(
            image.read()
        ).decode("utf-8")

    return "data:image/png;base64," + encoded


# =========================================
# KLING IMAGE TO VIDEO
# =========================================

def generate_with_kling(prompt, image_data, scene_number):

    print(
        f"Generating Duha scene {scene_number} with Kling..."
    )

    headers = {
        "Authorization": f"Bearer {KLING_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "contents": [
            {
                "type": "prompt",
                "text": prompt
            },
            {
                "type": "first_frame",
                "url": image_data
            }
        ],
        "settings": {
            "resolution": "720p",
            "duration": VIDEO_DURATION,
            "audio": "off",
            "multi_shot": False
        },
        "options": {
            "watermark_info": {
                "enabled": False
            }
        }
    }

    response = requests.post(
        f"{KLING_URL}/image-to-video/kling-3.0",
        headers=headers,
        json=payload,
        timeout=120
    )

    if not response.ok:
        raise ProviderError(
            f"Kling creation error: "
            f"HTTP {response.status_code}: "
            f"{response.text[:1000]}"
        )

    result = response.json()

    if result.get("code") != 0:
        raise ProviderError(
            f"Kling error: {result}"
        )

    task_id = result.get(
        "data", {}
    ).get("id")

    if not task_id:
        raise ProviderError(
            f"Kling task ID missing: {result}"
        )

    for attempt in range(MAX_POLLS):

        print(
            f"Scene {scene_number}: "
            f"Kling check {attempt + 1}/{MAX_POLLS}"
        )

        time.sleep(POLL_INTERVAL)

        response = requests.get(
            f"{KLING_URL}/tasks",
            headers=headers,
            params={
                "task_ids": task_id
            },
            timeout=90
        )

        response.raise_for_status()

        result = response.json()

        tasks = result.get("data", [])

        if not tasks:
            continue

        task = tasks[0]
        status = task.get("status")

        print(
            f"Scene {scene_number} status: {status}"
        )

        if status == "succeeded":

            for item in task.get("outputs", []):

                if (
                    item.get("type") == "video"
                    and item.get("url")
                ):
                    return item["url"]

            raise ProviderError(
                "Kling finished but video URL is missing."
            )

        if status == "failed":

            raise ProviderError(
                f"Kling scene {scene_number} failed: "
                f"{task.get('message', '')}"
            )

    raise ProviderError(
        f"Kling scene {scene_number} timed out."
    )


# =========================================
# DOWNLOAD VIDEO CLIP
# =========================================

def download_clip(url, destination):

    response = requests.get(
        url,
        stream=True,
        timeout=180
    )

    response.raise_for_status()

    with open(destination, "wb") as file:

        for chunk in response.iter_content(
            chunk_size=1024 * 1024
        ):

            if chunk:
                file.write(chunk)

    if not destination.exists():
        raise RuntimeError("Downloaded clip is missing.")

    if destination.stat().st_size == 0:
        raise RuntimeError("Downloaded clip is empty.")


# =========================================
# VIDEO PROCESSING
# =========================================

def run_ffmpeg(command):

    subprocess.run(
        command,
        check=True
    )


def prepare_scene_video(
    clip_path,
    audio_path,
    output_path
):

    duration = get_duration(audio_path)

    print(
        f"Preparing scene video: {duration:.2f} seconds"
    )

    run_ffmpeg([
        "ffmpeg",
        "-y",
        "-stream_loop", "-1",
        "-i", str(clip_path),
        "-t", str(duration),
        "-an",
        "-vf",
        (
            "scale=1280:720:"
            "force_original_aspect_ratio=decrease,"
            "pad=1280:720:(ow-iw)/2:(oh-ih)/2,"
            "setsar=1,fps=24,format=yuv420p"
        ),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-movflags", "+faststart",
        str(output_path)
    ])


def combine_final_video(scene_count):

    print("Combining all scenes...")

    list_file = OUTPUT_DIR / "video_list.txt"

    with list_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        for index in range(1, scene_count + 1):

            segment = (
                OUTPUT_DIR /
                f"segment_{index}.mp4"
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
        str(combined_video)
    ])

    print("Adding Persian voice and subtitles...")

    audio_file = OUTPUT_DIR / "story_audio.mp3"
    subtitle_file = OUTPUT_DIR / "story_subtitles.srt"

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
        "subtitles="
        + str(subtitle_file.resolve())
        + ":force_style='"
        + subtitle_style
        + "'"
    )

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
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "160k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        "-movflags", "+faststart",
        str(VIDEO_FILE)
    ])

    if not VIDEO_FILE.exists():
        raise RuntimeError("Final video was not created.")

    if VIDEO_FILE.stat().st_size == 0:
        raise RuntimeError("Final video is empty.")

    print("Final video ready:", VIDEO_FILE)


# =========================================
# MAIN
# =========================================

def main():

    check_configuration()

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("Generating a new Duha story...")

    story = generate_story()

    scenes = story.get("scenes", [])

    if len(scenes) != 6:
        raise RuntimeError(
            "The story must contain exactly 6 scenes."
        )

    print("Story generated:", story["title"])

    send_message(
        "✨ داستان جدید ضحی آماده شده است.\n"
        "اکنون شش صحنهٔ سه‌بعدی در حال ساخت است.\n"
        "پس از ترکیب صدا و زیرنویس، ویدیوی کامل ارسال می‌شود."
    )

    print("Generating Persian voice and subtitles...")

    audio_path, subtitle_path = asyncio.run(
        generate_media(story)
    )

    print("Audio and subtitles completed.")

    image_data = image_to_base64()

    for index, scene in enumerate(scenes, 1):

        prompt = scene["visual_prompt"]

        prompt += (
            "\nAnimate the exact girl from the reference image. "
            "Preserve her face, golden braided hair, "
            "large brown eyes, slightly chubby body, "
            "blue dress and pink decorations. "
            "Do not change her identity or clothing. "
            "Cinematic 3D cartoon animation. "
            "No text, no subtitles, no watermark."
        )

        print(
            f"\n========== SCENE {index}/6 =========="
        )

        video_url = generate_with_kling(
            prompt,
            image_data,
            index
        )

        clip_path = (
            OUTPUT_DIR /
            f"scene_{index}_video.mp4"
        )

        download_clip(
            video_url,
            clip_path
        )

        scene_audio = (
            OUTPUT_DIR /
            f"scene_{index}.mp3"
        )

        if not scene_audio.exists():
            raise RuntimeError(
                f"Audio for scene {index} is missing."
            )

        segment_path = (
            OUTPUT_DIR /
            f"segment_{index}.mp4"
        )

        prepare_scene_video(
            clip_path,
            scene_audio,
            segment_path
        )

    combine_final_video(len(scenes))

    send_message(
        "🎬 ساخت ویدیوی کامل ضحی به پایان رسید!\n\n"
        f"📖 {story['title']}\n"
        f"❤️ پیام داستان: {story['moral']}"
    )

    send_video(
        VIDEO_FILE,
        "✨ داستان سه‌بعدی ضحی | همراه با صدای فارسی و زیرنویس"
    )

    print("\nALL TASKS COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
