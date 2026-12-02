"""Проверки прав доступа, используемые во view-функциях и шаблонах."""
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def roles_required(*roles: str):
    """Декоратор: действие доступно только указанным системным ролям."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not current_user.has_role(*roles):
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def is_project_manager(user, project) -> bool:
    return project is not None and project.manager_id == user.id


def owns_asset(user, asset) -> bool:
    """Является ли пользователь владельцем набора данных (или администратором)."""
    if user.has_role("admin"):
        return True
    if asset is None:
        return False
    if user.has_role("owner") and is_project_manager(user, asset.project):
        return True
    return any(
        a.user_id == user.id
        for a in asset.active_assignments
        if a.responsibility_role == "owner"
    )


def stewards_asset(user, asset) -> bool:
    if user.has_role("admin"):
        return True
    if asset is None:
        return False
    return any(
        a.user_id == user.id
        for a in asset.active_assignments
        if a.responsibility_role == "steward"
    )


def can_edit_asset(user, asset) -> bool:
    """Метаданные набора данных редактируют владелец и куратор."""
    return owns_asset(user, asset) or stewards_asset(user, asset)


def can_manage_asset_roles(user, asset) -> bool:
    """Назначать и подтверждать ответственных может владелец набора."""
    return user.has_role("admin") or owns_asset(user, asset)
