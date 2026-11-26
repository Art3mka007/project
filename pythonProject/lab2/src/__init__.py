"""Пакет для проверки и поиска двоичных записей чисел, кратных 3."""

from .binary_div3 import (
    BINARY_DIV3_CORE,
    CANONICAL_BINARY_DIV3_CORE,
    EXACT_CANONICAL_PATTERN,
    EXACT_PATTERN,
    SEARCH_CANONICAL_PATTERN,
    SEARCH_PATTERN,
    BinaryMatch,
    FetchError,
    extract_text_from_html,
    find_binary_divisible_by_3,
    find_binary_matches_with_info,
    find_in_file,
    find_in_url,
    is_valid_binary_divisible_by_3,
)

__all__ = [
    "BINARY_DIV3_CORE",
    "CANONICAL_BINARY_DIV3_CORE",
    "EXACT_CANONICAL_PATTERN",
    "EXACT_PATTERN",
    "SEARCH_CANONICAL_PATTERN",
    "SEARCH_PATTERN",
    "BinaryMatch",
    "FetchError",
    "extract_text_from_html",
    "find_binary_divisible_by_3",
    "find_binary_matches_with_info",
    "find_in_file",
    "find_in_url",
    "is_valid_binary_divisible_by_3",
]
