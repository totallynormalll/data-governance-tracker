"""Тесты разграничения прав доступа по ролям."""
from datetime import date

from app.extensions import db
from app.models import ResponsibilityAssignment


def test_viewer_cannot_open_user_management(client, seeded, login):
    login("viewer", "viewer123")
    assert client.get("/users/").status_code == 403


def test_viewer_cannot_create_project(client, seeded, login):
    login("viewer", "viewer123")
    assert client.get("/projects/new").status_code == 403


def test_steward_cannot_create_project(client, seeded, login):
    login("steward", "steward123")
    assert client.get("/projects/new").status_code == 403


def test_owner_can_create_project(client, seeded, login):
    login("owner", "owner123")
    assert client.get("/projects/new").status_code == 200


def test_viewer_cannot_edit_asset(client, seeded, login):
    login("viewer", "viewer123")
    response = client.post(
        f"/assets/{seeded['asset_id']}/edit",
        data={
            "project_id": seeded["project_id"],
            "name": "Изменённое имя",
            "classification": "Внутренние",
            "quality_status": "В норме",
            "lifecycle_status": "Активен",
        },
    )
    assert response.status_code == 403


def test_steward_cannot_approve_assignment(client, app, seeded, login):
    with app.app_context():
        assignment = ResponsibilityAssignment(
            data_asset_id=seeded["asset_id"],
            user_id=seeded["steward_id"],
            responsibility_role="steward",
            start_date=date.today(),
            status="draft",
        )
        db.session.add(assignment)
        db.session.commit()
        assignment_id = assignment.id

    login("steward", "steward123")
    response = client.post(f"/assignments/{assignment_id}/approve")
    assert response.status_code == 403


def test_steward_can_edit_assigned_asset(client, app, seeded, login):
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

    login("steward", "steward123")
    response = client.post(
        f"/assets/{seeded['asset_id']}/edit",
        data={
            "project_id": seeded["project_id"],
            "name": "Тестовый набор",
            "description": "Обновлённое описание",
            "classification": "Внутренние",
            "source_system": "Test",
            "quality_status": "Требует внимания",
            "lifecycle_status": "Активен",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Изменения сохранены" in response.get_data(as_text=True)


def test_only_admin_manages_users(client, seeded, login):
    login("admin", "admin123")
    assert client.get("/users/").status_code == 200
