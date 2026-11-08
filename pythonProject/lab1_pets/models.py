"""Доменные модели предметной области 'Домашние животные'."""
from __future__ import annotations
from typing import Any, Dict

from exceptions import ValidationError


def format_age(age: int) -> str:
    """Склонение слова 'год' в зависимости от числа."""
    if 11 <= age % 100 <= 14:
        return f"{age} лет"
    remainder = age % 10
    if remainder == 1:
        return f"{age} год"
    if 2 <= remainder <= 4:
        return f"{age} года"
    return f"{age} лет"


class Person:
    """Базовый класс человека."""

    def __init__(self, full_name: str, phone: str) -> None:
        if not full_name.strip():
            raise ValidationError("Имя не может быть пустым.")
        self.full_name: str = full_name.strip()
        self.phone: str = phone.strip()

    def get_contact_info(self) -> str:
        return f"{self.full_name}, тел. {self.phone}"


class Owner(Person):
    """Владелец домашнего животного."""

    def __init__(self, full_name: str, phone: str, address: str) -> None:
        super().__init__(full_name, phone)
        self.address: str = address.strip()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "full_name": self.full_name,
            "phone": self.phone,
            "address": self.address,
        }


class Veterinarian(Person):
    """Ветеринарный врач."""

    def __init__(
        self,
        full_name: str,
        phone: str,
        specialization: str,
        license_id: str,
    ) -> None:
        super().__init__(full_name, phone)
        self.specialization: str = specialization.strip()
        self.license_id: str = license_id.strip()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "full_name": self.full_name,
            "phone": self.phone,
            "specialization": self.specialization,
            "license_id": self.license_id,
        }


class MedicalRecord:
    """Запись медицинской карты питомца."""

    def __init__(
        self,
        record_id: int,
        diagnosis: str,
        treatment: str,
        date: str,
    ) -> None:
        self.record_id: int = record_id
        self.diagnosis: str = diagnosis.strip()
        self.treatment: str = treatment.strip()
        self.date: str = date.strip()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "diagnosis": self.diagnosis,
            "treatment": self.treatment,
            "date": self.date,
        }


class Pet:
    """Базовый класс домашнего животного."""

    def __init__(self, pet_id: int, name: str, age: int, weight: float) -> None:
        if age < 0:
            raise ValidationError("Возраст не может быть отрицательным.")
        if weight <= 0:
            raise ValidationError("Вес должен быть положительным числом.")
        if not name.strip():
            raise ValidationError("Кличка питомца не может быть пустой.")

        self.pet_id: int = pet_id
        self.name: str = name.strip()
        self.age: int = age
        self.weight: float = weight

    def get_info(self) -> str:
        return f"№{self.pet_id} Питомец «{self.name}», {format_age(self.age)}, вес {self.weight} кг"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.__class__.__name__,
            "pet_id": self.pet_id,
            "name": self.name,
            "age": self.age,
            "weight": self.weight,
        }


class Dog(Pet):
    """Класс собаки."""

    def __init__(
        self,
        pet_id: int,
        name: str,
        age: int,
        weight: float,
        breed: str,
        is_trained: bool,
    ) -> None:
        super().__init__(pet_id, name, age, weight)
        self.breed: str = breed.strip()
        self.is_trained: bool = is_trained

    def get_info(self) -> str:
        training = "дрессирован" if self.is_trained else "не дрессирован"
        return f"№{self.pet_id} Собака «{self.name}», {format_age(self.age)}, {self.weight} кг (порода: {self.breed}, {training})"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update({"breed": self.breed, "is_trained": self.is_trained})
        return data


class Cat(Pet):
    """Класс кошки."""

    def __init__(
        self,
        pet_id: int,
        name: str,
        age: int,
        weight: float,
        is_indoor: bool,
        color: str,
    ) -> None:
        super().__init__(pet_id, name, age, weight)
        self.is_indoor: bool = is_indoor
        self.color: str = color.strip()

    def get_info(self) -> str:
        housing = "домашняя" if self.is_indoor else "гуляет на улице"
        return f"№{self.pet_id} Кошка «{self.name}», {format_age(self.age)}, {self.weight} кг (окрас: {self.color}, {housing})"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update({"is_indoor": self.is_indoor, "color": self.color})
        return data


class Bird(Pet):
    """Класс птицы."""

    def __init__(
        self,
        pet_id: int,
        name: str,
        age: int,
        weight: float,
        species: str,
        can_talk: bool,
    ) -> None:
        super().__init__(pet_id, name, age, weight)
        self.species: str = species.strip()
        self.can_talk: bool = can_talk

    def get_info(self) -> str:
        talking = "говорит" if self.can_talk else "не говорит"
        return f"№{self.pet_id} Птица «{self.name}», {format_age(self.age)}, {self.weight} кг (вид: {self.species}, {talking})"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update({"species": self.species, "can_talk": self.can_talk})
        return data


class Appointment:
    """Запись на прием в клинику."""

    def __init__(
        self,
        appointment_id: int,
        pet_id: int,
        vet_name: str,
        date: str,
        status: str = "Запланирован",
    ) -> None:
        self.appointment_id: int = appointment_id
        self.pet_id: int = pet_id
        self.vet_name: str = vet_name.strip()
        self.date: str = date.strip()
        self.status: str = status.strip()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "appointment_id": self.appointment_id,
            "pet_id": self.pet_id,
            "vet_name": self.vet_name,
            "date": self.date,
            "status": self.status,
        }