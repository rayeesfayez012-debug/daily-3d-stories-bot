import os
import random
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

def make_persian_story():
    # Safe starter content. Replace with a connected text-generation API later.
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
    return random.choice(openings) + "\n\n" + (
        "قهرمان داستان با شجاعت به دوستانش کمک کرد و در مسیر، "
        "یاد گرفت که نباید از پرسیدن و یادگرفتن بترسد. "
    ) + random.choice(endings)

def send_message(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    response = requests.post(
        url,
        json={"chat_id": CHAT_ID, "text": text},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram API error: {data}")
    return data

def main():
    story = make_persian_story()
    message = (
        "🎬 داستان روزانه شما\n\n"
        f"{story}\n\n"
        "ℹ️ این نسخه آزمایشی فقط داستان را می‌فرستد. "
        "تولید ویدیوی سه‌بعدی پس از انتخاب و اتصال سرویس ویدیویی فعال می‌شود."
    )
    send_message(message)
    print("Story message sent successfully.")

if __name__ == "__main__":
    main()
