
import asyncio
from pathlib import Path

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
