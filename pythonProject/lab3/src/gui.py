"""Графический интерфейс планировщика дня на базе Tkinter."""

from dataclasses import dataclass
from datetime import date, timedelta
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from .models import (
    DEFAULT_CATEGORIES,
    DayTask,
    PlannerError,
    PlannerValidationError,
    Priority,
    StorageError,
    TaskStatus,
    format_duration,
    validate_date_str,
)
from .planner import DayPlanner

MIN_WINDOW_WIDTH = 760
MIN_WINDOW_HEIGHT = 520
MAX_WINDOW_WIDTH = 7680
MAX_WINDOW_HEIGHT = 4320
WINDOW_PRESETS: tuple[tuple[str, int, int], ...] = (
    ("Компактный (800 × 600)", 800, 600),
    ("Стандартный (1024 × 680)", 1024, 680),
    ("Широкий (1280 × 760)", 1280, 760),
)


@dataclass
class WindowConfig:
    """Параметры геометрии главного окна приложения."""

    width: int = 1024
    height: int = 680

    @classmethod
    def validate_dimensions(
        cls, width: int, height: int
    ) -> tuple[int, int]:
        """Проверяет допустимые границы размеров окна."""
        if not (MIN_WINDOW_WIDTH <= width <= MAX_WINDOW_WIDTH):
            raise PlannerValidationError(
                f"Ширина окна должна быть от {MIN_WINDOW_WIDTH} "
                f"до {MAX_WINDOW_WIDTH} пикселей."
            )
        if not (MIN_WINDOW_HEIGHT <= height <= MAX_WINDOW_HEIGHT):
            raise PlannerValidationError(
                f"Высота окна должна быть от {MIN_WINDOW_HEIGHT} "
                f"до {MAX_WINDOW_HEIGHT} пикселей."
            )
        return width, height


def load_window_config(config_path: Path) -> WindowConfig:
    """Загружает настройки размера окна, возвращая значения по умолчанию."""
    try:
        if not config_path.exists():
            return WindowConfig()
        data = json.loads(config_path.read_text(encoding="utf-8"))
        width = int(data["width"])
        height = int(data["height"])
        WindowConfig.validate_dimensions(width, height)
        return WindowConfig(width=width, height=height)
    except (OSError, ValueError, KeyError, TypeError, PlannerValidationError):
        return WindowConfig()


def save_window_config(config_path: Path, config: WindowConfig) -> None:
    """Безопасно сохраняет размеры окна на диск."""
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(
            json.dumps(
                {"width": config.width, "height": config.height}, indent=2
            ),
            encoding="utf-8",
        )
    except OSError:
        # Ошибка записи пользовательских настроек не должна ломать выход.
        pass


