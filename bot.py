
from aiogram import Bot, Dispatcher, types
from aiogram.utils import executor
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.dispatcher.filters import Text 
from aiogram.types import ParseMode 
import json
import os
import asyncio

BOT_TOKEN = "8483128901:AAFQHcjoJ-XOGrr7c03lp5dQKs8tVDpleMA"
ADMIN_IDS = [5441886169, 1797229763]

bot = Bot(BOT_TOKEN)
dp = Dispatcher(bot)

admin_msg_to_user = {}             # admin message_id -> user_id
admin_reply_state = {}             # admin_id -> user_id (режим ответа)
admin_reply_context = {}           # admin_id -> (user_id, message_id, original_text)
anon_messages = {}                  # (user_id, message_id) -> текст сообщения

PENDING_MESSAGES_FILE = "pending_messages.json"

async def send_pending_messages():
    if not os.path.exists(PENDING_MESSAGES_FILE):
        return

    with open(PENDING_MESSAGES_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    for msg in data:
        user_id = msg["user_id"]
        content_type = msg["content_type"]
        text = msg.get("text", "")

        kb = InlineKeyboardMarkup(row_width=1)  # одна кнопка в строке
        kb.add(
            InlineKeyboardButton("Посмотреть автора", callback_data=f"who_{message.message_id}_{user.id}"),
            InlineKeyboardButton("Ответить", callback_data=f"reply_{message.message_id}_{user.id}")
        )


        for admin_id in ADMIN_IDS:
            if content_type == "text":
                await bot.send_message(
                    admin_id,
                    f"📨 Отложенное анонимное сообщение:\n\n{text}",
                    reply_markup=kb
                )
            else:
                await bot.send_message(
                    admin_id,
                    f"📨 Отложенное анонимное сообщение с типом {content_type}",
                    reply_markup=kb
                )
                # Копировать контент нельзя, т.к. нет объекта message

    os.remove(PENDING_MESSAGES_FILE)  # очищаем файл после отправки

def save_pending_message(user_id, message_id, content_type, text=None):
    if os.path.exists(PENDING_MESSAGES_FILE):
        with open(PENDING_MESSAGES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = []

    data.append({
        "user_id": user_id,
        "message_id": message_id,
        "content_type": content_type,
        "text": text
    })

    with open(PENDING_MESSAGES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    await message.answer(
        "🚀 Здесь можно отправить анонимное сообщение человеку, который опубликовал эту ссылку\n"
        "🖊 Напишите сюда всё, что хотите ему передать.\n"
        "Поддерживаются: фото, видео, текст, голосовые, видеосообщения и стикеры."
    )

@dp.message_handler(content_types=types.ContentTypes.ANY)
async def user_message_handler(message: types.Message):
    user = message.from_user
    
    # Обработка режима ответа админов
    if user.id in ADMIN_IDS and user.id in admin_reply_state:
        to_user_id = admin_reply_state[user.id]
        original_text = admin_reply_context.get(user.id, ("", 0, "Текст недоступен"))[2]
        try:
            keyboard = InlineKeyboardMarkup().add(
                InlineKeyboardButton("✍️ Написать ещё", callback_data="send_again")
            )
            resp_text = message.text or "<не текстовое сообщение>"

            await bot.send_message(
                to_user_id,
                f"💌 Вам ответили на анонимное сообщение:\n\n"
                f"✉️ Сообщение, на которое отвечали:\n{original_text}\n\n"
                f"📝 Ответ администратора:\n{resp_text}",
                reply_markup=keyboard
            )
            await bot.send_message(user.id, "✉️ Ваш ответ отправлен.", reply_markup=keyboard)
        except Exception:
            await bot.send_message(user.id, "❗️ Ошибка при отправке сообщения пользователю.")
        admin_reply_state.pop(user.id, None)
        admin_reply_context.pop(user.id, None)
        return

    # Сохраняем текст для цитаты
    if message.content_type == "text":
        anon_messages[(user.id, message.message_id)] = message.text

    # Создаём кнопки для админов
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("Посмотреть автора", callback_data=f"who_{message.message_id}_{user.id}"),
        InlineKeyboardButton("Ответить", callback_data=f"reply_{message.message_id}_{user.id}")
    )

    # Пересылаем сообщение администраторам
    for admin_id in ADMIN_IDS:
        if message.content_type == "text":
            sent_admin_msg = await bot.send_message(
                admin_id,
                f"🩷 У тебя новое сообщение!\n\n{message.text}\n\n↩️ Свайпни для ответа.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=kb
            )
        else: 
            if message.content_type == "photo": 
                file_id = message.photo[-1].file_id
                sent_msg = await bot.send_photo( 
                    chat_id=admin_id,
                    photo=file_id,
                    caption=message.caption,
                    parse_mode=ParseMode.MARKDOWN if message.caption else None,
                    reply_markup=kb 
                ) 
                anon_messages[(user.id, message.message_id)] = message 
            elif message.content_type == "video":
                file_id = message.video.file_id
                sent_msg = await bot.send_video( 
                    chat_id=admin_id,
                    video=file_id,
                    caption=message.caption,
                    parse_mode=ParseMode.MARKDOWN if message.caption else None,
                    reply_markup=kb 
                ) 
                anon_messages[(user.id, message.message_id)] = message 
            elif message.content_type == "sticker":
                file_id = message.sticker.file_id
                sent_msg = await bot.send_sticker(
                   chat_id=admin_id,
                   sticker=file_id,
                   reply_markup=kb 
                ) 
                anon_messages[(user.id, message.message_id)] = message 
            elif message.content_type == "audio":
                file_id = message.audio.file_id
                sent_msg = await bot.send_audio(
                  chat_id=admin_id,
                  audio=file_id,
                  caption=message.caption,
                  reply_markup=kb 
                ) 
                anon_messages[(user.id, message.message_id)] = message 
            elif message.content_type == "document":
                file_id = message.document.file_id
                sent_msg = await bot.send_document(
                  chat_id=admin_id,
                  document=file_id,
                  caption=message.caption,
                  reply_markup=kb 
                ) 
                anon_messages[(user.id, message.message_id)] = message 
            elif message.content_type == "animation":
                file_id = message.animation.file_id
                sent_msg = await bot.send_animation(
                  chat_id=admin_id,
                  animation=file_id,
                  caption=message.caption,
                  reply_markup=kb 
                ) 
                anon_messages[(user.id, message.message_id)] = message 


    if message.content_type != "text" and 'sent_admin_msg' in locals():
        admin_msg_to_user[sent_admin_msg.message_id] = user.id

    # Кнопки для пользователя
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        InlineKeyboardButton("✍️ Написать ещё", callback_data="send_again"),
        InlineKeyboardButton("🗑 Удалить сообщение", callback_data="delete_message")
    )

    # Ответ пользователю
    await bot.send_message(user.id, "Сообщение отправлено, ожидайте ответ!", reply_markup=keyboard)
    




    
# Обработка для написать ещё и удалить 

@dp.callback_query_handler(Text(equals="send_again"))
async def send_again_handler(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer("🚀 Здесь можно отправить анонимное сообщение человеку, который опубликовал эту ссылку\n"
"🖊 Напишите сюда всё, что хотите ему передать, и через несколько секунд он получит ваше сообщение, но не будет знать от кого\n"
"Отправить можно фото, видео, 💬 текст, 🔊 голосовые, 📷 видеосообщения (кружки), а также ✨ стикеры")

@dp.callback_query_handler(Text(equals="delete_message"))
async def delete_message_handler(callback: CallbackQuery):
    await callback.answer("Сообщение удалено 🗑", show_alert=True)
    await callback.message.delete()







@dp.callback_query_handler(Text(startswith="who_"))
async def callback_who(callback: CallbackQuery):
    _, msg_id, user_id = callback.data.split("_")
    user_id = int(user_id)

    try:
        user = await bot.get_chat(user_id)
        text = (f"🕵️‍♂️ Автор сообщения:\n"
                f" Имя: {user.full_name}\n"
                f" ID: {user_id}\n"
                f" Username: @{user.username if user.username else 'нет'}")
    except Exception:
        text = "❗️ Не удалось получить информацию об авторе."

    # Вместо alert отправляем сообщение
    await bot.send_message(callback.from_user.id, text)
    

@dp.callback_query_handler(Text(startswith="reply_"))
async def callback_reply(callback: CallbackQuery):
    _, msg_id, user_id = callback.data.split("_")
    user_id = int(user_id)
    admin_id = callback.from_user.id

    original_text = anon_messages.get((user_id, int(msg_id)), "Текст недоступен")

    admin_reply_state[admin_id] = user_id
    admin_reply_context[admin_id] = (user_id, int(msg_id), original_text)

    # Сообщение в чат вместо alert
    await bot.send_message(admin_id, 
        "✍️ Вы вошли в режим ответа пользователю {0}.\n"
        "\n"
        "📝Оригинальное сообщение:\n{1}".format(user_id, original_text)
    )
    await callback.answer()

@dp.callback_query_handler(Text(equals="send_again"))
async def callback_send_again(callback: CallbackQuery):
    admin_id = callback.from_user.id
    if admin_id in admin_reply_state:
        # Сообщение в чат вместо alert
        await bot.send_message(admin_id, "Напишите новый ответ.")
    else:
        await bot.send_message(admin_id, "Вы не в режиме ответа.")
    await callback.answer()

if __name__ == "__main__":
    executor.start_polling(dp)

