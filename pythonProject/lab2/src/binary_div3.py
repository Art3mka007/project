"""Проверка и поиск двоичных записей чисел, кратных 3.

Математическая формализация (ДКА по модулю 3):
При чтении двоичной записи слева направо остаток r in {0, 1, 2}
при очередном бите b in {0, 1} переходит в (2 * r + b) mod 3:
- S0 (остаток 0, начальное и допускающее): '0' -> S0, '1' -> S1;
- S1 (остаток 1): '0' -> S2, '1' -> S0;
- S2 (остаток 2): '0' -> S1, '1' -> S2.

Элементарные циклы из S0 в S0 описываются выражением (?:0|1(?:01*0)*1),
поэтому любое непустое двоичное слово, кратное 3, задаётся выражением:
    (?:0|1(?:01*0)*1)+
"""

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

# Базовое регулярное выражение (допускает ведущие нули, например "011").
BINARY_DIV3_CORE = r"(?:0|1(?:01*0)*1)+"

# Строгое выражение без ведущих нулей (допускает "0" или запись с "1").
CANONICAL_BINARY_DIV3_CORE = r"(?:0|1(?:01*0)*1(?:0|1(?:01*0)*1)*)"

# Границы токена при поиске в тексте:
# исключаем склейку с буквами, цифрами, '_' и десятичными дробями (110.5).
_BOUNDARY_LEFT = r"(?<!\w)(?<!\d\.)"
_BOUNDARY_RIGHT = r"(?!\.\d)(?!\w)"

# Предкомпилированные шаблоны для полной проверки строки (через fullmatch,
# чтобы исключить особенность '$' с завершающим переносом строки '\n').
EXACT_PATTERN = re.compile(BINARY_DIV3_CORE)
EXACT_CANONICAL_PATTERN = re.compile(CANONICAL_BINARY_DIV3_CORE)

# Предкомпилированные шаблоны для поиска всех вхождений в произвольном тексте.
SEARCH_PATTERN = re.compile(
    f"{_BOUNDARY_LEFT}{BINARY_DIV3_CORE}{_BOUNDARY_RIGHT}"
)
SEARCH_CANONICAL_PATTERN = re.compile(
    f"{_BOUNDARY_LEFT}{CANONICAL_BINARY_DIV3_CORE}{_BOUNDARY_RIGHT}"
)

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; BinaryDiv3Finder/1.0; "
        "+https://github.com/)"
    )
}


class FetchError(Exception):
    """Ошибка загрузки или разбора веб-страницы по URL."""


@dataclass(frozen=True)
class BinaryMatch:
    """Найденная в тексте двоичная запись числа, кратного 3."""

    binary: str
    decimal: int
    start: int
    end: int


