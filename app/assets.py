"""Реестр наборов данных."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .audit import log_action
from .constants import (
    CLASSIFICATIONS,
    LIFECYCLE_STATUSES,
    QUALITY_STATUSES,
)
from .extensions import db
from .forms import AssetForm
from .models import AuditLog, DataAsset, Project
from .permissions import can_edit_asset, can_manage_asset_roles, roles_required

bp = Blueprint("assets", __name__, url_prefix="/assets")


def _project_choices():
    projects = Project.query.order_by(Project.name).all()
    return [(p.id, p.name) for p in projects]


@bp.route("/")
@login_required
def list_assets():
    project_id = request.args.get("project_id", type=int)
    classification = request.args.get("classification", "").strip()
    quality_status = request.args.get("quality_status", "").strip()
    lifecycle_status = request.args.get("lifecycle_status", "").strip()
    assigned = request.args.get("assigned", "").strip()
    q = request.args.get("q", "").strip()

    query = DataAsset.query
    if project_id:
        query = query.filter_by(project_id=project_id)
    if classification:
        query = query.filter_by(classification=classification)
    if quality_status:
        query = query.filter_by(quality_status=quality_status)
    if lifecycle_status:
        query = query.filter_by(lifecycle_status=lifecycle_status)
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            db.or_(DataAsset.name.ilike(pattern), DataAsset.description.ilike(pattern))
        )

    assets = query.order_by(DataAsset.name).all()
    if assigned == "owner":
        assets = [a for a in assets if not a.has_owner]
    elif assigned == "steward":
        assets = [a for a in assets if not a.has_steward]
    elif assigned == "none":
        assets = [a for a in assets if not a.has_owner or not a.has_steward]

    return render_template(
        "assets/list.html",
        assets=assets,
        projects=Project.query.order_by(Project.name).all(),
        classifications=CLASSIFICATIONS,
        quality_statuses=QUALITY_STATUSES,
        lifecycle_statuses=LIFECYCLE_STATUSES,
        filters={
            "project_id": project_id,
            "classification": classification,
            "quality_status": quality_status,
            "lifecycle_status": lifecycle_status,
            "assigned": assigned,
            "q": q,
        },
    )


@bp.route("/new", methods=["GET", "POST"])
@roles_required("admin", "owner")
def create():
    form = AssetForm()
    form.project_id.choices = _project_choices()
    if request.method == "GET":
        requested_project = request.args.get("project_id", type=int)
        if requested_project:
            form.project_id.data = requested_project

    if form.validate_on_submit():
        asset = DataAsset(
            project_id=form.project_id.data,
            name=form.name.data.strip(),
            description=form.description.data,
            classification=form.classification.data,
            source_system=form.source_system.data,
            quality_status=form.quality_status.data,
            lifecycle_status=form.lifecycle_status.data,
        )
        db.session.add(asset)
        db.session.flush()
        log_action(
            current_user,
            "data_assets",
            asset.id,
            "создание",
            f"Создан набор данных «{asset.name}»",
        )
        db.session.commit()
        flash("Набор данных создан. Назначьте ответственных.", "success")
        return redirect(url_for("assets.detail", asset_id=asset.id))

    return render_template(
        "form.html",
        form=form,
        title="Новый набор данных",
        cancel_url=url_for("assets.list_assets"),
    )


@bp.route("/<int:asset_id>")
@login_required
def detail(asset_id):
    asset = db.get_or_404(DataAsset, asset_id)
    history = (
        AuditLog.query.filter_by(entity_type="data_assets", entity_id=asset.id)
        .order_by(AuditLog.changed_at.desc())
        .limit(20)
        .all()
    )
    return render_template(
        "assets/detail.html",
        asset=asset,
        history=history,
        can_edit=can_edit_asset(current_user, asset),
        can_manage_roles=can_manage_asset_roles(current_user, asset),
    )


@bp.route("/<int:asset_id>/edit", methods=["GET", "POST"])
@login_required
def edit(asset_id):
    asset = db.get_or_404(DataAsset, asset_id)
    if not can_edit_asset(current_user, asset):
        abort(403)

    form = AssetForm(obj=asset)
    form.project_id.choices = _project_choices()
    if form.validate_on_submit():
        asset.project_id = form.project_id.data
        asset.name = form.name.data.strip()
        asset.description = form.description.data
        asset.classification = form.classification.data
        asset.source_system = form.source_system.data
        asset.quality_status = form.quality_status.data
        asset.lifecycle_status = form.lifecycle_status.data
        log_action(
            current_user,
            "data_assets",
            asset.id,
            "изменение",
            f"Изменены метаданные набора «{asset.name}»",
        )
        db.session.commit()
        flash("Изменения сохранены.", "success")
        return redirect(url_for("assets.detail", asset_id=asset.id))

    return render_template(
        "form.html",
        form=form,
        title=f"Редактирование набора «{asset.name}»",
        cancel_url=url_for("assets.detail", asset_id=asset.id),
    )


@bp.post("/<int:asset_id>/delete")
@roles_required("admin")
def delete(asset_id):
    asset = db.get_or_404(DataAsset, asset_id)
    name = asset.name
    log_action(current_user, "data_assets", asset.id, "удаление", f"Удалён набор «{name}»")
    db.session.delete(asset)
    db.session.commit()
    flash(f"Набор данных «{name}» удалён.", "info")
    return redirect(url_for("assets.list_assets"))
