from datetime import datetime, timedelta

import pytest

import transfers
from models import PlannedTransfer, Store, db


def test_create_transfer_empty_list(logged_in_client):
    response = logged_in_client.post("/transfers", json={"transfers": []})
    assert response.status_code == 400
    assert response.get_json() == {"created": [], "errors": []}

def test_transfer_rejects_missing_brand_group(logged_in_client):
    missing = logged_in_client.post("/transfers", json={"transfers": [{"quantity": 1, "from_store_id": 1, "to_store_id": 2}]})
    old_shape = logged_in_client.post("/transfers", json={"transfers": [{"brand": "ECCO", "segment": "ADULTS", "quantity": 1, "from_store_id": 1, "to_store_id": 2}]})
    assert missing.status_code == 400
    assert missing.get_json()["errors"] == [{"index": 0, "error": "missing data"}]
    assert old_shape.status_code == 400
    assert old_shape.get_json()["errors"] == [{"index": 0, "error": "missing data"}]

def test_create_transfer_missing_quantity(logged_in_client):
    response = logged_in_client.post(
        "/transfers",
        json={"transfers": [{"brand_group": "STUDIO"}]}
    )

    assert response.status_code == 400
    assert len(response.get_json()["errors"]) == 1

def test_mixed_payload_returns_207_and_saves_valid_row(logged_in_client):
    from_store = Store(name="from_store", type="store")
    to_store = Store(name="to_store", type="store")
    
    db.session.add_all([from_store,to_store])
    db.session.commit()
    response = logged_in_client.post(
            "/transfers",
            json={"transfers": [{
                "brand_group": "ECCO ADULTS", "quantity": 120, "from_store_id": from_store.id, "to_store_id": to_store.id
            },
            {
                "brand_group": "ECCO ADULTS", "from_store_id": from_store.id, "to_store_id": to_store.id
            }]}
        )
    assert response.status_code == 207
    assert len(response.get_json()["errors"]) == 1
    assert len(response.get_json()["created"]) == 1
    db.session.rollback()
    assert PlannedTransfer.query.count() == 1


def test_transfer_rejects_boolean_quantity(logged_in_client):
    response = logged_in_client.post(
        "/transfers",
            json={"transfers": [{"brand_group": "ECCO ADULTS", "quantity": True, "from_store_id": 1, "to_store_id": 2}]},
    )

    assert response.status_code == 400
    assert response.get_json()["errors"] == [{"index": 0, "error": "quantity must be an integer"}]


def test_transfer_rejects_unknown_brand_groups(logged_in_client):
    source = Store(name="source", type="store")
    destination = Store(name="destination", type="store")
    db.session.add_all([source, destination])
    db.session.commit()

    response = logged_in_client.post("/transfers", json={"transfers": [
        {"brand_group": "BATA", "quantity": 1, "from_store_id": source.id, "to_store_id": destination.id},
        {"brand_group": "ECCOGEOXSTUDIO", "quantity": 1, "from_store_id": source.id, "to_store_id": destination.id},
        {"brand_group": "studio", "quantity": 1, "from_store_id": source.id, "to_store_id": destination.id},
    ]})

    assert response.status_code == 400
    assert response.get_json()["created"] == []
    assert response.get_json()["errors"] == [
        {"index": 0, "error": "invalid brand group"},
        {"index": 1, "error": "invalid brand group"},
        {"index": 2, "error": "invalid brand group"},
    ]


def test_transfer_list_and_delete_lifecycle(logged_in_client):
    source = Store(name="source", type="store")
    destination = Store(name="destination", type="warehouse")
    db.session.add_all([source, destination])
    db.session.commit()

    created = logged_in_client.post("/transfers", json={"transfers": [{
            "brand_group": "GEOX ADULTS", "quantity": 12, "from_store_id": source.id, "to_store_id": destination.id,
    }]})
    
    assert created.status_code == 201

    transfer_id = created.get_json()["created"][0]["id"]

    assert logged_in_client.get("/transfers").get_json()[0]["id"] == transfer_id
    assert logged_in_client.delete(f"/transfers/{transfer_id}").get_json()["deleted_id"] == transfer_id
    assert logged_in_client.get("/transfers").get_json() == []


def test_delete_unknown_transfer_returns_not_found(logged_in_client):
    response = logged_in_client.delete("/transfers/9999")

    assert response.status_code == 404
    assert "error" in response.get_json()


@pytest.mark.parametrize("url", ["/transfers", "/view-transfers"])
def test_transfer_lists_only_return_recent_plans(logged_in_client, monkeypatch, url):
    now = datetime(2026, 11, 19, 12, 0, 0)

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls):
            return now

    monkeypatch.setattr(transfers, "datetime", FrozenDatetime)
    source = Store(name="source", type="store")
    destination = Store(name="destination", type="store")
    db.session.add_all([source, destination])
    db.session.flush()
    cutoff = now - timedelta(days=5)
    plans = [
        PlannedTransfer(
            from_store_id=source.id,
            to_store_id=destination.id,
            brand_group="ECCO ADULTS",
            quantity=1,
            submitted_at=submitted_at,
        )
        for submitted_at in [
            cutoff - timedelta(seconds=1),
            cutoff,
            cutoff + timedelta(seconds=1),
            now,
        ]
    ]
    db.session.add_all(plans)
    db.session.commit()

    response = logged_in_client.get(url)

    assert response.status_code == 200
    assert {row["id"] for row in response.get_json()} == {plans[2].id, plans[3].id}
    assert PlannedTransfer.query.count() == 4


@pytest.mark.parametrize("brand_group", [None, [], {}, 123, True])
@pytest.mark.parametrize("mixed", [False, True])
def test_transfer_rejects_non_string_brand_group_and_preserves_valid_rows(logged_in_client, brand_group, mixed):
    source = Store(name="Brand validation source", type="store")
    destination = Store(name="Brand validation destination", type="warehouse")
    db.session.add_all([source, destination])
    db.session.commit()
    valid = {
        "brand_group": "ECCO ADULTS", "quantity": 2,
        "from_store_id": source.id, "to_store_id": destination.id,
    }
    invalid = {**valid, "brand_group": brand_group}
    rows = [valid, invalid] if mixed else [invalid]

    response = logged_in_client.post("/transfers", json={"transfers": rows})

    assert response.status_code == (207 if mixed else 400)
    payload = response.get_json()
    assert payload["errors"] == [{
        "index": 1 if mixed else 0, "error": "invalid brand group",
    }]
    assert len(payload["created"]) == (1 if mixed else 0)
    assert PlannedTransfer.query.count() == (1 if mixed else 0)
    if mixed:
        assert PlannedTransfer.query.one().brand_group == "ECCO ADULTS"
