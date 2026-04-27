# Telegram-бот “оживление фото”

Бот принимает фото в Telegram, отправляет его в Replicate/Kling image-to-video и возвращает готовое MP4. Опционально может отправлять как GIF-анимацию, если включить `SEND_AS_GIF=true`.

## Что нужно

1. Telegram token от BotFather.
2. Replicate API token: https://replicate.com/account/api-tokens
3. Python 3.10+.

## Запуск локально

```bash
cd photo_animator_bot
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

Открой `.env` и вставь токены:

```env
TELEGRAM_BOT_TOKEN=...
REPLICATE_API_TOKEN=...
```

Запуск:

```bash
python bot.py
```

После запуска отправь боту фото. Можно также отправить подпись к фото — она будет использована как prompt для движения.

## Команды

- `/start` — инструкция.
- `/help` — помощь.
- `/settings` — текущие настройки.

## Настройки в `.env`

- `VIDEO_PROMPT` — prompt по умолчанию.
- `VIDEO_DURATION` — обычно `5` или `10`, зависит от модели.
- `VIDEO_ASPECT_RATIO` — например `1:1`, `16:9`, `9:16`.
- `SEND_AS_GIF=true` — отправлять результат как анимацию Telegram, а не видео.

## Важно

Генерация видео платная на стороне Replicate. Ссылки output-файлов Replicate для API обычно временные, поэтому бот сразу скачивает результат и отправляет файл в Telegram.
