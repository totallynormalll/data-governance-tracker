"""Сводные страницы: главная, матрица ответственности, отчёты, журнал."""
from collections import Counter

from flask import Blueprint, render_template, request
from flask_login import login_required

from .constants import (
    AUDIT_ACTION_LABELS,
    AUDIT_ENTITY_LABELS,
    QUALITY_STATUSES,
    RESPONSIBILITY_MATRIX,
    SEVERITIES,
)
from .models import (
    AuditLog,
    DataAsset,
    DataIssue,
    Project,
    ResponsibilityAssignment,
)

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def dashboard():
    assets = DataAsset.query.all()
    issues = DataIssue.query.all()
    open_issues = [i for i in issues if i.status != "closed"]
    overdue = [i for i in open_issues if i.is_overdue]

    without_owner = [a for a in assets if not a.has_owner]
    without_steward = [a for a in assets if not a.has_steward]

    recent_issues = sorted(issues, key=lambda i: i.created_at, reverse=True)[:6]
    critical_issues = sorted(
        [i for i in open_issues if i.severity in ("Высокая", "Критическая")],
        key=lambda i: i.created_at,
        reverse=True,
    )[:6]

    stats = {
        "projects": Project.query.count(),
        "assets": len(assets),
        "assets_without_owner": len(without_owner),
        "assets_without_steward": len(without_steward),
        "open_issues": len(open_issues),
        "overdue_issues": len(overdue),
    }

    return render_template(
        "dashboard.html",
        stats=stats,
        recent_issues=recent_issues,
        critical_issues=critical_issues,
        problem_assets=without_owner[:8],
        overdue=overdue[:8],
    )


@bp.route("/matrix")
@login_required
def matrix():
    assets = DataAsset.query.order_by(DataAsset.name).all()
    coverage = {
        "with_owner": sum(1 for a in assets if a.has_owner),
        "with_steward": sum(1 for a in assets if a.has_steward),
        "total": len(assets),
    }
    return render_template(
        "matrix.html",
        matrix=RESPONSIBILITY_MATRIX,
        assets=assets,
        coverage=coverage,
    )


@bp.route("/reports")
@login_required
def reports():
    assets = DataAsset.query.all()
    issues = DataIssue.query.all()
    open_issues = [i for i in issues if i.status != "closed"]
    overdue = [i for i in open_issues if i.is_overdue]

    severity_counts = Counter(i.severity for i in open_issues)
    quality_counts = Counter(a.quality_status for a in assets)
    project_counts = Counter(a.project.name for a in assets if a.project)
    role_counts = Counter(
        a.responsibility_role
        for a in ResponsibilityAssignment.query.filter_by(status="active").all()
    )

    charts = {
        "severity": {
            "labels": [s for s in SEVERITIES if severity_counts.get(s)],
            "values": [severity_counts[s] for s in SEVERITIES if severity_counts.get(s)],
        },
        "quality": {
            "labels": QUALITY_STATUSES,
            "values": [quality_counts.get(s, 0) for s in QUALITY_STATUSES],
        },
        "projects": {
            "labels": list(project_counts.keys()),
            "values": list(project_counts.values()),
        },
        "roles": {
            "labels": ["Data Owner", "Data Steward"],
            "values": [role_counts.get("owner", 0), role_counts.get("steward", 0)],
        },
    }

    summary = {
        "assets": len(assets),
        "without_owner": sum(1 for a in assets if not a.has_owner),
        "without_steward": sum(1 for a in assets if not a.has_steward),
        "open_issues": len(open_issues),
        "overdue": len(overdue),
        "critical": sum(1 for i in open_issues if i.severity == "Критическая"),
        "closed": sum(1 for i in issues if i.status == "closed"),
    }

    return render_template(
        "reports.html",
        summary=summary,
        charts=charts,
        assets=assets,
        open_issues=open_issues,
        overdue=overdue,
    )


@bp.route("/audit")
@login_required
def audit():
    entity_type = request.args.get("entity_type", "").strip()
    action = request.args.get("action", "").strip()

    query = AuditLog.query
    if entity_type:
        query = query.filter_by(entity_type=entity_type)
    if action:
        query = query.filter_by(action=action)

    entries = query.order_by(AuditLog.changed_at.desc()).limit(300).all()

    return render_template(
        "audit.html",
        entries=entries,
        entities=AUDIT_ENTITY_LABELS,
        actions=AUDIT_ACTION_LABELS,
        selected_entity=entity_type,
        selected_action=action,
    )
