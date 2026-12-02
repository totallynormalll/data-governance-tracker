"""Тесты бизнес-правил назначения ответственности."""
from datetime import date

from app.extensions import db
from app.models import AuditLog, DataAsset, ResponsibilityAssignment


def test_steward_assignment_requires_owner_approval(client, app, seeded, login):
    login("owner", "owner123")
    response = client.post(
        f"/assets/{seeded['asset_id']}/assignments/new",
        data={
            "user_id": seeded["steward_id"],
            "responsibility_role": "steward",
            "start_date": date.today().isoformat(),
            "end_date": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200

    with app.app_context():
        assignment = ResponsibilityAssignment.query.filter_by(
            data_asset_id=seeded["asset_id"], responsibility_role="steward"
        ).one()
        assert assignment.status == "draft"
        assert assignment.approved_by is None
        assignment_id = assignment.id

    response = client.post(
        f"/assignments/{assignment_id}/approve", follow_redirects=True
    )
    assert "Назначение подтверждено" in response.get_data(as_text=True)

    with app.app_context():
        assignment = db.session.get(ResponsibilityAssignment, assignment_id)
        assert assignment.status == "active"
        assert assignment.approved_by == seeded["owner_id"]
        assert (
            AuditLog.query.filter_by(
                entity_type="responsibility_assignments", action="согласование"
            ).count()
            >= 1
        )


def test_second_active_owner_is_rejected(client, app, seeded, login):
    login("admin", "admin123")
    response = client.post(
        f"/assets/{seeded['asset_id']}/assignments/new",
        data={
            "user_id": seeded["owner2_id"],
            "responsibility_role": "owner",
            "start_date": date.today().isoformat(),
            "end_date": "",
        },
        follow_redirects=True,
    )
    assert "уже есть действующий" in response.get_data(as_text=True)

    with app.app_context():
        owners = ResponsibilityAssignment.query.filter_by(
            data_asset_id=seeded["asset_id"], responsibility_role="owner", status="active"
        ).all()
        assert len(owners) == 1


def test_finishing_assignment_sets_end_date(client, app, seeded, login):
    login("owner", "owner123")
    response = client.post(
        f"/assignments/{seeded['assignment_id']}/finish", follow_redirects=True
    )
    assert "Назначение завершено" in response.get_data(as_text=True)

    with app.app_context():
        assignment = db.session.get(ResponsibilityAssignment, seeded["assignment_id"])
        assert assignment.status == "finished"
        assert assignment.end_date == date.today()

        asset = db.session.get(DataAsset, seeded["asset_id"])
        assert asset.has_owner is False


def test_asset_without_responsible_is_flagged(client, app, seeded, login):
    login("viewer", "viewer123")
    response = client.get("/assets/?assigned=steward")
    assert response.status_code == 200
    assert "Тестовый набор" in response.get_data(as_text=True)

    with app.app_context():
        asset = db.session.get(DataAsset, seeded["asset_id"])
        assert asset.has_owner is True
        assert asset.has_steward is False


def test_assignment_end_before_start_is_rejected(client, seeded, login):
    login("owner", "owner123")
    response = client.post(
        f"/assets/{seeded['asset_id']}/assignments/new",
        data={
            "user_id": seeded["steward_id"],
            "responsibility_role": "steward",
            "start_date": date.today().isoformat(),
            "end_date": (date.today().replace(year=date.today().year - 1)).isoformat(),
        },
        follow_redirects=True,
    )
    assert "не может быть раньше" in response.get_data(as_text=True)
