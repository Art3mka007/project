"""Консольный интерфейс (CLI) для лабораторной работы № 2 (вариант 15)."""

import argparse
from collections.abc import Sequence
import sys

from src.binary_div3 import (
    BinaryMatch,
    FetchError,
    find_binary_matches_with_info,
    find_in_file,
    find_in_url,
    is_valid_binary_divisible_by_3,
)


def _print_matches(matches: list[BinaryMatch]) -> None:
    """Форматирует и выводит список найденных совпадений."""
    if not matches:
        print("Совпадения не найдены.")
        return

    print(f"Найдено совпадений: {len(matches)}")
    for idx, item in enumerate(matches, start=1):
        print(
            f"  {idx}. {item.binary} "
            f"(десятичное: {item.decimal}, позиция: {item.start}..{item.end})"
        )


def _handle_check(value: str, allow_leading_zeros: bool) -> None:
    """Выводит результат проверки одной строки."""
    is_valid = is_valid_binary_divisible_by_3(
        value, allow_leading_zeros=allow_leading_zeros
    )
    if is_valid:
        decimal_value = int(value, 2)
        print(
            f"Строка '{value}' КОРРЕКТНА: "
            f"двоичная запись числа {decimal_value}, кратного 3."
        )
    else:
        print(
            f"Строка '{value}' НЕКОРРЕКТНА "
            "(не является двоичной записью числа, кратного 3)."
        )


def _run_interactive_menu(initial_allow_leading_zeros: bool = True) -> int:
    """Запускает интерактивное текстовое меню."""
    allow_leading_zeros = initial_allow_leading_zeros

    while True:
        mode_label = (
            "разрешены" if allow_leading_zeros else "запрещены (строгий режим)"
        )
        print("\n=== Вариант 15: Двоичные числа, кратные 3 ===")
        print(f"Режим ведущих нулей: {mode_label}")
        print("1. Проверить введённую строку")
        print("2. Найти числа в произвольном тексте")
        print("3. Найти числа в локальном файле")
        print("4. Найти числа на веб-странице по URL")
        print("5. Переключить режим ведущих нулей")
        print("0. Выход")

        try:
            choice = input("Выберите действие: ").strip()
        except EOFError:
            print()
            return 0

        if choice == "0":
            print("Выход из программы.")
            return 0

        if choice == "1":
            user_str = input("Введите строку для проверки: ").strip()
            _handle_check(user_str, allow_leading_zeros)
        elif choice == "2":
            text = input("Введите текст для поиска: ")
            matches = find_binary_matches_with_info(
                text, allow_leading_zeros=allow_leading_zeros
            )
            _print_matches(matches)
        elif choice == "3":
            file_path = input("Введите путь к файлу: ").strip()
            try:
                matches = find_in_file(
                    file_path, allow_leading_zeros=allow_leading_zeros
                )
            except (OSError, UnicodeDecodeError) as exc:
                print(f"Ошибка чтения файла: {exc}")
            else:
                _print_matches(matches)
        elif choice == "4":
            url = input("Введите URL страницы: ").strip()
            try:
                matches = find_in_url(
                    url, allow_leading_zeros=allow_leading_zeros
                )
            except (ValueError, FetchError) as exc:
                print(f"Ошибка при работе с URL: {exc}")
            else:
                _print_matches(matches)
        elif choice == "5":
            allow_leading_zeros = not allow_leading_zeros
            print("Режим ведущих нулей изменён.")
        else:
            print("Неизвестный пункт меню. Попробуйте снова.")


def build_parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки."""
    parser = argparse.ArgumentParser(
        description=(
            "Проверка и поиск двоичных записей чисел, кратных 3 "
            "(Лабораторная работа № 2, вариант 15)."
        )
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--check",
        metavar="STRING",
        help="Проверить одну строку на соответствие регулярному выражению.",
    )
    group.add_argument(
        "--text",
        metavar="TEXT",
        help="Найти все подходящие двоичные числа в переданном тексте.",
    )
    group.add_argument(
        "--file",
        metavar="PATH",
        help="Найти все подходящие двоичные числа в указанном файле.",
    )
    group.add_argument(
        "--url",
        metavar="URL",
        help="Загрузить веб-страницу по URL и найти подходящие числа.",
    )
    parser.add_argument(
        "--no-leading-zeros",
        action="store_true",
        help="Запретить ведущие нули (кроме самого числа '0').",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    allow_leading_zeros = not args.no_leading_zeros

    if args.check is not None:
        _handle_check(args.check, allow_leading_zeros)
        return 0

    if args.text is not None:
        matches = find_binary_matches_with_info(
            args.text, allow_leading_zeros=allow_leading_zeros
        )
        _print_matches(matches)
        return 0

    if args.file is not None:
        try:
            matches = find_in_file(
                args.file, allow_leading_zeros=allow_leading_zeros
            )
        except (OSError, UnicodeDecodeError) as exc:
            print(f"Ошибка чтения файла: {exc}", file=sys.stderr)
            return 1
        _print_matches(matches)
        return 0

    if args.url is not None:
        try:
            matches = find_in_url(
                args.url, allow_leading_zeros=allow_leading_zeros
            )
        except (ValueError, FetchError) as exc:
            print(f"Ошибка при работе с URL: {exc}", file=sys.stderr)
            return 1
        _print_matches(matches)
        return 0

    return _run_interactive_menu(
        initial_allow_leading_zeros=allow_leading_zeros
    )


if __name__ == "__main__":
    raise SystemExit(main())
