"""
Модуль для работы с базой данных SQLite3.
Содержит функции для создания таблиц и работы с задачами.
"""

import sqlite3
import asyncio
from datetime import datetime
from typing import List, Tuple, Optional
import pytz
from config import DATABASE_PATH

# Константы для статусов задач
TASK_STATUSES = [
    "Черновик",
    "В ожидании",
    "В работе", 
    "На проверке",
    "Выполнено",
    "Отменено"
]

DEFAULT_STATUS = "Черновик"

# Константы для категорий задач
TASK_CATEGORIES = [
    "Личные",
    "Работа"
]

DEFAULT_CATEGORY = "Личные"


async def init_database():
    """
    Инициализирует базу данных и создает таблицы tasks и user_timezones.
    Вызывается при запуске бота.
    """
    # Создаем подключение к базе данных
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    # Создаем таблицу tasks если она не существует
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            user TEXT NOT NULL,
            user_id TEXT,
            status TEXT DEFAULT 'Черновик',
            category TEXT DEFAULT 'Личные',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Добавляем колонку user_id если её нет (для существующих баз данных)
    try:
        cursor.execute('ALTER TABLE tasks ADD COLUMN user_id TEXT')
    except sqlite3.OperationalError:
        # Колонка уже существует
        pass
    
    # Добавляем колонку status если её нет (для существующих баз данных)
    try:
        cursor.execute('ALTER TABLE tasks ADD COLUMN status TEXT DEFAULT "Черновик"')
    except sqlite3.OperationalError:
        # Колонка уже существует
        pass
    
    # Добавляем колонку category если её нет (для существующих баз данных)
    try:
        cursor.execute('ALTER TABLE tasks ADD COLUMN category TEXT DEFAULT "Личные"')
    except sqlite3.OperationalError:
        # Колонка уже существует
        pass
    
    # Создаем таблицу для хранения часовых поясов пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_timezones (
            user_id TEXT PRIMARY KEY,
            timezone TEXT NOT NULL DEFAULT 'UTC',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Сохраняем изменения и закрываем соединение
    conn.commit()
    conn.close()


async def add_task(text: str, user: str, user_id: str = None) -> bool:
    """
    Добавляет новую задачу в базу данных.
    
    Args:
        text (str): Текст задачи
        user (str): Имя пользователя
        user_id (str): ID пользователя
    
    Returns:
        bool: True если задача добавлена успешно
    """
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Получаем текущее UTC время
        from datetime import datetime
        utc_now = datetime.utcnow()
        utc_timestamp = utc_now.strftime('%Y-%m-%d %H:%M:%S')
        
        # Вставляем новую задачу с явным UTC временем, статусом и категорией по умолчанию
        cursor.execute(
            "INSERT INTO tasks (text, user, user_id, status, category, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (text, user, user_id, DEFAULT_STATUS, DEFAULT_CATEGORY, utc_timestamp)
        )
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Ошибка при добавлении задачи: {e}")
        return False


async def get_all_tasks() -> List[Tuple[int, str, str, str, str, str]]:
    """
    Получает все задачи из базы данных.
    
    Returns:
        List[Tuple]: Список кортежей (id, text, user, status, category, created_at)
    """
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Получаем все задачи, отсортированные по дате создания
        cursor.execute(
            "SELECT id, text, user, status, category, created_at FROM tasks ORDER BY created_at DESC"
        )
        
        tasks = cursor.fetchall()
        conn.close()
        return tasks
    except Exception as e:
        print(f"Ошибка при получении задач: {e}")
        return []


async def get_tasks_csv() -> str:
    """
    Формирует CSV-строку со всеми задачами.
    
    Returns:
        str: CSV-строка с заголовками и данными
    """
    tasks = await get_all_tasks()
    
    # Заголовки CSV
    csv_data = "ID,Текст,Пользователь,Статус,Категория,Дата создания\n"
    
    # Добавляем данные задач
    for task in tasks:
        id_task, text, user, status, category, created_at = task
        # Экранируем запятые и кавычки в тексте
        text_escaped = text.replace('"', '""')
        csv_data += f'{id_task},"{text_escaped}","{user}","{status}","{category}","{created_at}"\n'
    
    return csv_data


