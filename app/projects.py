"""Реестр проектов организации."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .audit import log_action
from .constants import PROJECT_STATUSES
from .extensions import db
from .forms import ProjectForm
from .models import Project, User
from .permissions import is_project_manager, roles_required

bp = Blueprint("projects", __name__, url_prefix="/projects")


def _manager_choices():
    users = User.query.filter_by(is_active=True).order_by(User.full_name).all()
    return [(0, "— не назначен —")] + [
        (u.id, f"{u.full_name} ({u.role_label})") for u in users
    ]


@bp.route("/")
@login_required
def list_projects():
    status = request.args.get("status", "").strip()
    q = request.args.get("q", "").strip()

    query = Project.query
    if status:
        query = query.filter_by(status=status)
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            db.or_(Project.name.ilike(pattern), Project.description.ilike(pattern))
        )

    projects = query.order_by(Project.name).all()
    return render_template(
        "projects/list.html",
        projects=projects,
        statuses=PROJECT_STATUSES,
        selected_status=status,
        q=q,
    )


@bp.route("/new", methods=["GET", "POST"])
@roles_required("admin", "owner")
def create():
    form = ProjectForm()
    form.manager_id.choices = _manager_choices()

    if form.validate_on_submit():
        project = Project(
            name=form.name.data.strip(),
            description=form.description.data,
            manager_id=form.manager_id.data or None,
            status=form.status.data,
        )
        db.session.add(project)
        db.session.flush()
        log_action(
            current_user,
            "projects",
            project.id,
            "создание",
            f"Создан проект «{project.name}»",
        )
        db.session.commit()
        flash("Проект создан.", "success")
        return redirect(url_for("projects.list_projects"))

    return render_template(
        "form.html",
        form=form,
        title="Новый проект",
        cancel_url=url_for("projects.list_projects"),
    )


@bp.route("/<int:project_id>")
@login_required
def detail(project_id):
    project = db.get_or_404(Project, project_id)
    return render_template("projects/detail.html", project=project)


@bp.route("/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
def edit(project_id):
    project = db.get_or_404(Project, project_id)
    if not (
        current_user.has_role("admin")
        or (current_user.has_role("owner") and is_project_manager(current_user, project))
    ):
        abort(403)

    form = ProjectForm(obj=project)
    form.manager_id.choices = _manager_choices()
    if form.validate_on_submit():
        project.name = form.name.data.strip()
        project.description = form.description.data
        project.manager_id = form.manager_id.data or None
        project.status = form.status.data
        log_action(
            current_user,
            "projects",
            project.id,
            "изменение",
            f"Изменён проект «{project.name}»",
        )
        db.session.commit()
        flash("Изменения сохранены.", "success")
        return redirect(url_for("projects.detail", project_id=project.id))

    return render_template(
        "form.html",
        form=form,
        title=f"Редактирование проекта «{project.name}»",
        cancel_url=url_for("projects.detail", project_id=project.id),
    )


@bp.post("/<int:project_id>/delete")
@roles_required("admin")
def delete(project_id):
    project = db.get_or_404(Project, project_id)
    name = project.name
    log_action(current_user, "projects", project.id, "удаление", f"Удалён проект «{name}»")
    db.session.delete(project)
    db.session.commit()
    flash(f"Проект «{name}» удалён вместе с наборами данных.", "info")
    return redirect(url_for("projects.list_projects"))
