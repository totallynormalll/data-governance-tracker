"""Запись событий в журнал действий."""
from . import docstore
from .extensions import db
from .models import AuditLog


def log_action(user, entity_type: str, entity_id, action: str, details: str = "") -> AuditLog:
    """Добавляет запись в журнал. Фиксация выполняется вместе с транзакцией вызывающего кода."""
    entry = AuditLog(
        user_id=user.id
        if user is not None and getattr(user, "is_authenticated", False)
        else None,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        details=details,
    )
    db.session.add(entry)
    docstore.write_event(
        {
            "user_id": entry.user_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "details": details,
        }
    )
    return entry
