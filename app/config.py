"""Конфигурация приложения."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config:
    """Базовые настройки. Для учебного проекта секрет задаётся переменной окружения."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "kursovaya-data-governance-secret")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(BASE_DIR, "instance", "data_governance.sqlite"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_TIME_LIMIT = None
    ITEMS_PER_PAGE = 50
    # Корневой каталог, внутри которого разрешено сканирование источника данных.
    SCAN_ROOT = os.environ.get("SCAN_ROOT", os.path.join(BASE_DIR, "sample_data"))
    # Данные страницы «Об авторе» (заполните свои).
    AUTHOR = {
        "name": "Чернышова Анастасия Николаевна",
        "group": "ИД23-3, Финансовый университет при Правительстве РФ",
        "supervisor": "Эбрахим Али, старший преподаватель",
        "contacts": "e-mail: УКАЖИТЕ_ПОЧТУ; Telegram: УКАЖИТЕ_НИК",
        "experience": "Python, Flask, SQLAlchemy, SQLite/PostgreSQL, Bootstrap, Chart.js — УКАЖИТЕ_СВОЙ_ОПЫТ",
        "started": "29.09.2026 (закрепление темы распоряжением № 0196/р-у)",
        "finished": "11.12.2026 (плановое завершение разработки)",
    }
