"""Unit-тесты Telegram-бота (API, настройки, форматтеры) и анализа данных."""

import csv
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import requests

from bot.api_client import AfishaApiClient, clean_html_text
from bot.config import BASE_DIR, BotConfig
from bot.formatters import format_events_message, format_settings_summary
from bot.settings import UserSettings, UserSettingsStore

HAS_PANDAS_AND_MPL = (
    importlib.util.find_spec("pandas") is not None
    and importlib.util.find_spec("matplotlib") is not None
)
HAS_TELEGRAM = importlib.util.find_spec("telegram") is not None


class TestConfigAndSettings(unittest.TestCase):
    """Тесты конфигурации и сохранения пользовательских настроек."""

    def test_from_env_requires_token_and_reads_dotenv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_env = Path(tmp_dir) / ".env"
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(RuntimeError):
                    BotConfig.from_env(env_path=missing_env)

            dotenv_file = Path(tmp_dir) / "test.env"
            dotenv_file.write_text(
                "TELEGRAM_BOT_TOKEN=999:DOTENV\n", encoding="utf-8"
            )
            with patch.dict(os.environ, {}, clear=True):
                cfg_dotenv = BotConfig.from_env(env_path=dotenv_file)
                self.assertEqual(cfg_dotenv.token, "999:DOTENV")

        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "123:ABC"}):
            cfg = BotConfig.from_env()
            self.assertEqual(cfg.token, "123:ABC")

    def test_settings_validation_and_persistence(self) -> None:
        invalid = UserSettings(
            city="unknown",
            category="bad",
            limit=999,
            free_only=1,  # type: ignore[arg-type]
        )
        self.assertEqual(invalid.city, "msk")
        self.assertEqual(invalid.category, "all")
        self.assertEqual(invalid.limit, 5)
        self.assertTrue(invalid.free_only)

        with tempfile.TemporaryDirectory() as tmp_dir:
            store_path = Path(tmp_dir) / "settings.json"
            store = UserSettingsStore(store_path)
            updated = store.update(
                42, city="spb", category="theater", limit=10, free_only=True
            )
            self.assertEqual(updated.city, "spb")
            self.assertEqual(updated.limit, 10)

            reloaded = UserSettingsStore(store_path)
            self.assertEqual(reloaded.get(42), updated)

            reset_val = reloaded.reset(42)
            self.assertEqual(reset_val, UserSettings())

    def test_corrupted_settings_file_recovers_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            bad_file = Path(tmp_dir) / "broken.json"
            bad_file.write_text("{broken json", encoding="utf-8")
            store = UserSettingsStore(bad_file)
            self.assertEqual(store.get(1), UserSettings())


