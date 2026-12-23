from datetime import datetime

from app.core.config import settings
from app.models.dataset import Dataset


def test_open_api_requires_token(client, monkeypatch):
    monkeypatch.setattr(settings, "OPEN_API_TOKEN", "test-open-token")
    resp = client.get("/open-api/datasets")
    assert resp.status_code == 401
    ok = client.get("/open-api/datasets", headers={"X-API-Key": "test-open-token"})
    assert ok.status_code == 200


def test_open_api_lists_only_published_datasets(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "OPEN_API_TOKEN", "test-open-token")
    db_session.add(
        Dataset(
            dataset_code="DS-OPEN-PUB",
            dataset_name="已发布开放数据集",
            status="PUBLISHED",
            version="V0.1",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
    )
    db_session.add(
        Dataset(
            dataset_code="DS-OPEN-DRAFT",
            dataset_name="草稿开放数据集",
            status="DRAFT",
            version="V0.1",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
    )
    db_session.commit()
    resp = client.get("/open-api/datasets", headers={"X-API-Key": "test-open-token"})
    assert resp.status_code == 200
    codes = [item["dataset_code"] for item in resp.json()]
    assert codes == ["DS-OPEN-PUB"]
