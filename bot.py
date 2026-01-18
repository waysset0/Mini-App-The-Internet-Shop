# bot.py - Исправленная версия с ленивой инициализацией
import asyncio
import logging
import os
from typing import Optional

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, CallbackQuery, 
    InlineKeyboardMarkup, InlineKeyboardButton,
    WebAppInfo, MenuButtonWebApp, BotCommand
)
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy.orm import Session, joinedload

from models import SessionLocal, User, Order, init_db, seed_demo_data
from config import config

# ==================== Configuration ====================

BOT_TOKEN = config.BOT_TOKEN
WEBAPP_URL = config.WEBAPP_URL
ADMIN_IDS = config.ADMIN_IDS

# ==================== Logging ====================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ==================== НЕ создаём Bot и Dispatcher здесь! ====================
# Они будут созданы внутри функции main()

# ==================== Database Helpers ====================

def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        return db
    finally:
        pass


def get_or_create_user(db: Session, telegram_id: int, name: str, username: Optional[str] = None) -> User:
    """Get or create user in database"""
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    
    if not user:
        user = User(
            telegram_id=telegram_id,
            name=name,
            username=username,
            is_admin=telegram_id in ADMIN_IDS
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.name = name
        if username:
            user.username = username
        db.commit()
    
    return user


# ==================== Keyboards ====================

def get_main_keyboard() -> InlineKeyboardMarkup:
    """Main menu keyboard with Mini App button"""
    keyboard = [
        [InlineKeyboardButton(
            text="🛒 Открыть магазин",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_admin_keyboard() -> InlineKeyboardMarkup:
    """Admin panel keyboard"""
    keyboard = [
        [InlineKeyboardButton(
            text="🛒 Открыть магазин",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📦 Заказы", callback_data="admin_orders")],
        [InlineKeyboardButton(text="👤 Пользователи", callback_data="admin_users")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_order_status_keyboard(order_id: int) -> InlineKeyboardMarkup:
    """Order status change keyboard"""
    keyboard = [
        [
            InlineKeyboardButton(text="🆕 Новый", callback_data=f"status_{order_id}_new"),
            InlineKeyboardButton(text="🔄 В работе", callback_data=f"status_{order_id}_processing")
        ],
        [
            InlineKeyboardButton(text="✅ Доставлен", callback_data=f"status_{order_id}_delivered"),
            InlineKeyboardButton(text="❌ Отменён", callback_data=f"status_{order_id}_canceled")
        ],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="admin_orders")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ==================== Handler Registration ====================

def register_handlers(dp: Dispatcher, bot: Bot):
    """Регистрация всех обработчиков"""
    
    @dp.message(CommandStart())
    async def cmd_start(message: Message):
        """Handle /start command"""
        db = get_db()
        try:
            user = get_or_create_user(
                db,
                message.from_user.id,
                message.from_user.full_name,
                message.from_user.username
            )
            
            welcome_text = f"""
👋 <b>Добро пожаловать в наш магазин, {message.from_user.first_name}!</b>

🛍️ Здесь вы можете:
• Просматривать каталог товаров
• Добавлять товары в корзину
• Оформлять заказы
• Отслеживать статус заказов

Нажмите кнопку ниже, чтобы открыть магазин!
            """
            
            if user.is_admin or message.from_user.id in ADMIN_IDS:
                await message.answer(welcome_text, reply_markup=get_admin_keyboard())
            else:
                await message.answer(welcome_text, reply_markup=get_main_keyboard())
                
        finally:
            db.close()

    @dp.message(Command("admin"))
    async def cmd_admin(message: Message):
        """Handle /admin command"""
        if message.from_user.id not in ADMIN_IDS:
            await message.answer("⛔ У вас нет доступа к админ-панели.")
            return
        
        await message.answer(
            "🔐 <b>Админ-панель</b>\n\nВыберите действие:",
            reply_markup=get_admin_keyboard()
        )

    @dp.message(Command("menu"))
    async def cmd_menu(message: Message):
        """Handle /menu command"""
        await message.answer(
            "📱 <b>Главное меню</b>\n\nВыберите действие:",
            reply_markup=get_main_keyboard()
        )

    @dp.callback_query(F.data == "back_to_menu")
    async def callback_back_to_menu(callback: CallbackQuery):
        """Handle back to menu callback"""
        await callback.answer()
        await callback.message.edit_text(
            "📱 <b>Главное меню</b>\n\nВыберите действие:",
            reply_markup=get_main_keyboard()
        )

    @dp.callback_query(F.data == "admin_stats")
    async def callback_admin_stats(callback: CallbackQuery):
        """Handle admin stats callback"""
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа", show_alert=True)
            return
        
        await callback.answer()
        
        db = get_db()
        try:
            total_users = db.query(User).count()
            total_orders = db.query(Order).count()
            new_orders = db.query(Order).filter(Order.status == "new").count()
            processing_orders = db.query(Order).filter(Order.status == "processing").count()
            
            from sqlalchemy import func
            total_revenue = db.query(func.sum(Order.total)).filter(Order.status == "delivered").scalar() or 0
            
            text = f"""
📊 <b>Статистика магазина</b>

👥 Пользователей: <b>{total_users}</b>
📦 Всего заказов: <b>{total_orders}</b>
🆕 Новых заказов: <b>{new_orders}</b>
🔄 В обработке: <b>{processing_orders}</b>

💰 Общая выручка: <b>{total_revenue:,.0f} ₽</b>
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_admin")]
            ])
            
            await callback.message.edit_text(text, reply_markup=keyboard)
            
        finally:
            db.close()

    @dp.callback_query(F.data == "admin_orders")
    async def callback_admin_orders(callback: CallbackQuery):
        """Handle admin orders callback"""
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа", show_alert=True)
            return
        
        await callback.answer()
        
        db = get_db()
        try:
            orders = db.query(Order).options(joinedload(Order.user)).order_by(Order.created_at.desc()).limit(10).all()
            
            if not orders:
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_admin")]
                ])
                await callback.message.edit_text(
                    "📦 <b>Заказов пока нет</b>",
                    reply_markup=keyboard
                )
                return
            
            text = "📦 <b>Последние заказы:</b>\n\n"
            
            for order in orders:
                status_emoji = {
                    "new": "🆕",
                    "processing": "⏳",
                    "delivered": "✅",
                    "canceled": "❌"
                }.get(order.status, "📦")
                
                user_name = order.customer_name or (order.user.name if order.user else "Гость")
                text += f"{status_emoji} <b>#{order.order_number}</b> - {order.total:,.0f} ₽\n"
                text += f"   👤 {user_name}\n"
                text += f"   📅 {order.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=f"📋 #{o.order_number}", callback_data=f"order_{o.id}") for o in orders[:3]],
                [InlineKeyboardButton(text="🔄 Обновить", callback_data="admin_orders")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_admin")]
            ])
            
            await callback.message.edit_text(text, reply_markup=keyboard)
            
        finally:
            db.close()

    @dp.callback_query(F.data.startswith("order_"))
    async def callback_order_detail(callback: CallbackQuery):
        """Handle order detail callback"""
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа", show_alert=True)
            return
        
        await callback.answer()
        
        order_id = int(callback.data.split("_")[1])
        
        db = get_db()
        try:
            order = db.query(Order).filter(Order.id == order_id).first()
            
            if not order:
                await callback.message.edit_text("❌ Заказ не найден.")
                return
            
            status_text = {
                "new": "🆕 Новый",
                "processing": "🔄 В обработке",
                "delivered": "✅ Доставлен",
                "canceled": "❌ Отменён"
            }
            
            delivery_text = "🚚 Курьер" if order.delivery_method == "courier" else "📦 Самовывоз"
            
            text = f"""
📦 <b>Заказ #{order.order_number}</b>

<b>Статус:</b> {status_text.get(order.status, order.status)}

<b>Клиент:</b>
👤 {order.customer_name}
📞 {order.customer_phone}

<b>Доставка:</b> {delivery_text}
"""
            if order.address:
                text += f"📍 {order.address}\n"
            
            if order.comment:
                text += f"\n💬 <b>Комментарий:</b> {order.comment}\n"
            
            text += f"\n<b>Товары:</b>\n"
            for item in order.items:
                text += f"• {item.product_name} × {item.quantity} = {item.price * item.quantity:,.0f} ₽\n"
            
            text += f"\n💰 <b>Итого: {order.total:,.0f} ₽</b>"
            text += f"\n📅 {order.created_at.strftime('%d.%m.%Y %H:%M')}"
            
            await callback.message.edit_text(
                text,
                reply_markup=get_order_status_keyboard(order_id)
            )
            
        finally:
            db.close()

    @dp.callback_query(F.data.startswith("status_"))
    async def callback_change_status(callback: CallbackQuery):
        """Handle status change callback"""
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа", show_alert=True)
            return
        
        parts = callback.data.split("_")
        order_id = int(parts[1])
        new_status = parts[2]
        
        db = get_db()
        try:
            order = db.query(Order).filter(Order.id == order_id).first()
            
            if not order:
                await callback.answer("❌ Заказ не найден", show_alert=True)
                return
            
            order.status = new_status
            db.commit()
            
            status_text = {
                "new": "Новый",
                "processing": "В обработке",
                "delivered": "Доставлен",
                "canceled": "Отменён"
            }
            
            await callback.answer(f"✅ Статус изменён: {status_text.get(new_status, new_status)}")
            
            # Уведомляем пользователя
            user = db.query(User).filter(User.id == order.user_id).first()
            if user and user.telegram_id:
                try:
                    notification = f"""
📦 <b>Обновление заказа #{order.order_number}</b>

Новый статус: <b>{status_text.get(new_status, new_status)}</b>
                    """
                    await bot.send_message(user.telegram_id, notification)
                except Exception as e:
                    logger.warning(f"Failed to notify user: {e}")
            
            # Обновляем сообщение
            db.refresh(order)
            
            status_display = {
                "new": "🆕 Новый",
                "processing": "🔄 В обработке",
                "delivered": "✅ Доставлен",
                "canceled": "❌ Отменён"
            }
            
            delivery_text = "🚚 Курьер" if order.delivery_method == "courier" else "📦 Самовывоз"
            
            text = f"""
📦 <b>Заказ #{order.order_number}</b>

<b>Статус:</b> {status_display.get(order.status, order.status)}

<b>Клиент:</b>
👤 {order.customer_name}
📞 {order.customer_phone}

<b>Доставка:</b> {delivery_text}
"""
            if order.address:
                text += f"📍 {order.address}\n"
            
            text += f"\n<b>Товары:</b>\n"
            for item in order.items:
                text += f"• {item.product_name} × {item.quantity} = {item.price * item.quantity:,.0f} ₽\n"
            
            text += f"\n💰 <b>Итого: {order.total:,.0f} ₽</b>"
            
            await callback.message.edit_text(
                text,
                reply_markup=get_order_status_keyboard(order_id)
            )
            
        finally:
            db.close()

    @dp.callback_query(F.data == "admin_users")
    async def callback_admin_users(callback: CallbackQuery):
        """Handle admin users callback"""
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("⛔ Нет доступа", show_alert=True)
            return
        
        await callback.answer()
        
        db = get_db()
        try:
            users = db.query(User).order_by(User.created_at.desc()).limit(20).all()
            
            text = "👥 <b>Последние пользователи:</b>\n\n"
            
            for user in users:
                admin_badge = "👑 " if user.is_admin else ""
                text += f"{admin_badge}👤 <b>{user.name}</b>\n"
                if user.username:
                    text += f"   @{user.username}\n"
                if user.phone:
                    text += f"   📞 {user.phone}\n"
                orders_count = db.query(Order).filter(Order.user_id == user.id).count()
                text += f"   📦 Заказов: {orders_count}\n\n"
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_admin")]
            ])
            
            await callback.message.edit_text(text, reply_markup=keyboard)
            
        finally:
            db.close()

    @dp.callback_query(F.data == "back_to_admin")
    async def callback_back_to_admin(callback: CallbackQuery):
        """Handle back to admin callback"""
        await callback.answer()
        await callback.message.edit_text(
            "🔐 <b>Админ-панель</b>\n\nВыберите действие:",
            reply_markup=get_admin_keyboard()
        )


# ==================== Main ====================
async def main():
    """Main function to run the bot"""
    logger.info("Starting bot...")
    
    # Инициализация БД
    init_db()
    seed_demo_data()
    
    # Создаём Bot и Dispatcher
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher(storage=MemoryStorage())
    
    # Регистрируем обработчики
    register_handlers(dp, bot)
    
    # Устанавливаем команды
    commands = [
        BotCommand(command="start", description="🚀 Начать работу"),
        BotCommand(command="menu", description="📱 Главное меню"),
        BotCommand(command="admin", description="🔐 Админ-панель"),
    ]
    await bot.set_my_commands(commands)
    
    # Устанавливаем кнопку меню
    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="🛒 Магазин",
                web_app=WebAppInfo(url=WEBAPP_URL)
            )
        )
    except Exception as e:
        logger.warning(f"Failed to set menu button: {e}")
    
    # Запуск polling
    logger.info("Bot is running!")
    
    try:
        # ВАЖНО: handle_signals=False для запуска в дочернем потоке!
        await dp.start_polling(
            bot,
            handle_signals=False  # <-- ЭТО КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())