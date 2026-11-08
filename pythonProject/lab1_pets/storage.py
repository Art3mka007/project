"""Модуль сериализации и десериализации данных в JSON и XML."""
import json
from typing import Any, Dict, List, TextIO
import xml.etree.ElementTree as et

from models import Bird, Cat, Dog, Pet


class DataStorage:
    """Класс для сохранения и загрузки сущностей в форматах JSON и XML."""

    @staticmethod
    def save_to_json(pets: List[Pet], filename: str) -> None:
        """Сохранение списка объектов в JSON-файл."""
        data = [pet.to_dict() for pet in pets]
        with open(filename, "w", encoding="utf-8") as f:
            file_stream: TextIO = f
            json.dump(data, file_stream, ensure_ascii=False, indent=4)

    @staticmethod
    def load_from_json(filename: str) -> List[Pet]:
        """Чтение списка объектов из JSON-файла."""
        with open(filename, "r", encoding="utf-8") as f:
            data: List[Dict[str, Any]] = json.load(f)

        pets: List[Pet] = []
        for item in data:
            pet_type = item.get("type")
            if pet_type == "Dog":
                pets.append(
                    Dog(
                        pet_id=int(item["pet_id"]),
                        name=str(item["name"]),
                        age=int(item["age"]),
                        weight=float(item["weight"]),
                        breed=str(item["breed"]),
                        is_trained=bool(item["is_trained"]),
                    )
                )
            elif pet_type == "Cat":
                pets.append(
                    Cat(
                        pet_id=int(item["pet_id"]),
                        name=str(item["name"]),
                        age=int(item["age"]),
                        weight=float(item["weight"]),
                        is_indoor=bool(item["is_indoor"]),
                        color=str(item["color"]),
                    )
                )
            elif pet_type == "Bird":
                pets.append(
                    Bird(
                        pet_id=int(item["pet_id"]),
                        name=str(item["name"]),
                        age=int(item["age"]),
                        weight=float(item["weight"]),
                        species=str(item["species"]),
                        can_talk=bool(item["can_talk"]),
                    )
                )
        return pets

    @staticmethod
    def save_to_xml(pets: List[Pet], filename: str) -> None:
        """Сериализация списка питомцев в иерархический XML-файл."""
        root = et.Element("pets")

        for pet in pets:
            pet_data = pet.to_dict()
            pet_elem = et.SubElement(root, "pet")
            for key, val in pet_data.items():
                child = et.SubElement(pet_elem, key)
                child.text = str(val)

        tree = et.ElementTree(root)
        et.indent(tree, space="    ", level=0)
        tree.write(filename, encoding="utf-8", xml_declaration=True)

    @staticmethod
    def load_from_xml(filename: str) -> List[Pet]:
        """Десериализация данных из XML-файла."""
        tree = et.parse(filename)
        root = tree.getroot()
        pets: List[Pet] = []

        for pet_elem in root.findall("pet"):
            data: Dict[str, str] = {}
            for child in pet_elem:
                data[child.tag] = child.text if child.text else ""

            pet_type = data.get("type")
            if pet_type == "Dog":
                pets.append(
                    Dog(
                        pet_id=int(data["pet_id"]),
                        name=data["name"],
                        age=int(data["age"]),
                        weight=float(data["weight"]),
                        breed=data["breed"],
                        is_trained=(data["is_trained"].lower() == "true"),
                    )
                )
            elif pet_type == "Cat":
                pets.append(
                    Cat(
                        pet_id=int(data["pet_id"]),
                        name=data["name"],
                        age=int(data["age"]),
                        weight=float(data["weight"]),
                        is_indoor=(data["is_indoor"].lower() == "true"),
                        color=data["color"],
                    )
                )
            elif pet_type == "Bird":
                pets.append(
                    Bird(
                        pet_id=int(data["pet_id"]),
                        name=data["name"],
                        age=int(data["age"]),
                        weight=float(data["weight"]),
                        species=data["species"],
                        can_talk=(data["can_talk"].lower() == "true"),
                    )
                )
        return pets