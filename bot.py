import asyncio
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

import httpx
import replicate
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN", "").strip()
REPLICATE_MODEL = os.getenv("REPLICATE_MODEL", "kwaivgi/kling-v1.6-standard").strip()
DEFAULT_PROMPT = os.getenv(
    "VIDEO_PROMPT",
    "Animate this photo with natural subtle motion, realistic movement, cinematic quality",
).strip()
VIDEO_DURATION = os.getenv("VIDEO_DURATION", "5").strip()
VIDEO_ASPECT_RATIO = os.getenv("VIDEO_ASPECT_RATIO", "1:1").strip()
SEND_AS_GIF = os.getenv("SEND_AS_GIF", "false").lower() in {"1", "true", "yes", "y"}

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("Заполни TELEGRAM_BOT_TOKEN в .env")
if not REPLICATE_API_TOKEN:
    raise RuntimeError("Заполни REPLICATE_API_TOKEN в .env")

os.environ["REPLICATE_API_TOKEN"] = REPLICATE_API_TOKEN

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("photo_animator_bot")

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()


def _extract_video_url(output: Any) -> str:
    """Replicate models may return FileOutput, URL string, list, or dict."""
    if output is None:
        raise RuntimeError("Модель не вернула output")

    if hasattr(output, "url"):
        return str(output.url)

    if isinstance(output, str):
        return output

    if isinstance(output, list) and output:
        return _extract_video_url(output[0])

    if isinstance(output, dict):
        for key in ("video", "output", "url", "file"):
            if key in output and output[key]:
                return _extract_video_url(output[key])

    raise RuntimeError(f"Не удалось понять формат output: {type(output)} {output}")


async def download_file(url: str) -> bytes:
    async with httpx.AsyncClient(timeout=180) as client:
        response = await client.get(url, follow_redirects=True)
        response.raise_for_status()
        return response.content


async def animate_photo(photo_path: Path, prompt: str) -> bytes:
    def run_model() -> str:
        # Kling v1.6 Standard on Replicate uses start_image as the first frame.
        with photo_path.open("rb") as image_file:
            output = replicate.run(
                REPLICATE_MODEL,
                input={
                    "prompt": prompt,
                    "start_image": image_file,
                    "duration": int(VIDEO_DURATION),
                    "aspect_ratio": VIDEO_ASPECT_RATIO,
                    "cfg_scale": 0.5,
                },
            )
        return _extract_video_url(output)

    video_url = await asyncio.to_thread(run_model)
    return await download_file(video_url)


@dp.message(Command("start"))
async def start(message: Message) -> None:
    await message.answer(
        "Привет! Пришли фото, и я оживлю его в короткое видео.\n\n"
        "Можно добавить подпись к фото — например: “улыбка, лёгкое движение камеры”. "
        "Если подписи нет, использую стандартное плавное движение."
    )


@dp.message(Command("help"))
async def help_cmd(message: Message) -> None:
    await message.answer(
        "Как пользоваться:\n"
        "1. Отправь фото.\n"
        "2. Подожди генерацию.\n"
        "3. Получи MP4 или GIF, если SEND_AS_GIF=true.\n\n"
        "Лучше отправлять чёткие фото с одним главным объектом."
    )


@dp.message(Command("settings"))
async def settings(message: Message) -> None:
    await message.answer(
        f"Модель: {REPLICATE_MODEL}\n"
        f"Длительность: {VIDEO_DURATION}s\n"
        f"Соотношение: {VIDEO_ASPECT_RATIO}\n"
        f"Формат отправки: {'GIF/animation' if SEND_AS_GIF else 'MP4/video'}\n"
        f"Prompt по умолчанию: {DEFAULT_PROMPT}"
    )


@dp.message(F.photo)
async def handle_photo(message: Message) -> None:
    status = await message.answer("Фото получил. Запускаю оживление…")
    photo = message.photo[-1]
    prompt = (message.caption or DEFAULT_PROMPT).strip()

    with tempfile.TemporaryDirectory() as tmpdir:
        photo_path = Path(tmpdir) / "input.jpg"
        try:
            await bot.download(photo.file_id, destination=photo_path)
            await status.edit_text("Генерирую видео. Это может занять некоторое время…")
            video_bytes = await animate_photo(photo_path, prompt)

            filename = "animated.mp4"
            input_file = BufferedInputFile(video_bytes, filename=filename)

            if SEND_AS_GIF:
                await message.answer_animation(input_file, caption="Готово ✨")
            else:
                await message.answer_video(input_file, caption="Готово ✨", supports_streaming=True)

            await status.delete()
        except Exception as exc:
            log.exception("Generation failed")
            await status.edit_text(
                "Не получилось оживить фото.\n\n"
                f"Ошибка: {exc}\n\n"
                "Проверь токен Replicate, баланс, доступность модели и настройки `.env`."
            )


@dp.message()
async def fallback(message: Message) -> None:
    await message.answer("Пришли фото — я оживлю его в видео.")


async def main() -> None:
    log.info("Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