async def set_user_timezone(user_id: str, timezone_offset: str) -> bool:
    """
    Устанавливает часовой пояс для пользователя.
    
    Args:
        user_id (str): ID пользователя
        timezone_offset (str): Смещение часового пояса (например, '+3', '-5', '+0')
    
    Returns:
        bool: True если часовой пояс установлен успешно
    """
    try:
        # Проверяем формат смещения
        if not is_valid_timezone_offset(timezone_offset):
            return False
            
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Обновляем или вставляем часовой пояс пользователя
        cursor.execute(
            "INSERT OR REPLACE INTO user_timezones (user_id, timezone, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (user_id, timezone_offset)
        )
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Ошибка при установке часового пояса: {e}")
        return False


def is_valid_timezone_offset(offset: str) -> bool:
    """
    Проверяет, является ли строка валидным смещением часового пояса.
    
    Args:
        offset (str): Строка со смещением (например, '+3', '-5', '+0')
    
    Returns:
        bool: True если смещение валидно
    """
    try:
        if not offset:
            return False
            
        # Проверяем формат: знак (+ или -) и число от 0 до 12
        if offset.startswith(('+', '-')):
            number = offset[1:]
            if number.isdigit():
                hour_offset = int(number)
                return 0 <= hour_offset <= 12
        elif offset.isdigit():
            hour_offset = int(offset)
            return 0 <= hour_offset <= 12
            
        return False
    except:
        return False


async def get_user_timezone(user_id: str) -> str:
    """
    Получает часовой пояс пользователя.
    
    Args:
        user_id (str): ID пользователя
    
    Returns:
        str: Смещение часового пояса или '+0' по умолчанию
    """
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT timezone FROM user_timezones WHERE user_id = ?",
            (user_id,)
        )
        
        result = cursor.fetchone()
        conn.close()
        
        return result[0] if result else '+0'
    except Exception as e:
        print(f"Ошибка при получении часового пояса: {e}")
        return '+0'


def format_datetime_with_timezone(dt_str: str, timezone_offset: str) -> str:
    """
    Форматирует дату и время с учетом часового пояса пользователя.
    
    Args:
        dt_str (str): Строка с датой и временем в UTC (формат SQLite)
        timezone_offset (str): Смещение часового пояса (например, '+3', '-5')
    
    Returns:
        str: Отформатированная дата и время
    """
    try:
        # Парсим дату из строки SQLite (формат: YYYY-MM-DD HH:MM:SS)
        if 'T' in dt_str:
            # ISO формат
            dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
        else:
            # SQLite формат
            dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
        
        # Вычисляем смещение в часах
        if timezone_offset.startswith(('+', '-')):
            offset_hours = int(timezone_offset)
        else:
            offset_hours = int(timezone_offset)
        
        # Добавляем смещение к UTC времени
        from datetime import timedelta
        local_dt = dt + timedelta(hours=offset_hours)
        
        # Форматируем дату и время с указанием смещения
        offset_str = f"UTC{timezone_offset}" if timezone_offset.startswith(('+', '-')) else f"UTC+{timezone_offset}"
        return local_dt.strftime(f'%d.%m.%Y %H:%M:%S {offset_str}')
    except Exception as e:
        print(f"Ошибка при форматировании времени: {e}")
        return dt_str


async def get_all_tasks_with_timezone() -> List[Tuple[int, str, str, str]]:
    """
    Получает все задачи с отформатированным временем для каждого пользователя.
    
    Returns:
        List[Tuple]: Список кортежей (id, text, user, formatted_time)
    """
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Получаем все задачи с информацией о пользователях и их часовых поясах
        cursor.execute('''
            SELECT t.id, t.text, t.user, t.status, t.category, t.created_at, 
                   COALESCE(ut.timezone, '+0') as user_timezone
            FROM tasks t
            LEFT JOIN user_timezones ut ON t.user_id = ut.user_id
            ORDER BY t.created_at DESC
        ''')
        
        tasks = []
        for row in cursor.fetchall():
            id_task, text, user, status, category, created_at, user_timezone = row
            formatted_time = format_datetime_with_timezone(created_at, user_timezone)
            tasks.append((id_task, text, user, status, category, formatted_time))
        
        conn.close()
        return tasks
    except Exception as e:
        print(f"Ошибка при получении задач с часовыми поясами: {e}")
        return []


