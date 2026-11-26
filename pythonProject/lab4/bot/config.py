"""Конфигурация бота, доступные города, категории и настройки API."""

from dataclasses import dataclass
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_ENV_PATH = BASE_DIR / ".env"
DEFAULT_SETTINGS_PATH = DATA_DIR / "user_settings.json"
DEFAULT_FALLBACK_PATH = DATA_DIR / "fallback_events.json"

KUDAGO_EVENTS_URL = "https://kudago.com/public-api/v1.4/events/"
KUDAGO_SEARCH_URL = "https://kudago.com/public-api/v1.4/search/"

CITIES: dict[str, str] = {
    "msk": "Москва",
    "spb": "Санкт-Петербург",
    "kzn": "Казань",
    "ekb": "Екатеринбург",
    "nsk": "Новосибирск",
}

CATEGORIES: dict[str, str] = {
    "all": "Все категории",
    "cinema": "Кино",
    "theater": "Театр",
    "concert": "Концерты",
    "exhibition": "Выставки",
}

VALID_LIMITS: tuple[int, ...] = (3, 5, 10)


def _read_dotenv_value(env_path: Path, key: str) -> str:
    """Считывает значение переменной из локального файла .env."""
    if not env_path.exists() or not env_path.is_file():
        return ""
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return ""
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() == key:
            return v.strip().strip('"').strip("'")
    return ""


@dataclass(frozen=True)
class BotConfig:
    """Параметры запуска и подключения к внешним сервисам."""

    token: str
    settings_path: Path = DEFAULT_SETTINGS_PATH
    fallback_path: Path = DEFAULT_FALLBACK_PATH
    request_timeout: float = 8.0

    @classmethod
    def from_env(cls, env_path: Path = DEFAULT_ENV_PATH) -> "BotConfig":
        """Загружает конфигурацию из окружения или файла .env."""
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            token = _read_dotenv_value(env_path, "TELEGRAM_BOT_TOKEN")
        if not token:
            raise RuntimeError(
                "Не задана переменная окружения TELEGRAM_BOT_TOKEN. "
                "Скопируйте .env.example в .env или экспортируйте токен."
            )
        return cls(token=token)
