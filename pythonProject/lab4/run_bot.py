"""Точка входа Telegram-бота «Афиша мероприятий» (вариант 15)."""

import logging
import sys

from bot.config import BotConfig
from bot.telegram_bot import build_application


def main() -> int:
    """Настраивает логирование и запускает long polling бота."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        config = BotConfig.from_env()
    except RuntimeError as exc:
        print(f"Ошибка конфигурации: {exc}", file=sys.stderr)
        return 1

    application = build_application(config)
    logging.info("Бот запущен. Ожидание сообщений...")
    application.run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
