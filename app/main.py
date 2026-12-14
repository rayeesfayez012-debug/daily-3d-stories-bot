
import os
import time
import uuid
import requests


# =========================================
# CONFIGURATION
# =========================================

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

REPLICATE_TOKEN = os.getenv("REPLICATE_API_TOKEN")
KLING_KEY = os.getenv("KLING_API_KEY")
RUNWARE_KEY = os.getenv("RUNWARE_API_KEY")

VIDEO_FILE = "daily_story.mp4"

REQUEST_TIMEOUT = 90
POLL_INTERVAL = 5
MAX_POLLS = 36


# =========================================
# ERRORS
# =========================================

class ProviderError(Exception):
    def __init__(self, provider, message, retryable=True):
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


def check_configuration():

    missing = []

    if not BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")

    if not CHAT_ID:
        missing.append("TELEGRAM_CHAT_ID")

    if not any([REPLICATE_TOKEN, KLING_KEY, RUNWARE_KEY]):
        missing.append(
            "At least one video API key"
        )

    if missing:
        raise RuntimeError(
            "Missing GitHub Secrets: "
            + ", ".join(missing)
        )


def classify_http_error(provider, response):

    status = response.status_code
    message = response.text[:1500]

    if status in (400, 401, 403, 404):
        retryable = False

    elif status in (402, 408, 409, 425, 429):
        retryable = True

    elif status >= 500:
        retryable = True

    else:
        retryable = False

    raise ProviderError(
        provider,
        f"HTTP {status}: {message}",
        retryable
    )


# =========================================
# PERSIAN STORY
# =========================================

def make_persian_story():

    return (
        "🕊️ راز کبوتر سفید\n\n"
        "در دهکده‌ای زیبا، کبوتر سفیدی به نام برفی "
        "زندگی می‌کرد.\n\n"
        "روزی پسربچه‌ای به نام احمد، او را در باغی پیدا کرد. "
        "بال کبوتر زخمی شده بود و نمی‌توانست پرواز کند.\n\n"
        "احمد با مهربانی از او مراقبت کرد و هر روز "
        "برای او آب و غذا آورد.\n\n"
        "چند روز بعد، برفی دوباره توانست پرواز کند. "
        "او چند بار دور احمد چرخید و سپس به آسمان رفت.\n\n"
        "احمد فهمید که مهربانی، حتی اگر کوچک باشد، "
        "می‌تواند زندگی موجودی را تغییر دهد.\n\n"
        "❤️ پیام داستان: با مهربانی دنیا را زیباتر کنیم."
    )


# =========================================
# VIDEO PROMPT
# =========================================

def make_video_prompt():

    return (
        "A beautiful cinematic 3D animated cartoon "
        "for a family friendly animated movie. "

        "A cute white pigeon named Barfi is flying "
        "over a peaceful traditional Afghan village. "

        "A 12 year old Afghan boy named Ahmad, "
        "with black hair and blue clothes, watches "
        "the pigeon with a happy expression. "

        "Beautiful gardens, traditional village houses, "
        "warm golden sunlight, detailed feathers, "
        "high quality 3D animation, expressive characters, "
        "smooth cinematic camera movement, "
        "emotional magical atmosphere. "

        "Keep the same character appearance throughout "
        "the scene. Wide 16:9 composition. "

        "No text, no subtitles, no watermark."
    )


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

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(
            f"Telegram error: {data}"
        )

    return data


def send_message(message):

    telegram_request(
        "sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": message
        }
    )


def send_video(path, caption):

    print("Sending video to Telegram...")

    with open(path, "rb") as video_file:

        telegram_request(
            "sendVideo",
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
            }
        )

    print("Telegram video sent.")


# =========================================
# DOWNLOAD VIDEO
# =========================================

def download_video(video_url):

    print("Downloading generated video...")

    response = requests.get(
        video_url,
        stream=True,
        timeout=180
    )

    response.raise_for_status()

    with open(VIDEO_FILE, "wb") as file:

        for chunk in response.iter_content(
            chunk_size=1024 * 1024
        ):

            if chunk:
                file.write(chunk)

    if not os.path.exists(VIDEO_FILE):
        raise RuntimeError("Video file not found.")

    if os.path.getsize(VIDEO_FILE) == 0:
        raise RuntimeError("Video file is empty.")

    return VIDEO_FILE


# =========================================
# PROVIDER 1: MINIMAX / REPLICATE
# =========================================

