# ЮЗАЧ · АльфаЧат МЧП

Дашборд по активности пользователей (MAU/MSG) мобильной чат-платформы.

## Источник данных
Google Sheets: https://docs.google.com/spreadsheets/d/1M_ZAEemw8HhnSJ5FoBagH52tXzxwO7XuXmXBWUDxg9w

Листы:
- `ЮЗАЧ клиент` — Клиент (ID) + Канал + месяцы (кол-во сообщений)
- `ЮЗАЧ менеджер` — Менеджер (логин) + Канал + месяцы

## Запуск локально
```
pip install -r requirements.txt
streamlit run app.py
```

## Деплой
Streamlit Cloud → New app → указать этот репо → `app.py`
