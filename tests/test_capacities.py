import json
import re
from datetime import datetime, timedelta

import pytest

from catalog import get_brands_by_age_group, is_valid_pair
from models import BrandCapacity, PlannedTransfer, StockSnapshot, Store, User, db


def add_store(name, store_type="store"):
    store = Store(name=name, type=store_type)
    db.session.add(store)
    db.session.commit()
    return store


def add_capacity(store, brand, capacity, segment="ADULTS"):
    row = BrandCapacity(store_id=store.id, brand=brand, segment=segment, capacity=capacity)
    db.session.add(row)
    db.session.commit()
    return row


def add_stock(store, brand, quantity, segment="ADULTS", category="FOOTWEAR"):
    row = StockSnapshot(
        store_id=store.id,
        brand=brand,
        category=category,
        segment=segment,
        quantity=quantity,
        snapshot_date=datetime.now(),
    )
    db.session.add(row)
    db.session.commit()
    return row


def add_transfer(source, destination, brand, quantity, segment="ADULTS", days_old=0):
    row = PlannedTransfer(
        from_store_id=source.id,
        to_store_id=destination.id,
        brand=brand,
        segment=segment,
        quantity=quantity,
        submitted_at=datetime.now() - timedelta(days=days_old),
    )
    db.session.add(row)
    db.session.commit()
    return row


def destination(payload, store_id):
    return next(store for store in payload["destinations"] if store["id"] == store_id)


def test_catalog_rules_describe_allowed_brand_segment_pairs():
    assert is_valid_pair("ECCO", "ADULTS")
    assert is_valid_pair("ECCO", "KIDS")
    assert is_valid_pair("AWLAB", "KIDS")
    assert not is_valid_pair("BATA", "KIDS")
    assert not is_valid_pair("ECOMM", "KIDS")
    assert is_valid_pair("CORSO", "KIDS")
    assert not is_valid_pair("OKAIDI", "KIDS")
    assert get_brands_by_age_group("ADULTS") == [
        "AWLAB", "BATA", "CORSO", "ECCO", "ECOMM", "GEOX", "REPLAY", "SCARPIERA", "STUDIO"
    ]
    assert get_brands_by_age_group("KIDS") == ["AWLAB", "BAMB", "CORSO", "ECCO", "GEOX"]


def test_capacity_list_shows_only_stocked_pairs_of_retail_stores(logged_in_client):
    alpha = add_store("Alpha")
    beta = add_store("Beta")
    warehouse = add_store("Warehouse", "warehouse")
    add_stock(warehouse, "ECCO", 20)
    add_capacity(alpha, "ECCO", 0)
    add_capacity(alpha, "ECCO", 7, segment="KIDS")
    add_capacity(alpha, "BATA", 50)
    add_stock(alpha, "ECCO", 5)
    add_stock(alpha, "ECCO", 3, segment="KIDS")
    add_stock(alpha, "GEOX", 4)
    add_stock(alpha, "BATA", 9, category="SLIPPERS")
    add_stock(alpha, "SCARPIERA", 0)
    add_stock(alpha, "OKAIDI", 8, segment="KIDS")
    add_stock(beta, "BAMB", 0, segment="KIDS")
    alpha.total_capacity = 500
    db.session.commit()

    response = logged_in_client.get("/capacities")

    assert response.status_code == 200
    assert response.get_json() == [
        {
            "store_id": alpha.id,
            "store_name": "Alpha",
            "total_capacity": 500,
            "capacities": [
                {"brand": "ECCO", "segment": "ADULTS", "capacity": 0},
                {"brand": "ECCO", "segment": "KIDS", "capacity": 7},
                {"brand": "GEOX", "segment": "ADULTS", "capacity": None},
            ],
        },
        {
            "store_id": beta.id,
            "store_name": "Beta",
            "total_capacity": None,
            "capacities": [],
        },
    ]


