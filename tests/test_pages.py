"""Дымовые тесты основных страниц."""
from datetime import date, timedelta

from app.extensions import db
from app.models import DataIssue


def test_dashboard_renders(client, app, seeded, login):
    with app.app_context():
        db.session.add(
            DataIssue(
                data_asset_id=seeded["asset_id"],
                title="Просроченная проблема",
                severity="Критическая",
                status="new",
                due_date=date.today() - timedelta(days=2),
            )
        )
        db.session.commit()

    login("viewer", "viewer123")
    response = client.get("/")
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert "Панель управления данными" in text
    assert "Просроченные задачи" in text


def test_matrix_and_reports_render(client, seeded, login):
    login("viewer", "viewer123")
    matrix = client.get("/matrix")
    assert matrix.status_code == 200
    assert "Матрица разграничения ответственности" in matrix.get_data(as_text=True)

    reports = client.get("/reports")
    assert reports.status_code == 200
    assert "Отчёты и контроль" in reports.get_data(as_text=True)


def test_audit_page_renders(client, seeded, login):
    login("admin", "admin123")
    response = client.get("/audit")
    assert response.status_code == 200
    assert "Журнал действий" in response.get_data(as_text=True)


def test_assets_page_filters(client, seeded, login):
    login("viewer", "viewer123")
    response = client.get("/assets/?assigned=owner")
    assert response.status_code == 200
    assert "Наборы данных" in response.get_data(as_text=True)


def test_404_page(client, seeded, login):
    login("viewer", "viewer123")
    response = client.get("/assets/99999")
    assert response.status_code == 404
    assert "Страница не найдена" in response.get_data(as_text=True)
