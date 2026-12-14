
import os
import time
import requests

# =====================================
# Configuration
# =====================================

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
REPLICATE_API_TOKEN = os.environ["REPLICATE_API_TOKEN"]

MODEL_URL = (
    "https://api.replicate.com/v1/models/"
    "minimax/video-01/predictions"
)

API_BASE = "https://api.replicate.com/v1"


# =====================================
# Persian Story
# =====================================

def make_persian_story():

    return (
        "🕊️ راز کبوتر سفید\n\n"
        "در دهکده‌ای زیبا، کبوتر سفیدی به نام برفی زندگی می‌کرد. "
        "روزی پسربچه‌ای به نام احمد، کبوتر را در باغی پیدا کرد. "
        "بال کبوتر زخمی شده بود و نمی‌توانست پرواز کند.\n\n"
        "احمد با مهربانی از او مراقبت کرد و هر روز برایش آب و غذا آورد. "
        "چند روز بعد، کبوتر دوباره توانست پرواز کند.\n\n"
        "برفی پیش از رفتن، چند بار دور احمد چرخید و سپس به آسمان رفت.\n\n"
        "احمد فهمید که مهربانی، حتی اگر کوچک باشد، "
        "می‌تواند زندگی موجودی را تغییر دهد.\n\n"
        "❤️ پیام داستان: با مهربانی دنیا را زیباتر کنیم."
    )


# =====================================
# Telegram Message
# =====================================

def send_message(text):

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": text
        },
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(f"Telegram error: {data}")

    return data


# =====================================
# Replicate API Headers
# =====================================

def replicate_headers():

    return {
        "Authorization": f"Bearer {REPLICATE_API_TOKEN}",
        "Content-Type": "application/json"
    }


# =====================================
# Create Video
# =====================================

def create_video(prompt):

    print("Connecting to Replicate...")

    payload = {
        "input": {
            "prompt": prompt,
            "prompt_optimizer": True
        }
    }

    response = requests.post(
        MODEL_URL,
        headers={
            **replicate_headers(),
            "Prefer": "wait=60"
        },
        json=payload,
        timeout=90
    )

    if not response.ok:
        raise RuntimeError(
            f"Replicate error {response.status_code}: "
            f"{response.text[:2000]}"
        )

    data = response.json()

    prediction_id = data.get("id")

    if not prediction_id:
        raise RuntimeError(
            f"Prediction ID missing: {data}"
        )

    print("Prediction created:", prediction_id)

    return data


# =====================================
# Wait for Video
# =====================================

def wait_for_video(prediction):

    prediction_id = prediction["id"]

    get_url = (
        prediction.get("urls", {}).get("get")
        or f"{API_BASE}/predictions/{prediction_id}"
    )

    for attempt in range(90):

        status = prediction.get("status")

        print(
            f"Video status: {status} "
            f"({attempt + 1}/90)"
        )

        if status == "succeeded":

            output = prediction.get("output")

            if isinstance(output, str):
                return output

            if isinstance(output, list) and output:
                return output[0]

            raise RuntimeError(
                f"Video output missing: {output}"
            )

        if status in ("failed", "canceled"):

            raise RuntimeError(
                "Video generation failed: "
                + str(prediction.get("error"))
                + "\n"
                + str(prediction.get("logs", ""))[-2000:]
            )

        time.sleep(10)

        response = requests.get(
            get_url,
            headers=replicate_headers(),
            timeout=60
        )

        if not response.ok:
            raise RuntimeError(
                f"Replicate status error "
                f"{response.status_code}: {response.text[:1500]}"
            )

        prediction = response.json()

    raise TimeoutError(
        "Video generation timed out."
    )


# =====================================
# Download Video
# =====================================

def download_video(video_url):

    print("Downloading video...")

    response = requests.get(
        video_url,
        stream=True,
        timeout=180
    )

    response.raise_for_status()

    path = "daily_story.mp4"

    with open(path, "wb") as file:

        for chunk in response.iter_content(
            chunk_size=1024 * 1024
        ):

            if chunk:
                file.write(chunk)

    if os.path.getsize(path) == 0:
        raise RuntimeError("Downloaded video is empty.")

    print("Video downloaded successfully.")

    return path


# =====================================
# Send Video to Telegram
# =====================================

def send_video(path, caption):

    print("Sending video to Telegram...")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo"

    with open(path, "rb") as video_file:

        response = requests.post(
            url,
            data={
                "chat_id": CHAT_ID,
                "caption": caption
            },
            files={
                "video": (
                    "daily_story.mp4",
                    video_file,
                    "video/mp4"
                )
            },
            timeout=300
        )

    response.raise_for_status()

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(
            f"Telegram video error: {data}"
        )

    print("Video sent successfully.")


# =====================================
# Main
# =====================================

def main():

    print("Preparing Persian story...")

    story = make_persian_story()

    send_message(
        "🎬 داستان امروز شما در حال تولید ویدیو است..."
    )

    prompt = (
        "Create a beautiful cinematic 3D animated cartoon "
        "scene for a family-friendly animated movie. "
        "A cute white pigeon named Barfi is flying over "
        "a peaceful traditional Afghan village. "
        "Colorful village houses, beautiful gardens, "
        "warm golden sunlight, detailed feathers, "
        "high quality 3D character animation, "
        "smooth cinematic camera movement, "
        "emotional and magical atmosphere. "
        "Wide cinematic composition. "
        "No text, no subtitles, no watermark."
    )

    print("Creating video with MiniMax...")

    prediction = create_video(prompt)

    print("Waiting for video generation...")

    video_url = wait_for_video(prediction)

    print("Video generated successfully.")

    video_path = download_video(video_url)

    print("Sending Persian story...")

    send_message(story)

    send_video(
        video_path,
        "🕊️ راز کبوتر سفید | انیمیشن سه‌بعدی"
    )

    print("All tasks completed successfully.")


# =====================================
# Start
# =====================================

if __name__ == "__main__":
    main()