def generate_with_replicate(prompt):

    provider = "MiniMax / Replicate"

    if not REPLICATE_TOKEN:
        raise ProviderError(
            provider,
            "API key not configured.",
            True
        )

    print("Trying MiniMax through Replicate...")

    base_url = (
        "https://api.replicate.com/v1"
    )

    headers = {
        "Authorization": f"Bearer {REPLICATE_TOKEN}",
        "Content-Type": "application/json"
    }

    create_url = (
        f"{base_url}/models/"
        "minimax/video-01/predictions"
    )

    response = requests.post(
        create_url,
        headers={
            **headers,
            "Prefer": "wait=60"
        },
        json={
            "input": {
                "prompt": prompt,
                "prompt_optimizer": True
            }
        },
        timeout=REQUEST_TIMEOUT
    )

    if not response.ok:
        classify_http_error(provider, response)

    prediction = response.json()

    prediction_id = prediction.get("id")

    if not prediction_id:
        raise ProviderError(
            provider,
            f"Prediction ID missing: {prediction}",
            True
        )

    get_url = (
        prediction.get("urls", {}).get("get")
        or f"{base_url}/predictions/{prediction_id}"
    )

    for attempt in range(MAX_POLLS):

        status = prediction.get("status")

        print(
            f"MiniMax status: {status} "
            f"({attempt + 1}/{MAX_POLLS})"
        )

        if status == "succeeded":

            output = prediction.get("output")

            if isinstance(output, str):
                return output

            if isinstance(output, list) and output:
                return output[0]

            raise ProviderError(
                provider,
                f"Video output missing: {output}",
                True
            )

        if status in ("failed", "canceled"):

            error = str(prediction.get("error", ""))

            retry_words = (
                "credit",
                "billing",
                "quota",
                "rate limit",
                "overload",
                "unavailable",
                "timeout",
                "capacity"
            )

            retryable = any(
                word in error.lower()
                for word in retry_words
            )

            raise ProviderError(
                provider,
                f"Generation failed: {error}",
                retryable
            )

        time.sleep(POLL_INTERVAL)

        response = requests.get(
            get_url,
            headers=headers,
            timeout=REQUEST_TIMEOUT
        )

        if not response.ok:
            classify_http_error(provider, response)

        prediction = response.json()

    raise ProviderError(
        provider,
        "MiniMax generation timed out.",
        True
    )


# =========================================
# PROVIDER 2: KLING AI
# =========================================

def generate_with_kling(prompt):

    provider = "Kling AI"

    if not KLING_KEY:
        raise ProviderError(
            provider,
            "API key not configured.",
            True
        )

    print("Trying Kling AI...")

    base_url = (
        "https://api-singapore.klingai.com"
    )

    headers = {
        "Authorization": f"Bearer {KLING_KEY}",
        "Content-Type": "application/json"
    }

    response = requests.post(
        f"{base_url}/text-to-video/kling-3.0",
        headers=headers,
        json={
            "prompt": prompt,
            "settings": {
                "resolution": "720p",
                "aspect_ratio": "16:9",
                "duration": 5,
                "audio": "off",
                "multi_shot": False
            },
            "options": {
                "watermark_info": {
                    "enabled": False
                }
            }
        },
        timeout=REQUEST_TIMEOUT
    )

    if not response.ok:
        classify_http_error(provider, response)

    result = response.json()

    if result.get("code") != 0:
        message = str(result.get("message", result))

        retry_words = (
            "quota",
            "balance",
            "credit",
            "capacity",
            "overload",
            "busy",
            "temporarily",
            "rate"
        )

        retryable = any(
            word in message.lower()
            for word in retry_words
        )

        raise ProviderError(
            provider,
            message,
            retryable
        )

    task_id = (
        result.get("data", {}).get("id")
    )

    if not task_id:
        raise ProviderError(
            provider,
            f"Kling task ID missing: {result}",
            True
        )

    for attempt in range(MAX_POLLS):

        print(
            f"Kling checking task "
            f"({attempt + 1}/{MAX_POLLS})"
        )

        time.sleep(POLL_INTERVAL)

        response = requests.get(
            f"{base_url}/tasks",
            headers=headers,
            params={
                "task_ids": task_id
            },
            timeout=REQUEST_TIMEOUT
        )

        if not response.ok:
            classify_http_error(provider, response)

        result = response.json()

        tasks = result.get("data", [])

        if not tasks:
            continue

        task = tasks[0]
        status = task.get("status")

        print("Kling status:", status)

        if status == "succeeded":

            outputs = task.get("outputs", [])

            for item in outputs:

                if (
                    item.get("type") == "video"
                    and item.get("url")
                ):
                    return item["url"]

            raise ProviderError(
                provider,
                "Kling completed but video URL is missing.",
                True
            )

        if status == "failed":

            message = str(task.get("message", ""))

            raise ProviderError(
                provider,
                f"Kling task failed: {message}",
                False
            )

    raise ProviderError(
        provider,
        "Kling generation timed out.",
        True
    )


