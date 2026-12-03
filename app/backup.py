"""Полное и инкрементальное резервное копирование данных приложения.

Копия — JSON-файл с содержимым всех таблиц. Полная копия хранит все строки,
инкрементальная — только добавленные/изменённые строки и первичные ключи
удалённых относительно предыдущей копии. Целостность проверяется по SHA-256.
Восстановление собирает цепочку «полная копия + инкременты» до выбранной точки.
"""
import hashlib
import json
import os
from datetime import date, datetime

from flask import current_app

from .crypto import decrypt_bytes, encrypt_bytes
from .extensions import db


def _dir() -> str:
    path = current_app.config["BACKUP_DIR"]
    os.makedirs(path, exist_ok=True)
    return path


def _index_path() -> str:
    return os.path.join(_dir(), "index.json")


def list_backups() -> list:
    if not os.path.exists(_index_path()):
        return []
    with open(_index_path(), encoding="utf-8") as fh:
        return json.load(fh)


def _save_index(items: list) -> None:
    with open(_index_path(), "w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=2)


def _enc(value):
    if isinstance(value, datetime):
        return {"__t": "dt", "v": value.isoformat()}
    if isinstance(value, date):
        return {"__t": "d", "v": value.isoformat()}
    return value


def _dec(value):
    if isinstance(value, dict) and "__t" in value:
        return (
            datetime.fromisoformat(value["v"])
            if value["__t"] == "dt"
            else date.fromisoformat(value["v"])
        )
    return value


def _snapshot() -> dict:
    """Текущее состояние: {таблица: {pk: {поле: значение}}}."""
    state = {}
    for table in db.metadata.sorted_tables:
        pk = table.primary_key.columns.values()[0].name
        rows = db.session.execute(table.select()).mappings().all()
        state[table.name] = {
            str(r[pk]): {k: _enc(v) for k, v in r.items()} for r in rows
        }
    return state


def _chain(backup_id: str) -> list:
    items = {b["id"]: b for b in list_backups()}
    chain, cur = [], items.get(backup_id)
    while cur:
        chain.append(cur)
        cur = items.get(cur["parent"]) if cur["parent"] else None
    return list(reversed(chain))


def _load(item: dict) -> dict:
    with open(os.path.join(_dir(), item["file"]), "rb") as fh:
        return json.loads(decrypt_bytes(fh.read()).decode("utf-8"))


def _apply(state: dict, payload: dict) -> dict:
    for table, part in payload["tables"].items():
        rows = state.setdefault(table, {})
        rows.update(part["upsert"])
        for pk in part["delete"]:
            rows.pop(pk, None)
    return state


def _state_of(backup_id: str) -> dict:
    state = {}
    for item in _chain(backup_id):
        _apply(state, _load(item))
    return state


def create_backup(kind: str) -> dict:
    """kind: 'full' или 'incremental' (без предыдущей копии создаётся полная)."""
    items = list_backups()
    parent = items[-1]["id"] if items and kind == "incremental" else None
    current = _snapshot()
    previous = _state_of(parent) if parent else {}
    tables = {}
    for name, rows in current.items():
        old = previous.get(name, {})
        tables[name] = {
            "upsert": {pk: r for pk, r in rows.items() if old.get(pk) != r},
            "delete": [pk for pk in old if pk not in rows],
        }
    stamp = datetime.now()
    backup_id = stamp.strftime("%Y%m%d_%H%M%S_%f")
    kind_real = "incremental" if parent else "full"
    payload = {"kind": kind_real, "created_at": stamp.isoformat(), "parent": parent, "tables": tables}
    # Копия шифруется целиком: в файле нет открытых данных.
    data = encrypt_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    filename = f"{backup_id}_{kind_real}.json"
    with open(os.path.join(_dir(), filename), "wb") as fh:
        fh.write(data)
    item = {
        "id": backup_id,
        "kind": kind_real,
        "parent": parent,
        "file": filename,
        "created_at": stamp.isoformat(timespec="seconds"),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "rows": sum(len(t["upsert"]) for t in tables.values()),
    }
    items.append(item)
    _save_index(items)
    return item


def verify_backup(backup_id: str) -> bool:
    """Проверяет контрольные суммы всей цепочки копий."""
    chain = _chain(backup_id)
    if not chain:
        return False
    for item in chain:
        path = os.path.join(_dir(), item["file"])
        if not os.path.exists(path):
            return False
        with open(path, "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() != item["sha256"]:
                return False
    return True


def restore_backup(backup_id: str) -> int:
    """Заменяет данные приложения состоянием из копии. Возвращает число строк."""
    if not verify_backup(backup_id):
        raise ValueError("Копия повреждена или не найдена")
    state = _state_of(backup_id)
    tables = db.metadata.sorted_tables
    for table in reversed(tables):
        db.session.execute(table.delete())
    total = 0
    for table in tables:
        rows = [{k: _dec(v) for k, v in r.items()} for r in state.get(table.name, {}).values()]
        if rows:
            db.session.execute(table.insert(), rows)
            total += len(rows)
    db.session.commit()
    return total
