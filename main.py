#!/usr/bin/env python3
"""
Главный файл для запуска Telegram-бота для командной работы.
Это точка входа в приложение.
"""

import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import BOT_TOKEN
from handlers import register_handlers
from database import init_database

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """
    Основная функция для запуска бота.
    Инициализирует бота, диспетчер и регистрирует обработчики.
    """
    # Создаем экземпляр бота
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    
    # Создаем диспетчер для обработки сообщений
    dp = Dispatcher()
    
    # Инициализируем базу данных
    await init_database()
    logger.info("База данных инициализирована")
    
    # Регистрируем обработчики команд
    register_handlers(dp)
    logger.info("Обработчики команд зарегистрированы")
    
    try:
        # Запускаем бота
        logger.info("Бот запускается...")
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        # Закрываем сессию бота
        await bot.session.close()


if __name__ == "__main__":
    # Запускаем основную функцию
    asyncio.run(main())
