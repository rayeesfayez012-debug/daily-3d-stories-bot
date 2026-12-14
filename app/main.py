
import os
import random
import time
import requests

# ==============================
# Configuration
# ==============================

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
AGNES_API_KEY = os.environ["AGNES_API_KEY"]

AGNES_MODEL = "agnes-video-2.5-flash"
AGNES_URL = "https://apihub.agnes-ai.com"


# ==============================
# Persian Story Generator
# ==============================

def make_persian_story():
    openings = [
        "در دهکده‌ای آرام، کبوتر سفیدی به نام برفی زندگی می‌کرد.",
        "روزی در جنگلی رنگارنگ، روباه کوچکی راز عجیبی پیدا کرد.",
        "در شهری از ابرها، پسربچه‌ای با یک ستاره کوچک دوست شد.",
    ]

    endings = [
        "او فهمید که مهربانی، بزرگ‌ترین جادوی دنیاست.",
        "از آن روز همه آموختند که همکاری، سخت‌ترین مشکل‌ها را حل می‌کند.",
        "و با امید تازه، ماجراجویی دیگری را آغاز کردند.",
    ]

    return (
        random.choice(openings)
        + "\n\n"
        + "قهرمان داستان با شجاعت به دوستانش کمک کرد و در مسیر، "
        + "یاد گرفت که نباید از پرسیدن و یادگرفتن بترسد. "
        + random.choice(endings)
    )


# ==============================
# Telegram Message
# ==============================

def send_message(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": text
        },
        timeout=30,
    )

    response.raise_for_status()

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(f"Telegram API error: {data}")

    return data


# ==============================
# Create Video with Retry
# ==============================

def create_video(prompt):
    url = f"{AGNES_URL}/v1/videos"

    headers = {
        "Authorization": f"Bearer {AGNES_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": AGNES_MODEL,
        "prompt": prompt,
        "mode": "text",
        "seconds": "8",
        "size": "720P",
        "aspect_ratio": "16:9",
        "n": 1,
    }

    delays = [20, 40, 80, 120, 120]

    for attempt in range(len(delays) + 1):

        print(f"Agnes request attempt {attempt + 1}")

        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=90,
            )

            if response.status_code == 503:

                print(
                    "Agnes server unavailable:",
                    response.text[:1000]
                )

                if attempt < len(delays):
                    wait = delays[attempt]

                    print(
                        f"Retrying after {wait} seconds..."
                    )

                    time.sleep(wait)
                    continue

            response.raise_for_status()

            data = response.json()

            video_id = data.get("video_id")

            if not video_id:
                raise RuntimeError(
                    f"Agnes video_id missing: {data}"
                )

            print("Video ID received:", video_id)

            return video_id

        except requests.RequestException as error:

            if attempt >= len(delays):
                raise RuntimeError(
                    f"Agnes API failed after retries: {error}"
                ) from error

            print("Request error:", error)

            wait = delays[attempt]

            print(f"Retrying after {wait} seconds...")

            time.sleep(wait)

    raise RuntimeError(
        "Video generation failed after all retries."
    )


# ==============================
# Wait for Video Completion
# ==============================

def wait_for_video(video_id):

    url = f"{AGNES_URL}/agnesapi"

    headers = {
        "Authorization": f"Bearer {AGNES_API_KEY}",
    }

    for attempt in range(48):

        response = requests.get(
            url,
            headers=headers,
            params={
                "video_id": video_id,
                "model_name": AGNES_MODEL,
            },
            timeout=60,
        )

        response.raise_for_status()

        data = response.json()

        status = data.get("status")

        print("Video status:", status)

        if status == "completed":

            video_url = data.get("url")

            if not video_url:
                raise RuntimeError(
                    f"Video URL missing: {data}"
                )

            return video_url

        if status == "failed":
            raise RuntimeError(
                f"Video generation failed: {data}"
            )

        time.sleep(10)

    raise TimeoutError(
        "Video generation took too long."
    )


# ==============================
# Download Video
# ==============================

def download_video(video_url):

    response = requests.get(
        video_url,
        stream=True,
        timeout=120,
    )

    response.raise_for_status()

    path = "daily_story.mp4"

    with open(path, "wb") as file:

        for chunk in response.iter_content(
            chunk_size=1024 * 1024
        ):

            if chunk:
                file.write(chunk)

    print("Video downloaded successfully.")

    return path


# ==============================
# Send Video to Telegram
# ==============================

def send_video(path, caption):

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo"

    with open(path, "rb") as video_file:

        response = requests.post(
            url,
            data={
                "chat_id": CHAT_ID,
                "caption": caption,
            },
            files={
                "video": (
                    "daily_story.mp4",
                    video_file,
                    "video/mp4",
                ),
            },
            timeout=180,
        )

    response.raise_for_status()

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(
            f"Telegram video error: {data}"
        )

    print("Video sent to Telegram successfully.")


# ==============================
# Main Function
# ==============================

def main():

    print("Preparing Persian story...")

    story = make_persian_story()

    send_message(
        "🎬 داستان امروز شما در حال آماده‌سازی است..."
    )

    prompt = (
        "Create an 8-second cinematic high-quality "
        "3D animated cartoon scene. "
        "A beautiful white pigeon named Barfi "
        "in a peaceful traditional village. "
        "Warm sunlight, colorful houses, expressive "
        "character animation, gentle camera movement, "
        "family-friendly atmosphere, detailed 3D cartoon "
        "style, 16:9 widescreen. "
        "No text, no subtitles, no watermark."
    )

    print("Creating 3D video with Agnes...")

    video_id = create_video(prompt)

    print("Waiting for video generation...")

    video_url = wait_for_video(video_id)

    print("Downloading generated video...")

    video_path = download_video(video_url)

    print("Sending Persian story...")

    send_message(
        "📖 داستان روزانه شما\n\n" + story
    )

    print("Sending generated video...")

    send_video(
        video_path,
        "🎥 کلیپ سه‌بعدی داستان امروز"
    )

    print("All tasks completed successfully.")


# ==============================
# Run Application
# ==============================

if __name__ == "__main__":
    main()
