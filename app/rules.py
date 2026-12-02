"""Правила и обязанности, закреплённые за ролями."""
from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from .audit import log_action
from .extensions import db
from .forms import RuleForm
from .models import DataAsset, ResponsibilityRule
from .permissions import can_edit_asset, can_manage_asset_roles, owns_asset

bp = Blueprint("rules", __name__)


@bp.route("/assets/<int:asset_id>/rules/new", methods=["GET", "POST"])
@login_required
def create(asset_id):
    asset = db.get_or_404(DataAsset, asset_id)
    if not can_edit_asset(current_user, asset):
        abort(403)

    form = RuleForm()
    if form.validate_on_submit():
        is_mandatory = bool(form.is_mandatory.data) and owns_asset(current_user, asset)
        if form.is_mandatory.data and not is_mandatory:
            flash(
                "Обязательность правила утверждает Data Owner; "
                "правило сохранено как рекомендация.",
                "info",
            )
        rule = ResponsibilityRule(
            data_asset_id=asset.id,
            responsibility_role=form.responsibility_role.data,
            rule_name=form.rule_name.data.strip(),
            description=form.description.data,
            frequency=form.frequency.data or None,
            is_mandatory=is_mandatory,
        )
        db.session.add(rule)
        db.session.flush()
        log_action(
            current_user,
            "responsibility_rules",
            rule.id,
            "создание",
            f"Добавлено правило «{rule.rule_name}» ({rule.role_label}) "
            f"для набора «{asset.name}»",
        )
        db.session.commit()
        flash("Правило добавлено.", "success")
        return redirect(url_for("assets.detail", asset_id=asset.id))

    return render_template(
        "rules/form.html",
        form=form,
        asset=asset,
        rule=None,
        cancel_url=url_for("assets.detail", asset_id=asset.id),
    )


@bp.route("/rules/<int:rule_id>/edit", methods=["GET", "POST"])
@login_required
def edit(rule_id):
    rule = db.get_or_404(ResponsibilityRule, rule_id)
    asset = rule.data_asset
    if not can_edit_asset(current_user, asset):
        abort(403)

    form = RuleForm(obj=rule)
    if form.validate_on_submit():
        is_mandatory = bool(form.is_mandatory.data) and owns_asset(current_user, asset)
        rule.responsibility_role = form.responsibility_role.data
        rule.rule_name = form.rule_name.data.strip()
        rule.description = form.description.data
        rule.frequency = form.frequency.data or None
        rule.is_mandatory = is_mandatory
        log_action(
            current_user,
            "responsibility_rules",
            rule.id,
            "изменение",
            f"Изменено правило «{rule.rule_name}» для набора «{asset.name}»",
        )
        db.session.commit()
        flash("Правило обновлено.", "success")
        return redirect(url_for("assets.detail", asset_id=asset.id))

    return render_template(
        "rules/form.html",
        form=form,
        asset=asset,
        rule=rule,
        cancel_url=url_for("assets.detail", asset_id=asset.id),
    )


@bp.post("/rules/<int:rule_id>/mandatory")
@login_required
def toggle_mandatory(rule_id):
    rule = db.get_or_404(ResponsibilityRule, rule_id)
    asset = rule.data_asset
    if not owns_asset(current_user, asset):
        abort(403)

    rule.is_mandatory = not rule.is_mandatory
    log_action(
        current_user,
        "responsibility_rules",
        rule.id,
        "согласование",
        f"Правило «{rule.rule_name}» отмечено как "
        f"{'обязательное' if rule.is_mandatory else 'рекомендательное'}",
    )
    db.session.commit()
    flash("Статус обязательности правила изменён.", "success")
    return redirect(url_for("assets.detail", asset_id=asset.id))


@bp.post("/rules/<int:rule_id>/delete")
@login_required
def delete(rule_id):
    rule = db.get_or_404(ResponsibilityRule, rule_id)
    asset = rule.data_asset
    if not can_manage_asset_roles(current_user, asset):
        abort(403)

    name = rule.rule_name
    log_action(
        current_user,
        "responsibility_rules",
        rule.id,
        "удаление",
        f"Удалено правило «{name}» для набора «{asset.name}»",
    )
    db.session.delete(rule)
    db.session.commit()
    flash(f"Правило «{name}» удалено.", "info")
    return redirect(url_for("assets.detail", asset_id=asset.id))
