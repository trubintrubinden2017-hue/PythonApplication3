import sqlite3
import threading
import telebot
from telebot import types

# Вставьте ваш токен здесь
TOKEN = '8588766019:AAFApiBch5_1QQVnq7Vj4XEd5lb0xb-iFqA'
bot = telebot.TeleBot(TOKEN)

# Блокировка для потокобезопасности SQLite
db_lock = threading.Lock()

# База данных для избранного
class SimpleDatabase:
    def __init__(self):
        with db_lock:
            self.conn = sqlite3.connect('simple_favorites.db', check_same_thread=False)
            cursor = self.conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS favorites 
                (user_id INTEGER, game_id TEXT, PRIMARY KEY (user_id, game_id))
            ''')
            self.conn.commit()
    
    def toggle_favorite(self, user_id, game_id):
        with db_lock:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM favorites WHERE user_id=? AND game_id=?", 
                          (user_id, game_id))
            if cursor.fetchone():
                cursor.execute("DELETE FROM favorites WHERE user_id=? AND game_id=?", 
                              (user_id, game_id))
                action = "removed"
            else:
                cursor.execute("INSERT INTO favorites VALUES (?, ?)", 
                              (user_id, game_id))
                action = "added"
            self.conn.commit()
            return action
    
    def get_favorites(self, user_id):
        with db_lock:
            cursor = self.conn.cursor()
            cursor.execute("SELECT game_id FROM favorites WHERE user_id=?", (user_id,))
            return [row[0] for row in cursor.fetchall()]

db = SimpleDatabase()

# Данные об играх
GAMES = {
    'gta5': {
        'name': 'GTA 5',
        'year': 2013,
        'dev': 'Rockstar Games',
        'desc': 'Открытый мир экшн-игра в городе Лос-Сантос. Три главных героя, криминальный сюжет, множество активностей.',
        'genre': 'Экшн',
        'platforms': 'PC, PS4, PS5, Xbox'
    },
    'cyberpunk': {
        'name': 'Cyberpunk 2077',
        'year': 2020,
        'dev': 'CD Projekt Red',
        'desc': 'RPG в антиутопичном будущем. Город Найт-Сити, кибернетические импланты, нелинейный сюжет.',
        'genre': 'RPG',
        'platforms': 'PC, PS4, PS5, Xbox'
    },
    'rdr2': {
        'name': 'Red Dead Redemption 2',
        'year': 2018,
        'dev': 'Rockstar Games',
        'desc': 'Вестерн-приключение на Диком Западе. История банды Ван дер Линде, реалистичный открытый мир.',
        'genre': 'Приключения',
        'platforms': 'PC, PS4, Xbox One'
    }
}

# Главное меню
@bot.message_handler(commands=['start'])
def start(message):
    try:
        user = message.from_user.first_name
        text = f"Привет, {user}!\n\nЭто бот с информацией о играх.\n\nКоманды:\n/games - список игр\n/fav - избранное\n/help - помощь"
        
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        btn1 = types.KeyboardButton('Список игр')
        btn2 = types.KeyboardButton('Мое избранное')
        btn3 = types.KeyboardButton('Помощь')
        markup.add(btn1, btn2, btn3)
        
        bot.send_message(message.chat.id, text, reply_markup=markup)
    except Exception as e:
        print(f"Ошибка в start: {e}")
        bot.send_message(message.chat.id, "Произошла ошибка. Попробуйте снова.")

@bot.message_handler(commands=['help'])
def help_cmd(message):
    try:
        text = "Доступные команды:\n\n"
        text += "/start - начать работу\n"
        text += "/games - показать все игры\n"
        text += "/fav - показать избранные игры\n"
        text += "/help - эта справка\n\n"
        text += "Или используйте кнопки внизу экрана."
        bot.send_message(message.chat.id, text)
    except Exception as e:
        print(f"Ошибка в help: {e}")

@bot.message_handler(commands=['games'])
def show_games(message):
    try:
        markup = types.InlineKeyboardMarkup(row_width=1)
        for game_id, game in GAMES.items():
            markup.add(types.InlineKeyboardButton(
                f"{game['name']} ({game['year']})",
                callback_data=f"info_{game_id}"
            ))
        bot.send_message(message.chat.id, "Выберите игру:", reply_markup=markup)
    except Exception as e:
        print(f"Ошибка в show_games: {e}")
        bot.send_message(message.chat.id, "Ошибка при загрузке списка игр")

@bot.message_handler(commands=['fav'])
def show_favorites(message):
    try:
        user_id = message.from_user.id
        favorites = db.get_favorites(user_id)
        
        if not favorites:
            bot.send_message(message.chat.id, "У вас нет избранных игр.")
            return
        
        text = "Ваши избранные игры:\n"
        for game_id in favorites:
            game = GAMES.get(game_id)
            if game:
                text += f"\n- {game['name']}"
        
        bot.send_message(message.chat.id, text)
    except Exception as e:
        print(f"Ошибка в show_favorites: {e}")
        bot.send_message(message.chat.id, "Ошибка при загрузке избранного")

# Обработчик текстовых сообщений с кнопок
@bot.message_handler(content_types=['text'])
def handle_text(message):
    try:
        if message.text == 'Список игр':
            show_games(message)
        elif message.text == 'Мое избранное':
            show_favorites(message)
        elif message.text == 'Помощь':
            help_cmd(message)
        else:
            bot.send_message(message.chat.id, "Используйте кнопки или команды.")
    except Exception as e:
        print(f"Ошибка в handle_text: {e}")

# Обработчик inline кнопок
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    try:
        if call.data.startswith("info_"):
            game_id = call.data.split("_")[1]
            show_game_info(call.message, game_id, call.from_user.id)
        elif call.data.startswith("fav_"):
            game_id = call.data.split("_")[1]
            toggle_favorite(call, game_id)
        elif call.data == "back_to_list":
            back_to_list(call)
    except Exception as e:
        print(f"Ошибка в handle_callback: {e}")
        try:
            bot.answer_callback_query(call.id, "Ошибка при обработке запроса")
        except:
            pass

def show_game_info(message, game_id, user_id=None):
    try:
        if user_id is None:
            user_id = message.from_user.id
            
        game = GAMES.get(game_id)
        if not game:
            bot.edit_message_text("Игра не найдена", 
                                 message.chat.id, 
                                 message.message_id)
            return
        
        favorites = db.get_favorites(user_id)
        
        text = f"Название: {game['name']}\n"
        text += f"Год: {game['year']}\n"
        text += f"Разработчик: {game['dev']}\n"
        text += f"Жанр: {game['genre']}\n"
        text += f"Платформы: {game['platforms']}\n\n"
        text += f"Описание:\n{game['desc']}\n\n"
        text += f"ID: {game_id}"
        
        markup = types.InlineKeyboardMarkup()
        
        # Кнопка избранного
        if game_id in favorites:
            markup.add(types.InlineKeyboardButton(
                "Убрать из избранного",
                callback_data=f"fav_{game_id}"
            ))
        else:
            markup.add(types.InlineKeyboardButton(
                "Добавить в избранное",
                callback_data=f"fav_{game_id}"
            ))
        
        # Кнопка назад
        markup.add(types.InlineKeyboardButton("Назад к списку", callback_data="back_to_list"))
        
        bot.edit_message_text(
            text,
            message.chat.id,
            message.message_id,
            reply_markup=markup
        )
    except Exception as e:
        print(f"Ошибка в show_game_info: {e}")
        try:
            bot.answer_callback_query(message.id, "Ошибка при загрузке информации")
        except:
            pass

def toggle_favorite(call, game_id):
    try:
        user_id = call.from_user.id
        action = db.toggle_favorite(user_id, game_id)
        game = GAMES.get(game_id)
        game_name = game['name'] if game else "Игра"
        
        if action == "added":
            bot.answer_callback_query(call.id, f"{game_name} добавлена в избранное")
        else:
            bot.answer_callback_query(call.id, f"{game_name} удалена из избранного")
        
        # Обновляем сообщение
        show_game_info(call.message, game_id, user_id)
    except Exception as e:
        print(f"Ошибка в toggle_favorite: {e}")
        bot.answer_callback_query(call.id, "Ошибка при обновлении избранного")

def back_to_list(call):
    try:
        markup = types.InlineKeyboardMarkup(row_width=1)
        for game_id, game in GAMES.items():
            markup.add(types.InlineKeyboardButton(
                f"{game['name']} ({game['year']})",
                callback_data=f"info_{game_id}"
            ))
        
        bot.edit_message_text(
            "Выберите игру:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=markup
        )
    except Exception as e:
        print(f"Ошибка в back_to_list: {e}")
        bot.answer_callback_query(call.id, "Ошибка при возврате к списку")

# Запуск бота
print("Бот запущен. Нажмите Ctrl+C для остановки.")
try:
    bot.polling(none_stop=True)
except KeyboardInterrupt:
    print("\nБот остановлен")
except Exception as e:
    print(f"Ошибка при запуске бота: {e}")