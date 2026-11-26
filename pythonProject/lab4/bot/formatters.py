"""Форматирование сообщений Telegram-бота «Афиша мероприятий»."""

from .api_client import FetchResult
from .config import CATEGORIES, CITIES
from .settings import UserSettings


def format_settings_summary(settings: UserSettings) -> str:
    """Формирует читаемую сводку текущих настроек пользователя."""
    city_name = CITIES.get(settings.city, settings.city)
    cat_name = CATEGORIES.get(settings.category, settings.category)
    free_label = "только бесплатные" if settings.free_only else "все цены"
    return (
        "Текущие настройки афиши:\n"
        f"• Город: {city_name}\n"
        f"• Категория: {cat_name}\n"
        f"• Количество событий: {settings.limit}\n"
        f"• Стоимость: {free_label}"
    )


def format_events_message(
    result: FetchResult, heading: str = "Актуальная афиша"
) -> str:
    """Преобразует список событий в структурированное сообщение."""
    lines = [heading]
    if result.from_fallback and result.warning:
        lines.append(f"\n[Примечание] {result.warning}")

    if not result.events:
        lines.append(
            "\nПодходящих мероприятий не найдено. "
            "Попробуйте изменить категорию, город или поисковый запрос."
        )
        return "\n".join(lines)

    for idx, event in enumerate(result.events, start=1):
        lines.append(
            f"\n{idx}. {event.title}\n"
            f"   Категория: {event.category} | Город: {event.city}\n"
            f"   Время: {event.date_label}\n"
            f"   Место: {event.place}\n"
            f"   Билеты: {event.price}\n"
            f"   {event.description}\n"
            f"   Ссылка: {event.site_url}"
        )
    return "\n".join(lines)
