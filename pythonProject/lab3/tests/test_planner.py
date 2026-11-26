"""Unit-тесты моделей, бизнес-логики, исключений и GUI планировщика дня."""

from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from src.gui import (
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    DailyPlannerApp,
    TaskDialog,
    WindowConfig,
    WindowSizeDialog,
    load_window_config,
    save_window_config,
)
from src.models import (
    DayTask,
    PlannerValidationError,
    Priority,
    StorageError,
    TaskStatus,
    format_duration,
    parse_time_to_minutes,
    validate_date_str,
)
from src.planner import DayPlanner


class TestModelsAndValidation(unittest.TestCase):
    """Тесты доменных моделей и строгой валидации."""

    def test_valid_task_creation_and_properties(self) -> None:
        task = DayTask(
            title="  Подготовить презентацию  ",
            plan_date="2026-11-27",
            start_time="09:00",
            end_time="10:30",
            category="Учёба",
            priority=Priority.HIGH,
            status=TaskStatus.IN_PROGRESS,
            notes="  Сделать слайды  ",
        )
        self.assertEqual(task.title, "Подготовить презентацию")
        self.assertEqual(task.notes, "Сделать слайды")
        self.assertEqual(task.duration_minutes, 90)
        self.assertEqual(format_duration(task.duration_minutes), "1 ч 30 мин")

    def test_invalid_task_raises_validation_error(self) -> None:
        invalid_cases = [
            {"title": "   "},
            {"title": "A" * 121},
            {"plan_date": "27.11.2026"},
            {"plan_date": "2026-02-30"},
            {"start_time": "25:00"},
            {"end_time": "09:00"},
            {"start_time": "10:00", "end_time": "09:30"},
            {"priority": "Критичный"},
            {"status": "Архив"},
        ]
        base = {
            "title": "Задача",
            "plan_date": "2026-11-27",
            "start_time": "10:00",
            "end_time": "11:00",
        }
        for overrides in invalid_cases:
            params = {**base, **overrides}
            with self.subTest(overrides=overrides):
                with self.assertRaises(PlannerValidationError):
                    DayTask(**params)

    def test_date_and_time_helpers(self) -> None:
        self.assertEqual(validate_date_str("2026-11-27"), "2026-11-27")
        self.assertEqual(parse_time_to_minutes("14:25"), 14 * 60 + 25)
        with self.assertRaises(PlannerValidationError):
            validate_date_str(123)  # type: ignore[arg-type]
        with self.assertRaises(PlannerValidationError):
            parse_time_to_minutes("9:00")

    def test_overlap_detection(self) -> None:
        t1 = DayTask("A", "2026-11-27", "09:00", "10:30", task_id="1")
        t2 = DayTask("B", "2026-11-27", "10:00", "11:00", task_id="2")
        t3 = DayTask("C", "2026-11-27", "10:30", "11:30", task_id="3")
        t4 = DayTask("D", "2026-11-28", "09:30", "10:15", task_id="4")

        self.assertTrue(t1.overlaps_with(t2))
        self.assertFalse(t1.overlaps_with(t3))
        self.assertFalse(t1.overlaps_with(t4))
        self.assertFalse(t1.overlaps_with(t1))