class _HTMLTextExtractor(HTMLParser):
    """Извлекает видимый текст из HTML, пропуская script/style/noscript."""

    _IGNORED_TAGS = frozenset({"script", "style", "noscript"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if tag.lower() in self._IGNORED_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0:
            # Разделяем соседние теги пробелом, чтобы числа из разных
            # ячеек таблицы или тегов не склеились в одно слово.
            self._chunks.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._IGNORED_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
        elif self._skip_depth == 0:
            self._chunks.append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._chunks.append(data)

    def get_text(self) -> str:
        return "".join(self._chunks)


def extract_text_from_html(html_content: str) -> str:
    """Преобразует HTML-документ в плоский текст для поиска совпадений."""
    parser = _HTMLTextExtractor()
    parser.feed(html_content)
    parser.close()
    return parser.get_text()


def _select_exact_pattern(allow_leading_zeros: bool) -> re.Pattern[str]:
    return EXACT_PATTERN if allow_leading_zeros else EXACT_CANONICAL_PATTERN


def _select_search_pattern(allow_leading_zeros: bool) -> re.Pattern[str]:
    return SEARCH_PATTERN if allow_leading_zeros else SEARCH_CANONICAL_PATTERN


def is_valid_binary_divisible_by_3(
    value: str,
    allow_leading_zeros: bool = True,
) -> bool:
    """Проверяет, является ли вся строка двоичной записью числа, кратного 3.

    Args:
        value: Проверяемая строка.
        allow_leading_zeros: Если True, допускаются ведущие нули (например,
            '011'). Если False, допустимы только '0' и числа с '1'.

    Returns:
        True, если строка синтаксически корректна и кратна 3, иначе False.
    """
    if not isinstance(value, str) or not value:
        return False
    pattern = _select_exact_pattern(allow_leading_zeros)
    return pattern.fullmatch(value) is not None


def find_binary_matches_with_info(
    text: str,
    allow_leading_zeros: bool = True,
) -> list[BinaryMatch]:
    """Находит в тексте все двоичные записи чисел, кратных 3, с позициями."""
    if not isinstance(text, str) or not text:
        return []
    pattern = _select_search_pattern(allow_leading_zeros)
    matches: list[BinaryMatch] = []
    for match in pattern.finditer(text):
        token = match.group(0)
        matches.append(
            BinaryMatch(
                binary=token,
                decimal=int(token, 2),
                start=match.start(),
                end=match.end(),
            )
        )
    return matches


def find_binary_divisible_by_3(
    text: str,
    allow_leading_zeros: bool = True,
) -> list[str]:
    """Возвращает список найденных в тексте двоичных записей, кратных 3."""
    return [
        item.binary
        for item in find_binary_matches_with_info(
            text, allow_leading_zeros=allow_leading_zeros
        )
    ]


def _looks_like_html(content: str, content_type: str = "") -> bool:
    if "html" in content_type.lower():
        return True
    sample = content.lstrip()[:256].lower()
    return sample.startswith("<!doctype html") or "<html" in sample


def find_in_file(
    file_path: str | Path,
    allow_leading_zeros: bool = True,
    encoding: str = "utf-8",
) -> list[BinaryMatch]:
    """Читает локальный файл и ищет в нём двоичные числа, кратные 3.

    Для HTML-файлов предварительно извлекается видимый текст.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Файл не найден: {path}")
    if path.is_dir():
        raise IsADirectoryError(f"Указана директория вместо файла: {path}")

    content = path.read_text(encoding=encoding)
    if path.suffix.lower() in {".html", ".htm"} or _looks_like_html(content):
        content = extract_text_from_html(content)

    return find_binary_matches_with_info(
        content, allow_leading_zeros=allow_leading_zeros
    )


def _fetch_via_requests(url: str, timeout: float) -> tuple[str, str]:
    """Загружает страницу через библиотеку requests."""
    try:
        response = requests.get(
            url, timeout=timeout, headers=_DEFAULT_HEADERS
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise FetchError(f"Ошибка HTTP-запроса: {exc}") from exc

    content_type = response.headers.get("Content-Type", "")
    return response.text, content_type


def _fetch_via_urllib(url: str, timeout: float) -> tuple[str, str]:
    """Резервная загрузка через стандартную библиотеку urllib."""
    req = Request(url, headers=_DEFAULT_HEADERS)
    try:
        with urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "")
            charset = resp.headers.get_content_charset() or "utf-8"
            raw = resp.read()
            return raw.decode(charset, errors="replace"), content_type
    except (HTTPError, URLError, OSError) as exc:
        raise FetchError(f"Ошибка HTTP-запроса: {exc}") from exc


def find_in_url(
    url: str,
    timeout: float = 10.0,
    allow_leading_zeros: bool = True,
) -> list[BinaryMatch]:
    """Загружает веб-страницу по URL и ищет двоичные числа, кратные 3."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(
            "Некорректный URL: требуется адрес со схемой http:// или https://"
        )

    if requests is not None:
        text, content_type = _fetch_via_requests(url.strip(), timeout)
    else:  # pragma: no cover
        text, content_type = _fetch_via_urllib(url.strip(), timeout)

    if _looks_like_html(text, content_type=content_type):
        text = extract_text_from_html(text)

    return find_binary_matches_with_info(
        text, allow_leading_zeros=allow_leading_zeros
    )
