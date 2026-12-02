"""Общие фикстуры тестов."""
import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    DataAsset,
    Project,
    ResponsibilityAssignment,
    User,
)


@pytest.fixture
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.sqlite'}",
            "WTF_CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def seeded(app):
    """Минимальный набор данных: 4 роли, проект, набор с владельцем."""
    with app.app_context():
        admin = User(full_name="Администратор", login="admin", system_role="admin")
        admin.set_password("admin123")
        owner = User(full_name="Владелец", login="owner", system_role="owner")
        owner.set_password("owner123")
        owner2 = User(full_name="Второй владелец", login="owner2", system_role="owner")
        owner2.set_password("owner123")
        steward = User(full_name="Куратор", login="steward", system_role="steward")
        steward.set_password("steward123")
        viewer = User(full_name="Наблюдатель", login="viewer", system_role="viewer")
        viewer.set_password("viewer123")
        inactive = User(
            full_name="Отключённый", login="inactive", system_role="steward", is_active=False
        )
        inactive.set_password("inactive123")
        db.session.add_all([admin, owner, owner2, steward, viewer, inactive])
        db.session.flush()

        project = Project(name="Тестовый проект", manager_id=viewer.id, status="Активен")
        db.session.add(project)
        db.session.flush()

        asset = DataAsset(
            project_id=project.id,
            name="Тестовый набор",
            description="Набор для тестов",
            classification="Внутренние",
            source_system="Test",
            quality_status="В норме",
            lifecycle_status="Активен",
        )
        db.session.add(asset)
        db.session.flush()

        assignment = ResponsibilityAssignment(
            data_asset_id=asset.id,
            user_id=owner.id,
            responsibility_role="owner",
            start_date=date.today() - timedelta(days=10),
            status="active",
            approved_by=admin.id,
        )
        db.session.add(assignment)
        db.session.commit()

        return {
            "admin_id": admin.id,
            "owner_id": owner.id,
            "owner2_id": owner2.id,
            "steward_id": steward.id,
            "viewer_id": viewer.id,
            "project_id": project.id,
            "asset_id": asset.id,
            "assignment_id": assignment.id,
        }


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(client):
    def _login(login_value, password):
        return client.post(
            "/login",
            data={"login": login_value, "password": password},
            follow_redirects=True,
        )

    return _login
