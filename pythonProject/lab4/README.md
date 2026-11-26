# Лабораторная работа № 4: Разработка чат-бота. Анализ данных

**Вариант 15:** Telegram-бот «Афиша мероприятий» (`python-telegram-bot` + `KudaGo Public API v1.4`) и исследование уникального набора данных мероприятий (`NumPy`, `Pandas`, `Matplotlib`).

## Часть 1. Telegram-бот «Афиша мероприятий»

- **Внешний API:** открытый REST API [KudaGo v1.4](https://kudago.com/public-api/v1.4/) (без обязательной регистрации ключа). При временной недоступности сети/API бот автоматически переключается на резервный локальный каталог [data/fallback_events.json](data/fallback_events.json) с уведомлением пользователя.
- **Способы ввода данных:**
  - команды (`/start`, `/help`, `/events`, `/search <текст>`, `/settings`, `/reset`);
  - постоянная `ReplyKeyboardMarkup` для быстрого перехода к афише, кино, театру и настройкам;
  - `InlineKeyboardMarkup` с `CallbackQueryHandler` для выбора города, категории, лимита выдачи (`3/5/10`) и фильтра «только бесплатные»;
  - свободный текстовый ввод поискового запроса в чат.
- **Сохранение пользовательских настроек:** `UserSettingsStore` сохраняет настройки каждого `user_id` в `data/user_settings.json`.
- **Обработка исключений:** перехват ошибок конфигурации (`TELEGRAM_BOT_TOKEN`), сетевых сбоев и таймаутов `requests`, ошибок ввода и глобальный `error_handler` в `python-telegram-bot`.

## Часть 2. Анализ данных (`analysis/`)

- **Датасет:** [data/events_afisha_dataset.csv](data/events_afisha_dataset.csv) — 360 записей (350 уникальных событий + 6 дубликатов + 4 выброса + ~5% пропусков для демонстрации очистки) по 5 городам и 4 категориям (`Кино`, `Театр`, `Концерты`, `Выставки`).
- **Подготовка данных (`load_and_clean_dataset`):** нормализация регистра и пробелов, удаление дубликатов и выбросов, заполнение пропусков цены и рейтинга медианой по категории, добавление признаков `is_weekend` и `price_per_hour`.
- **Визуализация (`Matplotlib`):** гистограмма цен, boxplot по категориям, столбчатая диаграмма заполняемости по городам (будни vs выходные), диаграмма рассеяния с линией тренда (рейтинг vs заполняемость).
- **Статистические гипотезы (`Pandas` + `NumPy`):**
  - `H1`: корреляция Пирсона и Спирмена между рейтингом и заполняемостью зала.
  - `H2`: сравнение средней стоимости билетов в выходные и будние дни (Z-критерий Уэлча).
- **Блокнот для Google Colab / Jupyter:** [analysis/afisha_analysis.ipynb](analysis/afisha_analysis.ipynb).

## Структура проекта

```text
lab4/
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── run_bot.py                           # Запуск Telegram-бота
├── bot/
│   ├── __init__.py
│   ├── config.py                        # Города, категории и BotConfig
│   ├── api_client.py                    # Клиент KudaGo API + локальный резерв
│   ├── settings.py                      # Хранение настроек пользователей
│   ├── formatters.py                    # Форматирование карточек событий
│   └── telegram_bot.py                  # Обработчики команд и кнопок
├── data/
│   ├── fallback_events.json             # Резервная афиша для офлайн-режима
│   └── events_afisha_dataset.csv        # Уникальный датасет для анализа
├── analysis/
│   ├── __init__.py
│   ├── data_analysis.py                 # Конвейер очистки, графики и гипотезы
│   └── afisha_analysis.ipynb            # Ноутбук для Google Colab / Jupyter
├── prototypes/
│   └── bot_architecture_and_ui.drawio   # Прототип UI и UML-схема классов
└── tests/
    ├── __init__.py
    └── test_lab4.py                     # Unit-тесты
```

## Установка и запуск

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### Запуск Telegram-бота

```powershell
$env:TELEGRAM_BOT_TOKEN = "ваш_токен_от_BotFather"
python run_bot.py
```

### Запуск анализа данных и тестов

```bash
# Анализ датасета, проверка гипотез и генерация графиков в analysis/output/
python -m analysis.data_analysis

# Запуск unit-тестов
python -m unittest discover -s tests -v
```
