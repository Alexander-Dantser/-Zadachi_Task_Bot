"""
Модуль с обработчиками команд для Telegram-бота.
Содержит функции для обработки команд /start, /add, /list, /list_csv.
"""

from aiogram import Dispatcher, types
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import (
    add_task, get_all_tasks, get_tasks_csv, 
    set_user_timezone, get_user_timezone, get_all_tasks_with_timezone,
    is_valid_timezone_offset, get_tasks_with_status_filter, 
    update_task_status, get_task_by_id, TASK_STATUSES,
    update_task_category, TASK_CATEGORIES
)


class TaskStates(StatesGroup):
    """Состояния для добавления задачи."""
    waiting_for_task_text = State()


class TimezoneStates(StatesGroup):
    """Состояния для настройки часового пояса."""
    waiting_for_timezone = State()


class StatusStates(StatesGroup):
    """Состояния для изменения статуса задачи."""
    waiting_for_task_id = State()
    waiting_for_status = State()


class CategoryStates(StatesGroup):
    """Состояния для изменения категории задачи."""
    waiting_for_task_id = State()
    waiting_for_category = State()


async def cmd_start(message: types.Message):
    """
    Обработчик команды /start.
    Приветствует пользователя и показывает доступные команды.
    """
    welcome_text = """
🤖 <b>Добро пожаловать в бот для командной работы!</b>

Этот бот поможет вам управлять общим списком задач.

<b>Доступные команды:</b>
• /start - показать это сообщение
• /add - добавить новую задачу
• /list - показать активные задачи
• /list_all - показать все задачи
• /list_csv - скачать список задач в формате CSV
• /status - изменить статус задачи
• /category - изменить категорию задачи
• /timezone - настроить часовой пояс

<b>🌍 Настройка часового пояса:</b>
Используйте /timezone для настройки вашего часового пояса. 
Введите простое смещение от UTC (например: +3, -5, 0).
Время создания задач будет отображаться в вашем часовом поясе.

Для начала работы используйте команду /add
    """
    
    await message.answer(welcome_text)


async def cmd_add(message: types.Message, state: FSMContext):
    """
    Обработчик команды /add.
    Запрашивает текст задачи у пользователя.
    """
    await message.answer(
        "📝 <b>Добавление новой задачи</b>\n\n"
        "Пожалуйста, отправьте текст задачи:"
    )
    
    # Устанавливаем состояние ожидания текста задачи
    await state.set_state(TaskStates.waiting_for_task_text)


async def process_task_text(message: types.Message, state: FSMContext):
    """
    Обработчик для получения текста задачи.
    Сохраняет задачу в базу данных.
    """
    # Проверяем, что сообщение содержит текст
    if not message.text:
        await message.answer("❌ Пожалуйста, отправьте текстовое сообщение с задачей.")
        await state.clear()
        return
        
    task_text = message.text.strip()
    
    # Проверяем, что текст не пустой
    if not task_text:
        await message.answer("❌ Текст задачи не может быть пустым. Попробуйте еще раз:")
        return
    
    # Получаем информацию о пользователе
    user_name = message.from_user.full_name or message.from_user.username or "Неизвестный"
    user_id = str(message.from_user.id)
    
    # Добавляем задачу в базу данных
    success = await add_task(task_text, user_name, user_id)
    
    if success:
        await message.answer(
            f"✅ <b>Задача добавлена!</b>\n\n"
            f"📝 <b>Текст:</b> {task_text}\n"
            f"👤 <b>Автор:</b> {user_name}\n\n"
            f"Используйте /list для просмотра всех задач."
        )
    else:
        await message.answer("❌ Произошла ошибка при добавлении задачи. Попробуйте еще раз.")
    
    # Сбрасываем состояние
    await state.clear()


