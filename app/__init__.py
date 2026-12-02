"""Фабрика Flask-приложения."""
import os
from datetime import date

from flask import Flask, render_template

from .config import Config
from .constants import (
    AUDIT_ACTION_LABELS,
    AUDIT_ENTITY_LABELS,
    ISSUE_STATUS_LABELS,
    ROLE_LABELS,
)
from .extensions import csrf, db, login_manager


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    instance_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance")
    os.makedirs(instance_dir, exist_ok=True)
    app.config.setdefault("BACKUP_DIR", os.path.join(instance_dir, "backups"))
    app.config.setdefault("DOC_STORE_PATH", os.path.join(instance_dir, "audit_events.jsonl"))

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Для выполнения действия войдите в систему."
    login_manager.login_message_category = "warning"

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from . import assignments, assets, auth, issues, main, ops, projects, rules, users

    app.register_blueprint(auth.bp)
    app.register_blueprint(main.bp)
    app.register_blueprint(projects.bp)
    app.register_blueprint(assets.bp)
    app.register_blueprint(assignments.bp)
    app.register_blueprint(rules.bp)
    app.register_blueprint(issues.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(ops.bp)

    @app.template_filter("date_ru")
    def date_ru(value):
        return value.strftime("%d.%m.%Y") if value else "—"

    @app.template_filter("datetime_ru")
    def datetime_ru(value):
        return value.strftime("%d.%m.%Y %H:%M") if value else "—"

    @app.context_processor
    def inject_labels():
        return {
            "ROLE_LABELS": ROLE_LABELS,
            "ISSUE_STATUS_LABELS": ISSUE_STATUS_LABELS,
            "AUDIT_ENTITY_LABELS": AUDIT_ENTITY_LABELS,
            "AUDIT_ACTION_LABELS": AUDIT_ACTION_LABELS,
            "today": date.today(),
        }

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    return app
