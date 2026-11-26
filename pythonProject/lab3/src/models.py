"""Модели предметной области, валидация и исключения планировщика дня."""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
import re
from typing import Any
import uuid

_TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")

DEFAULT_CATEGORIES: tuple[str, ...] = (
    "Учёба",
    "Работа",
    "Личное",
    "Здоровье",
    "Другое",
)


class PlannerError(Exception):
    """Базовое исключение приложения планирования дня."""


class PlannerValidationError(PlannerError):
    """Ошибка валидации данных задачи или параметров окна."""


class StorageError(PlannerError):
    """Ошибка чтения, разбора или записи файла расписания."""


class Priority(str, Enum):
    """Приоритет задачи."""

    LOW = "Низкий"
    MEDIUM = "Средний"
    HIGH = "Высокий"

    @classmethod
    def from_value(cls, value: "Priority | str") -> "Priority":
        """Преобразует строку или enum в Priority."""
        if isinstance(value, cls):
            return value
        if isinstance(value, str):
            normalized = value.strip()
            for item in cls:
                if item.value == normalized or item.name == normalized.upper():
                    return item
        raise PlannerValidationError(
            f"Неизвестный приоритет: {value!r}. "
            f"Допустимые значения: {', '.join(p.value for p in cls)}."
        )


class TaskStatus(str, Enum):
    """Текущий статус выполнения задачи."""

    PLANNED = "Запланировано"
    IN_PROGRESS = "В процессе"
    DONE = "Выполнено"

    @classmethod
    def from_value(cls, value: "TaskStatus | str") -> "TaskStatus":
        """Преобразует строку или enum в TaskStatus."""
        if isinstance(value, cls):
            return value
        if isinstance(value, str):
            normalized = value.strip()
            for item in cls:
                if item.value == normalized or item.name == normalized.upper():
                    return item
        raise PlannerValidationError(
            f"Неизвестный статус: {value!r}. "
            f"Допустимые значения: {', '.join(s.value for s in cls)}."
        )


def validate_date_str(value: str) -> str:
    """Проверяет дату в формате ГГГГ-ММ-ДД и возвращает нормализованную."""
    if not isinstance(value, str):
        raise PlannerValidationError("Дата должна быть строкой.")
    cleaned = value.strip()
    if len(cleaned) != 10:
        raise PlannerValidationError(
            "Некорректный формат даты: ожидается ГГГГ-ММ-ДД "
            "(например, 2026-11-27)."
        )
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise PlannerValidationError(
            f"Некорректная дата '{cleaned}': ожидается ГГГГ-ММ-ДД."
        ) from exc
    return parsed.isoformat()


def parse_time_to_minutes(value: str) -> int:
    """Преобразует время ЧЧ:ММ в количество минут от начала суток."""
    if not isinstance(value, str):
        raise PlannerValidationError("Время должно быть строкой.")
    cleaned = value.strip()
    if not _TIME_PATTERN.fullmatch(cleaned):
        raise PlannerValidationError(
            f"Некорректный формат времени '{cleaned}': ожидается ЧЧ:ММ."
        )
    hours_str, minutes_str = cleaned.split(":")
    hours = int(hours_str)
    minutes = int(minutes_str)
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise PlannerValidationError(
            f"Время '{cleaned}' вне допустимого диапазона 00:00–23:59."
        )
    return hours * 60 + minutes


def validate_time_str(value: str) -> str:
    """Проверяет корректность времени в формате ЧЧ:ММ."""
    parse_time_to_minutes(value)
    return value.strip()


def format_duration(minutes: int) -> str:
    """Форматирует длительность в минутах в человекочитаемый вид."""
    hours, rem_minutes = divmod(max(0, minutes), 60)
    if hours and rem_minutes:
        return f"{hours} ч {rem_minutes} мин"
    if hours:
        return f"{hours} ч"
    return f"{rem_minutes} мин"


@dataclass
class DayTask:
    """Задача в расписании дня с проверкой инвариантов предметной области."""

    title: str
    plan_date: str
    start_time: str
    end_time: str
    category: str = "Другое"
    priority: Priority = Priority.MEDIUM
    status: TaskStatus = TaskStatus.PLANNED
    notes: str = ""
    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def __post_init__(self) -> None:
        if not isinstance(self.title, str) or not self.title.strip():
            raise PlannerValidationError(
                "Название задачи не может быть пустым."
            )
        self.title = self.title.strip()
        if len(self.title) > 120:
            raise PlannerValidationError(
                "Название задачи не должно превышать 120 символов."
            )

        self.plan_date = validate_date_str(self.plan_date)
        self.start_time = validate_time_str(self.start_time)
        self.end_time = validate_time_str(self.end_time)

        if self.end_minutes <= self.start_minutes:
            raise PlannerValidationError(
                "Время окончания должно быть строго больше времени начала."
            )

        if not isinstance(self.category, str) or not self.category.strip():
            self.category = "Другое"
        else:
            self.category = self.category.strip()

        self.priority = Priority.from_value(self.priority)
        self.status = TaskStatus.from_value(self.status)
        self.notes = self.notes.strip() if isinstance(self.notes, str) else ""

        if not isinstance(self.task_id, str) or not self.task_id.strip():
            self.task_id = uuid.uuid4().hex[:8]
        else:
            self.task_id = self.task_id.strip()

    @property
    def start_minutes(self) -> int:
        """Время начала в минутах от полуночи."""
        return parse_time_to_minutes(self.start_time)

    @property
    def end_minutes(self) -> int:
        """Время окончания в минутах от полуночи."""
        return parse_time_to_minutes(self.end_time)

    @property
    def duration_minutes(self) -> int:
        """Длительность задачи в минутах."""
        return self.end_minutes - self.start_minutes

    def overlaps_with(self, other: "DayTask") -> bool:
        """Проверяет пересечение временных интервалов в один и тот же день."""
        if self.task_id == other.task_id:
            return False
        if self.plan_date != other.plan_date:
            return False
        return (
            self.start_minutes < other.end_minutes
            and other.start_minutes < self.end_minutes
        )

    def to_dict(self) -> dict[str, Any]:
        """Сериализует задачу в словарь для сохранения в JSON."""
        return {
            "task_id": self.task_id,
            "title": self.title,
            "plan_date": self.plan_date,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "category": self.category,
            "priority": self.priority.value,
            "status": self.status.value,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DayTask":
        """Восстанавливает задачу из словаря с полной валидацией полей."""
        if not isinstance(data, dict):
            raise PlannerValidationError(
                "Запись задачи должна быть JSON-объектом."
            )
        required_fields = ("title", "plan_date", "start_time", "end_time")
        for key in required_fields:
            if key not in data:
                raise PlannerValidationError(
                    f"В описании задачи отсутствует обязательное поле '{key}'."
                )

        return cls(
            task_id=str(data.get("task_id") or uuid.uuid4().hex[:8]),
            title=data["title"],
            plan_date=data["plan_date"],
            start_time=data["start_time"],
            end_time=data["end_time"],
            category=data.get("category", "Другое"),
            priority=data.get("priority", Priority.MEDIUM.value),
            status=data.get("status", TaskStatus.PLANNED.value),
            notes=data.get("notes", ""),
        )