async def get_tasks_with_status_filter(exclude_statuses: List[str] = None) -> List[Tuple[int, str, str, str, str]]:
    """
    Получает задачи с фильтрацией по статусу.
    
    Args:
        exclude_statuses: Список статусов для исключения
    
    Returns:
        List[Tuple]: Список кортежей (id, text, user, status, formatted_time)
    """
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        if exclude_statuses:
            # Создаем плейсхолдеры для исключения статусов
            placeholders = ','.join(['?' for _ in exclude_statuses])
            query = f'''
                SELECT t.id, t.text, t.user, t.status, t.category, t.created_at, 
                       COALESCE(ut.timezone, '+0') as user_timezone
                FROM tasks t
                LEFT JOIN user_timezones ut ON t.user_id = ut.user_id
                WHERE t.status NOT IN ({placeholders})
                ORDER BY t.created_at DESC
            '''
            cursor.execute(query, exclude_statuses)
        else:
            # Получаем все задачи
            cursor.execute('''
                SELECT t.id, t.text, t.user, t.status, t.category, t.created_at, 
                       COALESCE(ut.timezone, '+0') as user_timezone
                FROM tasks t
                LEFT JOIN user_timezones ut ON t.user_id = ut.user_id
                ORDER BY t.created_at DESC
            ''')
        
        tasks = []
        for row in cursor.fetchall():
            id_task, text, user, status, category, created_at, user_timezone = row
            formatted_time = format_datetime_with_timezone(created_at, user_timezone)
            tasks.append((id_task, text, user, status, category, formatted_time))
        
        conn.close()
        return tasks
    except Exception as e:
        print(f"Ошибка при получении задач с фильтрацией: {e}")
        return []


async def update_task_status(task_id: int, new_status: str) -> bool:
    """
    Обновляет статус задачи.
    
    Args:
        task_id (int): ID задачи
        new_status (str): Новый статус
    
    Returns:
        bool: True если статус обновлен успешно
    """
    try:
        # Проверяем, что статус валидный
        if new_status not in TASK_STATUSES:
            return False
            
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Обновляем статус задачи
        cursor.execute(
            "UPDATE tasks SET status = ? WHERE id = ?",
            (new_status, task_id)
        )
        
        if cursor.rowcount == 0:
            # Задача с таким ID не найдена
            conn.close()
            return False
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Ошибка при обновлении статуса задачи: {e}")
        return False


async def get_task_by_id(task_id: int) -> Optional[Tuple[int, str, str, str, str, str]]:
    """
    Получает задачу по ID.
    
    Args:
        task_id (int): ID задачи
    
    Returns:
        Optional[Tuple]: Кортеж (id, text, user, status, created_at, user_id) или None
    """
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT id, text, user, status, created_at, user_id FROM tasks WHERE id = ?",
            (task_id,)
        )
        
        result = cursor.fetchone()
        conn.close()
        
        return result if result else None
    except Exception as e:
        print(f"Ошибка при получении задачи по ID: {e}")
        return None


async def update_task_category(task_id: int, new_category: str) -> bool:
    """
    Обновляет категорию задачи.
    
    Args:
        task_id (int): ID задачи
        new_category (str): Новая категория
    
    Returns:
        bool: True если категория обновлена успешно
    """
    try:
        # Проверяем, что категория валидная
        if new_category not in TASK_CATEGORIES:
            return False
            
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Обновляем категорию задачи
        cursor.execute(
            "UPDATE tasks SET category = ? WHERE id = ?",
            (new_category, task_id)
        )
        
        if cursor.rowcount == 0:
            # Задача с таким ID не найдена
            conn.close()
            return False
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Ошибка при обновлении категории задачи: {e}")
        return False
