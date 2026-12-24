from datetime import datetime

from sqlalchemy import select

from app.core.crypto import encrypt_text
from app.models.dataset import Dataset
from app.models.open_client import OpenClient


def _seed_open_client(db_session, key: str = "test-open-token") -> OpenClient:
    row = db_session.scalar(select(OpenClient).where(OpenClient.is_builtin.is_(True)))
    if row is None:
        row = OpenClient(
            client_code="BUILTIN",
            client_name="内置调用方",
            status="ACTIVE",
            api_key_prefix=key[:12],
            api_key_cipher=encrypt_text(key),
            rate_limit_qpm=600,
            concurrency_limit=20,
            violation_threshold=20,
            degrade_seconds=60,
            is_builtin=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        db_session.add(row)
    else:
        row.api_key_prefix = key[:12]
        row.api_key_cipher = encrypt_text(key)
        row.status = "ACTIVE"
    db_session.commit()
    db_session.refresh(row)
    return row


def test_open_api_requires_token(client, db_session):
    _seed_open_client(db_session)
    resp = client.get("/open-api/datasets")
    assert resp.status_code == 401
    ok = client.get("/open-api/datasets", headers={"X-API-Key": "test-open-token"})
    assert ok.status_code == 200


def test_open_api_lists_only_published_datasets(client, db_session):
    _seed_open_client(db_session)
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
