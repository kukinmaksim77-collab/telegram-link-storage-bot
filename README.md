# Telegram Link Storage Bot 📦

Персональное хранилище в Telegram.

Бот для хранения:
- 🔗 Ссылок
- 📝 Заметок
- 💻 Кода / сниппетов
- 📁 Любых данных с тегами и категориями

## Возможности

| Команда | Описание |
|---------|----------|
| `/start` | Приветствие и список команд |
| `/add` | Добавить элемент (ссылка / заметка / код) |
| `/list` | Показать все сохранённое |
| `/search <запрос>` | Поиск по тегам и содержимому |
| `/tags` | Показать все теги |
| `/delete <id>` | Удалить запись по ID |
| `/export` | Экспорт всех данных в JSON |
| `/stats` | Статистика хранилища |
| `/help` | Справка |

### Быстрое добавление

Просто отправь ссылку боту — он автоматически предложит сохранить её.

Или используй:
```
/add link https://example.com тег1 тег2
/add note Текст заметки #тег
/add code python print("Hello") #пример
```

## Установка

1. Создай бота через [@BotFather](https://t.me/BotFather) и получи токен
2. Склонируй репозиторий:
```bash
git clone https://github.com/kukinmaksim77-collab/telegram-link-storage-bot.git
cd telegram-link-storage-bot
```
3. Установи зависимости:
```bash
pip install -r requirements.txt
```
4. Создай файл `.env`:
```bash
cp .env.example .env
```
5. Впиши в `.env` свой `BOT_TOKEN` и `ADMIN_ID` (tvoj Telegram ID можно узнать у @userinfobot)
6. Запусти:
```bash
python bot.py
```

## Структура

- `bot.py` — основной файл бота
- `database.py` — работа с SQLite
- `requirements.txt` — зависимости

Данные хранятся в файле `storage.db`.

## Лицензия

MIT
