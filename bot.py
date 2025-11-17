import os
import logging
import asyncio
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
import asyncpg
from aiohttp import web

# (Ваші функції create_db_pool та register_user залишаються без змін)
# ...
# (Ваш обробник handle_start залишається без змін)
# ...

# --- Webhook та Конфігурація ---

# Змінні, які надає App Platform
WEB_SERVER_HOST = '0.0.0.0' # Слухати всі інтерфейси
WEB_SERVER_PORT = os.getenv('PORT', 8080) # Використовувати порт від DO, або 8080 за замовчуванням

# URL, який Telegram буде використовувати для надсилання оновлень.
# Встановіть тут домен вашої DigitalOcean App Platform (наприклад, https://example-app.ondigitalocean.app)
# Або можна отримати його програмно, якщо він відомий, але для простоти краще встановити вручну.
# В App Platform цей URL буде автоматично визначено як https://<ваш-домен>.ondigitalocean.app/
WEBHOOK_PATH = "/webhook"
WEBHOOK_URL = os.getenv('WEBHOOK_BASE_URL') + WEBHOOK_PATH


async def on_startup(bot: Bot, db_pool):
    """Виконується один раз при запуску застосунку."""
    logging.info("Налаштування Webhook...")
    
    # Скидаємо попередній Webhook (якщо був)
    await bot.delete_webhook() 
    
    # Встановлюємо новий Webhook. Telegram надсилатиме повідомлення на цей URL.
    await bot.set_webhook(url=WEBHOOK_URL)
    
    # Створюємо пул підключень до бази даних
    await create_db_pool() # Викликаємо вашу функцію ініціалізації БД
    
    logging.info(f"Webhook встановлено на: {WEBHOOK_URL}")


async def on_shutdown(bot: Bot):
    """Виконується при зупинці застосунку."""
    logging.info("Видалення Webhook...")
    await bot.delete_webhook()
    
    # Закриття пулу підключень до БД
    global db_pool
    if db_pool:
        await db_pool.close()
    
    logging.info("Бот зупинено.")


async def main():
    """Основна функція запуску бота на Webhook."""
    load_dotenv()
    
    # Отримання URL App Platform зі змінних середовища.
    # Встановіть WEBHOOK_BASE_URL у DigitalOcean як https://<ваш-домен>.ondigitalocean.app
    if not os.getenv('WEBHOOK_BASE_URL'):
        logging.error("Змінна WEBHOOK_BASE_URL не встановлена!")
        exit(1)

    # Ініціалізація об'єктів aiogram
    bot = Bot(token=os.getenv('BOT_TOKEN'), parse_mode=ParseMode.MARKDOWN)
    dp = Dispatcher()

    # Реєстрація обробників та функцій життєвого циклу
    dp.message.register(handle_start, types.BotCommand(commands=["start"]))
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # --- Налаштування aiohttp Web-сервера ---
    
    # Створюємо AIOHTTP застосунок
    app = web.Application()

    # Налаштовуємо обробник запитів від Telegram
    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        # Забезпечення, що наш db_pool буде доступний в обробниках
        # data={'db_pool': db_pool} # Можна передавати ресурси через data
    )
    
    # Реєструємо обробник на шляху /webhook
    webhook_requests_handler.register(app, path=WEBHOOK_PATH)

    # Налаштовуємо App Platform для Диспетчера
    setup_application(app, dp, bot=bot)
    
    # Запуск web-сервера aiohttp
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host=WEB_SERVER_HOST, port=WEB_SERVER_PORT)
    
    logging.info(f"Запуск веб-сервера на {WEB_SERVER_HOST}:{WEB_SERVER_PORT}")
    await site.start()

    # Тримаємо основний потік активним, поки не буде сигналу зупинки
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот зупинено.")
