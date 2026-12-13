# Daily 3D Stories Bot

Cloud-run starter for a Persian daily-story Telegram bot.

## Current scope
- Runs on GitHub Actions on a daily schedule or manually.
- Generates a Persian story locally in the workflow as a safe starter.
- Sends a text status/story to Telegram.
- Video generation is intentionally an adapter placeholder: no free, unlimited 3D video API is assumed.

## Required GitHub Actions secrets
- `TELEGRAM_BOT_TOKEN`: token from BotFather. Never commit it.
- `TELEGRAM_CHAT_ID`: your personal Telegram chat ID (see setup below).

## Setup
1. Upload the contents of this folder into your repository's root.
2. In Telegram, open your bot and press Start.
3. Add the two secrets under Settings -> Secrets and variables -> Actions.
4. Run Actions -> Daily story bot -> Run workflow to test.

## Find your chat ID
After pressing Start in your bot, temporarily open this URL in a browser (replace TOKEN locally; do not share it):
`https://api.telegram.org/botTOKEN/getUpdates`
Find `message.chat.id` in the response. Do not paste your token into public places.

## Important
GitHub Actions is suitable for orchestration, not GPU video rendering. The included workflow does not claim to produce a finished 2-minute 3D video yet. A real video provider with a usable free API quota must be selected and configured first.
