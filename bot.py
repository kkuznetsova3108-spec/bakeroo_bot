import logging
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
    ConversationHandler,
)
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# ------------------ Логи ------------------
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ------------------ Google Sheets ------------------
SCOPE = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
CREDS_FILE = 'cakes-476820-b7fa4aacc448.json'
SHEET_NAME = 'Заказы_тортов'

credentials = ServiceAccountCredentials.from_json_keyfile_name(CREDS_FILE, SCOPE)
gc = gspread.authorize(credentials)
sheet = gc.open(SHEET_NAME).sheet1

# ------------------ Состояния ------------------
DATE, WEIGHT, CAKE, FILLING, PHOTO, COMMENT, CONFIRM = range(7)

# ------------------ Админ ------------------
ADMIN_ID = 1121428030

# ------------------ Токен ------------------
import os
TOKEN = os.getenv("TOKEN")

# ------------------ Старт ------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🍰 Добрый день! Я — bakeroo_bot. Давайте оформим Ваш заказ.\nНа какое число нужен торт? (ДД.MM)"
    )
    context.user_data['order'] = {}
    return DATE

# ------------------ Дата ------------------
async def receive_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not re.match(r'^\d{2}\.\d{2}$', text):
        await update.message.reply_text("Пожалуйста, введите дату в формате ДД.MM, например: 05.11")
        return DATE
    context.user_data['order']['Дата'] = text

    keyboard = [
        [InlineKeyboardButton("Бенто 450г", callback_data='Бенто 450г')],
        [InlineKeyboardButton("Бенто-Макси ~1кг", callback_data='Бенто-Макси')],
        [InlineKeyboardButton("Торты от 2кг", callback_data='Торты от 2кг')],
    ]
    await update.message.reply_text("Выберите вес торта:", reply_markup=InlineKeyboardMarkup(keyboard))
    return WEIGHT

# ------------------ Вес ------------------
async def choose_weight(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['order']['Вес'] = query.data

    keyboard = [
        [InlineKeyboardButton("Ванильный", callback_data='Ванильный')],
        [InlineKeyboardButton("Шоколадный", callback_data='Шоколадный')],
        [InlineKeyboardButton("Красный бархат", callback_data='Красный бархат')],
    ]
    await query.edit_message_text("Выберите бисквит:", reply_markup=InlineKeyboardMarkup(keyboard))
    return CAKE

# ------------------ Бисквит ------------------
async def choose_cake(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['order']['Бисквит'] = query.data

    keyboard = [
        [InlineKeyboardButton("Вишня", callback_data='Вишня')],
        [InlineKeyboardButton("Малина", callback_data='Малина')],
        [InlineKeyboardButton("Клубника", callback_data='Клубника')],
        [InlineKeyboardButton("Манго-маракуйя", callback_data='Манго-маракуйя')],
        [InlineKeyboardButton("Сникерс", callback_data='Сникерс')],
        [InlineKeyboardButton("Банан-Карамель", callback_data='Банан-Карамель')],
        [InlineKeyboardButton("Черная смородина", callback_data='Черная смородина')],
        [InlineKeyboardButton("Абрикос", callback_data='Абрикос')],
    ]
    await query.edit_message_text("Выберите начинку:", reply_markup=InlineKeyboardMarkup(keyboard))
    return FILLING

# ------------------ Начинка ------------------
async def choose_filling(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['order']['Начинка'] = query.data

    keyboard = [[InlineKeyboardButton("Пропустить", callback_data='Пропустить')]]
    await query.edit_message_text("Пришлите фото декора или нажмите «Пропустить»", reply_markup=InlineKeyboardMarkup(keyboard))
    return PHOTO

# ------------------ Фото ------------------
async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
        context.user_data['order']['Фото'] = file_id
        await update.message.reply_photo(file_id, caption="Фото добавлено ✅")
    else:
        context.user_data['order']['Фото'] = 'Пропущено'
        await update.message.reply_text("Фото пропущено.")
    await update.message.reply_text("Есть ли комментарии к заказу?")
    return COMMENT

async def skip_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['order']['Фото'] = 'Пропущено'
    await update.callback_query.edit_message_text("Фото пропущено.\nЕсть ли комментарии к заказу?")
    return COMMENT

# ------------------ Комментарии ------------------
async def receive_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['order']['Комментарий'] = update.message.text
    user = update.message.from_user
    context.user_data['order']['Пользователь'] = f"@{user.username}" if user.username else user.first_name

    order_summary = format_order(context.user_data['order'])
    keyboard = [
        [InlineKeyboardButton("✅ Подтвердить заказ", callback_data='confirm')],
        [InlineKeyboardButton("✏️ Изменить вес", callback_data='change_weight')],
        [InlineKeyboardButton("✏️ Изменить бисквит", callback_data='change_cake')],
        [InlineKeyboardButton("✏️ Изменить начинку", callback_data='change_filling')],
    ]
    await update.message.reply_text(f"{order_summary}", reply_markup=InlineKeyboardMarkup(keyboard))
    return CONFIRM

# ------------------ Формат заказа ------------------
def format_order(order):
    lines = []
    if 'Дата' in order: lines.append(f"📅 Дата: {order['Дата']}")
    if 'Вес' in order: lines.append(f"⚖️ Вес: {order['Вес']}")
    if 'Бисквит' in order: lines.append(f"🍰 Бисквит: {order['Бисквит']}")
    if 'Начинка' in order: lines.append(f"🍓 Начинка: {order['Начинка']}")
    if 'Фото' in order: lines.append(f"🖼️ Фото декора: {order['Фото']}")
    if 'Комментарий' in order: lines.append(f"💬 Комментарии: {order['Комментарий']}")
    lines.append("🩷 Ваш заказ почти готов! Подтвердите или измените его выше.")
    return '\n'.join(lines)

# ------------------ Подтверждение ------------------
async def confirm_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user

    if query.data == 'confirm':
        sheet.append_row([
            user.first_name,
            f"@{user.username}" if user.username else user.first_name,
            context.user_data['order'].get('Дата',''),
            context.user_data['order'].get('Вес',''),
            context.user_data['order'].get('Бисквит',''),
            context.user_data['order'].get('Начинка',''),
            context.user_data['order'].get('Фото',''),
            context.user_data['order'].get('Комментарий',''),
            'Новая'
        ])
        await query.edit_message_text("🩷 Спасибо! Мы скоро свяжемся с Вами для подтверждения заказа.")
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"Новая заявка от @{user.username if user.username else user.first_name}:\n{format_order(context.user_data['order'])}"
        )
        return ConversationHandler.END

# ------------------ Основной запуск ------------------
if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_date)],
            WEIGHT: [CallbackQueryHandler(choose_weight)],
            CAKE: [CallbackQueryHandler(choose_cake)],
            FILLING: [CallbackQueryHandler(choose_filling)],
            PHOTO: [
                MessageHandler(filters.PHOTO, receive_photo),
                CallbackQueryHandler(skip_photo, pattern='Пропустить')
            ],
            COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_comment)],
            CONFIRM: [CallbackQueryHandler(confirm_order)]
        },
        fallbacks=[]
    )

    app.add_handler(conv_handler)

    print("Бот запущен...")
    app.run_polling()
