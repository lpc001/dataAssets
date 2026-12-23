"""主题数据集接口测试。"""

from datetime import datetime

from app.models.asset import Asset
from app.models.asset_column import AssetColumn
from app.models.caliber import Caliber
from app.models.indicator import Indicator
from app.models.resource_column import ResourceColumn
from app.models.resource_table import ResourceTable


def _seed_members(db):
    resource = ResourceTable(
        datasource_id=1,
        schema_name="cdm",
        table_name="dws_mkt_revenue_month",
        table_comment="营销收入月汇总",
        row_count=0,
        column_count=1,
    )
    db.add(resource)
    db.flush()
    column = ResourceColumn(resource_table_id=resource.id, column_name="recovery_rate", ordinal=1, data_type="numeric")
    db.add(column)
    db.flush()
    asset = Asset(
        resource_table_id=resource.id,
        asset_code="DA90001",
        asset_name="营销收入月汇总",
        group_type="DOMAIN",
        domain_code="mkt",
        status="PUBLISHED",
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.add(asset)
    db.flush()
    asset_column = AssetColumn(
        asset_id=asset.id,
        resource_column_id=column.id,
        column_name="recovery_rate",
        ordinal=1,
        sensitive_level="L1",
    )
    db.add(asset_column)
    db.flush()
    indicator = Indicator(
        indicator_code="BM90001",
        indicator_name="水费回收率",
        domain_code="mkt",
        aggregation="AVG",
        status="DRAFT",
        source_asset_column_id=asset_column.id,
    )
    caliber = Caliber(caliber_code="CAL_TEST_RECOVERY", caliber_name="水费回收率")
    db.add_all([indicator, caliber])
    db.commit()
    return asset, indicator, caliber


def test_dataset_create_detail_patch_publish(client, db_session):
    asset, indicator, caliber = _seed_members(db_session)
    payload = {
        "dataset_code": "DS-TEST-001",
        "dataset_name": "测试主题数据集",
        "domain_code": "mkt",
        "business_theme": "测试主题",
        "asset_ids": [asset.id],
        "indicator_ids": [indicator.id],
        "caliber_ids": [caliber.id],
    }
    resp = client.post("/api/v1/datasets", json=payload)
    assert resp.status_code == 201, resp.text
    created = resp.json()
    assert created["dataset_code"] == "DS-TEST-001"
    assert created["asset_count"] == 1
    assert created["indicator_count"] == 1
    assert created["caliber_count"] == 1
    assert created["assets"][0]["table_name"] == "dws_mkt_revenue_month"
    assert created["indicators"][0]["indicator_code"] == "BM90001"
    assert created["calibers"][0]["caliber_code"] == "CAL_TEST_RECOVERY"

    listing = client.get("/api/v1/datasets", params={"keyword": "测试"}).json()
    assert len(listing) == 1 and listing[0]["id"] == created["id"]

    patched = client.patch(
        f"/api/v1/datasets/{created['id']}",
        json={"business_goal": "验证模型到数据集链路", "asset_ids": []},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["business_goal"] == "验证模型到数据集链路"
    assert body["asset_count"] == 0

    blocked = client.post(f"/api/v1/datasets/{created['id']}/publish")
    assert blocked.status_code == 409

    client.patch(f"/api/v1/datasets/{created['id']}", json={"asset_ids": [asset.id]})
    published = client.post(f"/api/v1/datasets/{created['id']}/publish")
    assert published.status_code == 200
    assert published.json()["status"] == "PUBLISHED"


def test_dataset_form_options_auto_code_update_and_delete(client, db_session):
    asset, indicator, caliber = _seed_members(db_session)
    options = client.get("/api/v1/datasets/form-options")
    assert options.status_code == 200
    body = options.json()
    assert any(a["id"] == asset.id for a in body["assets"])
    assert any(i["id"] == indicator.id for i in body["indicators"])
    assert any(c["id"] == caliber.id for c in body["calibers"])

    first = client.post(
        "/api/v1/datasets",
        json={
            "dataset_name": "自动编码测试一",
            "domain_code": "mkt",
            "asset_ids": [asset.id],
            "indicator_ids": [indicator.id],
            "caliber_ids": [caliber.id],
        },
    )
    assert first.status_code == 201, first.text
    first_body = first.json()
    assert first_body["dataset_code"] == "DS-MKT-001"

    second = client.post(
        "/api/v1/datasets",
        json={"dataset_name": "自动编码测试二", "domain_code": "mkt"},
    )
    assert second.status_code == 201
    second_body = second.json()
    assert second_body["dataset_code"] == "DS-MKT-002"

    kept_code = client.patch(
        f"/api/v1/datasets/{first_body['id']}", json={"dataset_code": "", "dataset_name": "自动编码测试一（改）"}
    )
    assert kept_code.status_code == 200
    assert kept_code.json()["dataset_code"] == "DS-MKT-001"

    deleted = client.delete(f"/api/v1/datasets/{second_body['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/datasets/{second_body['id']}").status_code == 404
    listing = client.get("/api/v1/datasets").json()
    assert [d["id"] for d in listing] == [first_body["id"]]


def test_publish_creates_version_and_edit_returns_to_draft(client, db_session):
    asset, indicator, caliber = _seed_members(db_session)
    created = client.post(
        "/api/v1/datasets",
        json={
            "dataset_name": "版本快照测试",
            "domain_code": "mkt",
            "version": "V0.1",
            "asset_ids": [asset.id],
            "indicator_ids": [indicator.id],
            "caliber_ids": [caliber.id],
        },
    ).json()
    check = client.get(f"/api/v1/datasets/{created['id']}/publish-check").json()
    assert check["can_publish"] is True
    assert all(i["severity"] != "BLOCK" for i in check["issues"])

    published = client.post(f"/api/v1/datasets/{created['id']}/publish")
    assert published.status_code == 200, published.text
    body = published.json()
    assert body["status"] == "PUBLISHED"
    assert len(body["versions"]) == 1
    assert body["versions"][0]["version_no"] == 1
    assert body["latest_version_no"] == 1
    assert len(body["versions"][0]["snapshot_hash"]) == 64

    edited = client.patch(
        f"/api/v1/datasets/{created['id']}",
        json={"business_goal": "发布后修改应回到草稿"},
    )
    assert edited.status_code == 200
    assert edited.json()["status"] == "DRAFT"
    assert len(edited.json()["versions"]) == 1

    republished = client.post(f"/api/v1/datasets/{created['id']}/publish").json()
    assert republished["status"] == "PUBLISHED"
    assert len(republished["versions"]) == 2
    assert republished["latest_version_no"] == 2


def test_publish_check_blocks_empty_dataset_and_preview_fields(client, db_session):
    asset, indicator, caliber = _seed_members(db_session)
    empty = client.post(
        "/api/v1/datasets",
        json={"dataset_name": "空数据集", "domain_code": "mkt"},
    ).json()
    check = client.get(f"/api/v1/datasets/{empty['id']}/publish-check").json()
    assert check["can_publish"] is False
    assert check["blocking_count"] >= 2
    blocked = client.post(f"/api/v1/datasets/{empty['id']}/publish")
    assert blocked.status_code == 409

    dataset = client.post(
        "/api/v1/datasets",
        json={
            "dataset_name": "预览字段测试",
            "domain_code": "mkt",
            "asset_ids": [asset.id],
            "indicator_ids": [indicator.id],
            "caliber_ids": [caliber.id],
        },
    ).json()
    fields = client.get(
        f"/api/v1/datasets/{dataset['id']}/preview-fields", params={"indicator_id": indicator.id}
    )
    assert fields.status_code == 200, fields.text
    body = fields.json()
    assert body["indicator_code"] == "BM90001"
    assert any(f["column_name"] == "recovery_rate" for f in body["fields"])


def test_dataset_duplicate_code_and_invalid_member(client, db_session):
    asset, _, _ = _seed_members(db_session)
    payload = {"dataset_code": "DS-TEST-002", "dataset_name": "重复测试", "asset_ids": [asset.id]}
    assert client.post("/api/v1/datasets", json=payload).status_code == 201
    dup = client.post("/api/v1/datasets", json=payload)
    assert dup.status_code == 409

    bad = client.post(
        "/api/v1/datasets",
        json={"dataset_code": "DS-TEST-003", "dataset_name": "无效关联", "asset_ids": [999999]},
    )
    assert bad.status_code == 400
