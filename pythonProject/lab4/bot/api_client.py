"""Клиент открытого API афиши KudaGo с резервным локальным каталогом."""

from dataclasses import dataclass
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import re
from typing import Any

import requests

from .config import (
    CATEGORIES,
    CITIES,
    KUDAGO_EVENTS_URL,
    KUDAGO_SEARCH_URL,
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")


class AfishaApiError(Exception):
    """Ошибка взаимодействия с внешним API афиши."""


@dataclass(frozen=True)
class EventItem:
    """Карточка мероприятия (фильма, спектакля, концерта, выставки)."""

    event_id: int
    title: str
    category: str
    city: str
    place: str
    price: str
    is_free: bool
    date_label: str
    description: str
    site_url: str


@dataclass(frozen=True)
class FetchResult:
    """Результат запроса афиши с отметкой источника данных."""

    events: list[EventItem]
    from_fallback: bool = False
    warning: str = ""


def clean_html_text(raw_text: str) -> str:
    """Удаляет HTML-теги и лишние пробелы из текстовых полей API."""
    if not raw_text:
        return ""
    without_tags = _HTML_TAG_RE.sub(" ", raw_text)
    unescaped = html.unescape(without_tags)
    return " ".join(unescaped.split())


def _format_event_dates(dates_raw: Any) -> str:
    if not isinstance(dates_raw, list) or not dates_raw:
        return "Расписание уточняется"
    now_ts = int(datetime.now(timezone.utc).timestamp())
    chosen_ts: int | None = None
    for item in dates_raw:
        if not isinstance(item, dict):
            continue
        start_ts = item.get("start")
        if isinstance(start_ts, int) and start_ts >= now_ts - 86400:
            chosen_ts = start_ts
            break
    if chosen_ts is None:
        first = dates_raw[0]
        if isinstance(first, dict) and isinstance(first.get("start"), int):
            chosen_ts = first["start"]
    if chosen_ts is None:
        return "Постоянная экспозиция / по расписанию"
    dt = datetime.fromtimestamp(chosen_ts, tz=timezone.utc)
    return dt.strftime("%d.%m.%Y %H:%M UTC")


def _extract_place_title(place_raw: Any) -> str:
    if isinstance(place_raw, dict):
        title = str(place_raw.get("title") or "").strip()
        address = str(place_raw.get("address") or "").strip()
        if title and address:
            return f"{title} ({address})"
        return title or address or "Площадка не указана"
    if isinstance(place_raw, str) and place_raw.strip():
        return place_raw.strip()
    return "Площадка не указана"


def _parse_kudago_event(
    item: dict[str, Any], city_code: str, default_category: str
) -> EventItem:
    categories_raw = item.get("categories") or []
    cat_code = (
        str(categories_raw[0])
        if isinstance(categories_raw, list) and categories_raw
        else default_category
    )
    is_free = bool(item.get("is_free", False))
    price_raw = clean_html_text(str(item.get("price") or ""))
    if is_free and not price_raw:
        price_raw = "Бесплатно"
    elif not price_raw:
        price_raw = "Цена уточняется"

    raw_title = clean_html_text(str(item.get("title") or "Без названия"))
    title = raw_title[:1].upper() + raw_title[1:] if raw_title else "Событие"
    desc = clean_html_text(str(item.get("description") or ""))
    if len(desc) > 200:
        desc = desc[:197].rstrip() + "..."

    return EventItem(
        event_id=int(item.get("id") or 0),
        title=title,
        category=CATEGORIES.get(cat_code, cat_code),
        city=CITIES.get(city_code, city_code),
        place=_extract_place_title(item.get("place")),
        price=price_raw,
        is_free=is_free,
        date_label=_format_event_dates(item.get("dates")),
        description=desc or "Описание отсутствует.",
        site_url=str(item.get("site_url") or "https://kudago.com/"),
    )


class AfishaApiClient:
    """Клиент получения расписания мероприятий через KudaGo API."""

    def __init__(
        self,
        fallback_path: Path,
        timeout: float = 8.0,
        session: requests.Session | None = None,
    ) -> None:
        self._fallback_path = Path(fallback_path)
        self._timeout = timeout
        self._session = session or requests.Session()
        self._headers = {
            "User-Agent": "AfishaTelegramBot/1.0 (Educational Lab4)"
        }

    def get_events(
        self,
        city: str = "msk",
        category: str = "all",
        limit: int = 5,
        free_only: bool = False,
    ) -> FetchResult:
        """Запрашивает актуальную афишу по городу и категории."""
        city_code = city if city in CITIES else "msk"
        cat_code = category if category in CATEGORIES else "all"
        params: dict[str, Any] = {
            "location": city_code,
            "page_size": max(1, min(limit, 20)),
            "fields": (
                "id,title,description,price,is_free,dates,"
                "place,categories,site_url"
            ),
            "expand": "place",
            "order_by": "-publication_date",
        }
        if cat_code != "all":
            params["categories"] = cat_code
        if free_only:
            params["is_free"] = "1"

        try:
            events = self._request_events(
                KUDAGO_EVENTS_URL, params, city_code, cat_code
            )
            return FetchResult(events=events[:limit], from_fallback=False)
        except AfishaApiError as exc:
            fallback = self._load_fallback(
                city=city_code,
                category=cat_code,
                limit=limit,
                free_only=free_only,
            )
            return FetchResult(
                events=fallback,
                from_fallback=True,
                warning=f"API временно недоступен ({exc}). Показан резерв.",
            )

    def search_events(
        self,
        query: str,
        city: str = "msk",
        limit: int = 5,
    ) -> FetchResult:
        """Ищет мероприятия по ключевым словам."""
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Поисковый запрос не может быть пустым.")
        if len(cleaned) > 100:
            raise ValueError(
                "Поисковый запрос слишком длинный (максимум 100 символов)."
            )

        city_code = city if city in CITIES else "msk"
        params: dict[str, Any] = {
            "q": cleaned,
            "ctype": "event",
            "location": city_code,
            "page_size": max(1, min(limit, 20)),
        }
        try:
            response = self._session.get(
                KUDAGO_SEARCH_URL,
                params=params,
                timeout=self._timeout,
                headers=self._headers,
            )
            response.raise_for_status()
            payload = response.json()
            raw_results = payload.get("results", [])
            if not isinstance(raw_results, list):
                raise AfishaApiError("Неожиданный формат ответа поиска.")

            events: list[EventItem] = []
            for item in raw_results[:limit]:
                if not isinstance(item, dict):
                    continue
                events.append(
                    EventItem(
                        event_id=int(item.get("id") or 0),
                        title=clean_html_text(str(item.get("title") or "")),
                        category="Поиск",
                        city=CITIES.get(city_code, city_code),
                        place=_extract_place_title(item.get("place")),
                        price="См. страницу события",
                        is_free=False,
                        date_label="По расписанию площадки",
                        description=clean_html_text(
                            str(item.get("description") or "")
                        )[:200]
                        or "Подробности доступны по ссылке.",
                        site_url=str(
                            item.get("item_url") or "https://kudago.com/"
                        ),
                    )
                )
            return FetchResult(events=events, from_fallback=False)
        except (requests.RequestException, ValueError, AfishaApiError) as exc:
            fallback = self._load_fallback(
                city=city_code,
                category="all",
                limit=limit,
                query=cleaned,
            )
            return FetchResult(
                events=fallback,
                from_fallback=True,
                warning=(
                    f"Поиск через API временно недоступен ({exc}). "
                    "Показаны совпадения из локального каталога."
                ),
            )

    def _request_events(
        self,
        url: str,
        params: dict[str, Any],
        city_code: str,
        cat_code: str,
    ) -> list[EventItem]:
        try:
            response = self._session.get(
                url,
                params=params,
                timeout=self._timeout,
                headers=self._headers,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise AfishaApiError(str(exc)) from exc

        results = payload.get("results")
        if not isinstance(results, list):
            raise AfishaApiError("Отсутствует список 'results' в ответе API.")

        return [
            _parse_kudago_event(item, city_code, cat_code)
            for item in results
            if isinstance(item, dict)
        ]

    def _load_fallback(
        self,
        city: str,
        category: str,
        limit: int,
        free_only: bool = False,
        query: str = "",
    ) -> list[EventItem]:
        if not self._fallback_path.exists():
            return []
        try:
            raw = json.loads(
                self._fallback_path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return []
        if not isinstance(raw, list):
            return []

        q_lower = query.lower()
        city_name = CITIES.get(city, city)
        cat_name = CATEGORIES.get(category, category)

        items: list[EventItem] = []
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            if entry.get("city_code") != city:
                continue
            if category != "all" and entry.get("category_code") != category:
                continue
            if free_only and not entry.get("is_free", False):
                continue
            title = str(entry.get("title", ""))
            desc = str(entry.get("description", ""))
            if q_lower and q_lower not in f"{title} {desc}".lower():
                continue

            items.append(
                EventItem(
                    event_id=int(entry.get("id", 0)),
                    title=title,
                    category=CATEGORIES.get(
                        str(entry.get("category_code", "")), cat_name
                    ),
                    city=city_name,
                    place=str(entry.get("place", "Площадка уточняется")),
                    price=str(entry.get("price", "Уточняется")),
                    is_free=bool(entry.get("is_free", False)),
                    date_label=str(entry.get("date_label", "По расписанию")),
                    description=desc,
                    site_url=str(entry.get("site_url", "https://kudago.com/")),
                )
            )
            if len(items) >= limit:
                break
        return items
