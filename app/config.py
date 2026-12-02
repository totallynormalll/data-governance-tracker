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