async def cmd_list(message: types.Message):
    """
    Обработчик команды /list.
    Показывает активные задачи (исключая "Черновик", "Выполнено" и "Отменено").
    """
    # Исключаем выполненные, отмененные и черновики
    exclude_statuses = ["Черновик", "Выполнено", "Отменено"]
    tasks = await get_tasks_with_status_filter(exclude_statuses)
    
    if not tasks:
        await message.answer("📋 <b>Активных задач нет</b>\n\nДобавьте первую задачу командой /add")
        return
    
    # Формируем сообщение со списком задач
    tasks_text = "📋 <b>Список активных задач:</b>\n\n"
    
    for i, task in enumerate(tasks, 1):
        id_task, text, user, status, category, formatted_time = task
        # Обрезаем длинный текст
        display_text = text[:70] + "..." if len(text) > 70 else text
        tasks_text += f"{i}. <b>ID {id_task}</b> - <b>{status}</b> - <b>{category}</b>\n"
        tasks_text += f"   📝 {display_text}\n"
        tasks_text += f"   👤 {user} | 📅 {formatted_time}\n\n"
    
    # Telegram имеет лимит на длину сообщения (4096 символов)
    if len(tasks_text) > 4000:
        tasks_text = tasks_text[:4000] + "\n\n... (сообщение обрезано, используйте /list_all для полного списка)"
    
    await message.answer(tasks_text)


async def cmd_list_all(message: types.Message):
    """
    Обработчик команды /list_all.
    Показывает все задачи из базы данных с учетом часовых поясов.
    """
    tasks = await get_all_tasks_with_timezone()
    
    if not tasks:
        await message.answer("📋 <b>Список задач пуст</b>\n\nДобавьте первую задачу командой /add")
        return
    
    # Формируем сообщение со списком задач
    tasks_text = "📋 <b>Список всех задач:</b>\n\n"
    
    for i, task in enumerate(tasks, 1):
        id_task, text, user, status, category, formatted_time = task
        # Обрезаем длинный текст
        display_text = text[:70] + "..." if len(text) > 70 else text
        tasks_text += f"{i}. <b>ID {id_task}</b> - <b>{status}</b> - <b>{category}</b>\n"
        tasks_text += f"   📝 {display_text}\n"
        tasks_text += f"   👤 {user} | 📅 {formatted_time}\n\n"
    
    # Telegram имеет лимит на длину сообщения (4096 символов)
    if len(tasks_text) > 4000:
        tasks_text = tasks_text[:4000] + "\n\n... (сообщение обрезано, используйте /list_csv для полного списка)"
    
    await message.answer(tasks_text)


async def cmd_list_csv(message: types.Message):
    """
    Обработчик команды /list_csv.
    Отправляет файл CSV со всеми задачами.
    """
    try:
        # Получаем CSV данные
        csv_data = await get_tasks_csv()
        
        # Создаем файл в памяти
        from io import StringIO
        csv_file = StringIO(csv_data)
        
        # Отправляем файл пользователю
        await message.answer_document(
            types.BufferedInputFile(
                csv_data.encode('utf-8'),
                filename="tasks.csv"
            ),
            caption="📊 <b>Экспорт задач в CSV</b>\n\nФайл содержит все задачи из базы данных."
        )
        
    except Exception as e:
        await message.answer(f"❌ Ошибка при создании CSV файла: {str(e)}")


async def cmd_timezone(message: types.Message, state: FSMContext):
    """
    Обработчик команды /timezone.
    Показывает текущий часовой пояс и предлагает изменить его.
    """
    user_id = str(message.from_user.id)
    current_offset = await get_user_timezone(user_id)
    
    # Получаем текущее время в часовом поясе пользователя
    from datetime import datetime, timedelta
    utc_now = datetime.utcnow()
    offset_hours = int(current_offset)
    current_time = utc_now + timedelta(hours=offset_hours)
    
    offset_str = f"UTC{current_offset}" if current_offset.startswith(('+', '-')) else f"UTC+{current_offset}"
    
    timezone_text = f"""
🌍 <b>Настройка часового пояса</b>

<b>Текущий часовой пояс:</b> {offset_str}
<b>Текущее время:</b> {current_time.strftime('%d.%m.%Y %H:%M:%S')} {offset_str}

<b>Популярные часовые пояса:</b>
• <b>+3</b> - Москва, Санкт-Петербург
• <b>+5</b> - Екатеринбург
• <b>+8</b> - Владивосток
• <b>+1</b> - Лондон (зима), Париж
• <b>-5</b> - Нью-Йорк
• <b>+9</b> - Токио
• <b>+0</b> - UTC (Всемирное время)

<b>Для изменения часового пояса:</b>
Отправьте смещение от UTC (например: +3, -5, 0)
или используйте команду /cancel для отмены.
    """
    
    await message.answer(timezone_text)
    await state.set_state(TimezoneStates.waiting_for_timezone)


