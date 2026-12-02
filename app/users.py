"""Администрирование учётных записей."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .audit import log_action
from .extensions import db
from .forms import UserForm
from .models import User
from .permissions import roles_required

bp = Blueprint("users", __name__, url_prefix="/users")


@bp.route("/")
@roles_required("admin")
def list_users():
    users = User.query.order_by(User.full_name).all()
    return render_template("users/list.html", users=users)


@bp.route("/new", methods=["GET", "POST"])
@roles_required("admin")
def create():
    form = UserForm()
    if form.validate_on_submit():
        login = form.login.data.strip()
        if User.query.filter_by(login=login).first():
            flash("Пользователь с таким логином уже существует.", "danger")
        elif not form.password.data:
            flash("Для новой учётной записи задайте пароль (не менее 6 символов).", "danger")
        else:
            user = User(
                full_name=form.full_name.data.strip(),
                login=login,
                system_role=form.system_role.data,
                is_active=form.is_active.data,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()
            log_action(
                current_user,
                "users",
                user.id,
                "создание",
                f"Создана учётная запись {user.login} ({user.role_label})",
            )
            db.session.commit()
            flash("Учётная запись создана.", "success")
            return redirect(url_for("users.list_users"))

    return render_template(
        "users/form.html", form=form, title="Новая учётная запись", user=None
    )


@bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def edit(user_id):
    user = db.get_or_404(User, user_id)
    form = UserForm(obj=user)
    if form.validate_on_submit():
        login = form.login.data.strip()
        duplicate = User.query.filter(User.login == login, User.id != user.id).first()
        if duplicate:
            flash("Пользователь с таким логином уже существует.", "danger")
        else:
            user.full_name = form.full_name.data.strip()
            user.login = login
            user.system_role = form.system_role.data
            user.is_active = form.is_active.data
            if form.password.data:
                user.set_password(form.password.data)
            log_action(
                current_user,
                "users",
                user.id,
                "изменение",
                f"Изменена учётная запись {user.login} ({user.role_label})",
            )
            db.session.commit()
            flash("Изменения сохранены.", "success")
            return redirect(url_for("users.list_users"))

    return render_template(
        "users/form.html", form=form, title=f"Учётная запись {user.login}", user=user
    )


@bp.post("/<int:user_id>/toggle")
@roles_required("admin")
def toggle(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("Нельзя отключить собственную учётную запись.", "warning")
    else:
        user.is_active = not user.is_active
        log_action(
            current_user,
            "users",
            user.id,
            "деактивация" if not user.is_active else "изменение",
            f"Учётная запись {user.login} "
            f"{'отключена' if not user.is_active else 'включена'}",
        )
        db.session.commit()
        flash("Статус учётной записи изменён.", "success")
    return redirect(url_for("users.list_users"))
