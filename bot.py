import os
import logging
import asyncio
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, types
import asyncpg

# Завантаження змінних середовища з файлу .env
load_dotenv()

# Налаштування логування
logging.basicConfig(level=logging.INFO)

# Отримання токена бота з .env
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Ініціалізація пулу БД
db_pool = None


async def create_db_pool():
    """Створює пул підключень до PostgreSQL."""
    global db_pool
    try:
        db_pool = await asyncpg.create_pool(
            user=os.getenv('DB_USER'),
            password=os.getenv('DB_PASSWORD'),
            database=os.getenv('DB_NAME'),
            host=os.getenv('DB_HOST'),
            port=os.getenv('DB_PORT'),
            # DigitalOcean вимагає SSL
            ssl='require'
        )
        logging.info("Підключення до PostgreSQL успішно встановлено.")
    except Exception as e:
        logging.error(f"Помилка підключення до бази даних: {e}")
        # Зупинка програми, якщо неможливо підключитися до БД
        exit(1)


async def register_user(user_id: int, username: str, first_name: str):
    """
    Додає нового користувача до БД, якщо його там немає.
    """
    global db_pool
    if db_pool is None:
        logging.error("Пул БД не ініціалізовано.")
        return

    # SQL-запит з використанням ON CONFLICT для уникнення дублікатів
    sql = """
    INSERT INTO users (telegram_id, username, first_name)
    VALUES ($1, $2, $3)
    ON CONFLICT (telegram_id) DO NOTHING;
    """
    try:
        await db_pool.execute(sql, user_id, username, first_name)
        logging.info(f"Користувач {user_id} зареєстрований або вже існував.")
    except Exception as e:
        logging.error(f"Помилка при реєстрації користувача {user_id}: {e}")


# --- Обробники Telegram-команд ---

async def handle_start(message: types.Message):
    """Обробник команди /start."""
    user = message.from_user

    # 1. Реєструємо користувача в базі даних
    await register_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name
    )

    # 2. Відповідаємо користувачеві
    await message.reply(
        f"Вітаю, **{user.first_name}**! 👋\n"
        f"Ваш Telegram ID ({user.id}) успішно збережено у базі даних DigitalOcean PostgreSQL.",
        parse_mode="Markdown"
    )


# --- Запуск бота ---

async def main():
    """Основна функція запуску бота."""

    # Створення пулу БД перед запуском бота
    await create_db_pool()

    # Ініціалізація об'єктів aiogram
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Реєстрація обробників
    dp.message.register(handle_start, types.BotCommand(commands=["start"]))

    # Запуск бота (використання Long Polling)
    try:
        await dp.start_polling(bot)
    finally:
        # Закриття пулу підключень при зупинці бота
        if db_pool:
            await db_pool.close()
            logging.info("Пул підключень до БД закрито.")
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот зупинено.")