class TaskDialog(tk.Toplevel):
    """Модальное диалоговое окно создания и редактирования задачи."""

    def __init__(
        self,
        parent: tk.Misc,
        default_date: str,
        task: DayTask | None = None,
    ) -> None:
        super().__init__(parent)
        self.result: DayTask | None = None
        self._existing_task = task

        self.title(
            "Редактирование задачи" if task else "Новая задача в расписании"
        )
        self.resizable(False, False)
        self.transient(parent)

        self._title_var = tk.StringVar(value=task.title if task else "")
        self._date_var = tk.StringVar(
            value=task.plan_date if task else default_date
        )
        self._start_var = tk.StringVar(
            value=task.start_time if task else "09:00"
        )
        self._end_var = tk.StringVar(
            value=task.end_time if task else "10:00"
        )
        self._category_var = tk.StringVar(
            value=task.category if task else DEFAULT_CATEGORIES[0]
        )
        self._priority_var = tk.StringVar(
            value=task.priority.value if task else Priority.MEDIUM.value
        )
        self._status_var = tk.StringVar(
            value=task.status.value if task else TaskStatus.PLANNED.value
        )

        self._build_form(task.notes if task else "")
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda _event: self._on_cancel())

        self.update_idletasks()
        self.grab_set()

    def _build_form(self, initial_notes: str) -> None:
        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Название задачи:*").grid(
            row=0, column=0, sticky=tk.W, pady=4
        )
        title_entry = ttk.Entry(
            frame, textvariable=self._title_var, width=42
        )
        title_entry.grid(row=0, column=1, columnspan=3, sticky=tk.EW, pady=4)
        title_entry.focus_set()

        ttk.Label(frame, text="Дата (ГГГГ-ММ-ДД):*").grid(
            row=1, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(frame, textvariable=self._date_var, width=14).grid(
            row=1, column=1, sticky=tk.W, pady=4
        )

        ttk.Label(frame, text="Время (ЧЧ:ММ):*").grid(
            row=2, column=0, sticky=tk.W, pady=4
        )
        time_box = ttk.Frame(frame)
        time_box.grid(row=2, column=1, columnspan=3, sticky=tk.W, pady=4)
        ttk.Entry(time_box, textvariable=self._start_var, width=8).pack(
            side=tk.LEFT
        )
        ttk.Label(time_box, text="  —  ").pack(side=tk.LEFT)
        ttk.Entry(time_box, textvariable=self._end_var, width=8).pack(
            side=tk.LEFT
        )

        ttk.Label(frame, text="Категория:").grid(
            row=3, column=0, sticky=tk.W, pady=4
        )
        ttk.Combobox(
            frame,
            textvariable=self._category_var,
            values=list(DEFAULT_CATEGORIES),
            width=20,
        ).grid(row=3, column=1, sticky=tk.W, pady=4)

        ttk.Label(frame, text="Приоритет:").grid(
            row=4, column=0, sticky=tk.W, pady=4
        )
        ttk.Combobox(
            frame,
            textvariable=self._priority_var,
            values=[p.value for p in Priority],
            state="readonly",
            width=20,
        ).grid(row=4, column=1, sticky=tk.W, pady=4)

        ttk.Label(frame, text="Статус:").grid(
            row=5, column=0, sticky=tk.W, pady=4
        )
        ttk.Combobox(
            frame,
            textvariable=self._status_var,
            values=[s.value for s in TaskStatus],
            state="readonly",
            width=20,
        ).grid(row=5, column=1, sticky=tk.W, pady=4)

        ttk.Label(frame, text="Заметка:").grid(
            row=6, column=0, sticky=tk.NW, pady=4
        )
        self._notes_text = tk.Text(frame, width=40, height=5, wrap=tk.WORD)
        self._notes_text.grid(
            row=6, column=1, columnspan=3, sticky=tk.EW, pady=4
        )
        if initial_notes:
            self._notes_text.insert("1.0", initial_notes)

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=7, column=0, columnspan=4, sticky=tk.E, pady=(10, 0))
        ttk.Button(btn_row, text="Сохранить", command=self._on_submit).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(btn_row, text="Отмена", command=self._on_cancel).pack(
            side=tk.LEFT
        )

    def _on_submit(self) -> None:
        notes_value = self._notes_text.get("1.0", tk.END).strip()
        try:
            task_kwargs: dict[str, Any] = {
                "title": self._title_var.get(),
                "plan_date": self._date_var.get(),
                "start_time": self._start_var.get(),
                "end_time": self._end_var.get(),
                "category": self._category_var.get(),
                "priority": self._priority_var.get(),
                "status": self._status_var.get(),
                "notes": notes_value,
            }
            if self._existing_task is not None:
                task_kwargs["task_id"] = self._existing_task.task_id
            self.result = DayTask(**task_kwargs)
        except PlannerValidationError as exc:
            messagebox.showerror(
                "Ошибка ввода", str(exc), parent=self
            )
            return
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = None
        self.destroy()