def test_capacity_update_creates_updates_and_rejects_invalid_input(logged_in_client):
    store = add_store("City Store")
    url = f"/capacities/{store.id}/ECCO/KIDS"

    assert logged_in_client.put(url, json={"capacity": 42}).get_json() == {
        "brand": "ECCO",
        "segment": "KIDS",
        "capacity": 42,
    }
    assert logged_in_client.put(url, json={"capacity": 0}).get_json()["capacity"] == 0
    assert BrandCapacity.query.one().capacity == 0
    assert logged_in_client.put(url, json={"capacity": -1}).status_code == 400
    assert logged_in_client.put(url, json={"capacity": "many"}).status_code == 400
    assert logged_in_client.put(f"/capacities/{store.id}/BATA/KIDS", json={"capacity": 1}).status_code == 404
    assert logged_in_client.put(f"/capacities/{store.id}/ECCOGEOXSTUDIO/ADULTS", json={"capacity": 1}).status_code == 404
    assert logged_in_client.put(f"/capacities/{store.id}/ECCO", json={"capacity": 1}).status_code == 404
    assert logged_in_client.put("/capacities/999/ECCO/ADULTS", json={"capacity": 1}).status_code == 404


def test_total_capacity_update_saves_overwrites_and_rejects_invalid_input(admin_client):
    store = add_store("City Store")
    url = f"/stores/{store.id}/total-capacity"

    assert admin_client.put(url, json={"capacity": 900}).get_json() == {
        "store_id": store.id,
        "total_capacity": 900,
    }
    assert admin_client.put(url, json={"capacity": 0}).get_json()["total_capacity"] == 0
    assert db.session.get(Store, store.id).total_capacity == 0
    assert admin_client.put(url, json={"capacity": -1}).status_code == 400
    assert admin_client.put(url, json={"capacity": True}).status_code == 400
    assert admin_client.put(url, json={"capacity": 2_147_483_648}).status_code == 400
    assert admin_client.put(url, json=[900]).status_code == 400
    assert admin_client.put("/stores/999/total-capacity", json={"capacity": 1}).status_code == 404
    assert admin_client.put("/stores/0/total-capacity", json={"capacity": 1}).status_code == 404


def test_only_admin_can_change_total_capacity(logged_in_client):
    store = add_store("City Store")
    response = logged_in_client.put(f"/stores/{store.id}/total-capacity", json={"capacity": 900})
    assert response.status_code == 403
    assert db.session.get(Store, store.id).total_capacity is None
    assert logged_in_client.put(f"/capacities/{store.id}/ECCO/ADULTS", json={"capacity": 50}).status_code == 200


@pytest.mark.parametrize("fixture,expected", [("logged_in_client", "false"), ("admin_client", "true")])
def test_capacities_page_shows_total_edit_only_to_admin(request, fixture, expected):
    response = request.getfixturevalue(fixture).get("/edit-capacities")
    html = response.get_data(as_text=True)
    assert f"const CAN_EDIT_TOTAL = {expected};" in html


