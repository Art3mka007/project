"""Unit-тесты для проверки и поиска двоичных записей чисел, кратных 3."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import main as cli
from src import binary_div3
from src.binary_div3 import (
    BinaryMatch,
    FetchError,
    extract_text_from_html,
    find_binary_divisible_by_3,
    find_binary_matches_with_info,
    find_in_file,
    find_in_url,
    is_valid_binary_divisible_by_3,
)


class _DummyRequestException(Exception):
    """Имитация requests.RequestException для автономного тестирования."""


class TestBinaryValidation(unittest.TestCase):
    """Тесты проверки одиночной строки регулярным выражением."""

    def test_exhaustive_range_0_to_2000(self) -> None:
        """Сравнение регулярного выражения с делением на 3 для 0..2000."""
        for number in range(2001):
            binary_str = bin(number)[2:]
            expected = number % 3 == 0
            with self.subTest(number=number, binary=binary_str):
                self.assertEqual(
                    is_valid_binary_divisible_by_3(binary_str),
                    expected,
                )
                self.assertEqual(
                    is_valid_binary_divisible_by_3(
                        binary_str, allow_leading_zeros=False
                    ),
                    expected,
                )

    def test_leading_zeros_modes(self) -> None:
        """Проверка поведения с ведущими нулями и в строгом режиме."""
        cases = [
            ("0", True, True),
            ("00", True, False),
            ("000", True, False),
            ("011", True, False),
            ("00110", True, False),
            ("0101", False, False),
            ("01", False, False),
        ]
        for value, expected_relaxed, expected_strict in cases:
            with self.subTest(value=value):
                self.assertEqual(
                    is_valid_binary_divisible_by_3(
                        value, allow_leading_zeros=True
                    ),
                    expected_relaxed,
                )
                self.assertEqual(
                    is_valid_binary_divisible_by_3(
                        value, allow_leading_zeros=False
                    ),
                    expected_strict,
                )

    def test_large_binary_numbers(self) -> None:
        """Проверка длинных 64+ битных двоичных чисел."""
        divisible = bin(3 * (2**62 + 1234567))[2:]
        not_divisible = bin(3 * (2**62 + 1234567) + 1)[2:]
        self.assertTrue(is_valid_binary_divisible_by_3(divisible))
        self.assertFalse(is_valid_binary_divisible_by_3(not_divisible))

    def test_invalid_inputs_and_edge_cases(self) -> None:
        """Пустые строки, пробелы, переносы строк и посторонние символы."""
        invalid_values = [
            "",
            " ",
            " 110",
            "110 ",
            "110\n",
            "\n110",
            "-110",
            "+110",
            "0b110",
            "102",
            "110a",
            "abc",
            "11.0",
        ]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                self.assertFalse(is_valid_binary_divisible_by_3(value))

        self.assertFalse(
            is_valid_binary_divisible_by_3(None)  # type: ignore[arg-type]
        )


class TestTextSearch(unittest.TestCase):
    """Тесты поиска двоичных записей в произвольном тексте."""

    def test_search_filters_boundaries_and_non_multiples(self) -> None:
        """Поиск не должен захватывать подстроки из некорректных токенов."""
        text = (
            "Валидные: 0, 11, 110, 1001, 10101, [1100], (1111), 011. "
            "Невалидные: 1, 10, 101, 1101, 102, 110a, a110, 0b110, "
            "110.5, 2.110, а110, 110б. Конец: 110011."
        )
        found = find_binary_divisible_by_3(text, allow_leading_zeros=True)
        self.assertEqual(
            found,
            [
                "0",
                "11",
                "110",
                "1001",
                "10101",
                "1100",
                "1111",
                "011",
                "110011",
            ],
        )

    def test_search_strict_no_leading_zeros(self) -> None:
        """В строгом режиме токены с ведущими нулями пропускаются."""
        text = "0 00 011 11 0110 110"
        found = find_binary_divisible_by_3(text, allow_leading_zeros=False)
        self.assertEqual(found, ["0", "11", "110"])

    def test_matches_include_decimal_and_positions(self) -> None:
        """Проверка метаданных BinaryMatch: десятичное значение и индексы."""
        text = "abc 110 xyz 1001"
        matches = find_binary_matches_with_info(text)
        self.assertEqual(
            matches,
            [
                BinaryMatch(binary="110", decimal=6, start=4, end=7),
                BinaryMatch(binary="1001", decimal=9, start=12, end=16),
            ],
        )

    def test_empty_text_returns_empty_list(self) -> None:
        self.assertEqual(find_binary_matches_with_info(""), [])
        self.assertEqual(find_binary_divisible_by_3("без чисел"), [])


class TestHtmlAndFileSearch(unittest.TestCase):
    """Тесты извлечения текста из HTML и поиска в файлах."""

    def test_extract_text_from_html_ignores_scripts_and_styles(self) -> None:
        html = (
            "<!DOCTYPE html><html><head>"
            "<style>.x { width: 110px; }</style>"
            "<script>const x = '110';</script>"
            "</head><body>"
            "<table><tr><td>11</td><td>110</td></tr></table>"
            "<p>Число &amp; код: 1001 и 101.</p>"
            "</body></html>"
        )
        extracted = extract_text_from_html(html)
        self.assertEqual(
            find_binary_divisible_by_3(extracted), ["11", "110", "1001"]
        )

    def test_find_in_txt_and_html_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            txt_file = tmp_path / "numbers.txt"
            txt_file.write_text("Числа: 11, 101, 1100", encoding="utf-8")

            html_file = tmp_path / "page.html"
            html_file.write_text(
                "<html><body><b>1001</b><i>1101</i></body></html>",
                encoding="utf-8",
            )

            self.assertEqual(
                [m.binary for m in find_in_file(txt_file)],
                ["11", "1100"],
            )
            self.assertEqual(
                [m.binary for m in find_in_file(html_file)],
                ["1001"],
            )

    def test_find_in_sample_data_file(self) -> None:
        """Проверка работы на входящем в проект файле data/sample_input.txt."""
        sample_path = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "sample_input.txt"
        )
        found = [m.binary for m in find_in_file(sample_path)]
        self.assertIn("0", found)
        self.assertIn("10101", found)
        self.assertIn("110011", found)
        self.assertNotIn("1101", found)
        self.assertNotIn("102", found)

    def test_find_in_file_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            with self.assertRaises(FileNotFoundError):
                find_in_file(tmp_path / "missing.txt")
            with self.assertRaises(IsADirectoryError):
                find_in_file(tmp_path)


class TestUrlSearch(unittest.TestCase):
    """Тесты загрузки веб-страниц по URL с имитацией HTTP-ответов."""

    def test_invalid_url_raises_value_error(self) -> None:
        for bad_url in ["example.com", "ftp://example.com/a", "http://"]:
            with self.subTest(url=bad_url):
                with self.assertRaises(ValueError):
                    find_in_url(bad_url)

    def test_find_in_url_with_mocked_requests_html(self) -> None:
        class FakeResponse:
            text = "<html><body><p>Values: 11, 101, 1001</p></body></html>"
            headers = {"Content-Type": "text/html; charset=utf-8"}

            def raise_for_status(self) -> None:
                return None

        fake_requests = types.SimpleNamespace(
            RequestException=_DummyRequestException,
            get=lambda url, timeout, headers: FakeResponse(),
        )
        with patch.object(binary_div3, "requests", fake_requests):
            matches = find_in_url("https://example.com/test")

        self.assertEqual([m.binary for m in matches], ["11", "1001"])

    def test_find_in_url_with_mocked_requests_plain_text(self) -> None:
        class FakeResponse:
            text = "plain 110 and 011 and 101"
            headers = {"Content-Type": "text/plain"}

            def raise_for_status(self) -> None:
                return None

        fake_requests = types.SimpleNamespace(
            RequestException=_DummyRequestException,
            get=lambda url, timeout, headers: FakeResponse(),
        )
        with patch.object(binary_div3, "requests", fake_requests):
            matches = find_in_url(
                "https://example.com/data.txt", allow_leading_zeros=False
            )

        self.assertEqual([m.binary for m in matches], ["110"])

    def test_find_in_url_http_error_raises_fetch_error(self) -> None:
        def failing_get(url: str, timeout: float, headers: dict[str, str]):
            raise _DummyRequestException("404 Not Found")

        fake_requests = types.SimpleNamespace(
            RequestException=_DummyRequestException,
            get=failing_get,
        )
        with patch.object(binary_div3, "requests", fake_requests):
            with self.assertRaises(FetchError):
                find_in_url("https://example.com/missing")

    def test_find_in_url_urllib_fallback(self) -> None:
        class FakeHeaders(dict):
            def get_content_charset(self) -> str:
                return "utf-8"

        class FakeUrllibResponse:
            headers = FakeHeaders({"Content-Type": "text/plain"})

            def read(self) -> bytes:
                return b"110 111 10101"

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb) -> None:
                return None

        with (
            patch.object(binary_div3, "requests", None),
            patch.object(
                binary_div3, "urlopen", return_value=FakeUrllibResponse()
            ),
        ):
            matches = find_in_url("https://example.com/raw")

        self.assertEqual([m.binary for m in matches], ["110", "10101"])


class TestCli(unittest.TestCase):
    """Тесты консольного интерфейса (флаги и интерактивное меню)."""

    def test_cli_check_and_text_flags(self) -> None:
        buf = StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--check", "110"])
        self.assertEqual(code, 0)
        self.assertIn("КОРРЕКТНА", buf.getvalue())

        buf = StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--check", "101"])
        self.assertEqual(code, 0)
        self.assertIn("НЕКОРРЕКТНА", buf.getvalue())

        buf = StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--text", "11 101 1001"])
        self.assertEqual(code, 0)
        self.assertIn("Найдено совпадений: 2", buf.getvalue())

    def test_cli_file_flag_success_and_missing(self) -> None:
        sample_path = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "sample_input.txt"
        )
        buf = StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--file", str(sample_path)])
        self.assertEqual(code, 0)
        self.assertIn("Найдено совпадений:", buf.getvalue())

        err_buf = StringIO()
        with patch("sys.stderr", err_buf):
            code = cli.main(["--file", "nonexistent_file_12345.txt"])
        self.assertEqual(code, 1)
        self.assertIn("Ошибка чтения файла", err_buf.getvalue())

    def test_cli_interactive_menu(self) -> None:
        inputs = iter(["1", "1001", "5", "1", "011", "0"])
        buf = StringIO()
        with (
            patch("builtins.input", lambda _: next(inputs)),
            redirect_stdout(buf),
        ):
            code = cli.main([])

        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("КОРРЕКТНА", output)
        self.assertIn("НЕКОРРЕКТНА", output)
        self.assertIn("Выход из программы.", output)


if __name__ == "__main__":
    unittest.main()