class WindowSizeDialog(tk.Toplevel):
    """Диалоговое окно настройки размеров главного окна."""

    def __init__(
        self, parent: tk.Misc, current_width: int, current_height: int
    ) -> None:
        super().__init__(parent)
        self.result: tuple[int, int] | None = None

        self.title("Настройка размеров окна")
        self.resizable(False, False)
        self.transient(parent)

        self._width_var = tk.StringVar(value=str(current_width))
        self._height_var = tk.StringVar(value=str(current_height))

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda _event: self._on_cancel())

        self.update_idletasks()
        self.grab_set()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text=(
                f"Допустимый размер: от {MIN_WINDOW_WIDTH}×"
                f"{MIN_WINDOW_HEIGHT} "
                f"до {MAX_WINDOW_WIDTH}×{MAX_WINDOW_HEIGHT}"
            ),
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))

        ttk.Label(frame, text="Ширина (px):").grid(
            row=1, column=0, sticky=tk.W, pady=4
        )
        width_entry = ttk.Entry(frame, textvariable=self._width_var, width=12)
        width_entry.grid(row=1, column=1, sticky=tk.W, pady=4)
        width_entry.focus_set()

        ttk.Label(frame, text="Высота (px):").grid(
            row=2, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(frame, textvariable=self._height_var, width=12).grid(
            row=2, column=1, sticky=tk.W, pady=4
        )

        presets_box = ttk.LabelFrame(
            frame, text="Готовые пресеты", padding=8
        )
        presets_box.grid(
            row=3, column=0, columnspan=2, sticky=tk.EW, pady=(8, 4)
        )
        for label, width, height in WINDOW_PRESETS:
            ttk.Button(
                presets_box,
                text=label,
                command=lambda w=width, h=height: self._fill_preset(w, h),
            ).pack(fill=tk.X, pady=2)

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=4, column=0, columnspan=2, sticky=tk.E, pady=(10, 0))
        ttk.Button(btn_row, text="Применить", command=self._on_apply).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(btn_row, text="Отмена", command=self._on_cancel).pack(
            side=tk.LEFT
        )

    def _fill_preset(self, width: int, height: int) -> None:
        self._width_var.set(str(width))
        self._height_var.set(str(height))

    def _on_apply(self) -> None:
        try:
            width = int(self._width_var.get().strip())
            height = int(self._height_var.get().strip())
            self.result = WindowConfig.validate_dimensions(width, height)
        except ValueError:
            messagebox.showerror(
                "Некорректный ввод",
                "Ширина и высота должны быть целыми числами.",
                parent=self,
            )
            return
        except PlannerValidationError as exc:
            messagebox.showerror("Ошибка размера", str(exc), parent=self)
            return
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = None
        self.destroy()