def test_transfer_options_calculate_total_free_space_across_all_brands(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    other_store = add_store("Other")
    destination_store.total_capacity = 1000
    db.session.commit()
    add_capacity(destination_store, "ECCO", 300)
    add_stock(destination_store, "ECCO", 100)
    add_stock(destination_store, "BATA", 200)
    add_stock(destination_store, "ECCO", 50, segment="KIDS")
    add_stock(destination_store, "UNKNOWN", 25)
    add_stock(destination_store, "BAMB", 400, segment="KIDS", category="SLIPPERS")
    add_stock(other_store, "ECCO", 999)
    add_transfer(source, destination_store, "SCARPIERA", 30)
    add_transfer(source, destination_store, "GEOX", 20, segment="KIDS")
    add_transfer(source, destination_store, "ECCO", 500, days_old=6)
    add_transfer(destination_store, source, "ECCO", 70)

    payload = logged_in_client.get("/transfer-options?brand=ECCO&segment=ADULTS").get_json()

    assert destination(payload, destination_store.id)["total_free_space"] == 575
    assert destination(payload, destination_store.id)["free_space"] == 200


def test_transfer_options_total_free_space_is_none_when_unset_and_can_be_negative(logged_in_client):
    unset = add_store("Unset total")
    overfull = add_store("Overfull total")
    warehouse = add_store("Warehouse", "warehouse")
    add_capacity(unset, "ECCO", 100)
    add_capacity(overfull, "ECCO", 100)
    overfull.total_capacity = 10
    db.session.commit()
    add_stock(overfull, "BATA", 11)

    payload = logged_in_client.get("/transfer-options?brand=ECCO&segment=ADULTS").get_json()

    assert destination(payload, unset.id)["total_free_space"] is None
    assert destination(payload, overfull.id)["total_free_space"] == -1
    assert destination(payload, warehouse.id)["total_free_space"] is None


def test_transfer_options_calculate_free_space_for_selected_pool(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    add_capacity(destination_store, "ECCO", 10000)
    add_stock(destination_store, "ECCO", 5000)
    add_stock(destination_store, "ECCO", 700, segment="KIDS")
    add_transfer(source, destination_store, "ECCO", 1000)

    response = logged_in_client.get("/transfer-options?brand=ECCO&segment=ADULTS")

    assert response.status_code == 200
    assert destination(response.get_json(), destination_store.id)["free_space"] == 4000


def test_transfer_options_keep_each_brand_segment_pair_separate(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    add_capacity(destination_store, "BATA", 100)
    add_capacity(destination_store, "BAMB", 100, segment="KIDS")
    add_stock(destination_store, "BATA", 10)
    add_stock(destination_store, "BAMB", 15, segment="KIDS")
    add_stock(destination_store, "ECCO", 20, segment="KIDS")
    add_stock(destination_store, "BAMB", 50, segment="KIDS", category="SLIPPERS")
    add_transfer(source, destination_store, "BATA", 3)
    add_transfer(source, destination_store, "ECCO", 4, segment="KIDS")
    add_transfer(source, destination_store, "BAMB", 2, segment="KIDS")

    adults = logged_in_client.get("/transfer-options?brand=BATA&segment=ADULTS").get_json()
    kids = logged_in_client.get("/transfer-options?brand=BAMB&segment=KIDS").get_json()

    assert destination(adults, destination_store.id)["free_space"] == 87
    assert destination(kids, destination_store.id)["free_space"] == 83


def test_transfer_options_ignore_old_transfers(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    add_capacity(destination_store, "ECCO", 10000)
    add_transfer(source, destination_store, "ECCO", 1000, days_old=6)

    payload = logged_in_client.get(
        "/transfer-options?brand=ECCO&segment=ADULTS"
    ).get_json()

    assert destination(payload, destination_store.id)["free_space"] == 10000


def test_transfer_options_use_exact_pair_for_sources_and_destinations(logged_in_client):
    ecco_source = add_store("Ecco Source")
    geox_source = add_store("Geox Source")
    kids_destination = add_store("Kids Destination")
    adult_destination = add_store("Adult Destination")
    warehouse = add_store("Warehouse", "warehouse")
    add_stock(ecco_source, "ECCO", 4, segment="KIDS")
    add_stock(geox_source, "GEOX", 7, segment="KIDS")
    add_capacity(kids_destination, "ECCO", 100, segment="KIDS")
    add_capacity(adult_destination, "ECCO", 100)

    response = logged_in_client.get("/transfer-options?brand=ECCO&segment=KIDS")
    payload = response.get_json()

    assert response.status_code == 200
    assert {store["id"] for store in payload["sources"]} == {ecco_source.id, warehouse.id}
    assert {store["id"] for store in payload["destinations"]} == {
        kids_destination.id,
        warehouse.id,
    }
    assert destination(payload, kids_destination.id)["free_space"] == 100
    assert destination(payload, warehouse.id)["free_space"] is None


def test_transfer_options_list_gamarj_warehouse_only_as_source(logged_in_client):
    gamarj = add_store("WH_Gamarj", "warehouse")
    gamarj.location_code = "WH-GAMARJ"
    konserv = add_store("WH_Konserv", "warehouse")
    konserv.location_code = "WH-KONSERV"
    db.session.commit()

    payload = logged_in_client.get("/transfer-options?brand=ECCO&segment=ADULTS").get_json()

    assert {store["id"] for store in payload["sources"]} == {gamarj.id, konserv.id}
    assert {store["id"] for store in payload["destinations"]} == {konserv.id}


def test_transfer_options_reject_invalid_catalog_selection(logged_in_client):
    assert logged_in_client.get("/transfer-options?brand=BATA&segment=KIDS").status_code == 400
    assert logged_in_client.get("/transfer-options?brand=ECCO&segment=BABIES").status_code == 400


@pytest.mark.parametrize("segment", ["ADULTS", "KIDS"])
def test_zero_capacity_hides_retail_destination_but_not_sources_or_warehouses(
    logged_in_client, segment,
):
    zero = add_store("Zero capacity")
    unset = add_store("Unset capacity")
    full = add_store("Full store")
    overfull = add_store("Overfull store")
    zero_warehouse = add_store("Zero warehouse", "warehouse")
    unset_warehouse = add_store("Unset warehouse", "warehouse")
    for store, capacity in ((zero, 0), (full, 10), (overfull, 10), (zero_warehouse, 0)):
        add_capacity(store, "ECCO", capacity, segment=segment)
    for store, quantity in ((zero, 1), (full, 10), (overfull, 11)):
        add_stock(store, "ECCO", quantity, segment=segment)

    response = logged_in_client.get(f"/transfer-options?brand=ECCO&segment={segment}")
    assert response.status_code == 200
    payload = response.get_json()
    destination_ids = {store["id"] for store in payload["destinations"]}
    assert zero.id not in destination_ids
    assert unset.id not in destination_ids
    assert destination_ids == {full.id, overfull.id, zero_warehouse.id, unset_warehouse.id}
    assert zero.id in {store["id"] for store in payload["sources"]}
    assert destination(payload, full.id)["free_space"] == 0
    assert destination(payload, overfull.id)["free_space"] == -1
    assert destination(payload, zero_warehouse.id)["free_space"] == 0
    assert destination(payload, unset_warehouse.id)["free_space"] is None


def test_setting_capacity_to_zero_removes_destination_on_next_load(logged_in_client):
    store = add_store("Destination")
    add_capacity(store, "ECCO", 100)
    options_url = "/transfer-options?brand=ECCO&segment=ADULTS"
    assert destination(logged_in_client.get(options_url).get_json(), store.id)

    response = logged_in_client.put(
        f"/capacities/{store.id}/ECCO/ADULTS", json={"capacity": 0},
    )
    assert response.status_code == 200
    payload = logged_in_client.get(options_url).get_json()
    assert store.id not in {row["id"] for row in payload["destinations"]}
    assert BrandCapacity.query.one().capacity == 0


def test_transfer_page_embeds_catalog_and_removed_routes_are_gone(logged_in_client):
    page = logged_in_client.get("/transfers-page").get_data(as_text=True)

    assert "const BRANDS_BY_SEGMENT" in page
    assert '"BAMB"' in page
    assert "/transfer-options" in page
    assert "/catalog" not in page
    assert "/capacity-check" not in page
    assert logged_in_client.get("/catalog").status_code == 404
    assert logged_in_client.get("/capacity-check").status_code == 404
    assert logged_in_client.get("/capacity-groups").status_code == 404
    assert logged_in_client.get("/transfer-stores").status_code == 404


def login_brand_user(client, brand_scope):
    user = User(username="branduser", role="supply_chain", brand_scope=brand_scope)
    user.set_password("secret123")
    db.session.add(user)
    db.session.commit()
    assert client.post("/login", json={"username": "branduser", "password": "secret123"}).status_code == 200


@pytest.mark.parametrize("brand_scope,allowed,blocked", [
    ("AWLAB", [("AWLAB", "KIDS"), ("ECOMM", "ADULTS")], [("BATA", "ADULTS"), ("ECCO", "ADULTS")]),
    ("BAMBINO", [("BAMB", "KIDS")], [("BATA", "ADULTS"), ("GEOX", "KIDS")]),
    ("BATA", [("BATA", "ADULTS")], [("BAMB", "KIDS"), ("ECOMM", "ADULTS")]),
    ("CORSO", [("CORSO", "ADULTS"), ("CORSO", "KIDS")], [("STUDIO", "ADULTS")]),
    ("SCARPIERA", [("SCARPIERA", "ADULTS")], [("STUDIO", "ADULTS")]),
    ("STUDIO", [("STUDIO", "ADULTS")], [("SCARPIERA", "ADULTS"), ("REPLAY", "ADULTS")]),
])
def test_brand_user_can_change_only_own_brands(client, brand_scope, allowed, blocked):
    store = add_store("City Store")
    login_brand_user(client, brand_scope)

    for brand, segment in allowed:
        response = client.put(f"/capacities/{store.id}/{brand}/{segment}", json={"capacity": 40})
        assert response.status_code == 200
    for brand, segment in blocked:
        response = client.put(f"/capacities/{store.id}/{brand}/{segment}", json={"capacity": 40})
        assert response.status_code == 403
    assert client.put(f"/stores/{store.id}/total-capacity", json={"capacity": 40}).status_code == 403
    assert sorted(c.brand for c in BrandCapacity.query.all()) == sorted(b for b, _ in allowed)


def test_capacities_page_lists_editable_brands(client, logged_in_client):
    assert "const EDITABLE_BRANDS = null;" in logged_in_client.get("/edit-capacities").get_data(as_text=True)
    logged_in_client.post("/logout")
    login_brand_user(client, "AWLAB")
    html = client.get("/edit-capacities").get_data(as_text=True)
    assert 'const EDITABLE_BRANDS = ["AWLAB", "ECOMM"];' in html


def test_brand_user_sees_only_stores_with_own_brands(client):
    awlab_store = add_store("Awlab Store")
    ecomm_store = add_store("Ecomm Store")
    bata_store = add_store("Bata Store")
    empty_store = add_store("Empty Store")
    add_stock(awlab_store, "AWLAB", 10)
    add_stock(awlab_store, "BATA", 5)
    add_stock(ecomm_store, "ECOMM", 3)
    add_stock(bata_store, "BATA", 8)
    db.session.commit()
    login_brand_user(client, "AWLAB")

    stores = client.get("/capacities").get_json()
    assert [s["store_name"] for s in stores] == ["Awlab Store", "Ecomm Store"]
    assert [p["brand"] for p in stores[0]["capacities"]] == ["AWLAB"]
    assert [p["brand"] for p in stores[1]["capacities"]] == ["ECOMM"]
    assert empty_store.name not in [s["store_name"] for s in stores]


def test_brand_user_plans_only_own_brands(client):
    source = add_store("Source")
    destination = add_store("Destination")
    now = datetime.now()
    bata_transfer = PlannedTransfer(
        brand="BATA", segment="ADULTS", quantity=5, submitted_at=now,
        from_store_id=source.id, to_store_id=destination.id,
    )
    awlab_transfer = PlannedTransfer(
        brand="AWLAB", segment="KIDS", quantity=3, submitted_at=now,
        from_store_id=source.id, to_store_id=destination.id,
    )
    db.session.add_all([bata_transfer, awlab_transfer])
    db.session.commit()
    login_brand_user(client, "AWLAB")

    html = client.get("/transfers-page").get_data(as_text=True)
    brands = json.loads(re.search(r"data-brands-by-segment='([^']*)'", html).group(1))
    assert brands == {"ADULTS": ["AWLAB", "ECOMM"], "KIDS": ["AWLAB"]}

    assert client.get("/transfer-options?brand=AWLAB&segment=KIDS").status_code == 200
    assert client.get("/transfer-options?brand=BATA&segment=ADULTS").status_code == 403

    response = client.post("/transfers", json={"transfers": [
        {"brand": "ECOMM", "segment": "ADULTS", "quantity": 2, "from_store_id": source.id, "to_store_id": destination.id},
        {"brand": "BATA", "segment": "ADULTS", "quantity": 2, "from_store_id": source.id, "to_store_id": destination.id},
    ]})
    assert response.status_code == 207
    assert response.get_json()["errors"] == [{"index": 1, "error": "you can only plan your own brands"}]

    assert {t["brand"] for t in client.get("/transfers").get_json()} == {"AWLAB", "ECOMM"}
    assert {t["brand"] for t in client.get("/view-transfers").get_json()} == {"AWLAB", "ECOMM"}
    assert client.delete(f"/transfers/{bata_transfer.id}").status_code == 403
    assert client.delete(f"/transfers/{awlab_transfer.id}").status_code == 200
    assert PlannedTransfer.query.filter_by(brand="BATA").count() == 1
