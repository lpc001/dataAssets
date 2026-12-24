from datetime import datetime

from app.models.dataset import Dataset


def _dataset(code: str, name: str) -> Dataset:
    now = datetime.now()
    return Dataset(
        dataset_code=code,
        dataset_name=name,
        status="PUBLISHED",
        version="V0.1",
        created_at=now,
        updated_at=now,
    )


def test_open_client_registration_and_dataset_authorization(client, db_session):
    ds_a = _dataset("DS-OPEN-A", "开放数据集A")
    ds_b = _dataset("DS-OPEN-B", "开放数据集B")
    db_session.add_all([ds_a, ds_b])
    db_session.commit()

    resp = client.post(
        "/api/v1/open-clients",
        json={
            "client_name": "驾驶舱调用方",
            "rate_limit_qpm": 30,
            "concurrency_limit": 2,
            "violation_threshold": 3,
            "degrade_seconds": 30,
            "dataset_ids": [ds_a.id],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    key = data["api_key"]
    assert data["client_code"].startswith("CLI")
    assert data["authorized_datasets"][0]["dataset_code"] == "DS-OPEN-A"

    listed = client.get("/open-api/datasets", headers={"X-API-Key": key})
    assert listed.status_code == 200
    assert [row["dataset_code"] for row in listed.json()] == ["DS-OPEN-A"]

    denied = client.get("/open-api/datasets/DS-OPEN-B", headers={"X-API-Key": key})
    assert denied.status_code == 403

    detail = client.get(f"/api/v1/open-clients/{data['id']}")
    assert detail.status_code == 200
    assert detail.json()["authorized_dataset_count"] == 1