class DailyPlannerApp:
    """Главное окно графического приложения «Планировщик дня»."""

    def __init__(
        self,
        root: tk.Tk,
        initial_file: Path | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.root = root
        self.planner = DayPlanner()
        self.current_file: Path | None = None
        self._config_path = config_path or (
            Path.home() / ".daily_planner_window.json"
        )
        self._window_config = load_window_config(self._config_path)

        self._selected_date_var = tk.StringVar(
            value=date.today().isoformat()
        )
        self._category_filter_var = tk.StringVar(value="Все")
        self._status_filter_var = tk.StringVar(value="Все")
        self._search_var = tk.StringVar(value="")
        self._status_bar_var = tk.StringVar(value="")
        self._summary_var = tk.StringVar(value="")

        self._configure_root()
        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()

        if initial_file is not None and initial_file.exists():
            self._load_file_silent(initial_file)

        self.refresh_view()

    def _configure_root(self) -> None:
        self.root.title("Планировщик дня — Вариант 15")
        self.root.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.apply_window_size(
            self._window_config.width,
            self._window_config.height,
            save=False,
        )
        # Перехватываем любые неожиданные исключения внутри цикла событий Tk,
        # чтобы приложение не завершалось аварийно при действиях пользователя.
        self.root.report_callback_exception = self._handle_tk_exception
        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)
        self.root.bind("<Configure>", self._on_window_configure)

    def _handle_tk_exception(
        self, exc_type: type[BaseException], exc_value: BaseException, _tb: Any
    ) -> None:
        """Глобальный обработчик ошибок коллбэков Tkinter."""
        messagebox.showerror(
            "Непредвиденная ошибка",
            f"Произошла ошибка ({exc_type.__name__}):\n{exc_value}\n\n"
            "Работа приложения продолжена.",
            parent=self.root,
        )

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(
            label="Новый план", accelerator="Ctrl+N", command=self.on_new_plan
        )
        file_menu.add_command(
            label="Открыть JSON...",
            accelerator="Ctrl+O",
            command=self.on_open_file,
        )
        file_menu.add_command(
            label="Сохранить", accelerator="Ctrl+S", command=self.on_save_file
        )
        file_menu.add_command(
            label="Сохранить как...", command=self.on_save_file_as
        )
        file_menu.add_separator()
        file_menu.add_command(
            label="Экспорт плана дня (.txt)...",
            command=self.on_export_day,
        )
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.on_exit)
        menubar.add_cascade(label="Файл", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(
            label="Добавить задачу...", command=self.on_add_task
        )
        edit_menu.add_command(
            label="Редактировать выбранную...", command=self.on_edit_task
        )
        edit_menu.add_command(
            label="Отметить выполненной / вернуть",
            command=self.on_toggle_done,
        )
        edit_menu.add_command(
            label="Удалить выбранную",
            accelerator="Del",
            command=self.on_delete_task,
        )
        edit_menu.add_separator()
        edit_menu.add_command(
            label="Удалить выполненные за день",
            command=self.on_clear_completed,
        )
        menubar.add_cascade(label="Правка", menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        size_menu = tk.Menu(view_menu, tearoff=0)
        for label, width, height in WINDOW_PRESETS:
            size_menu.add_command(
                label=label,
                command=lambda w=width, h=height: self.apply_window_size(w, h),
            )
        size_menu.add_separator()
        size_menu.add_command(
            label="Развернуть на весь экран",
            command=self.on_maximize_window,
        )
        size_menu.add_command(
            label="Настроить размер вручную...",
            command=self.on_custom_window_size,
        )
        view_menu.add_cascade(label="Размер окна", menu=size_menu)
        view_menu.add_command(
            label="Сбросить фильтры", command=self.on_reset_filters
        )
        menubar.add_cascade(label="Вид", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="О программе", command=self.on_about)
        menubar.add_cascade(label="Справка", menu=help_menu)

        self.root.config(menu=menubar)

    def _build_layout(self) -> None:
        top_bar = ttk.Frame(self.root, padding=(10, 8))
        top_bar.pack(fill=tk.X)

        ttk.Button(
            top_bar, text="◀", width=3, command=lambda: self.shift_date(-1)
        ).pack(side=tk.LEFT)
        ttk.Label(top_bar, text=" Дата:").pack(side=tk.LEFT, padx=(4, 2))
        date_entry = ttk.Entry(
            top_bar, textvariable=self._selected_date_var, width=11
        )
        date_entry.pack(side=tk.LEFT)
        date_entry.bind("<Return>", lambda _e: self.on_apply_date())
        ttk.Button(top_bar, text="Перейти", command=self.on_apply_date).pack(
            side=tk.LEFT, padx=3
        )
        ttk.Button(top_bar, text="Сегодня", command=self.on_today).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            top_bar, text="▶", width=3, command=lambda: self.shift_date(1)
        ).pack(side=tk.LEFT, padx=(2, 10))

        ttk.Label(top_bar, text="Категория:").pack(side=tk.LEFT)
        cat_combo = ttk.Combobox(
            top_bar,
            textvariable=self._category_filter_var,
            values=["Все", *DEFAULT_CATEGORIES],
            state="readonly",
            width=11,
        )
        cat_combo.pack(side=tk.LEFT, padx=(3, 8))
        cat_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self.refresh_view()
        )

        ttk.Label(top_bar, text="Статус:").pack(side=tk.LEFT)
        status_combo = ttk.Combobox(
            top_bar,
            textvariable=self._status_filter_var,
            values=["Все", *[s.value for s in TaskStatus]],
            state="readonly",
            width=14,
        )
        status_combo.pack(side=tk.LEFT, padx=(3, 8))
        status_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self.refresh_view()
        )

        ttk.Label(top_bar, text="Поиск:").pack(side=tk.LEFT)
        search_entry = ttk.Entry(
            top_bar, textvariable=self._search_var, width=16
        )
        search_entry.pack(side=tk.LEFT, padx=(3, 8))
        self._search_var.trace_add("write", lambda *_args: self.refresh_view())

        ttk.Button(
            top_bar, text="+ Добавить задачу", command=self.on_add_task
        ).pack(side=tk.RIGHT)

        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        left_frame = ttk.Frame(main_pane)
        columns = (
            "time",
            "duration",
            "title",
            "category",
            "priority",
            "status",
        )
        self.tree = ttk.Treeview(
            left_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        headings = {
            "time": ("Время", 105),
            "duration": ("Длит.", 80),
            "title": ("Задача", 230),
            "category": ("Категория", 95),
            "priority": ("Приоритет", 90),
            "status": ("Статус", 115),
        }
        for col, (text, width) in headings.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, minwidth=60)

        self.tree.tag_configure("done", foreground="#6c757d")
        self.tree.tag_configure("high", foreground="#b02a37")
        self.tree.tag_configure("conflict", background="#fff3cd")

        scrollbar = ttk.Scrollbar(
            left_frame, orient=tk.VERTICAL, command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind(
            "<<TreeviewSelect>>", lambda _e: self._update_details_panel()
        )
        self.tree.bind("<Double-1>", lambda _e: self.on_edit_task())
        main_pane.add(left_frame, weight=3)

        right_frame = ttk.Frame(main_pane, padding=(10, 0, 0, 0))
        summary_box = ttk.LabelFrame(
            right_frame, text="Сводка за день", padding=8
        )
        summary_box.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(
            summary_box,
            textvariable=self._summary_var,
            justify=tk.LEFT,
            wraplength=250,
        ).pack(anchor=tk.W)

        actions_box = ttk.LabelFrame(
            right_frame, text="Действия с задачей", padding=8
        )
        actions_box.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            actions_box, text="Редактировать", command=self.on_edit_task
        ).pack(fill=tk.X, pady=2)
        ttk.Button(
            actions_box,
            text="Выполнено / Вернуть",
            command=self.on_toggle_done,
        ).pack(fill=tk.X, pady=2)
        ttk.Button(
            actions_box, text="Удалить", command=self.on_delete_task
        ).pack(fill=tk.X, pady=2)

        details_box = ttk.LabelFrame(
            right_frame, text="Подробности задачи", padding=8
        )
        details_box.pack(fill=tk.BOTH, expand=True)
        self._details_text = tk.Text(
            details_box,
            wrap=tk.WORD,
            height=10,
            width=30,
            state=tk.DISABLED,
        )
        self._details_text.pack(fill=tk.BOTH, expand=True)
        main_pane.add(right_frame, weight=1)

        status_bar = ttk.Label(
            self.root,
            textvariable=self._status_bar_var,
            relief=tk.SUNKEN,
            anchor=tk.W,
            padding=(8, 3),
        )
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-n>", lambda _e: self.on_new_plan())
        self.root.bind("<Control-o>", lambda _e: self.on_open_file())
        self.root.bind("<Control-s>", lambda _e: self.on_save_file())
        self.tree.bind("<Delete>", lambda _e: self.on_delete_task())

    def apply_window_size(
        self, width: int, height: int, save: bool = True
    ) -> None:
        """Устанавливает размеры окна с проверкой допустимых границ."""
        valid_w, valid_h = WindowConfig.validate_dimensions(width, height)
        self.root.state("normal")
        self.root.geometry(f"{valid_w}x{valid_h}")
        self._window_config = WindowConfig(width=valid_w, height=valid_h)
        if save:
            save_window_config(self._config_path, self._window_config)
        self._update_status_bar()

    def _on_window_configure(self, event: "tk.Event[tk.Misc]") -> None:
        if event.widget is self.root:
            self._update_status_bar()

    def _get_selected_task_id(self) -> str | None:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def _load_file_silent(self, path: Path) -> None:
        try:
            self.planner.load_from_json(path)
            self.current_file = path
            all_tasks = self.planner.list_tasks()
            if all_tasks:
                self._selected_date_var.set(all_tasks[0].plan_date)
        except PlannerError:
            self.current_file = None

    def refresh_view(self) -> None:
        """Обновляет таблицу, сводку дня, детали и строку состояния."""
        try:
            current_date = validate_date_str(self._selected_date_var.get())
        except PlannerValidationError:
            return

        status_filter: TaskStatus | None = None
        if self._status_filter_var.get() != "Все":
            try:
                status_filter = TaskStatus.from_value(
                    self._status_filter_var.get()
                )
            except PlannerValidationError:
                status_filter = None

        tasks = self.planner.list_tasks(
            plan_date=current_date,
            category=self._category_filter_var.get(),
            status=status_filter,
            search_query=self._search_var.get(),
        )
        summary = self.planner.get_day_summary(current_date)

        selected_before = self._get_selected_task_id()
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        for task in tasks:
            tags: list[str] = []
            if task.task_id in summary.conflict_ids:
                tags.append("conflict")
            if task.status == TaskStatus.DONE:
                tags.append("done")
            elif task.priority == Priority.HIGH:
                tags.append("high")

            title_display = task.title
            if task.task_id in summary.conflict_ids:
                title_display = f"[!] {title_display}"

            self.tree.insert(
                "",
                tk.END,
                iid=task.task_id,
                values=(
                    f"{task.start_time}–{task.end_time}",
                    format_duration(task.duration_minutes),
                    title_display,
                    task.category,
                    task.priority.value,
                    task.status.value,
                ),
                tags=tuple(tags),
            )

        if selected_before and self.tree.exists(selected_before):
            self.tree.selection_set(selected_before)

        conflict_line = (
            f"\nКонфликты времени: {len(summary.conflict_ids)} задач(и)"
            if summary.conflict_ids
            else "\nКонфликтов по времени нет"
        )
        self._summary_var.set(
            f"Дата: {current_date}\n"
            f"Всего задач: {summary.total}\n"
            f"Выполнено: {summary.done} ({summary.completion_percent}%)\n"
            f"В процессе: {summary.in_progress} | "
            f"План: {summary.planned}\n"
            f"Занято времени: {format_duration(summary.total_minutes)}"
            f"{conflict_line}"
        )

        self._update_details_panel()
        self._update_status_bar(visible_count=len(tasks))

    def _update_details_panel(self) -> None:
        task_id = self._get_selected_task_id()
        self._details_text.configure(state=tk.NORMAL)
        self._details_text.delete("1.0", tk.END)
        if task_id:
            try:
                task = self.planner.get_task(task_id)
                details = (
                    f"Название: {task.title}\n"
                    f"Дата: {task.plan_date}\n"
                    f"Интервал: {task.start_time} – {task.end_time} "
                    f"({format_duration(task.duration_minutes)})\n"
                    f"Категория: {task.category}\n"
                    f"Приоритет: {task.priority.value}\n"
                    f"Статус: {task.status.value}\n\n"
                    f"Заметка:\n{task.notes or '—'}"
                )
                self._details_text.insert("1.0", details)
            except PlannerValidationError:
                pass
        else:
            self._details_text.insert(
                "1.0", "Выберите задачу в таблице для просмотра деталей."
            )
        self._details_text.configure(state=tk.DISABLED)

    def _update_status_bar(self, visible_count: int | None = None) -> None:
        file_label = (
            str(self.current_file.name)
            if self.current_file is not None
            else "Новый план"
        )
        if self.planner.dirty:
            file_label += " *"
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        if w <= 1 or h <= 1:
            w = self._window_config.width
            h = self._window_config.height
        count_part = (
            f" | Показано задач: {visible_count}"
            if visible_count is not None
            else ""
        )
        self._status_bar_var.set(
            f"Файл: {file_label}{count_part} | Окно: {w}×{h} px"
        )

    def on_apply_date(self) -> None:
        try:
            normalized = validate_date_str(self._selected_date_var.get())
        except PlannerValidationError as exc:
            messagebox.showerror(
                "Некорректная дата", str(exc), parent=self.root
            )
            return
        self._selected_date_var.set(normalized)
        self.refresh_view()

    def on_today(self) -> None:
        self._selected_date_var.set(date.today().isoformat())
        self.refresh_view()

    def shift_date(self, delta_days: int) -> None:
        try:
            current = date.fromisoformat(
                validate_date_str(self._selected_date_var.get())
            )
        except PlannerValidationError:
            current = date.today()
        self._selected_date_var.set(
            (current + timedelta(days=delta_days)).isoformat()
        )
        self.refresh_view()

    def on_add_task(self) -> None:
        try:
            default_date = validate_date_str(self._selected_date_var.get())
        except PlannerValidationError:
            default_date = date.today().isoformat()

        dialog = TaskDialog(self.root, default_date=default_date)
        self.root.wait_window(dialog)
        if dialog.result is None:
            return

        try:
            self.planner.add_task(dialog.result)
        except PlannerValidationError as exc:
            messagebox.showerror(
                "Ошибка добавления", str(exc), parent=self.root
            )
            return

        self._selected_date_var.set(dialog.result.plan_date)
        self.refresh_view()
        if self.tree.exists(dialog.result.task_id):
            self.tree.selection_set(dialog.result.task_id)

    def on_edit_task(self) -> None:
        task_id = self._get_selected_task_id()
        if not task_id:
            messagebox.showinfo(
                "Выбор задачи",
                "Сначала выберите задачу в списке.",
                parent=self.root,
            )
            return

        try:
            task = self.planner.get_task(task_id)
        except PlannerValidationError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.root)
            return

        dialog = TaskDialog(
            self.root, default_date=task.plan_date, task=task
        )
        self.root.wait_window(dialog)
        if dialog.result is None:
            return

        try:
            self.planner.update_task(
                task_id,
                title=dialog.result.title,
                plan_date=dialog.result.plan_date,
                start_time=dialog.result.start_time,
                end_time=dialog.result.end_time,
                category=dialog.result.category,
                priority=dialog.result.priority,
                status=dialog.result.status,
                notes=dialog.result.notes,
            )
        except PlannerValidationError as exc:
            messagebox.showerror(
                "Ошибка обновления", str(exc), parent=self.root
            )
            return

        self._selected_date_var.set(dialog.result.plan_date)
        self.refresh_view()

    def on_toggle_done(self) -> None:
        task_id = self._get_selected_task_id()
        if not task_id:
            messagebox.showinfo(
                "Выбор задачи",
                "Выберите задачу для изменения статуса.",
                parent=self.root,
            )
            return
        try:
            self.planner.toggle_task_done(task_id)
        except PlannerValidationError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.root)
            return
        self.refresh_view()

    def on_delete_task(self) -> None:
        task_id = self._get_selected_task_id()
        if not task_id:
            messagebox.showinfo(
                "Выбор задачи",
                "Выберите задачу для удаления.",
                parent=self.root,
            )
            return
        if not messagebox.askyesno(
            "Подтверждение",
            "Удалить выбранную задачу?",
            parent=self.root,
        ):
            return
        try:
            self.planner.remove_task(task_id)
        except PlannerValidationError as exc:
            messagebox.showerror("Ошибка удаления", str(exc), parent=self.root)
            return
        self.refresh_view()

    def on_clear_completed(self) -> None:
        try:
            current_date = validate_date_str(self._selected_date_var.get())
            removed = self.planner.clear_completed(current_date)
        except PlannerValidationError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.root)
            return
        messagebox.showinfo(
            "Очистка",
            f"Удалено выполненных задач за {current_date}: {removed}.",
            parent=self.root,
        )
        self.refresh_view()

    def on_reset_filters(self) -> None:
        self._category_filter_var.set("Все")
        self._status_filter_var.set("Все")
        self._search_var.set("")
        self.refresh_view()

    def on_custom_window_size(self) -> None:
        w = max(MIN_WINDOW_WIDTH, self.root.winfo_width())
        h = max(MIN_WINDOW_HEIGHT, self.root.winfo_height())
        dialog = WindowSizeDialog(self.root, w, h)
        self.root.wait_window(dialog)
        if dialog.result is not None:
            try:
                self.apply_window_size(*dialog.result)
            except PlannerValidationError as exc:
                messagebox.showerror(
                    "Ошибка размера", str(exc), parent=self.root
                )

    def on_maximize_window(self) -> None:
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.attributes("-zoomed", True)
        self._update_status_bar()

    def _confirm_discard_unsaved(self) -> bool:
        if not self.planner.dirty:
            return True
        answer = messagebox.askyesnocancel(
            "Несохранённые изменения",
            "В текущем плане есть несохранённые изменения.\n"
            "Сохранить их перед продолжением?",
            parent=self.root,
        )
        if answer is None:
            return False
        if answer:
            return self.on_save_file()
        return True

    def on_new_plan(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        self.planner.clear_all()
        self.current_file = None
        self.refresh_view()

    def on_open_file(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        file_name = filedialog.askopenfilename(
            parent=self.root,
            title="Открыть файл расписания",
            filetypes=[("JSON файлы", "*.json"), ("Все файлы", "*.*")],
        )
        if not file_name:
            return
        try:
            path = Path(file_name)
            self.planner.load_from_json(path)
            self.current_file = path
        except StorageError as exc:
            messagebox.showerror("Ошибка открытия", str(exc), parent=self.root)
            return
        self.refresh_view()

    def on_save_file(self) -> bool:
        if self.current_file is None:
            return self.on_save_file_as()
        try:
            self.planner.save_to_json(self.current_file)
        except StorageError as exc:
            messagebox.showerror(
                "Ошибка сохранения", str(exc), parent=self.root
            )
            return False
        self.refresh_view()
        return True

    def on_save_file_as(self) -> bool:
        file_name = filedialog.asksaveasfilename(
            parent=self.root,
            title="Сохранить расписание как",
            defaultextension=".json",
            filetypes=[("JSON файлы", "*.json"), ("Все файлы", "*.*")],
        )
        if not file_name:
            return False
        try:
            path = Path(file_name)
            self.planner.save_to_json(path)
            self.current_file = path
        except StorageError as exc:
            messagebox.showerror(
                "Ошибка сохранения", str(exc), parent=self.root
            )
            return False
        self.refresh_view()
        return True

    def on_export_day(self) -> None:
        try:
            current_date = validate_date_str(self._selected_date_var.get())
        except PlannerValidationError as exc:
            messagebox.showerror("Ошибка даты", str(exc), parent=self.root)
            return

        file_name = filedialog.asksaveasfilename(
            parent=self.root,
            title="Экспорт расписания дня",
            initialfile=f"plan_{current_date}.txt",
            defaultextension=".txt",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")],
        )
        if not file_name:
            return
        try:
            self.planner.export_day_report(current_date, file_name)
        except StorageError as exc:
            messagebox.showerror(
                "Ошибка экспорта", str(exc), parent=self.root
            )
            return
        messagebox.showinfo(
            "Экспорт завершён",
            f"Расписание на {current_date} сохранено.",
            parent=self.root,
        )

    def on_about(self) -> None:
        messagebox.showinfo(
            "О программе",
            "Планировщик дня (Лабораторная работа № 3, вариант 15)\n\n"
            "Возможности:\n"
            "• Создание, редактирование и удаление задач на день\n"
            "• Контроль пересечений по времени и расчёт статистики\n"
            "• Сохранение/загрузка в JSON и экспорт в TXT\n"
            "• Настройка размеров окна через меню 'Вид'\n"
            "• Защита от аварийного завершения при ошибках ввода и ФС",
            parent=self.root,
        )

    def on_exit(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        if w >= MIN_WINDOW_WIDTH and h >= MIN_WINDOW_HEIGHT:
            save_window_config(self._config_path, WindowConfig(w, h))
        self.root.destroy()
