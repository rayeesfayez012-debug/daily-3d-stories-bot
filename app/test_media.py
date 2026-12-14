
import asyncio
import sys
from pathlib import Path

# اضافه کردن مسیر اصلی پروژه به Python
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.media import generate_media

test_story = {
    "title": "آزمایش صدای ضحی",
    "scenes": [
        {
            "narration": "سلام دوستان عزیز! امروز ضحی به یک ماجرای جادویی می‌رود.",
            "dialogue": "ضحی گفت: چه جای زیبایی! بیایید ماجراجویی را آغاز کنیم."
        }
    ]
}

async def main():
    audio, subtitles = await generate_media(test_story)

    if not Path(audio).exists():
        raise RuntimeError("فایل صوتی ساخته نشد.")

    if not Path(subtitles).exists():
        raise RuntimeError("فایل زیرنویس ساخته نشد.")

    print("آزمایش موفق بود!")
    print("فایل صوتی:", audio)
    print("فایل زیرنویس:", subtitles)

asyncio.run(main())
