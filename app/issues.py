"""Проблемы качества данных и их жизненный цикл."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .audit import log_action
from .constants import ISSUE_STATUS_LABELS, SEVERITIES, SEVERITY_ORDER
from .extensions import db
from .forms import IssueForm
from .models import AuditLog, DataAsset, DataIssue, Project, User
from .permissions import can_edit_asset

bp = Blueprint("issues", __name__, url_prefix="/issues")


def _responsible_choices():
    users = User.query.filter_by(is_active=True).order_by(User.full_name).all()
    return [(0, "— не назначен —")] + [
        (u.id, f"{u.full_name} ({u.role_label})") for u in users
    ]


@bp.route("/")
@login_required
def list_issues():
    status = request.args.get("status", "").strip()
    severity = request.args.get("severity", "").strip()
    project_id = request.args.get("project_id", type=int)
    asset_id = request.args.get("asset_id", type=int)
    overdue = request.args.get("overdue", "") == "1"
    q = request.args.get("q", "").strip()

    query = DataIssue.query
    if status:
        query = query.filter_by(status=status)
    if severity:
        query = query.filter_by(severity=severity)
    if asset_id:
        query = query.filter_by(data_asset_id=asset_id)
    if project_id:
        query = query.join(DataAsset).filter(DataAsset.project_id == project_id)
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            db.or_(DataIssue.title.ilike(pattern), DataIssue.description.ilike(pattern))
        )

    issues = query.order_by(DataIssue.created_at.desc()).all()
    if overdue:
        issues = [i for i in issues if i.is_overdue]
    issues = sorted(
        issues,
        key=lambda i: (i.status == "closed", -SEVERITY_ORDER.get(i.severity, 0)),
    )

    return render_template(
        "issues/list.html",
        issues=issues,
        statuses=ISSUE_STATUS_LABELS,
        severities=SEVERITIES,
        projects=Project.query.order_by(Project.name).all(),
        filters={
            "status": status,
            "severity": severity,
            "project_id": project_id,
            "asset_id": asset_id,
            "overdue": overdue,
            "q": q,
        },
    )


@bp.route("/asset/<int:asset_id>/new", methods=["GET", "POST"])
@login_required
def create(asset_id):
    asset = db.get_or_404(DataAsset, asset_id)
    if not can_edit_asset(current_user, asset):
        abort(403)

    form = IssueForm()
    form.responsible_user_id.choices = _responsible_choices()
    if form.validate_on_submit():
        issue = DataIssue(
            data_asset_id=asset.id,
            title=form.title.data.strip(),
            description=form.description.data,
            severity=form.severity.data,
            status="new",
            reported_by=current_user.id,
            responsible_user_id=form.responsible_user_id.data or None,
            due_date=form.due_date.data,
        )
        db.session.add(issue)
        db.session.flush()
        log_action(
            current_user,
            "data_issues",
            issue.id,
            "создание",
            f"Зарегистрирована проблема «{issue.title}» "
            f"({issue.severity}) по набору «{asset.name}»",
        )
        db.session.commit()
        flash("Проблема зарегистрирована.", "success")
        return redirect(url_for("issues.detail", issue_id=issue.id))

    return render_template(
        "issues/form.html",
        form=form,
        asset=asset,
        issue=None,
        cancel_url=url_for("assets.detail", asset_id=asset.id),
    )


@bp.route("/<int:issue_id>")
@login_required
def detail(issue_id):
    issue = db.get_or_404(DataIssue, issue_id)
    history = (
        AuditLog.query.filter_by(entity_type="data_issues", entity_id=issue.id)
        .order_by(AuditLog.changed_at.desc())
        .all()
    )
    return render_template(
        "issues/detail.html",
        issue=issue,
        history=history,
        can_edit=can_edit_asset(current_user, issue.data_asset)
        or issue.responsible_user_id == current_user.id,
        statuses=ISSUE_STATUS_LABELS,
    )


@bp.route("/<int:issue_id>/edit", methods=["GET", "POST"])
@login_required
def edit(issue_id):
    issue = db.get_or_404(DataIssue, issue_id)
    if not can_edit_asset(current_user, issue.data_asset):
        abort(403)

    form = IssueForm(obj=issue)
    form.responsible_user_id.choices = _responsible_choices()
    if form.validate_on_submit():
        issue.title = form.title.data.strip()
        issue.description = form.description.data
        issue.severity = form.severity.data
        issue.responsible_user_id = form.responsible_user_id.data or None
        issue.due_date = form.due_date.data
        log_action(
            current_user,
            "data_issues",
            issue.id,
            "изменение",
            f"Изменена проблема «{issue.title}»",
        )
        db.session.commit()
        flash("Проблема обновлена.", "success")
        return redirect(url_for("issues.detail", issue_id=issue.id))

    return render_template(
        "issues/form.html",
        form=form,
        asset=issue.data_asset,
        issue=issue,
        cancel_url=url_for("issues.detail", issue_id=issue.id),
    )


@bp.post("/<int:issue_id>/status")
@login_required
def change_status(issue_id):
    issue = db.get_or_404(DataIssue, issue_id)
    if not (
        can_edit_asset(current_user, issue.data_asset)
        or issue.responsible_user_id == current_user.id
    ):
        abort(403)

    new_status = request.form.get("status", "")
    if new_status not in ISSUE_STATUS_LABELS:
        abort(400)

    old_label = issue.status_label
    issue.status = new_status
    log_action(
        current_user,
        "data_issues",
        issue.id,
        "закрытие" if new_status == "closed" else "изменение",
        f"Статус проблемы «{issue.title}»: {old_label} → {issue.status_label}",
    )
    db.session.commit()
    flash("Статус проблемы изменён.", "success")
    return redirect(url_for("issues.detail", issue_id=issue.id))