async def process_timezone_input(message: types.Message, state: FSMContext):
    """
    Обработчик для получения часового пояса от пользователя.
    """
    if not message.text:
        await message.answer("❌ Пожалуйста, отправьте текстовое сообщение со смещением часового пояса.")
        await state.clear()
        return
        
    timezone_input = message.text.strip()
    user_id = str(message.from_user.id)
    
    # Проверяем, что это валидное смещение
    if not is_valid_timezone_offset(timezone_input):
        await message.answer(
            f"❌ <b>Неверное смещение часового пояса!</b>\n\n"
            f"'{timezone_input}' не является корректным смещением.\n\n"
            f"<b>Примеры правильных смещений:</b>\n"
            f"• <b>+3</b> - для Москвы\n"
            f"• <b>-5</b> - для Нью-Йорка\n"
            f"• <b>0</b> или <b>+0</b> - для UTC\n"
            f"• <b>+9</b> - для Токио\n\n"
            f"Смещение должно быть от -12 до +12 часов.\n"
            f"Попробуйте еще раз или отправьте /cancel для отмены."
        )
        return
    
    # Сохраняем часовой пояс пользователя
    success = await set_user_timezone(user_id, timezone_input)
    
    if success:
        # Получаем текущее время в новом часовом поясе
        from datetime import datetime, timedelta
        utc_now = datetime.utcnow()
        offset_hours = int(timezone_input)
        current_time = utc_now + timedelta(hours=offset_hours)
        
        offset_str = f"UTC{timezone_input}" if timezone_input.startswith(('+', '-')) else f"UTC+{timezone_input}"
        
        await message.answer(
            f"✅ <b>Часовой пояс успешно установлен!</b>\n\n"
            f"🌍 <b>Новый часовой пояс:</b> {offset_str}\n"
            f"🕐 <b>Текущее время:</b> {current_time.strftime('%d.%m.%Y %H:%M:%S')} {offset_str}\n\n"
            f"Теперь время создания задач будет отображаться в вашем часовом поясе."
        )
    else:
        await message.answer("❌ Произошла ошибка при установке часового пояса. Попробуйте еще раз.")
    
    # Сбрасываем состояние
    await state.clear()


async def cmd_status(message: types.Message, state: FSMContext):
    """
    Обработчик команды /status.
    Показывает все задачи и предлагает выбрать для изменения статуса.
    """
    tasks = await get_all_tasks_with_timezone()
    
    if not tasks:
        await message.answer("📋 <b>Список задач пуст</b>\n\nДобавьте первую задачу командой /add")
        return
    
    # Формируем сообщение со списком задач
    tasks_text = "📋 <b>Выберите задачу для изменения статуса:</b>\n\n"
    
    for i, task in enumerate(tasks, 1):
        id_task, text, user, status, category, formatted_time = task
        # Обрезаем длинный текст
        display_text = text[:50] + "..." if len(text) > 50 else text
        tasks_text += f"{i}. <b>ID {id_task}</b> - <b>{status}</b> - <b>{category}</b>\n"
        tasks_text += f"   📝 {display_text}\n"
        tasks_text += f"   👤 {user} | 📅 {formatted_time}\n\n"
    
    tasks_text += "\n<b>Отправьте ID задачи для изменения статуса:</b>"
    
    # Telegram имеет лимит на длину сообщения (4096 символов)
    if len(tasks_text) > 4000:
        tasks_text = tasks_text[:4000] + "\n\n... (сообщение обрезано)"
    
    await message.answer(tasks_text)
    await state.set_state(StatusStates.waiting_for_task_id)


async def process_task_id_input(message: types.Message, state: FSMContext):
    """
    Обработчик для получения ID задачи.
    """
    if not message.text:
        await message.answer("❌ Пожалуйста, отправьте ID задачи.")
        await state.clear()
        return
        
    task_id_input = message.text.strip()
    
    try:
        task_id = int(task_id_input)
    except ValueError:
        await message.answer(
            f"❌ <b>Неверный ID задачи!</b>\n\n"
            f"'{task_id_input}' не является корректным ID.\n\n"
            f"ID должен быть числом. Попробуйте еще раз или отправьте /cancel для отмены."
        )
        return
    
    # Проверяем, что задача существует
    task = await get_task_by_id(task_id)
    if not task:
        await message.answer(
            f"❌ <b>Задача не найдена!</b>\n\n"
            f"Задача с ID {task_id} не существует.\n\n"
            f"Попробуйте другой ID или отправьте /cancel для отмены."
        )
        return
    
    # Сохраняем ID задачи в состоянии
    await state.update_data(task_id=task_id)
    
    # Показываем доступные статусы
    status_text = f"""
📋 <b>Изменение статуса задачи ID {task_id}</b>

<b>Текущий статус:</b> {task[3]}

<b>Доступные статусы:</b>
• <b>1</b> - Черновик
• <b>2</b> - В ожидании
• <b>3</b> - В работе
• <b>4</b> - На проверке
• <b>5</b> - Выполнено
• <b>6</b> - Отменено

<b>Отправьте номер статуса (1-6) или отправьте /cancel для отмены:</b>
    """
    
    await message.answer(status_text)
    await state.set_state(StatusStates.waiting_for_status)


