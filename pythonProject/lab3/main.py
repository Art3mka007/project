"""Точка входа графического приложения «Планировщик дня» (вариант 15)."""

from pathlib import Path
import tkinter as tk
from tkinter import messagebox

from src.gui import DailyPlannerApp


def main() -> int:
    """Инициализирует главное окно Tkinter и запускает цикл событий."""
    root = tk.Tk()
    sample_path = Path(__file__).resolve().parent / "data" / "sample_plan.json"
    try:
        DailyPlannerApp(root, initial_file=sample_path)
        root.mainloop()
    except Exception as exc:  # pragma: no cover
        messagebox.showerror(
            "Критическая ошибка инициализации",
            f"Не удалось запустить интерфейс: {exc}",
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
