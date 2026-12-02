"""Документное (нереляционное) хранилище событий аудита.

Если задана переменная окружения MONGODB_URI и установлен pymongo, события
записываются в коллекцию MongoDB. Иначе используется файл JSON Lines
(один документ на строку) — тот же документный формат без внешнего сервера.
"""
import json
import os
from datetime import datetime

from flask import current_app


def _mongo_collection():
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        return None
    try:
        from pymongo import MongoClient

        client = MongoClient(uri, serverSelectionTimeoutMS=1500)
        return client[os.environ.get("MONGODB_DB", "data_governance")]["audit_events"]
    except Exception:  # pragma: no cover - зависит от внешней среды
        return None


def write_event(event: dict) -> None:
    """Записывает событие; сбой хранилища не должен ломать основной сценарий."""
    event = {**event, "timestamp": datetime.now().isoformat(timespec="seconds")}
    try:
        collection = _mongo_collection()
        if collection is not None:  # pragma: no cover
            collection.insert_one(event)
            return
        path = current_app.config["DOC_STORE_PATH"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:  # pragma: no cover
        current_app.logger.exception("Не удалось записать событие в документное хранилище")


def read_events(limit: int = 50) -> list:
    path = current_app.config["DOC_STORE_PATH"]
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        lines = fh.readlines()[-limit:]
    return [json.loads(x) for x in reversed(lines)]