# =========================================
# PROVIDER 3: RUNWARE
# =========================================

def generate_with_runware(prompt):

    provider = "Runware"

    if not RUNWARE_KEY:
        raise ProviderError(
            provider,
            "API key not configured.",
            True
        )

    print("Trying Runware...")

    api_url = "https://api.runware.ai/v1"

    headers = {
        "Authorization": f"Bearer {RUNWARE_KEY}",
        "Content-Type": "application/json"
    }

    task_id = str(uuid.uuid4())

    payload = [
        {
            "taskType": "videoInference",
            "taskUUID": task_id,
            "model": "minimax:h3@max-turbo",
            "positivePrompt": prompt,
            "width": 1280,
            "height": 720,
            "duration": 5,
            "deliveryMethod": "async"
        }
    ]

    response = requests.post(
        api_url,
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT
    )

    if not response.ok:
        classify_http_error(provider, response)

    result = response.json()

    errors = result.get("errors", [])

    if errors:

        message = str(errors[0])

        retry_words = (
            "balance",
            "credit",
            "quota",
            "rate",
            "overload",
            "timeout",
            "unavailable",
            "capacity"
        )

        retryable = any(
            word in message.lower()
            for word in retry_words
        )

        raise ProviderError(
            provider,
            message,
            retryable
        )

    data = result.get("data", [])

    video_url = None

    for item in data:

        if item.get("videoURL"):
            video_url = item["videoURL"]
            break

    if video_url:
        return video_url

    for attempt in range(MAX_POLLS):

        print(
            f"Runware checking task "
            f"({attempt + 1}/{MAX_POLLS})"
        )

        time.sleep(POLL_INTERVAL)

        response = requests.post(
            api_url,
            headers=headers,
            json=[
                {
                    "taskType": "getResponse",
                    "taskUUID": task_id
                }
            ],
            timeout=REQUEST_TIMEOUT
        )

        if not response.ok:
            classify_http_error(provider, response)

        result = response.json()

        errors = result.get("errors", [])

        if errors:

            message = str(errors[0])

            retry_words = (
                "balance",
                "credit",
                "quota",
                "rate",
                "overload",
                "timeout",
                "unavailable",
                "capacity"
            )

            retryable = any(
                word in message.lower()
                for word in retry_words
            )

            raise ProviderError(
                provider,
                message,
                retryable
            )

        for item in result.get("data", []):

            status = item.get("status")

            print("Runware status:", status)

            if item.get("videoURL"):
                return item["videoURL"]

            if status == "error":

                raise ProviderError(
                    provider,
                    str(item),
                    False
                )

    raise ProviderError(
        provider,
        "Runware generation timed out.",
        True
    )


# =========================================
# AUTOMATIC FALLBACK
# =========================================

def generate_video(prompt):

    providers = [
        (
            "MiniMax",
            generate_with_replicate
        ),
        (
            "Kling",
            generate_with_kling
        ),
        (
            "Runware",
            generate_with_runware
        )
    ]

    errors = []

    for name, function in providers:

        print("\n==============================")
        print("Provider:", name)
        print("==============================")

        try:

            video_url = function(prompt)

            if video_url:
                print(
                    "Video generated by:",
                    name
                )
                return video_url

        except ProviderError as error:

            print(
                f"{error.provider} error: {error}"
            )

            errors.append(
                f"{error.provider}: {error}"
            )

            if not error.retryable:

                print(
                    "This is not a retryable error. "
                    "Stopping provider fallback."
                )

                break

            print(
                "Trying the next provider..."
            )

        except requests.RequestException as error:

            print(
                f"{name} network error: {error}"
            )

            errors.append(
                f"{name}: {error}"
            )

            print(
                "Trying the next provider..."
            )

    raise RuntimeError(
        "All available video providers failed:\n"
        + "\n".join(errors)
    )


# =========================================
# MAIN
# =========================================

def main():

    check_configuration()

    print("Preparing Persian story...")

    story = make_persian_story()

    prompt = make_video_prompt()

    send_message(
        "🎬 داستان امروز در حال تولید ویدیو است...\n"
        "لطفاً کمی منتظر بمانید."
    )

    print("Starting automatic video generation...")

    video_url = generate_video(prompt)

    print("Video generation completed.")

    video_path = download_video(video_url)

    send_message(story)

    send_video(
        video_path,
        "🕊️ راز کبوتر سفید | انیمیشن سه‌بعدی"
    )

    print("All tasks completed successfully.")


if __name__ == "__main__":
    main()