async def process_status_input(message: types.Message, state: FSMContext):
    """
    Обработчик для получения нового статуса.
    """
    if not message.text:
        await message.answer("❌ Пожалуйста, отправьте номер статуса.")
        await state.clear()
        return
        
    status_input = message.text.strip()
    
    # Получаем данные из состояния
    data = await state.get_data()
    task_id = data.get('task_id')
    
    if not task_id:
        await message.answer("❌ Ошибка: ID задачи не найден. Попробуйте еще раз.")
        await state.clear()
        return
    
    try:
        status_number = int(status_input)
        if 1 <= status_number <= 6:
            new_status = TASK_STATUSES[status_number - 1]
        else:
            raise ValueError()
    except ValueError:
        await message.answer(
            f"❌ <b>Неверный номер статуса!</b>\n\n"
            f"'{status_input}' не является корректным номером.\n\n"
            f"Отправьте число от 1 до 6 или отправьте /cancel для отмены."
        )
        return
    
    # Обновляем статус задачи
    success = await update_task_status(task_id, new_status)
    
    if success:
        await message.answer(
            f"✅ <b>Статус задачи обновлен!</b>\n\n"
            f"📋 <b>ID задачи:</b> {task_id}\n"
            f"🔄 <b>Новый статус:</b> {new_status}\n\n"
            f"Используйте /list для просмотра активных задач."
        )
    else:
        await message.answer("❌ Произошла ошибка при обновлении статуса. Попробуйте еще раз.")
    
    # Сбрасываем состояние
    await state.clear()


async def cmd_category(message: types.Message, state: FSMContext):
    """
    Обработчик команды /category.
    Показывает все задачи и предлагает выбрать для изменения категории.
    """
    tasks = await get_all_tasks_with_timezone()
    
    if not tasks:
        await message.answer("📋 <b>Список задач пуст</b>\n\nДобавьте первую задачу командой /add")
        return
    
    # Формируем сообщение со списком задач
    tasks_text = "📋 <b>Выберите задачу для изменения категории:</b>\n\n"
    
    for i, task in enumerate(tasks, 1):
        id_task, text, user, status, category, formatted_time = task
        # Обрезаем длинный текст
        display_text = text[:50] + "..." if len(text) > 50 else text
        tasks_text += f"{i}. <b>ID {id_task}</b> - <b>{status}</b> - <b>{category}</b>\n"
        tasks_text += f"   📝 {display_text}\n"
        tasks_text += f"   👤 {user} | 📅 {formatted_time}\n\n"
    
    tasks_text += "\n<b>Отправьте ID задачи для изменения категории:</b>"
    
    # Telegram имеет лимит на длину сообщения (4096 символов)
    if len(tasks_text) > 4000:
        tasks_text = tasks_text[:4000] + "\n\n... (сообщение обрезано)"
    
    await message.answer(tasks_text)
    await state.set_state(CategoryStates.waiting_for_task_id)


async def process_category_task_id_input(message: types.Message, state: FSMContext):
    """
    Обработчик для получения ID задачи для изменения категории.
    """
    if not message.text:
        await message.answer("❌ Пожалуйста, отправьте ID задачи.")
        await state.clear()
        return
        
    task_id_input = message.text.strip()
    
    try:
        task_id = int(task_id_input)
    except ValueError:
        await message.answer(
            f"❌ <b>Неверный ID задачи!</b>\n\n"
            f"'{task_id_input}' не является корректным ID.\n\n"
            f"ID должен быть числом. Попробуйте еще раз или отправьте /cancel для отмены."
        )
        return
    
    # Проверяем, что задача существует
    task = await get_task_by_id(task_id)
    if not task:
        await message.answer(
            f"❌ <b>Задача не найдена!</b>\n\n"
            f"Задача с ID {task_id} не существует.\n\n"
            f"Попробуйте другой ID или отправьте /cancel для отмены."
        )
        return
    
    # Сохраняем ID задачи в состоянии
    await state.update_data(task_id=task_id)
    
    # Показываем доступные категории
    category_text = f"""
📋 <b>Изменение категории задачи ID {task_id}</b>

<b>Текущая категория:</b> {task[4] if len(task) > 4 else "Не указана"}

<b>Доступные категории:</b>
• <b>1</b> - Личные
• <b>2</b> - Работа

<b>Отправьте номер категории (1-2) или отправьте /cancel для отмены:</b>
    """
    
    await message.answer(category_text)
    await state.set_state(CategoryStates.waiting_for_category)


