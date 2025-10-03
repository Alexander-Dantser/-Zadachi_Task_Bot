"""
Конфигурационный файл для Telegram-бота.
Здесь хранятся все настройки и константы.
"""

import os
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Токен бота (получите у @BotFather в Telegram)
# ВАЖНО: Создайте файл .env и укажите ваш реальный токен!
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
    raise ValueError(
        "BOT_TOKEN не найден! "
        "Создайте файл .env и укажите ваш токен бота. "
        "Смотрите env_example.txt для примера."
    )

# Настройки базы данных
DATABASE_PATH = os.getenv("DATABASE_PATH", "tasks.db")

# Настройки CSV файла
CSV_FILENAME = os.getenv("CSV_FILENAME", "tasks.csv")
