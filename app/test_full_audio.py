
import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.story_generator import generate_story
from app.media import generate_media


async def main():
    print("در حال تولید داستان تازه ضحی...")

    story = generate_story()

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    story_file = output_dir / "story.json"

    story_file.write_text(
        json.dumps(
            story,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("عنوان داستان:", story["title"])
    print("تعداد صحنه‌ها:", len(story["scenes"]))

    print("در حال ساخت صدای فارسی و زیرنویس...")

    audio, subtitles = await generate_media(story)

    if not Path(audio).exists():
        raise RuntimeError("فایل صوتی ساخته نشد.")

    if not Path(subtitles).exists():
        raise RuntimeError("فایل زیرنویس ساخته نشد.")

    print("آزمایش موفق بود!")
    print("داستان:", story_file)
    print("صدا:", audio)
    print("زیرنویس:", subtitles)


if __name__ == "__main__":
    asyncio.run(main())
