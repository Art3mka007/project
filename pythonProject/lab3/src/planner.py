"""Бизнес-логика планировщика дня: управление задачами, отчёты и JSON."""

from dataclasses import dataclass, replace
import json
from pathlib import Path
from typing import Any

from .models import (
    DayTask,
    PlannerValidationError,
    Priority,
    StorageError,
    TaskStatus,
    format_duration,
    validate_date_str,
)


@dataclass(frozen=True)
class DaySummary:
    """Агрегированная статистика расписания на выбранный день."""

    total: int
    done: int
    in_progress: int
    planned: int
    completion_percent: float
    total_minutes: int
    conflict_ids: frozenset[str]


class DayPlanner:
    """Хранилище и менеджер задач ежедневного планировщика."""

    def __init__(self) -> None:
        self._tasks: dict[str, DayTask] = {}
        self.dirty: bool = False

    def __len__(self) -> int:
        return len(self._tasks)

    def clear_all(self) -> None:
        """Полностью очищает текущий список задач."""
        self._tasks.clear()
        self.dirty = False

    def add_task(self, task: DayTask) -> DayTask:
        """Добавляет новую задачу в планировщик."""
        if task.task_id in self._tasks:
            raise PlannerValidationError(
                f"Задача с идентификатором '{task.task_id}' уже существует."
            )
        self._tasks[task.task_id] = task
        self.dirty = True
        return task

    def get_task(self, task_id: str) -> DayTask:
        """Возвращает задачу по идентификатору или вызывает ошибку."""
        if task_id not in self._tasks:
            raise PlannerValidationError(
                f"Задача с идентификатором '{task_id}' не найдена."
            )
        return self._tasks[task_id]

    def update_task(self, task_id: str, **updates: Any) -> DayTask:
        """Обновляет поля существующей задачи с проверкой корректности."""
        current = self.get_task(task_id)
        updated = replace(current, **updates)
        # Повторный вызов __post_init__ выполняется в replace автоматически,
        # поэтому при невалидных значениях current останется нетронутым.
        self._tasks[task_id] = updated
        self.dirty = True
        return updated

    def remove_task(self, task_id: str) -> DayTask:
        """Удаляет задачу из планировщика."""
        task = self.get_task(task_id)
        del self._tasks[task_id]
        self.dirty = True
        return task

    def toggle_task_done(self, task_id: str) -> DayTask:
        """Переключает статус задачи между 'Выполнено' и 'Запланировано'."""
        task = self.get_task(task_id)
        new_status = (
            TaskStatus.PLANNED
            if task.status == TaskStatus.DONE
            else TaskStatus.DONE
        )
        return self.update_task(task_id, status=new_status)

    def clear_completed(self, plan_date: str | None = None) -> int:
        """Удаляет выполненные задачи (за выбранную дату или за все дни)."""
        normalized_date = (
            validate_date_str(plan_date) if plan_date is not None else None
        )
        to_delete = [
            task_id
            for task_id, task in self._tasks.items()
            if task.status == TaskStatus.DONE
            and (normalized_date is None or task.plan_date == normalized_date)
        ]
        for task_id in to_delete:
            del self._tasks[task_id]
        if to_delete:
            self.dirty = True
        return len(to_delete)

    def list_tasks(
        self,
        plan_date: str | None = None,
        category: str | None = None,
        status: TaskStatus | None = None,
        search_query: str = "",
    ) -> list[DayTask]:
        """Возвращает отфильтрованный и отсортированный список задач."""
        normalized_date = (
            validate_date_str(plan_date) if plan_date is not None else None
        )
        query = search_query.strip().lower()

        filtered: list[DayTask] = []
        for task in self._tasks.values():
            if normalized_date and task.plan_date != normalized_date:
                continue
            if category and category != "Все" and task.category != category:
                continue
            if status is not None and task.status != status:
                continue
            if query:
                haystack = f"{task.title} {task.notes} {task.category}".lower()
                if query not in haystack:
                    continue
            filtered.append(task)

        filtered.sort(
            key=lambda item: (
                item.plan_date,
                item.start_minutes,
                item.end_minutes,
                item.title.lower(),
            )
        )
        return filtered

    def find_conflicts(self, plan_date: str) -> set[str]:
        """Находит ID задач на указанную дату, пересекающихся по времени."""
        day_tasks = self.list_tasks(plan_date=plan_date)
        conflicts: set[str] = set()
        for idx, first in enumerate(day_tasks):
            for second in day_tasks[idx + 1 :]:
                if first.overlaps_with(second):
                    conflicts.add(first.task_id)
                    conflicts.add(second.task_id)
        return conflicts

    def get_day_summary(self, plan_date: str) -> DaySummary:
        """Вычисляет сводную статистику и конфликты для выбранной даты."""
        day_tasks = self.list_tasks(plan_date=plan_date)
        total = len(day_tasks)
        done = sum(1 for t in day_tasks if t.status == TaskStatus.DONE)
        in_progress = sum(
            1 for t in day_tasks if t.status == TaskStatus.IN_PROGRESS
        )
        planned = sum(1 for t in day_tasks if t.status == TaskStatus.PLANNED)
        completion = round((done / total) * 100.0, 1) if total else 0.0
        total_minutes = sum(t.duration_minutes for t in day_tasks)
        conflicts = frozenset(self.find_conflicts(plan_date))
        return DaySummary(
            total=total,
            done=done,
            in_progress=in_progress,
            planned=planned,
            completion_percent=completion,
            total_minutes=total_minutes,
            conflict_ids=conflicts,
        )

    def save_to_json(self, file_path: str | Path) -> None:
        """Сохраняет все задачи в JSON-файл."""
        path = Path(file_path)
        payload = {
            "version": 1,
            "tasks": [task.to_dict() for task in self.list_tasks()],
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as exc:
            raise StorageError(
                f"Не удалось сохранить файл '{path}': {exc}"
            ) from exc
        self.dirty = False

    def load_from_json(self, file_path: str | Path) -> None:
        """Загружает задачи из JSON-файла, заменяя текущее состояние."""
        path = Path(file_path)
        if not path.exists():
            raise StorageError(f"Файл не найден: {path}")
        if path.is_dir():
            raise StorageError(f"Указана папка вместо файла: {path}")

        try:
            raw_text = path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StorageError(
                f"Ошибка чтения или формата JSON '{path}': {exc}"
            ) from exc

        if not isinstance(payload, dict) or not isinstance(
            payload.get("tasks"), list
        ):
            raise StorageError(
                "Некорректная структура JSON: ожидается объект с "
                "полем 'tasks'."
            )

        loaded_tasks: dict[str, DayTask] = {}
        for item in payload["tasks"]:
            try:
                task = DayTask.from_dict(item)
            except PlannerValidationError as exc:
                raise StorageError(
                    f"Некорректная задача в файле '{path}': {exc}"
                ) from exc
            if task.task_id in loaded_tasks:
                raise StorageError(
                    f"Дублирующийся идентификатор задачи '{task.task_id}'."
                )
            loaded_tasks[task.task_id] = task

        self._tasks = loaded_tasks
        self.dirty = False

    def export_day_report(
        self, plan_date: str, file_path: str | Path
    ) -> None:
        """Экспортирует расписание за выбранный день в текстовый файл."""
        normalized_date = validate_date_str(plan_date)
        day_tasks = self.list_tasks(plan_date=normalized_date)
        summary = self.get_day_summary(normalized_date)

        total_dur = format_duration(summary.total_minutes)
        lines = [
            f"План дня на {normalized_date}",
            "=" * 40,
            f"Всего задач: {summary.total}",
            f"Выполнено: {summary.done} ({summary.completion_percent}%)",
            f"Суммарная длительность: {total_dur}",
            "",
        ]
        if not day_tasks:
            lines.append("На выбранный день задачи отсутствуют.")
        else:
            for idx, task in enumerate(day_tasks, start=1):
                conflict_mark = (
                    " [КОНФЛИКТ ВРЕМЕНИ]"
                    if task.task_id in summary.conflict_ids
                    else ""
                )
                lines.append(
                    f"{idx}. {task.start_time}–{task.end_time} | "
                    f"[{task.status.value}] {task.title} "
                    f"({task.category}, приоритет: {task.priority.value})"
                    f"{conflict_mark}"
                )
                if task.notes:
                    lines.append(f"   Заметка: {task.notes}")

        path = Path(file_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as exc:
            raise StorageError(
                f"Не удалось экспортировать отчёт '{path}': {exc}"
            ) from exc


def get_priority_weight(priority: Priority) -> int:
    """Возвращает числовой вес приоритета для сортировки или аналитики."""
    weights = {
        Priority.LOW: 1,
        Priority.MEDIUM: 2,
        Priority.HIGH: 3,
    }
    return weights[priority]
