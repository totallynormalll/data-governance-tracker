"""Тесты жизненного цикла проблем качества."""
from datetime import date, timedelta

from app.extensions import db
from app.models import AuditLog, DataIssue, ResponsibilityAssignment


def _assign_steward(app, seeded):
    with app.app_context():
        db.session.add(
            ResponsibilityAssignment(
                data_asset_id=seeded["asset_id"],
                user_id=seeded["steward_id"],
                responsibility_role="steward",
                start_date=date.today(),
                status="active",
                approved_by=seeded["owner_id"],
            )
        )
        db.session.commit()


def test_steward_registers_issue(client, app, seeded, login):
    _assign_steward(app, seeded)
    login("steward", "steward123")
    response = client.post(
        f"/issues/asset/{seeded['asset_id']}/new",
        data={
            "title": "Пропуски в данных",
            "description": "В наборе отсутствуют значения за прошлую неделю.",
            "severity": "Высокая",
            "responsible_user_id": seeded["steward_id"],
            "due_date": (date.today() + timedelta(days=3)).isoformat(),
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Проблема зарегистрирована" in response.get_data(as_text=True)

    with app.app_context():
        issue = DataIssue.query.filter_by(title="Пропуски в данных").one()
        assert issue.status == "new"
        assert issue.reported_by == seeded["steward_id"]
        assert (
            AuditLog.query.filter_by(entity_type="data_issues", action="создание").count()
            == 1
        )


def test_viewer_cannot_register_issue(client, app, seeded, login):
    login("viewer", "viewer123")
    response = client.post(
        f"/issues/asset/{seeded['asset_id']}/new",
        data={"title": "Проблема", "severity": "Низкая", "responsible_user_id": 0},
    )
    assert response.status_code == 403


def test_overdue_flag(app, seeded):
    with app.app_context():
        overdue = DataIssue(
            data_asset_id=seeded["asset_id"],
            title="Просроченная",
            severity="Средняя",
            status="new",
            due_date=date.today() - timedelta(days=1),
        )
        closed = DataIssue(
            data_asset_id=seeded["asset_id"],
            title="Закрытая",
            severity="Средняя",
            status="closed",
            due_date=date.today() - timedelta(days=1),
        )
        future = DataIssue(
            data_asset_id=seeded["asset_id"],
            title="Будущая",
            severity="Средняя",
            status="new",
            due_date=date.today() + timedelta(days=2),
        )
        db.session.add_all([overdue, closed, future])
        db.session.commit()

        assert overdue.is_overdue is True
        assert closed.is_overdue is False
        assert future.is_overdue is False


def test_status_change_is_logged(client, app, seeded, login):
    _assign_steward(app, seeded)
    with app.app_context():
        issue = DataIssue(
            data_asset_id=seeded["asset_id"],
            title="Проблема для закрытия",
            severity="Низкая",
            status="new",
            reported_by=seeded["steward_id"],
            due_date=date.today() + timedelta(days=5),
        )
        db.session.add(issue)
        db.session.commit()
        issue_id = issue.id

    login("steward", "steward123")
    response = client.post(
        f"/issues/{issue_id}/status", data={"status": "closed"}, follow_redirects=True
    )
    assert "Статус проблемы изменён" in response.get_data(as_text=True)

    with app.app_context():
        issue = db.session.get(DataIssue, issue_id)
        assert issue.status == "closed"
        assert (
            AuditLog.query.filter_by(entity_type="data_issues", action="закрытие").count()
            >= 1
        )


def test_invalid_status_is_rejected(client, app, seeded, login):
    _assign_steward(app, seeded)
    with app.app_context():
        issue = DataIssue(
            data_asset_id=seeded["asset_id"],
            title="Проблема",
            severity="Низкая",
            status="new",
        )
        db.session.add(issue)
        db.session.commit()
        issue_id = issue.id

    login("steward", "steward123")
    response = client.post(f"/issues/{issue_id}/status", data={"status": "unknown"})
    assert response.status_code == 400
