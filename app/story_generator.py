
import os
import json
from pathlib import Path
from openai import OpenAI

MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
HISTORY_FILE = Path("story_history.json")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

DUHA_LOOK = (
    "Duha is a cute, slightly chubby little girl with a round fair face, "
    "prominent cheeks, large brown eyes, golden blonde braided hair, "
    "and a blue dress with pink decorations. "
    "High-quality cinematic 3D cartoon animation. "
    "Her face, hair, body proportions and clothes must remain consistent."
)


def read_history():
    if not HISTORY_FILE.exists():
        return []

    try:
        return json.loads(
            HISTORY_FILE.read_text(encoding="utf-8")
        )
    except Exception:
        return []


def save_history(history):
    HISTORY_FILE.write_text(
        json.dumps(
            history[-30:],
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def generate_story():

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing.")

    history = read_history()

    previous_stories = [
        item.get("title", "")
        for item in history[-15:]
    ]

    prompt = f"""
Create one completely new Persian children's fantasy story.

MAIN HERO:
Duha, a little girl whose appearance must remain exactly:
{DUHA_LOOK}

STORY RULES:
- Write naturally in Persian.
- Make the story magical, emotional and adventurous.
- Every episode must have a different plot.
- Do not repeat previous stories.
- Duha must be the main hero.
- Give the story a meaningful and kind moral.
- Include natural conversations between characters.
- Create exactly 6 video scenes.
- Each scene should be suitable for a 15-second video.
- The complete narration should be suitable for a 90-second story.
- Each scene must have narration, dialogue and a detailed English visual prompt.
- Do not include subtitles or written text inside video prompts.

PREVIOUS STORY TITLES:
{json.dumps(previous_stories, ensure_ascii=False)}

Return ONLY valid JSON in this format:

{{
  "title": "عنوان داستان",
  "moral": "پیام داستان",
  "scenes": [
    {{
      "narration": "متن فارسی راوی",
      "dialogue": "گفتگوی شخصیت‌ها به فارسی",
      "visual_prompt": "Detailed English cinematic 3D video prompt"
    }}
  ]
}}
"""

    response = client.responses.create(
        model=MODEL,
        input=prompt,
        max_output_tokens=4500
    )

    raw = response.output_text.strip()

    if raw.startswith("```"):
        raw = raw.replace("```json", "", 1)
        raw = raw.rsplit("```", 1)[0].strip()

    story = json.loads(raw)

    scenes = story.get("scenes", [])

    if len(scenes) != 6:
        raise RuntimeError(
            "Story must contain exactly 6 scenes."
        )

    for scene in scenes:
        if not all(
            scene.get(key)
            for key in ("narration", "dialogue", "visual_prompt")
        ):
            raise RuntimeError("A scene is missing required content.")

        scene["visual_prompt"] += (
            "\nCharacter consistency: " + DUHA_LOOK
        )

    history.append({
        "title": story["title"],
        "moral": story["moral"]
    })

    save_history(history)

    return story


if __name__ == "__main__":

    result = generate_story()

    print("\n" + result["title"])
    print(result["moral"])

    for number, scene in enumerate(
        result["scenes"], 1
    ):
        print(f"\nScene {number}")
        print(scene["narration"])
        print(scene["dialogue"])
