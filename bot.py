import os
import json
import asyncio
from pathlib import Path
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
CONTACT = os.getenv("CONTACT", "@Pauntini")
SHOP_NAME = os.getenv("SHOP_NAME", "Snow Clan Market")
DATA_FILE = Path("inventory.json")

DEFAULT_PRICES = {
    "7 дней": 25,
    "14 дней": 40,
    "30 дней": 75,
    "3 месяца": 200,
    "6 месяцев": 325,
    "Навсегда": 750,
}

def load_data():
    if not DATA_FILE.exists():
        DATA_FILE.write_text(json.dumps({"tags": [], "orders": []}, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = {"tags": [], "orders": []}
    data.setdefault("tags", [])
    data.setdefault("orders", [])
    return data

def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def is_admin(user_id):
    return ADMIN_ID != 0 and user_id == ADMIN_ID

def main_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="❄️ Каталог тегов", callback_data="catalog")
    kb.button(text="📋 Как купить", callback_data="how")
    kb.button(text="☎️ Связаться", url=f"https://t.me/{CONTACT.lstrip('@')}")
    kb.adjust(1)
    return kb.as_markup()

def admin_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="➕ Добавить тег", callback_data="admin_add_help")
    kb.button(text="➖ Удалить тег", callback_data="admin_remove_list")
    kb.button(text="💰 Изменить цену", callback_data="admin_price_list")
    kb.button(text="📨 Заявки", callback_data="admin_orders")
    kb.button(text="📊 Статистика", callback_data="admin_stats")
    kb.adjust(1)
    return kb.as_markup()

def tag_keyboard(tags):
    kb = InlineKeyboardBuilder()
    for i, tag in enumerate(tags):
        kb.button(text=f"🏷 {tag['name']}", callback_data=f"tag:{i}")
    kb.button(text="⬅️ В меню", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()

async def show_tag(callback: CallbackQuery, index: int):
    data = load_data()
    if index < 0 or index >= len(data["tags"]):
        await callback.message.edit_text("Этот тег уже недоступен.", reply_markup=main_menu())
        return
    tag = data["tags"][index]
    prices = tag.get("prices", DEFAULT_PRICES)
    lines = [f"🏷 <b>{tag['name']}</b>", tag.get("description", "Описание не указано."), "", "<b>Сроки и цены:</b>"]
    lines += [f"• {term} — {price} голды" for term, price in prices.items()]
    kb = InlineKeyboardBuilder()
    for term, price in prices.items():
        kb.button(text=f"Купить: {term} — {price}G", callback_data=f"buy:{index}:{term}")
    kb.button(text="⬅️ К каталогу", callback_data="catalog")
    kb.adjust(1)
    await callback.message.edit_text("\n".join(lines), reply_markup=kb.as_markup(), parse_mode="HTML")

dp = Dispatcher()

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        f"❄️ <b>{SHOP_NAME}</b>\n\nДобро пожаловать! Здесь можно посмотреть доступные клан-теги Standoff 2 и отправить заявку на покупку.",
        reply_markup=main_menu(), parse_mode="HTML"
    )

@dp.message(Command("id"))
async def get_id(message: Message):
    await message.answer(f"Твой Telegram ID: <code>{message.from_user.id}</code>", parse_mode="HTML")

@dp.message(Command("admin"))
async def admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ только для администратора.")
        return
    await message.answer("❄️ Панель управления магазином:", reply_markup=admin_menu())

@dp.callback_query(F.data == "home")
async def home(callback: CallbackQuery):
    await callback.message.edit_text(f"❄️ <b>{SHOP_NAME}</b>\nВыбери действие:", reply_markup=main_menu(), parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data == "catalog")
async def catalog(callback: CallbackQuery):
    tags = load_data()["tags"]
    if not tags:
        await callback.message.edit_text("Пока нет тегов в наличии. Загляни позже!", reply_markup=main_menu())
    else:
        await callback.message.edit_text("❄️ <b>Каталог тегов</b>\nВыбери тег:", reply_markup=tag_keyboard(tags), parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data.startswith("tag:"))
async def tag_details(callback: CallbackQuery):
    await show_tag(callback, int(callback.data.split(":")[1]))
    await callback.answer()

@dp.callback_query(F.data == "how")
async def how(callback: CallbackQuery):
    await callback.message.edit_text(
        "📋 <b>Как оформить заявку</b>\n1. Открой каталог.\n2. Выбери тег и срок.\n3. Нажми кнопку покупки.\n4. Администратор получит заявку и свяжется с тобой.\n\nОплата и передача тега согласуются с продавцом отдельно.",
        reply_markup=main_menu(), parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("buy:"))
