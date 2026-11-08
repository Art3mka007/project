"""Менеджер CRUD операций над питомцами."""
from typing import Dict, List, Optional
from exceptions import EntityNotFoundError
from models import Pet


class ClinicManager:
    """Контроллер для управления записями о домашних животных."""

    def __init__(self) -> None:
        self._pets: Dict[int, Pet] = {}

    def create(self, pet: Pet) -> None:
        """Create: добавление нового питомца."""
        self._pets[pet.pet_id] = pet

    def read_all(self) -> List[Pet]:
        """Read All: получение всех питомцев."""
        return list(self._pets.values())

    def read_by_id(self, pet_id: int) -> Pet:
        """Read: поиск по ID."""
        if pet_id not in self._pets:
            raise EntityNotFoundError(f"Питомец с ID {pet_id} не найден.")
        return self._pets[pet_id]

    def update(
        self,
        pet_id: int,
        name: Optional[str] = None,
        age: Optional[int] = None,
        weight: Optional[float] = None,
    ) -> Pet:
        """Update: обновление базовых параметров."""
        pet = self.read_by_id(pet_id)
        if name is not None and name.strip():
            pet.name = name.strip()
        if age is not None:
            if age < 0:
                raise ValueError("Возраст не может быть отрицательным.")
            pet.age = age
        if weight is not None:
            if weight <= 0:
                raise ValueError("Вес должен быть положительным.")
            pet.weight = weight
        return pet

    def delete(self, pet_id: int) -> Pet:
        """Delete: удаление питомца по ID."""
        pet = self.read_by_id(pet_id)
        del self._pets[pet_id]
        return pet

    def get_next_id(self) -> int:
        """Генерация следующего свободного ID."""
        return max(self._pets.keys(), default=0) + 1

    def set_pets(self, pets: List[Pet]) -> None:
        """Перезапись списка питомцев (при загрузке из файла)."""
        self._pets = {pet.pet_id: pet for pet in pets}