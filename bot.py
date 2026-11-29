import asyncio
import logging
import os
import re
import json
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

import database as db

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not set in .env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class AddStates(StatesGroup):
    waiting_for_content = State()
    waiting_for_tags = State()


def is_url(text: str) -> bool:
    return bool(re.match(r"https?://\S+", text.strip()))


def format_item(item: dict, short: bool = False) -> str:
    icon = {"link": "🔗", "note": "📝", "code": "💻", "other": "📦"}.get(item["type"], "📁")
    title = item.get("title") or item["content"][:50]
    tags = f"\n🏷️ {item['tags']}" if item.get("tags") else ""
    lang = f" ({item['language']})" if item.get("language") else ""

    if short:
        return f"{icon} <b>#{item['id']}</b> {title[:60]}{lang}{tags}"

    content = item["content"]
    if item["type"] == "code":
        content = f"<pre><code class=\"language-{item.get('language', '')}\">{content}</code></pre>"
    elif item["type"] == "link":
        content = f"<a href=\"{content}\">{content}</a>"

    created = item.get("created_at", "")[:16].replace("T", " ")
    return (
        f"{icon} <b>#{item['id']}</b> [{item['type']}]{lang}\n"
        f"{content}\n"
        f"{tags}\n"
        f"📅 {created}"
    )


@dp.message(CommandStart())
async def cmd_start(message: Message):
    text = (
        "📦 <b>Добро пожаловать в твоё личное хранилище!</b>\n\n"
        "Я умею хранить:\n"
        "• 🔗 Ссылки\n"
        "• 📝 Заметки\n"
        "• 💻 Код и сниппеты\n"
        "• 📁 Любые данные\n\n"
        "<b>Команды:</b>\n"
        "/add — добавить что-то\n"
        "/list — показать всё\n"
        "/search <текст> — поиск\n"
        "/tags — все теги\n"
        "/delete <id> — удалить\n"
        "/export — экспорт JSON\n"
        "/stats — статистика\n"
        "/help — справка\n\n"
        "Просто отправь ссылку — я предложу сохранить."
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await cmd_start(message)


@dp.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    args = message.text.split(maxsplit=2)
    if len(args) >= 3:
        item_type = args[1].lower()
        rest = args[2]

        if item_type not in ("link", "note", "code", "other"):
            await message.answer("Тип должен быть: link, note, code или other")
            return

        # Извлекаем теги
        tags = " "
        content = rest
        if "#" in rest:
            parts = rest.rsplit("#", 1)
            content = parts[0].strip()
            tags = parts[1].replace("#", " ").strip()

        language = ""
        if item_type == "code":
            # первое слово может быть языком
            words = content.split(maxsplit=1)
            if len(words) == 2 and len(words[0]) < 15:
                language = words[0]
                content = words[1]

        item_id = await db.add_item(
            user_id=message.from_user.id,
            item_type=item_type,
            content=content,
            tags=tags,
            language=language,
        )
        await message.answer(f"✅ Сохранено! ID: <b>#{item_id}</b>", parse_mode="HTML")
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔗 Ссылка", callback_data="add_type:link"),
            InlineKeyboardButton(text="📝 Заметка", callback_data="add_type:note"),
        ],
        [
            InlineKeyboardButton(text="💻 Код", callback_data="add_type:code"),
            InlineKeyboardButton(text="📦 Другое", callback_data="add_type:other"),
        ],
    ])
    await message.answer("Что хочешь сохранить?", reply_markup=kb)


@dp.callback_query(F.data.startswith("add_type:"))
async def process_add_type(callback: CallbackQuery, state: FSMContext):
    item_type = callback.data.split(":")[1]
    await state.update_data(item_type=item_type)
    await state.set_state(AddStates.waiting_for_content)

    hints = {
        "link": "Отправь ссылку (https://...)",
        "note": "Отправь текст заметки",
        "code": "Отправь код. Можешь начать с языка: python\nprint('hi')",
        "other": "Отправь любой текст",
    }
    await callback.message.edit_text(hints.get(item_type, "Отправь содержимое:"))
    await callback.answer()


@dp.message(AddStates.waiting_for_content)
async def process_content(message: Message, state: FSMContext):
    data = await state.get_data()
    item_type = data["item_type"]
    content = message.text.strip()

    language = ""
    if item_type == "code":
        lines = content.split("\n", 1)
        first = lines[0].strip().lower()
        if first in ("python", "js", "javascript", "ts", "typescript", "go", "rust", "java", "c", "cpp", "c++", "sql", "bash", "html", "css", "json"):
            language = first
            content = lines[1] if len(lines) > 1 else content

    await state.update_data(content=content, language=language)
    await state.set_state(AddStates.waiting_for_tags)
    await message.answer("Добавь теги (через пробел) или отправь /skip")