class TestApiClientAndFormatters(unittest.TestCase):
    """Тесты клиента KudaGo API, резервного каталога и форматирования."""

    def setUp(self) -> None:
        self.fallback_path = BASE_DIR / "data" / "fallback_events.json"

    def test_clean_html_text(self) -> None:
        raw = "<p>Премьера &laquo;Солярис&raquo;<br>в <b>19:00</b></p>"
        self.assertEqual(clean_html_text(raw), "Премьера «Солярис» в 19:00")

    def test_get_events_parses_api_response(self) -> None:
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "results": [
                {
                    "id": 77,
                    "title": "<p>тестовый спектакль</p>",
                    "description": "<p>Описание <b>события</b></p>",
                    "price": "500 руб.",
                    "is_free": False,
                    "dates": [{"start": 1893456000}],
                    "place": {"title": "Театр", "address": "Центр"},
                    "categories": ["theater"],
                    "site_url": "https://kudago.com/msk/event/77/",
                }
            ]
        }
        mock_session = MagicMock()
        mock_session.get.return_value = mock_response

        client = AfishaApiClient(
            fallback_path=self.fallback_path, session=mock_session
        )
        result = client.get_events(city="msk", category="theater", limit=5)
        self.assertFalse(result.from_fallback)
        self.assertEqual(len(result.events), 1)
        self.assertEqual(result.events[0].title, "Тестовый спектакль")
        self.assertEqual(result.events[0].place, "Театр (Центр)")

        formatted = format_events_message(result)
        self.assertIn("Тестовый спектакль", formatted)

    def test_get_events_falls_back_on_network_error(self) -> None:
        mock_session = MagicMock()
        mock_session.get.side_effect = requests.ConnectionError("offline")
        client = AfishaApiClient(
            fallback_path=self.fallback_path, session=mock_session
        )

        result = client.get_events(
            city="msk", category="exhibition", limit=5, free_only=True
        )
        self.assertTrue(result.from_fallback)
        self.assertGreaterEqual(len(result.events), 1)
        self.assertTrue(all(ev.is_free for ev in result.events))

    def test_search_validation_and_fallback(self) -> None:
        mock_session = MagicMock()
        mock_session.get.side_effect = requests.Timeout("timed out")
        client = AfishaApiClient(
            fallback_path=self.fallback_path, session=mock_session
        )

        with self.assertRaises(ValueError):
            client.search_events("   ")
        with self.assertRaises(ValueError):
            client.search_events("a" * 101)

        result = client.search_events("Мастер", city="msk", limit=3)
        self.assertTrue(result.from_fallback)
        self.assertEqual(len(result.events), 1)
        self.assertIn("Мастер", result.events[0].title)

    def test_format_settings_summary(self) -> None:
        text = format_settings_summary(
            UserSettings(
                city="kzn", category="cinema", limit=3, free_only=True
            )
        )
        self.assertIn("Казань", text)
        self.assertIn("Кино", text)
        self.assertIn("только бесплатные", text)


class TestDatasetAndAnalysis(unittest.TestCase):
    """Тесты структуры датасета и конвейера анализа данных."""

    def test_dataset_csv_structure(self) -> None:
        csv_path = BASE_DIR / "data" / "events_afisha_dataset.csv"
        self.assertTrue(csv_path.exists())
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 360)
        self.assertIn("price_rub", rows[0])
        self.assertIn("occupancy_pct", rows[0])

    @unittest.skipUnless(
        HAS_PANDAS_AND_MPL, "Требуются pandas и matplotlib из requirements.txt"
    )
    def test_cleaning_hypotheses_and_charts(self) -> None:
        from analysis.data_analysis import (  # noqa: PLC0415
            build_visualizations,
            load_and_clean_dataset,
            test_hypotheses,
        )

        df, report = load_and_clean_dataset()
        self.assertEqual(report.raw_rows, 360)
        self.assertEqual(report.duplicates_removed, 6)
        self.assertEqual(report.outliers_removed, 4)
        self.assertEqual(report.clean_rows, 350)
        self.assertFalse(df["price_rub"].isna().any())

        hypotheses = test_hypotheses(df)
        self.assertEqual(len(hypotheses), 2)
        self.assertTrue(all(h.confirmed for h in hypotheses))

        with tempfile.TemporaryDirectory() as tmp_dir:
            charts = build_visualizations(df, Path(tmp_dir))
            self.assertEqual(len(charts), 4)
            self.assertTrue(all(p.exists() for p in charts))


class TestTelegramIntegration(unittest.TestCase):
    """Тест сборки приложения python-telegram-bot при наличии пакета."""

    @unittest.skipUnless(
        HAS_TELEGRAM, "Требуется python-telegram-bot из requirements.txt"
    )
    def test_build_application(self) -> None:
        from bot.telegram_bot import build_application  # noqa: PLC0415

        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg = BotConfig(
                token="123456:TEST",
                settings_path=Path(tmp_dir) / "settings.json",
                fallback_path=BASE_DIR / "data" / "fallback_events.json",
            )
            app = build_application(cfg)
            self.assertIsNotNone(app)


if __name__ == "__main__":
    unittest.main()
