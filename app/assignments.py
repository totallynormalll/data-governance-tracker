"""Назначение ответственных и подтверждение назначений."""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .audit import log_action
from .extensions import db
from .forms import AssignmentForm
from .models import DataAsset, ResponsibilityAssignment, User
from .permissions import can_manage_asset_roles, is_project_manager

bp = Blueprint("assignments", __name__)


def _allowed_users(role: str):
    return (
        User.query.filter_by(is_active=True, system_role=role)
        .order_by(User.full_name)
        .all()
    )


@bp.route("/assets/<int:asset_id>/assignments/new", methods=["GET", "POST"])
@login_required
def create(asset_id):
    asset = db.get_or_404(DataAsset, asset_id)
    if not can_manage_asset_roles(current_user, asset):
        abort(403)

    form = AssignmentForm()
    if request.method == "GET":
        role = request.args.get("role", "steward")
        form.responsibility_role.data = role if role in ("owner", "steward") else "steward"
        form.start_date.data = date.today()

    role = form.responsibility_role.data or "steward"
    form.user_id.choices = [
        (u.id, u.full_name) for u in _allowed_users(role)
    ]

    if form.validate_on_submit():
        role = form.responsibility_role.data
        target = db.session.get(User, form.user_id.data)
        if target is None or target.system_role != role:
            flash(
                "Выбранный сотрудник не имеет соответствующей системной роли. "
                "Роль пользователя назначается администратором.",
                "danger",
            )
            return render_template(
                "assignments/form.html", form=form, asset=asset,
                cancel_url=url_for("assets.detail", asset_id=asset.id)
            )

        if role == "owner" and not (
            current_user.has_role("admin")
            or (
                current_user.has_role("owner")
                and is_project_manager(current_user, asset.project)
            )
        ):
            flash(
                "Назначение Data Owner согласует администратор или руководитель проекта.",
                "warning",
            )
            return render_template(
                "assignments/form.html", form=form, asset=asset,
                cancel_url=url_for("assets.detail", asset_id=asset.id)
            )

        if form.end_date.data and form.end_date.data < form.start_date.data:
            flash("Дата окончания не может быть раньше даты начала.", "danger")
            return render_template(
                "assignments/form.html", form=form, asset=asset,
                cancel_url=url_for("assets.detail", asset_id=asset.id)
            )

        existing = [
            a
            for a in asset.active_assignments
            if a.responsibility_role == role and a.user_id == target.id
        ]
        if existing:
            flash("У этого сотрудника уже есть действующее назначение на данную роль.", "warning")
            return render_template(
                "assignments/form.html", form=form, asset=asset,
                cancel_url=url_for("assets.detail", asset_id=asset.id)
            )

        if role == "owner":
            current_owners = [
                a
                for a in asset.active_assignments
                if a.responsibility_role == "owner" and a.user_id != target.id
            ]
            if current_owners:
                flash(
                    "У набора уже есть действующий Data Owner. "
                    "Сначала завершите текущее назначение.",
                    "warning",
                )
                return render_template(
                    "assignments/form.html", form=form, asset=asset,
                cancel_url=url_for("assets.detail", asset_id=asset.id)
                )

        assignment = ResponsibilityAssignment(
            data_asset_id=asset.id,
            user_id=target.id,
            responsibility_role=role,
            start_date=form.start_date.data,
            end_date=form.end_date.data,
            status="active" if role == "owner" else "draft",
            approved_by=current_user.id if role == "owner" else None,
        )
        db.session.add(assignment)
        db.session.flush()
        log_action(
            current_user,
            "responsibility_assignments",
            assignment.id,
            "назначение",
            f"{target.full_name} назначен(а) на роль {assignment.role_label} "
            f"по набору «{asset.name}» ({assignment.status_label})",
        )
        db.session.commit()
        flash(
            "Data Owner назначен." if role == "owner"
            else "Назначение Data Steward создано и ожидает подтверждения владельцем.",
            "success",
        )
        return redirect(url_for("assets.detail", asset_id=asset.id))

    return render_template("assignments/form.html", form=form, asset=asset,
                cancel_url=url_for("assets.detail", asset_id=asset.id))


@bp.post("/assignments/<int:assignment_id>/approve")
@login_required
def approve(assignment_id):
    assignment = db.get_or_404(ResponsibilityAssignment, assignment_id)
    asset = assignment.data_asset
    if not can_manage_asset_roles(current_user, asset):
        abort(403)
    if assignment.status != "draft":
        flash("Подтвердить можно только назначение в статусе «Черновик».", "warning")
        return redirect(url_for("assets.detail", asset_id=asset.id))

    assignment.status = "active"
    assignment.approved_by = current_user.id
    if assignment.start_date is None:
        assignment.start_date = date.today()
    log_action(
        current_user,
        "responsibility_assignments",
        assignment.id,
        "согласование",
        f"Подтверждено назначение {assignment.user.full_name} "
        f"({assignment.role_label}) по набору «{asset.name}»",
    )
    db.session.commit()
    flash("Назначение подтверждено.", "success")
    return redirect(url_for("assets.detail", asset_id=asset.id))


@bp.post("/assignments/<int:assignment_id>/finish")
@login_required
def finish(assignment_id):
    assignment = db.get_or_404(ResponsibilityAssignment, assignment_id)
    asset = assignment.data_asset
    if not (
        can_manage_asset_roles(current_user, asset)
        or assignment.user_id == current_user.id
    ):
        abort(403)
    if assignment.status == "finished":
        flash("Назначение уже завершено.", "info")
        return redirect(url_for("assets.detail", asset_id=asset.id))

    assignment.status = "finished"
    assignment.end_date = date.today()
    log_action(
        current_user,
        "responsibility_assignments",
        assignment.id,
        "завершение",
        f"Завершено назначение {assignment.user.full_name} "
        f"({assignment.role_label}) по набору «{asset.name}»",
    )
    db.session.commit()
    flash("Назначение завершено.", "info")
    return redirect(url_for("assets.detail", asset_id=asset.id))
