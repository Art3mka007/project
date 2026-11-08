"""Консольный интерфейс ветеринарной клиники."""
from exceptions import PetClinicException
from manager import ClinicManager
from models import Bird, Cat, Dog
from storage import DataStorage


def print_menu() -> None:
    print("\n--- Меню клиники ---")
    print("1. Добавить питомца")
    print("2. Список всех питомцев")
    print("3. Найти питомца по номеру ID")
    print("4. Изменить данные питомца")
    print("5. Удалить питомца")
    print("6. Сохранить в JSON")
    print("7. Загрузить из JSON")
    print("8. Сохранить в XML")
    print("9. Загрузить из XML")
    print("0. Выход")


def add_pet_flow(manager: ClinicManager) -> None:
    pet_id = manager.get_next_id()
    print(f"\nРегистрация питомца (ID: {pet_id})")
    print("Кого добавляем? 1 - Собака, 2 - Кошка, 3 - Птица")
    choice = input("Выбор: ").strip()

    name = input("Кличка: ")
    age = int(input("Возраст: "))
    weight = float(input("Вес (кг): "))

    if choice == "1":
        breed = input("Порода: ")
        trained_raw = input("Знает команды? (да/нет): ").strip().lower()
        pet = Dog(pet_id, name, age, weight, breed, trained_raw in ["да", "д", "yes", "1"])
    elif choice == "2":
        color = input("Окрас: ")
        indoor_raw = input("Живет только дома? (да/нет): ").strip().lower()
        pet = Cat(pet_id, name, age, weight, indoor_raw in ["да", "д", "yes", "1"], color)
    elif choice == "3":
        species = input("Вид птицы: ")
        talk_raw = input("Умеет говорить? (да/нет): ").strip().lower()
        pet = Bird(pet_id, name, age, weight, species, talk_raw in ["да", "д", "yes", "1"])
    else:
        print("Ошибка: такого варианта нет.")
        return

    manager.create(pet)
    print(f"Питомец «{name}» добавлен.")


def update_pet_flow(manager: ClinicManager) -> None:
    pet_id = int(input("ID питомца для редактирования: "))
    pet = manager.read_by_id(pet_id)
    print(f"Сейчас в базе: {pet.get_info()}")

    new_name = input("Новая кличка (Enter — оставить): ").strip()
    new_age_str = input("Новый возраст (Enter — оставить): ").strip()
    new_weight_str = input("Новый вес (Enter — оставить): ").strip()

    age = int(new_age_str) if new_age_str else None
    weight = float(new_weight_str) if new_weight_str else None

    manager.update(pet_id, name=new_name if new_name else None, age=age, weight=weight)
    print("Изменения сохранены.")


def main() -> None:
    manager = ClinicManager()

    # Стартовые данные для наглядности
    manager.create(Dog(1, "Ральф", 6, 42.5, "Немецкая овчарка", True))
    manager.create(Cat(2, "Кеша", 2, 4, True, "Серый"))

    while True:
        print_menu()
        choice = input("Действие: ").strip()

        if choice == "0":
            print("Сеанс завершен.")
            break

        try:
            if choice == "1":
                add_pet_flow(manager)

            elif choice == "2":
                pets = manager.read_all()
                if not pets:
                    print("Список пуст.")
                else:
                    print("\nПитомцы в клинике:")
                    for p in pets:
                        print(f"  {p.get_info()}")

            elif choice == "3":
                pet_id = int(input("Введите ID: "))
                pet = manager.read_by_id(pet_id)
                print(f"Карточка: {pet.get_info()}")

            elif choice == "4":
                update_pet_flow(manager)

            elif choice == "5":
                pet_id = int(input("Введите ID: "))
                deleted_pet = manager.delete(pet_id)
                print(f"Запись о питомце «{deleted_pet.name}» (ID: {pet_id}) удалена.")

            elif choice == "6":
                filename = input("Имя файла [pets.json]: ").strip() or "pets.json"
                DataStorage.save_to_json(manager.read_all(), filename)
                print(f"Сохранено в {filename}")

            elif choice == "7":
                filename = input("Имя файла [pets.json]: ").strip() or "pets.json"
                loaded = DataStorage.load_from_json(filename)
                manager.set_pets(loaded)
                print(f"Загружено записей: {len(loaded)}")

            elif choice == "8":
                filename = input("Имя файла [pets.xml]: ").strip() or "pets.xml"
                DataStorage.save_to_xml(manager.read_all(), filename)
                print(f"Сохранено в {filename}")

            elif choice == "9":
                filename = input("Имя файла [pets.xml]: ").strip() or "pets.xml"
                loaded = DataStorage.load_from_xml(filename)
                manager.set_pets(loaded)
                print(f"Загружено записей: {len(loaded)}")

            else:
                print("Неизвестный пункт.")

        except ValueError as e:
            print(f"[Ошибка ввода]: Неверный формат значения: {e}")
        except FileNotFoundError:
            print("[Ошибка]: Файл не найден на диске.")
        except PetClinicException as e:
            print(f"[Ошибка]: {e}")
        except Exception as e:
            print(f"[Сбой]: {e}")


if __name__ == "__main__":
    main()