class TestDayPlanner(unittest.TestCase):
    """Тесты менеджера задач, фильтрации, статистики и сохранения."""

    def setUp(self) -> None:
        self.planner = DayPlanner()
        self.t1 = DayTask(
            "Зарядка",
            "2026-11-27",
            "07:30",
            "08:00",
            category="Здоровье",
            status=TaskStatus.DONE,
            task_id="t1",
        )
        self.t2 = DayTask(
            "Лабораторная № 3",
            "2026-11-27",
            "10:00",
            "12:00",
            category="Учёба",
            priority=Priority.HIGH,
            status=TaskStatus.IN_PROGRESS,
            task_id="t2",
        )
        self.t3 = DayTask(
            "Созвон",
            "2026-11-27",
            "11:30",
            "12:30",
            category="Работа",
            status=TaskStatus.PLANNED,
            task_id="t3",
        )
        for task in (self.t2, self.t1, self.t3):
            self.planner.add_task(task)

    def test_sorting_and_filtering(self) -> None:
        all_day = self.planner.list_tasks(plan_date="2026-11-27")
        self.assertEqual([t.task_id for t in all_day], ["t1", "t2", "t3"])

        study = self.planner.list_tasks(
            plan_date="2026-11-27", category="Учёба"
        )
        self.assertEqual([t.task_id for t in study], ["t2"])

        searched = self.planner.list_tasks(search_query="лабораторная")
        self.assertEqual([t.task_id for t in searched], ["t2"])

    def test_summary_and_conflicts(self) -> None:
        summary = self.planner.get_day_summary("2026-11-27")
        self.assertEqual(summary.total, 3)
        self.assertEqual(summary.done, 1)
        self.assertEqual(summary.in_progress, 1)
        self.assertEqual(summary.planned, 1)
        self.assertEqual(summary.total_minutes, 210)
        self.assertEqual(summary.conflict_ids, frozenset({"t2", "t3"}))

    def test_update_toggle_and_clear_completed(self) -> None:
        with self.assertRaises(PlannerValidationError):
            self.planner.update_task("t2", end_time="09:00")
        self.assertEqual(self.planner.get_task("t2").end_time, "12:00")

        toggled = self.planner.toggle_task_done("t3")
        self.assertEqual(toggled.status, TaskStatus.DONE)

        removed_count = self.planner.clear_completed("2026-11-27")
        self.assertEqual(removed_count, 2)
        self.assertEqual(len(self.planner), 1)

    def test_json_save_load_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            json_path = tmp_path / "plan.json"
            self.planner.save_to_json(json_path)
            self.assertFalse(self.planner.dirty)

            restored = DayPlanner()
            restored.load_from_json(json_path)
            self.assertEqual(len(restored), 3)
            self.assertEqual(
                restored.get_task("t2").title, "Лабораторная № 3"
            )

            report_path = tmp_path / "day_report.txt"
            restored.export_day_report("2026-11-27", report_path)
            report_text = report_path.read_text(encoding="utf-8")
            self.assertIn("КОНФЛИКТ ВРЕМЕНИ", report_text)
            self.assertIn("Лабораторная № 3", report_text)

            bad_json = tmp_path / "broken.json"
            bad_json.write_text("{broken", encoding="utf-8")
            with self.assertRaises(StorageError):
                restored.load_from_json(bad_json)

            with self.assertRaises(StorageError):
                restored.load_from_json(tmp_path / "missing.json")


class TestWindowAndGui(unittest.TestCase):
    """Тесты конфигурации размеров окна и интерфейса Tkinter."""

    def setUp(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self) -> None:
        if self.root.winfo_exists():
            self.root.update_idletasks()
            self.root.destroy()

    def test_window_config_validation_and_persistence(self) -> None:
        with self.assertRaises(PlannerValidationError):
            WindowConfig.validate_dimensions(MIN_WINDOW_WIDTH - 1, 600)
        with self.assertRaises(PlannerValidationError):
            WindowConfig.validate_dimensions(800, MIN_WINDOW_HEIGHT - 1)

        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "window.json"
            save_window_config(cfg_path, WindowConfig(1100, 720))
            loaded = load_window_config(cfg_path)
            self.assertEqual(loaded, WindowConfig(1100, 720))

            cfg_path.write_text("not-json", encoding="utf-8")
            self.assertEqual(
                load_window_config(cfg_path), WindowConfig(1024, 680)
            )

    def test_app_loads_sample_and_resizes_window(self) -> None:
        sample = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "sample_plan.json"
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "win.json"
            app = DailyPlannerApp(
                self.root, initial_file=sample, config_path=cfg_path
            )
            self.assertEqual(len(app.tree.get_children()), 4)

            app.apply_window_size(900, 620)
            self.assertEqual(app._window_config, WindowConfig(900, 620))

            with self.assertRaises(PlannerValidationError):
                app.apply_window_size(200, 200)

    def test_dialogs_reject_invalid_input_without_crashing(self) -> None:
        task_dialog = TaskDialog(self.root, default_date="2026-11-27")
        task_dialog._title_var.set("")
        with patch("src.gui.messagebox.showerror") as mock_err:
            task_dialog._on_submit()
        mock_err.assert_called_once()
        self.assertIsNone(task_dialog.result)
        self.assertTrue(task_dialog.winfo_exists())
        task_dialog.destroy()

        size_dialog = WindowSizeDialog(self.root, 1024, 680)
        size_dialog._width_var.set("abc")
        with patch("src.gui.messagebox.showerror") as mock_err:
            size_dialog._on_apply()
        mock_err.assert_called_once()
        self.assertIsNone(size_dialog.result)
        self.assertTrue(size_dialog.winfo_exists())
        size_dialog.destroy()

    def test_global_tk_exception_handler_keeps_app_alive(self) -> None:
        app = DailyPlannerApp(self.root)
        with patch("src.gui.messagebox.showerror") as mock_err:
            app._handle_tk_exception(ValueError, ValueError("boom"), None)
        mock_err.assert_called_once()
        self.assertTrue(self.root.winfo_exists())


if __name__ == "__main__":
    unittest.main()