async def process_category_input(message: types.Message, state: FSMContext):
    """
    Обработчик для получения новой категории.
    """
    if not message.text:
        await message.answer("❌ Пожалуйста, отправьте номер категории.")
        await state.clear()
        return
        
    category_input = message.text.strip()
    
    # Получаем данные из состояния
    data = await state.get_data()
    task_id = data.get('task_id')
    
    if not task_id:
        await message.answer("❌ Ошибка: ID задачи не найден. Попробуйте еще раз.")
        await state.clear()
        return
    
    try:
        category_number = int(category_input)
        if 1 <= category_number <= 2:
            new_category = TASK_CATEGORIES[category_number - 1]
        else:
            raise ValueError()
    except ValueError:
        await message.answer(
            f"❌ <b>Неверный номер категории!</b>\n\n"
            f"'{category_input}' не является корректным номером.\n\n"
            f"Отправьте число от 1 до 2 или отправьте /cancel для отмены."
        )
        return
    
    # Обновляем категорию задачи
    success = await update_task_category(task_id, new_category)
    
    if success:
        await message.answer(
            f"✅ <b>Категория задачи обновлена!</b>\n\n"
            f"📋 <b>ID задачи:</b> {task_id}\n"
            f"🏷️ <b>Новая категория:</b> {new_category}\n\n"
            f"Используйте /list для просмотра активных задач."
        )
    else:
        await message.answer("❌ Произошла ошибка при обновлении категории. Попробуйте еще раз.")
    
    # Сбрасываем состояние
    await state.clear()


async def handle_other_messages(message: types.Message, state: FSMContext):
    """
    Обработчик для всех остальных сообщений.
    Проверяет, ожидаем ли мы текст задачи, часовой пояс или данные для статуса.
    """
    # Проверяем, в каком состоянии мы находимся
    current_state = await state.get_state()
    
    if current_state == TaskStates.waiting_for_task_text:
        # Обрабатываем как текст задачи
        await process_task_text(message, state)
    elif current_state == TimezoneStates.waiting_for_timezone:
        # Обрабатываем как часовой пояс
        await process_timezone_input(message, state)
    elif current_state == StatusStates.waiting_for_task_id:
        # Обрабатываем как ID задачи
        await process_task_id_input(message, state)
    elif current_state == StatusStates.waiting_for_status:
        # Обрабатываем как статус
        await process_status_input(message, state)
    elif current_state == CategoryStates.waiting_for_task_id:
        # Обрабатываем как ID задачи для категории
        await process_category_task_id_input(message, state)
    elif current_state == CategoryStates.waiting_for_category:
        # Обрабатываем как категорию
        await process_category_input(message, state)
    else:
        # Сообщаем о неизвестной команде
        await message.answer(
            "❓ <b>Неизвестная команда</b>\n\n"
            "Используйте /start для просмотра доступных команд."
        )


def register_handlers(dp: Dispatcher):
    """
    Регистрирует все обработчики команд в диспетчере.
    
    Args:
        dp (Dispatcher): Диспетчер aiogram
    """
    # Регистрируем обработчики команд
    dp.message.register(cmd_start, Command("start"))
    dp.message.register(cmd_add, Command("add"))
    dp.message.register(cmd_list, Command("list"))
    dp.message.register(cmd_list_all, Command("list_all"))
    dp.message.register(cmd_list_csv, Command("list_csv"))
    dp.message.register(cmd_status, Command("status"))
    dp.message.register(cmd_category, Command("category"))
    dp.message.register(cmd_timezone, Command("timezone"))
    
    # Регистрируем обработчик для всех остальных сообщений
    dp.message.register(handle_other_messages)
