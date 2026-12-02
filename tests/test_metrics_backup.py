"""Тесты метрик токсичности, резервного копирования и документного хранилища."""
import json
from datetime import date

import pytest

from app import backup, metrics
from app.extensions import db
from app.models import DataAsset, MetricSnapshot, Project, User


@pytest.fixture
def storage_app(app, tmp_path):
    app.config["BACKUP_DIR"] = str(tmp_path / "backups")
    app.config["DOC_STORE_PATH"] = str(tmp_path / "events.jsonl")
    return app


def test_weights_sum_to_one():
    assert round(sum(metrics.WEIGHTS.values()), 6) == 1.0


def test_integral_index_is_weighted_sum():
    scores = {k: 100.0 for k in metrics.WEIGHTS}
    assert metrics.integral_index(scores) == 100.0
    scores = {k: 0.0 for k in metrics.WEIGHTS}
    assert metrics.integral_index(scores) == 0.0


def test_scores_in_range_and_redundancy(app, seeded):
    asset = DataAsset.query.first()
    asset.size_mb, asset.copies, asset.last_used = 1000, 3, date.today()
    db.session.commit()
    result = metrics.compute()
    assert all(0 <= v <= 100 for v in result["scores"].values())
    assert result["scores"]["redundancy"] == pytest.approx(66.7, abs=0.1)
    assert result["scores"]["actuality"] == 0.0


def test_duplicates_detected(app, seeded):
    first = DataAsset.query.first()
    db.session.add(DataAsset(project_id=first.project_id, name=first.name,
                             source_system=first.source_system))
    db.session.commit()
    assert len(metrics.find_duplicates(DataAsset.query.all())) == 1


def test_metrics_page_and_snapshot(client, seeded, login):
    login("steward", "steward123")
    assert client.get("/metrics").status_code == 200
    assert client.post("/metrics/snapshot").status_code == 302
    assert MetricSnapshot.query.count() == 1


def test_viewer_cannot_save_snapshot(client, seeded, login):
    login("viewer", "viewer123")
    assert client.post("/metrics/snapshot").status_code == 403


def test_full_and_incremental_backup_restore(storage_app, seeded):
    full = backup.create_backup("full")
    assert full["kind"] == "full"
    db.session.add(Project(name="Новый проект", status="Активен"))
    db.session.commit()
    inc = backup.create_backup("incremental")
    assert inc["kind"] == "incremental" and inc["rows"] < full["rows"] + 5
    users_before = User.query.count()
    # Портим данные и восстанавливаем из инкрементальной копии.
    Project.query.delete()
    db.session.commit()
    assert Project.query.count() == 0
    backup.restore_backup(inc["id"])
    assert Project.query.filter_by(name="Новый проект").count() == 1
    assert User.query.count() == users_before
    # Восстановление из полной копии возвращает состояние до добавления проекта.
    backup.restore_backup(full["id"])
    assert Project.query.filter_by(name="Новый проект").count() == 0


def test_backup_corruption_detected(storage_app, seeded):
    item = backup.create_backup("full")
    assert backup.verify_backup(item["id"])
    path = f"{storage_app.config['BACKUP_DIR']}/{item['file']}"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(" ")
    assert not backup.verify_backup(item["id"])
    with pytest.raises(ValueError):
        backup.restore_backup(item["id"])


def test_backups_admin_only(client, seeded, login):
    login("owner", "owner123")
    assert client.get("/backups").status_code == 403


def test_backup_page_for_admin(client, storage_app, seeded, login):
    login("admin", "admin123")
    assert client.post("/backups/create", data={"kind": "full"}).status_code == 302
    assert client.get("/backups").status_code == 200


def test_docstore_receives_audit_events(client, storage_app, seeded, login):
    login("steward", "steward123")
    client.post("/metrics/snapshot")
    with open(storage_app.config["DOC_STORE_PATH"], encoding="utf-8") as fh:
        lines = [json.loads(x) for x in fh]
    assert any(e["entity_type"] == "metric_snapshots" for e in lines)


def test_about_page_public(client):
    assert client.get("/about").status_code == 200
