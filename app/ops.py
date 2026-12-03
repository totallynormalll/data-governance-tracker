"""Метрики токсичности, резервное копирование и страница «Об авторе»."""
import json

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from . import backup, docstore, metrics, scanner
from .audit import log_action
from .extensions import db
from .models import MetricSnapshot, Project
from .permissions import roles_required

bp = Blueprint("ops", __name__)


@bp.route("/metrics")
@login_required
def show_metrics():
    result = metrics.compute()
    history = MetricSnapshot.query.order_by(MetricSnapshot.calculated_at).limit(30).all()
    chart = {
        "labels": [metrics.GROUP_LABELS[k] for k in metrics.WEIGHTS],
        "values": [result["scores"][k] for k in metrics.WEIGHTS],
    }
    trend = {
        "labels": [s.calculated_at.strftime("%d.%m %H:%M") for s in history],
        "values": [s.integral_index for s in history],
    }
    return render_template(
        "metrics.html",
        r=result,
        labels=metrics.GROUP_LABELS,
        chart=chart,
        trend=trend,
        history=list(reversed(history))[:10],
        can_save=current_user.has_role("admin", "owner", "steward"),
    )


@bp.route("/metrics/snapshot", methods=["POST"])
@roles_required("admin", "owner", "steward")
def save_snapshot():
    result = metrics.compute()
    s = result["scores"]
    db.session.add(
        MetricSnapshot(
            calculated_by=current_user.id,
            volume=s["volume"],
            redundancy=s["redundancy"],
            actuality=s["actuality"],
            quality=s["quality"],
            responsibility=s["responsibility"],
            integral_index=result["index"],
            weights=json.dumps(result["weights"]),
        )
    )
    log_action(current_user, "metric_snapshots", None, "создание",
               f"Сохранён расчёт индекса токсичности: {result['index']}")
    db.session.commit()
    flash("Расчёт показателей сохранён.", "success")
    return redirect(url_for("ops.show_metrics"))


@bp.route("/backups")
@roles_required("admin")
def backups():
    return render_template(
        "backups.html",
        items=list(reversed(backup.list_backups())),
        events=docstore.read_events(10),
    )


@bp.route("/backups/create", methods=["POST"])
@roles_required("admin")
def create_backup():
    kind = request.form.get("kind", "full")
    if kind not in ("full", "incremental"):
        kind = "full"
    item = backup.create_backup(kind)
    log_action(current_user, "backups", None, "создание",
               f"Создана резервная копия ({item['kind']}), строк: {item['rows']}")
    db.session.commit()
    flash(f"Резервная копия создана: {item['id']} ({item['kind']}).", "success")
    return redirect(url_for("ops.backups"))


@bp.route("/backups/<backup_id>/verify", methods=["POST"])
@roles_required("admin")
def verify_backup(backup_id):
    ok = backup.verify_backup(backup_id)
    flash("Контрольные суммы совпадают." if ok else "Копия повреждена или не найдена.",
          "success" if ok else "danger")
    return redirect(url_for("ops.backups"))


@bp.route("/backups/<backup_id>/restore", methods=["POST"])
@roles_required("admin")
def restore_backup(backup_id):
    try:
        rows = backup.restore_backup(backup_id)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("ops.backups"))
    log_action(current_user, "backups", None, "восстановление",
               f"Данные восстановлены из копии {backup_id}, строк: {rows}")
    db.session.commit()
    flash(f"Данные восстановлены из копии {backup_id} (строк: {rows}).", "success")
    return redirect(url_for("ops.backups"))


@bp.route("/inventory", methods=["GET", "POST"])
@roles_required("admin", "owner", "steward")
def inventory():
    projects = Project.query.order_by(Project.name).all()
    summary = None
    if request.method == "POST":
        try:
            project_id = int(request.form.get("project_id", ""))
            if db.session.get(Project, project_id) is None:
                raise ValueError
        except ValueError:
            flash("Выберите проект, в который нужно загрузить наборы данных.", "danger")
            return redirect(url_for("ops.inventory"))
        try:
            summary = scanner.scan_directory(
                current_app.config["SCAN_ROOT"],
                request.form.get("directory", "").strip(),
                project_id,
            )
        except scanner.ScanError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
            return redirect(url_for("ops.inventory"))
        log_action(current_user, "data_assets", None, "создание",
                   f"Инвентаризация источника: добавлено {summary['added']}, пропущено {summary['skipped']}")
        db.session.commit()
        flash(f"Инвентаризация завершена: добавлено {summary['added']}, "
              f"уже известных {summary['skipped']}, ошибок чтения {summary['errors']}.", "success")
    return render_template("inventory.html", projects=projects, root=current_app.config["SCAN_ROOT"])


@bp.route("/about")
def about():
    return render_template("about.html", author=current_app.config["AUTHOR"])
