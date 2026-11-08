"""Модуль собственных исключений предметной области."""


class PetClinicException(Exception):
    """Базовое исключение для ветеринарной клиники."""

    def __init__(self, message: str) -> None:
        self.message: str = message
        super().__init__(self.message)


class ValidationError(PetClinicException):
    """Исключение при некорректных входных параметрах сущностей."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class EntityNotFoundError(PetClinicException):
    """Исключение, возникающее при отсутствии запрашиваемой сущности."""

    def __init__(self, message: str) -> None:
        super().__init__(message)