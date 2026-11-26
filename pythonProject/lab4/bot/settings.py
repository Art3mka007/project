"""Хранение и валидация пользовательских настроек бота в формате JSON."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from .config import CATEGORIES, CITIES, VALID_LIMITS


class SettingsError(Exception):
    """Ошибка работы с пользовательскими настройками."""


@dataclass
class UserSettings:
    """Персональные настройки пользователя для ленты афиши."""

    city: str = "msk"
    category: str = "all"
    limit: int = 5
    free_only: bool = False

    def __post_init__(self) -> None:
        if self.city not in CITIES:
            self.city = "msk"
        if self.category not in CATEGORIES:
            self.category = "all"
        if self.limit not in VALID_LIMITS:
            self.limit = 5
        self.free_only = bool(self.free_only)

    def to_dict(self) -> dict[str, Any]:
        """Преобразует настройки в JSON-совместимый словарь."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "UserSettings":
        """Безопасно восстанавливает настройки из словаря."""
        if not isinstance(data, dict):
            return cls()
        raw_limit = data.get("limit", 5)
        try:
            limit = int(raw_limit)
        except (TypeError, ValueError):
            limit = 5
        return cls(
            city=str(data.get("city", "msk")),
            category=str(data.get("category", "all")),
            limit=limit,
            free_only=bool(data.get("free_only", False)),
        )


class UserSettingsStore:
    """Файловое хранилище настроек пользователей с защитой от сбоев."""

    def __init__(self, file_path: Path) -> None:
        self._path = Path(file_path)
        self._cache: dict[str, UserSettings] = self._load_all()

    def _load_all(self) -> dict[str, UserSettings]:
        if not self._path.exists():
            return {}
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            # При повреждении файла настроек бот не падает, а стартует чисто.
            return {}
        if not isinstance(raw, dict):
            return {}

        result: dict[str, UserSettings] = {}
        for user_key, value in raw.items():
            result[str(user_key)] = UserSettings.from_dict(value)
        return result

    def _save_all(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                uid: settings.to_dict()
                for uid, settings in self._cache.items()
            }
            self._path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as exc:
            raise SettingsError(
                f"Не удалось сохранить настройки: {exc}"
            ) from exc

    def get(self, user_id: int) -> UserSettings:
        """Возвращает настройки пользователя (или значения по умолчанию)."""
        key = str(user_id)
        if key not in self._cache:
            self._cache[key] = UserSettings()
        return self._cache[key]

    def update(self, user_id: int, **changes: Any) -> UserSettings:
        """Обновляет отдельные поля настроек и сохраняет их на диск."""
        current = self.get(user_id)
        merged = {**current.to_dict(), **changes}
        updated = UserSettings.from_dict(merged)
        self._cache[str(user_id)] = updated
        self._save_all()
        return updated

    def reset(self, user_id: int) -> UserSettings:
        """Сбрасывает настройки пользователя к значениям по умолчанию."""
        default_settings = UserSettings()
        self._cache[str(user_id)] = default_settings
        self._save_all()
        return default_settings