async def buy(callback: CallbackQuery, bot: Bot):
    _, idx, term = callback.data.split(":", 2)
    data = load_data()
    idx = int(idx)
    if idx >= len(data["tags"]):
        await callback.answer("Тег уже недоступен.", show_alert=True)
        return
    tag = data["tags"][idx]
    price = tag.get("prices", DEFAULT_PRICES).get(term)
    if price is None:
        await callback.answer("Эта цена больше недоступна.", show_alert=True)
        return
    user = callback.from_user
    username = f"@{user.username}" if user.username else "нет username"
    order = {
        "id": len(data["orders"]) + 1,
        "user_id": user.id,
        "username": username,
        "full_name": user.full_name,
        "tag": tag["name"],
        "term": term,
        "price": price,
        "status": "Новая"
    }
    data["orders"].append(order)
    save_data(data)
    await callback.message.edit_text(
        f"✅ Заявка №{order['id']} отправлена!\n\nТег: <b>{tag['name']}</b>\nСрок: {term}\nЦена: {price} голды\n\nПродавец свяжется с тобой. Контакт: {CONTACT}",
        reply_markup=main_menu(), parse_mode="HTML"
    )
    if ADMIN_ID:
        try:
            await bot.send_message(
                ADMIN_ID,
                f"📨 <b>Новая заявка №{order['id']}</b>\nТег: {tag['name']}\nСрок: {term}\nЦена: {price} голды\nПокупатель: {user.full_name}\nUsername: {username}\nID: <code>{user.id}</code>",
                parse_mode="HTML"
            )
        except Exception:
            pass
    await callback.answer("Заявка отправлена!")

@dp.callback_query(F.data.startswith("admin_"))
async def admin_actions(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа.", show_alert=True)
        return
    data = load_data()
    action = callback.data
    if action == "admin_add_help":
        await callback.message.answer(
            "Чтобы добавить тег, отправь команду в таком формате:\n"
            "<code>/add TAG | описание | 7 дней:25, 14 дней:40, 30 дней:75, 3 месяца:200, 6 месяцев:325, Навсегда:750</code>\n\n"
            "Пример:\n<code>/add HOK | Медийный клан | 7 дней:25, 14 дней:40</code>",
            parse_mode="HTML"
        )
    elif action == "admin_remove_list":
        if not data["tags"]:
            await callback.message.answer("Список тегов пуст.")
        else:
            kb = InlineKeyboardBuilder()
            for tag in data["tags"]:
                kb.button(text=f"Удалить {tag['name']}", callback_data=f"del:{tag['name']}")
            kb.adjust(1)
            await callback.message.answer("Выбери тег для удаления:", reply_markup=kb.as_markup())
    elif action == "admin_price_list":
        if not data["tags"]:
            await callback.message.answer("Сначала добавь тег.")
        else:
            await callback.message.answer("Чтобы изменить цену, отправь:\n<code>/price TAG | срок | новая_цена</code>\nПример: <code>/price HOK | 7 дней | 30</code>", parse_mode="HTML")
    elif action == "admin_orders":
        if not data["orders"]:
            await callback.message.answer("Заявок пока нет.")
        else:
            lines = []
            for o in data["orders"][-20:]:
                lines.append(f"№{o['id']} — {o['tag']} / {o['term']} / {o['price']}G\n{o['full_name']} ({o['username']}, ID {o['user_id']}) — {o['status']}")
            await callback.message.answer("📨 <b>Последние заявки</b>\n\n" + "\n\n".join(lines), parse_mode="HTML")
    elif action == "admin_stats":
        await callback.message.answer(f"📊 Тегов в каталоге: {len(data['tags'])}\nЗаявок всего: {len(data['orders'])}\nНовых заявок: {sum(1 for o in data['orders'] if o['status']=='Новая')}")
    await callback.answer()

@dp.callback_query(F.data.startswith("del:"))
async def delete_tag(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа.", show_alert=True)
        return
    name = callback.data[4:]
    data = load_data()
    before = len(data["tags"])
    data["tags"] = [t for t in data["tags"] if t["name"].lower() != name.lower()]
    save_data(data)
    await callback.message.edit_text("Тег удалён." if len(data["tags"]) < before else "Тег не найден.")
    await callback.answer()

@dp.message(Command("add"))
async def add_tag(message: Message):
    if not is_admin(message.from_user.id):
        return
    raw = message.text.partition(" ")[2]
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 2 or not parts[0]:
        await message.answer("Формат: /add TAG | описание | 7 дней:25, 14 дней:40")
        return
    name, description = parts[0], parts[1]
    prices = {}
    if len(parts) >= 3 and parts[2]:
        for item in parts[2].split(","):
            if ":" in item:
                term, value = item.split(":", 1)
                try:
                    prices[term.strip()] = int(value.strip())
                except ValueError:
                    pass
    if not prices:
        prices = DEFAULT_PRICES.copy()
    data = load_data()
    if any(t["name"].lower() == name.lower() for t in data["tags"]):
        await message.answer("Такой тег уже есть.")
        return
    data["tags"].append({"name": name, "description": description, "prices": prices})
    save_data(data)
    await message.answer(f"✅ Тег {name} добавлен в каталог.")

@dp.message(Command("price"))
async def change_price(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = [p.strip() for p in message.text.partition(" ")[2].split("|")]
    if len(parts) != 3:
        await message.answer("Формат: /price TAG | срок | новая_цена")
        return
    name, term, value = parts
    try:
        value = int(value)
        if value < 0:
            raise ValueError
    except ValueError:
        await message.answer("Цена должна быть целым числом не меньше нуля.")
        return
    data = load_data()
    for tag in data["tags"]:
        if tag["name"].lower() == name.lower():
            tag.setdefault("prices", DEFAULT_PRICES.copy())[term] = value
            save_data(data)
            await message.answer(f"Цена для {name}, {term}: {value} голды.")
            return
    await message.answer("Тег не найден.")

async def main():
    if not TOKEN:
        raise RuntimeError("Укажи BOT_TOKEN в переменных окружения.")
    bot = Bot(TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