@dp.message(AddStates.waiting_for_tags)
async def process_tags(message: Message, state: FSMContext):
    data = await state.get_data()
    tags = ""
    if message.text.strip().lower() != "/skip":
        tags = message.text.replace("#", " ").strip()

    item_id = await db.add_item(
        user_id=message.from_user.id,
        item_type=data["item_type"],
        content=data["content"],
        tags=tags,
        language=data.get("language", ""),
    )
    await state.clear()
    await message.answer(f"✅ Сохранено! ID: <b>#{item_id}</b>\n🏷️ Теги: {tags or '—'}", parse_mode="HTML")


@dp.message(Command("list"))
async def cmd_list(message: Message):
    args = message.text.split()
    item_type = args[1].lower() if len(args) > 1 else None
    if item_type and item_type not in ("link", "note", "code", "other"):
        item_type = None

    items = await db.get_items(message.from_user.id, item_type=item_type, limit=30)
    if not items:
        await message.answer("Хранилище пусто 📦")
        return

    text = f"📦 <b>Хранилище</b> ({len(items)}):\n\n"
    for item in items:
        text += format_item(item, short=True) + "\n\n"

    if len(text) > 4000:
        text = text[:4000] + "\n\n... (слишком много, используй /search)"

    await message.answer(text, parse_mode="HTML", disable_web_page_preview=True)


@dp.message(Command("search"))
async def cmd_search(message: Message):
    query = message.text.split(maxsplit=1)
    if len(query) < 2:
        await message.answer("Использование: /search <запрос>")
        return

    items = await db.search_items(message.from_user.id, query[1])
    if not items:
        await message.answer("Ничего не найдено 🔍")
        return

    text = f"🔍 <b>Результаты поиска</b> ({len(items)}):\n\n"
    for item in items:
        text += format_item(item, short=True) + "\n\n"

    await message.answer(text[:4000], parse_mode="HTML", disable_web_page_preview=True)


@dp.message(Command("tags"))
async def cmd_tags(message: Message):
    tags = await db.get_all_tags(message.from_user.id)
    if not tags:
        await message.answer("Тегов пока нет")
        return
    await message.answer("🏷️ <b>Теги:</b>\n" + ", ".join(f"#{t}" for t in tags), parse_mode="HTML")


@dp.message(Command("delete"))
async def cmd_delete(message: Message):
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.answer("Использование: /delete <id>")
        return

    item_id = int(args[1])
    ok = await db.delete_item(item_id, message.from_user.id)
    if ok:
        await message.answer(f"🗑️ Удалено #{item_id}")
    else:
        await message.answer("Запись не найдена или не твоя")


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    stats = await db.get_stats(message.from_user.id)
    text = (
        f"📊 <b>Статистика хранилища</b>\n\n"
        f"Всего: <b>{stats['total']}</b>\n"
        f"🔗 Ссылки: {stats.get('link', 0)}\n"
        f"📝 Заметки: {stats.get('note', 0)}\n"
        f"💻 Код: {stats.get('code', 0)}\n"
        f"📦 Другое: {stats.get('other', 0)}"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("export"))
async def cmd_export(message: Message):
    items = await db.export_all(message.from_user.id)
    if not items:
        await message.answer("Нечего экспортировать")
        return

    data = json.dumps(items, ensure_ascii=False, indent=2)
    filename = f"export_{message.from_user.id}_{datetime.now().strftime('%Y%m%d_%H%M')}.json"

    # Отправляем как документ
    from aiogram.types import BufferedInputFile
    file = BufferedInputFile(data.encode("utf-8"), filename=filename)
    await message.answer_document(file, caption=f"📤 Экспорт ({len(items)} записей)")


@dp.message(F.text.regexp(r"https?://\S+"))
async def auto_save_link(message: Message):
    """Автоматическое предложение сохранить ссылку"""
    url = message.text.strip().split()[0]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Сохранить", callback_data=f"quick_save:{url[:100]}"),
            InlineKeyboardButton(text="❌ Нет", callback_data="quick_cancel"),
        ]
    ])
    await message.answer(f"Сохранить ссылку?\n{url}", reply_markup=kb, disable_web_page_preview=True)


@dp.callback_query(F.data.startswith("quick_save:"))
async def quick_save(callback: CallbackQuery):
    url = callback.data[len("quick_save:"):]
    # Если URL был обрезан — берём из сообщения
    if len(url) >= 100:
        match = re.search(r"https?://\S+", callback.message.text or "")
        if match:
            url = match.group(0)

    item_id = await db.add_item(
        user_id=callback.from_user.id,
        item_type="link",
        content=url,
    )
    await callback.message.edit_text(f"✅ Ссылка сохранена! ID: #{item_id}")
    await callback.answer()


@dp.callback_query(F.data == "quick_cancel")
async def quick_cancel(callback: CallbackQuery):
    await callback.message.edit_text("Отменено")
    await callback.answer()


@dp.message(Command("get"))
async def cmd_get(message: Message):
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.answer("Использование: /get <id>")
        return

    item = await db.get_item(int(args[1]), message.from_user.id)
    if not item:
        await message.answer("Не найдено")
        return

    await message.answer(format_item(item), parse_mode="HTML", disable_web_page_preview=False)


async def main():
    await db.init_db()
    logger.info("Database initialized")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
