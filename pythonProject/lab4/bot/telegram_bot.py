"""Обработчики Telegram-бота на базе библиотеки python-telegram-bot."""

import logging

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .api_client import AfishaApiClient
from .config import CATEGORIES, CITIES, VALID_LIMITS, BotConfig
from .formatters import format_events_message, format_settings_summary
from .settings import SettingsError, UserSettingsStore

logger = logging.getLogger(__name__)

BTN_EVENTS = "Афиша по настройкам"
BTN_CINEMA = "Кино"
BTN_THEATER = "Театр"
BTN_SETTINGS = "Настройки"
BTN_HELP = "Помощь"


def build_reply_keyboard() -> ReplyKeyboardMarkup:
    """Создаёт постоянную reply-клавиатуру для быстрого доступа."""
    keyboard = [
        [KeyboardButton(BTN_EVENTS), KeyboardButton(BTN_CINEMA)],
        [KeyboardButton(BTN_THEATER), KeyboardButton(BTN_SETTINGS)],
        [KeyboardButton(BTN_HELP)],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def build_settings_keyboard() -> InlineKeyboardMarkup:
    """Создаёт inline-клавиатуру для управления настройками."""
    city_buttons = [
        InlineKeyboardButton(
            text=name, callback_data=f"set_city:{code}"
        )
        for code, name in CITIES.items()
    ]
    cat_buttons = [
        InlineKeyboardButton(
            text=name, callback_data=f"set_cat:{code}"
        )
        for code, name in CATEGORIES.items()
    ]
    limit_buttons = [
        InlineKeyboardButton(
            text=f"Лимит: {lim}", callback_data=f"set_limit:{lim}"
        )
        for lim in VALID_LIMITS
    ]
    rows = [
        city_buttons[:3],
        city_buttons[3:],
        cat_buttons[:3],
        cat_buttons[3:],
        limit_buttons,
        [
            InlineKeyboardButton(
                text="Переключить: только бесплатные",
                callback_data="toggle_free",
            ),
            InlineKeyboardButton(
                text="Сбросить",
                callback_data="reset_settings",
            ),
        ],
    ]
    return InlineKeyboardMarkup(rows)


class AfishaBotHandlers:
    """Инкапсулирует обработчики команд, кнопок и ошибок бота."""

    def __init__(
        self,
        api_client: AfishaApiClient,
        settings_store: UserSettingsStore,
    ) -> None:
        self._api = api_client
        self._store = settings_store

    async def start_command(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработчик /start."""
        if not update.effective_user or not update.message:
            return
        settings = self._store.get(update.effective_user.id)
        text = (
            "Привет! Я бот «Афиша мероприятий» (вариант 15).\n"
            "Помогаю искать сеансы кино, спектакли, концерты и выставки "
            "через открытый API KudaGo.\n\n"
            f"{format_settings_summary(settings)}\n\n"
            "Отправьте ключевое слово для поиска (например: 'мастер') "
            "или выберите действие на клавиатуре."
        )
        await update.message.reply_text(
            text, reply_markup=build_reply_keyboard()
        )

    async def help_command(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработчик /help."""
        if not update.message:
            return
        text = (
            "Доступные команды:\n"
            "/start — запуск и краткая сводка\n"
            "/events — показать афишу по вашим настройкам\n"
            "/search <текст> — поиск мероприятий по названию\n"
            "/settings — изменить город, категорию, лимит и фильтр цены\n"
            "/reset — сбросить настройки по умолчанию\n\n"
            "Также можно просто написать в чат название фильма или события."
        )
        await update.message.reply_text(
            text, reply_markup=build_reply_keyboard()
        )

    async def events_command(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработчик /events."""
        if not update.effective_user or not update.message:
            return
        settings = self._store.get(update.effective_user.id)
        result = self._api.get_events(
            city=settings.city,
            category=settings.category,
            limit=settings.limit,
            free_only=settings.free_only,
        )
        city_name = CITIES.get(settings.city, settings.city)
        cat_name = CATEGORIES.get(settings.category, settings.category)
        msg = format_events_message(
            result, heading=f"Афиша: {city_name} — {cat_name}"
        )
        await update.message.reply_text(
            msg, disable_web_page_preview=True
        )

    async def search_command(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработчик /search <запрос>."""
        if not update.effective_user or not update.message:
            return
        query = " ".join(context.args).strip()
        await self._run_search(update, query)

    async def settings_command(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработчик /settings."""
        if not update.effective_user or not update.message:
            return
        settings = self._store.get(update.effective_user.id)
        await update.message.reply_text(
            format_settings_summary(settings),
            reply_markup=build_settings_keyboard(),
        )

    async def reset_command(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обработчик /reset."""
        if not update.effective_user or not update.message:
            return
        try:
            settings = self._store.reset(update.effective_user.id)
        except SettingsError as exc:
            await update.message.reply_text(f"Ошибка сброса: {exc}")
            return
        await update.message.reply_text(
            f"Настройки сброшены.\n\n{format_settings_summary(settings)}",
            reply_markup=build_settings_keyboard(),
        )

    async def text_message_handler(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обрабатывает кнопки клавиатуры и текстовые поисковые запросы."""
        if not update.effective_user or not update.message:
            return
        text = (update.message.text or "").strip()

        if text == BTN_EVENTS:
            await self.events_command(update, _context)
            return
        if text == BTN_CINEMA:
            await self._send_quick_category(update, "cinema")
            return
        if text == BTN_THEATER:
            await self._send_quick_category(update, "theater")
            return
        if text == BTN_SETTINGS:
            await self.settings_command(update, _context)
            return
        if text == BTN_HELP:
            await self.help_command(update, _context)
            return

        await self._run_search(update, text)

    async def callback_query_handler(
        self, update: Update, _context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Обрабатывает нажатия inline-кнопок настройки фильтров."""
        query = update.callback_query
        if not query or not update.effective_user:
            return
        await query.answer()

        user_id = update.effective_user.id
        data = query.data or ""
        try:
            if data.startswith("set_city:"):
                city = data.split(":", 1)[1]
                settings = self._store.update(user_id, city=city)
            elif data.startswith("set_cat:"):
                cat = data.split(":", 1)[1]
                settings = self._store.update(user_id, category=cat)
            elif data.startswith("set_limit:"):
                limit = int(data.split(":", 1)[1])
                settings = self._store.update(user_id, limit=limit)
            elif data == "toggle_free":
                current = self._store.get(user_id)
                settings = self._store.update(
                    user_id, free_only=not current.free_only
                )
            elif data == "reset_settings":
                settings = self._store.reset(user_id)
            else:
                await query.edit_message_text("Неизвестная команда кнопки.")
                return
        except (ValueError, SettingsError) as exc:
            await query.edit_message_text(f"Ошибка настроек: {exc}")
            return

        await query.edit_message_text(
            format_settings_summary(settings),
            reply_markup=build_settings_keyboard(),
        )

    async def error_handler(
        self, update: object, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Глобальный обработчик исключений Telegram-бота."""
        logger.exception(
            "Ошибка при обработке обновления %s",
            update,
            exc_info=context.error,
        )
        if isinstance(update, Update) and update.effective_message:
            try:
                await update.effective_message.reply_text(
                    "Произошла внутренняя ошибка при обработке запроса. "
                    "Попробуйте ещё раз или используйте /help."
                )
            except Exception:  # pragma: no cover
                pass

    async def _send_quick_category(
        self, update: Update, category_code: str
    ) -> None:
        if not update.effective_user or not update.message:
            return
        settings = self._store.get(update.effective_user.id)
        result = self._api.get_events(
            city=settings.city,
            category=category_code,
            limit=settings.limit,
            free_only=settings.free_only,
        )
        city_name = CITIES.get(settings.city, settings.city)
        cat_name = CATEGORIES.get(category_code, category_code)
        msg = format_events_message(
            result, heading=f"{cat_name}: {city_name}"
        )
        await update.message.reply_text(
            msg, disable_web_page_preview=True
        )

    async def _run_search(self, update: Update, query: str) -> None:
        if not update.effective_user or not update.message:
            return
        settings = self._store.get(update.effective_user.id)
        try:
            result = self._api.search_events(
                query=query, city=settings.city, limit=settings.limit
            )
        except ValueError as exc:
            await update.message.reply_text(
                f"Некорректный запрос: {exc}\n"
                "Пример: /search комедия"
            )
            return

        msg = format_events_message(
            result, heading=f"Результаты поиска по запросу «{query}»"
        )
        await update.message.reply_text(
            msg, disable_web_page_preview=True
        )


def build_application(config: BotConfig) -> Application:
    """Собирает экземпляр Application со всеми обработчиками."""
    store = UserSettingsStore(config.settings_path)
    api = AfishaApiClient(
        fallback_path=config.fallback_path,
        timeout=config.request_timeout,
    )
    handlers = AfishaBotHandlers(api_client=api, settings_store=store)

    app = Application.builder().token(config.token).build()
    app.add_handler(CommandHandler("start", handlers.start_command))
    app.add_handler(CommandHandler("help", handlers.help_command))
    app.add_handler(CommandHandler("events", handlers.events_command))
    app.add_handler(CommandHandler("search", handlers.search_command))
    app.add_handler(CommandHandler("settings", handlers.settings_command))
    app.add_handler(CommandHandler("reset", handlers.reset_command))
    app.add_handler(CallbackQueryHandler(handlers.callback_query_handler))
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handlers.text_message_handler,
        )
    )
    app.add_error_handler(handlers.error_handler)
    return app
