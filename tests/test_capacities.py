import json
import re
from datetime import datetime, timedelta

import pytest

from catalog import capacity_group_of, capacity_group_pairs
from models import BrandCapacity, PlannedTransfer, StockSnapshot, Store, User, db


def add_store(name, store_type="store", location_code=None):
    store = Store(name=name, type=store_type, location_code=location_code)
    db.session.add(store)
    db.session.commit()
    return store


def add_capacity(store, brand_group, capacity):
    row = BrandCapacity(store_id=store.id, brand_group=brand_group, capacity=capacity)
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


def add_transfer(source, destination, brand_group, quantity, days_old=0):
    row = PlannedTransfer(
        from_store_id=source.id,
        to_store_id=destination.id,
        brand_group=brand_group,
        quantity=quantity,
        submitted_at=datetime.now() - timedelta(days=days_old),
    )
    db.session.add(row)
    db.session.commit()
    return row


def destination(payload, store_id):
    return next(store for store in payload["destinations"] if store["id"] == store_id)


def options(client, brand_group):
    return client.get("/transfer-options", query_string={"brand_group": brand_group})


def test_catalog_maps_transfer_groups_to_capacity_groups():
    assert capacity_group_of("BATABAMBINO") == "BATABAMBINO"
    assert capacity_group_of("ECCO KIDS") == "BATABAMBINO"
    assert capacity_group_of("GEOX KIDS") == "BATABAMBINO"
    assert capacity_group_of("CORSO") == "CORSO"
    assert capacity_group_of("ECCO ADULTS") == "ECCO ADULTS"
    assert capacity_group_of("ECCO") is None
    assert capacity_group_pairs("BATABAMBINO") == [
        ("BATA", "ADULTS"), ("BAMB", "KIDS"), ("ECCO", "KIDS"), ("GEOX", "KIDS"),
    ]
    assert capacity_group_pairs("CORSO") == [("CORSO", "ADULTS"), ("CORSO", "KIDS")]


def test_capacity_list_shows_only_stocked_groups_of_visible_retail_stores(logged_in_client):
    alpha = add_store("Alpha")
    beta = add_store("Beta")
    corso = add_store("Corso")
    hidden = add_store("Hidden", location_code="AW1-0105")
    warehouse = add_store("Warehouse", "warehouse")
    add_stock(warehouse, "ECCO", 20)
    add_stock(hidden, "ECCO", 20)
    add_capacity(alpha, "ECCO ADULTS", 0)
    add_capacity(alpha, "BATABAMBINO", 7)
    add_capacity(alpha, "CORSO", 50)
    add_stock(alpha, "ECCO", 5)
    add_stock(alpha, "ECCO", 3, segment="KIDS")
    add_stock(alpha, "GEOX", 4)
    add_stock(alpha, "CORSO", 9, category="SLIPPERS")
    add_stock(alpha, "SCARPIERA", 0)
    add_stock(alpha, "OKAIDI", 8, segment="KIDS")
    add_stock(beta, "BAMB", 0, segment="KIDS")
    add_capacity(corso, "CORSO", 80)
    add_stock(corso, "CORSO", 10, segment="KIDS")
    alpha.total_capacity = 500
    corso.total_capacity = 80
    db.session.commit()

    response = logged_in_client.get("/capacities")

    assert response.status_code == 200
    assert response.get_json() == [
        {
            "store_id": alpha.id,
            "store_name": "Alpha",
            "total_capacity": 500,
            "capacities": [
                {"brand_group": "BATABAMBINO", "capacity": 7},
                {"brand_group": "ECCO ADULTS", "capacity": 0},
                {"brand_group": "GEOX ADULTS", "capacity": None},
            ],
            "total_only_group": None,
        },
        {
            "store_id": beta.id,
            "store_name": "Beta",
            "total_capacity": None,
            "capacities": [],
            "total_only_group": None,
        },
        {
            "store_id": corso.id,
            "store_name": "Corso",
            "total_capacity": 80,
            "capacities": [{"brand_group": "CORSO", "capacity": 80}],
            "total_only_group": "CORSO",
        },
    ]


def test_capacity_update_creates_updates_and_rejects_invalid_input(logged_in_client):
    store = add_store("City Store")
    url = f"/capacities/{store.id}/BATABAMBINO"

    assert logged_in_client.put(url, json={"capacity": 42}).get_json() == {
        "brand_group": "BATABAMBINO",
        "capacity": 42,
    }
    assert logged_in_client.put(url, json={"capacity": 0}).get_json()["capacity"] == 0
    assert BrandCapacity.query.one().capacity == 0
    assert logged_in_client.put(url, json={"capacity": -1}).status_code == 400
    assert logged_in_client.put(url, json={"capacity": "many"}).status_code == 400
    assert logged_in_client.put(f"/capacities/{store.id}/ECCO%20KIDS", json={"capacity": 1}).status_code == 404
    assert logged_in_client.put(f"/capacities/{store.id}/ECCO", json={"capacity": 1}).status_code == 404
    assert logged_in_client.put(f"/capacities/{store.id}/ECCO/ADULTS", json={"capacity": 1}).status_code == 404
    assert logged_in_client.put("/capacities/999/STUDIO", json={"capacity": 1}).status_code == 404
    assert db.session.get(Store, store.id).total_capacity is None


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
    assert logged_in_client.put(f"/capacities/{store.id}/ECCO%20ADULTS", json={"capacity": 50}).status_code == 200


@pytest.mark.parametrize("fixture,expected", [("logged_in_client", "false"), ("admin_client", "true")])
def test_capacities_page_shows_total_edit_only_to_admin(request, fixture, expected):
    response = request.getfixturevalue(fixture).get("/edit-capacities")
    html = response.get_data(as_text=True)
    assert f"const CAN_EDIT_TOTAL = {expected};" in html


def test_corso_only_store_keeps_capacity_and_total_as_one_number(admin_client):
    store = add_store("Corso Store")
    add_capacity(store, "CORSO", 100)
    add_stock(store, "CORSO", 40)
    add_stock(store, "CORSO", 10, segment="KIDS")

    assert admin_client.put(f"/capacities/{store.id}/CORSO", json={"capacity": 300}).status_code == 200
    assert db.session.get(Store, store.id).total_capacity == 300

    assert admin_client.put(f"/stores/{store.id}/total-capacity", json={"capacity": 250}).status_code == 200
    assert BrandCapacity.query.one().capacity == 250
    assert db.session.get(Store, store.id).total_capacity == 250


def test_corso_store_with_other_brands_keeps_capacity_and_total_apart(admin_client):
    store = add_store("Mixed Store")
    add_capacity(store, "CORSO", 100)
    add_stock(store, "CORSO", 40)
    add_stock(store, "AWLAB", 5)
    store.total_capacity = 900
    db.session.commit()

    assert admin_client.put(f"/capacities/{store.id}/CORSO", json={"capacity": 300}).status_code == 200
    assert db.session.get(Store, store.id).total_capacity == 900

    assert admin_client.put(f"/stores/{store.id}/total-capacity", json={"capacity": 800}).status_code == 200
    assert BrandCapacity.query.one().capacity == 300


def test_transfer_options_calculate_group_and_total_free_space(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    other_store = add_store("Other")
    destination_store.total_capacity = 1000
    db.session.commit()
    add_capacity(destination_store, "BATABAMBINO", 300)
    add_stock(destination_store, "BATA", 100)
    add_stock(destination_store, "BAMB", 50, segment="KIDS")
    add_stock(destination_store, "ECCO", 20, segment="KIDS")
    add_stock(destination_store, "GEOX", 200)
    add_stock(destination_store, "UNKNOWN", 25)
    add_stock(destination_store, "BAMB", 400, segment="KIDS", category="SLIPPERS")
    add_stock(other_store, "BATA", 999)
    add_transfer(source, destination_store, "ECCO KIDS", 30)
    add_transfer(source, destination_store, "GEOX ADULTS", 20)
    add_transfer(source, destination_store, "BATABAMBINO", 500, days_old=6)
    add_transfer(destination_store, source, "BATABAMBINO", 70)

    for brand_group in ("BATABAMBINO", "ECCO KIDS", "GEOX KIDS"):
        row = destination(options(logged_in_client, brand_group).get_json(), destination_store.id)
        assert row["free_space"] == 100
        assert row["capacity"] == 300
        assert row["total_free_space"] == 555
        assert row["total_capacity"] == 1000


def test_transfer_options_total_free_space_is_none_when_unset_and_can_be_negative(logged_in_client):
    unset = add_store("Unset total")
    overfull = add_store("Overfull total")
    warehouse = add_store("Warehouse", "warehouse")
    add_capacity(unset, "ECCO ADULTS", 100)
    add_capacity(overfull, "ECCO ADULTS", 100)
    overfull.total_capacity = 10
    db.session.commit()
    add_stock(overfull, "BATA", 11)

    payload = options(logged_in_client, "ECCO ADULTS").get_json()

    assert destination(payload, unset.id)["total_free_space"] is None
    assert destination(payload, overfull.id)["total_free_space"] == -1
    assert destination(payload, warehouse.id)["total_free_space"] is None
    assert destination(payload, warehouse.id)["capacity"] is None


def test_transfer_options_keep_capacity_groups_separate(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    add_capacity(destination_store, "ECCO ADULTS", 100)
    add_capacity(destination_store, "BATABAMBINO", 100)
    add_stock(destination_store, "ECCO", 10)
    add_stock(destination_store, "ECCO", 15, segment="KIDS")
    add_transfer(source, destination_store, "ECCO ADULTS", 3)
    add_transfer(source, destination_store, "ECCO KIDS", 4)

    adults = options(logged_in_client, "ECCO ADULTS").get_json()
    kids = options(logged_in_client, "ECCO KIDS").get_json()

    assert destination(adults, destination_store.id)["free_space"] == 87
    assert destination(kids, destination_store.id)["free_space"] == 81


def test_transfer_options_ignore_old_transfers(logged_in_client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    add_capacity(destination_store, "STUDIO", 10000)
    add_transfer(source, destination_store, "STUDIO", 1000, days_old=6)

    payload = options(logged_in_client, "STUDIO").get_json()

    assert destination(payload, destination_store.id)["free_space"] == 10000


def test_transfer_options_use_transfer_group_sources_and_capacity_group_destinations(logged_in_client):
    ecco_source = add_store("Ecco Kids Source")
    bata_source = add_store("Bata Source")
    kids_destination = add_store("Kids Destination")
    adult_destination = add_store("Adult Destination")
    warehouse = add_store("Warehouse", "warehouse")
    add_stock(ecco_source, "ECCO", 4, segment="KIDS")
    add_stock(bata_source, "BATA", 7)
    add_capacity(kids_destination, "BATABAMBINO", 100)
    add_capacity(adult_destination, "ECCO ADULTS", 100)

    response = options(logged_in_client, "ECCO KIDS")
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
    gamarj = add_store("WH_Gamarj", "warehouse", "WH-GAMARJ")
    konserv = add_store("WH_Konserv", "warehouse", "WH-KONSERV")

    payload = options(logged_in_client, "ECCO ADULTS").get_json()

    assert {store["id"] for store in payload["sources"]} == {gamarj.id, konserv.id}
    assert {store["id"] for store in payload["destinations"]} == {konserv.id}


def test_transfer_options_reject_unknown_brand_group(logged_in_client):
    assert options(logged_in_client, "ECCO").status_code == 400
    assert options(logged_in_client, "AWLAB").status_code == 400
    assert logged_in_client.get("/transfer-options").status_code == 400


def test_zero_capacity_hides_retail_destination_but_not_sources_or_warehouses(logged_in_client):
    zero = add_store("Zero capacity")
    unset = add_store("Unset capacity")
    full = add_store("Full store")
    overfull = add_store("Overfull store")
    zero_warehouse = add_store("Zero warehouse", "warehouse")
    unset_warehouse = add_store("Unset warehouse", "warehouse")
    for store, capacity in ((zero, 0), (full, 10), (overfull, 10), (zero_warehouse, 0)):
        add_capacity(store, "SCARPIERA", capacity)
    for store, quantity in ((zero, 1), (full, 10), (overfull, 11)):
        add_stock(store, "SCARPIERA", quantity)

    response = options(logged_in_client, "SCARPIERA")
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
    add_capacity(store, "GEOX ADULTS", 100)
    assert destination(options(logged_in_client, "GEOX ADULTS").get_json(), store.id)

    response = logged_in_client.put(f"/capacities/{store.id}/GEOX%20ADULTS", json={"capacity": 0})
    assert response.status_code == 200
    payload = options(logged_in_client, "GEOX ADULTS").get_json()
    assert store.id not in {row["id"] for row in payload["destinations"]}
    assert BrandCapacity.query.one().capacity == 0


def page_brand_groups(html):
    return json.loads(re.search(r"data-brand-groups='([^']*)'", html).group(1))


def test_transfer_page_embeds_brand_groups_and_removed_routes_are_gone(logged_in_client):
    page = logged_in_client.get("/transfers-page").get_data(as_text=True)

    assert page_brand_groups(page) == [
        "BATABAMBINO", "ECCO KIDS", "GEOX KIDS", "CORSO",
        "ECCO ADULTS", "GEOX ADULTS", "SCARPIERA", "STUDIO",
    ]
    assert "data-total-only-groups='[\"CORSO\"]'" in page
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
    ("BAMBINO", ["BATABAMBINO"], ["CORSO", "ECCO ADULTS"]),
    ("BATA", ["BATABAMBINO"], ["STUDIO", "GEOX ADULTS"]),
    ("CORSO", ["CORSO"], ["BATABAMBINO", "STUDIO"]),
    ("SCARPIERA", ["SCARPIERA"], ["STUDIO"]),
    ("STUDIO", ["STUDIO"], ["SCARPIERA", "ECCO ADULTS"]),
])
def test_brand_user_can_change_only_own_groups(client, brand_scope, allowed, blocked):
    store = add_store("City Store")
    login_brand_user(client, brand_scope)

    for group in allowed:
        response = client.put(f"/capacities/{store.id}/{group}", json={"capacity": 40})
        assert response.status_code == 200
    for group in blocked:
        response = client.put(f"/capacities/{store.id}/{group}", json={"capacity": 40})
        assert response.status_code == 403
    assert client.put(f"/stores/{store.id}/total-capacity", json={"capacity": 40}).status_code == 403
    assert sorted(c.brand_group for c in BrandCapacity.query.all()) == sorted(allowed)


def test_capacities_page_lists_editable_groups(client, logged_in_client):
    assert "const EDITABLE_GROUPS = null;" in logged_in_client.get("/edit-capacities").get_data(as_text=True)
    logged_in_client.post("/logout")
    login_brand_user(client, "BATA")
    html = client.get("/edit-capacities").get_data(as_text=True)
    assert 'const EDITABLE_GROUPS = ["BATABAMBINO"];' in html


def test_brand_user_sees_only_stores_with_own_groups(client):
    bata_store = add_store("Bata Store")
    kids_store = add_store("Kids Store")
    corso_store = add_store("Corso Store")
    add_stock(bata_store, "BATA", 10)
    add_stock(bata_store, "GEOX", 5)
    add_stock(kids_store, "ECCO", 3, segment="KIDS")
    add_stock(corso_store, "CORSO", 8)
    login_brand_user(client, "BAMBINO")

    stores = client.get("/capacities").get_json()
    assert [s["store_name"] for s in stores] == ["Bata Store", "Kids Store"]
    assert [p["brand_group"] for p in stores[0]["capacities"]] == ["BATABAMBINO"]
    assert [p["brand_group"] for p in stores[1]["capacities"]] == ["BATABAMBINO"]


def test_brand_user_plans_only_own_groups(client):
    source = add_store("Source")
    destination_store = add_store("Destination")
    corso_transfer = add_transfer(source, destination_store, "CORSO", 5)
    kids_transfer = add_transfer(source, destination_store, "GEOX KIDS", 3)
    login_brand_user(client, "BATA")

    html = client.get("/transfers-page").get_data(as_text=True)
    assert page_brand_groups(html) == ["BATABAMBINO", "ECCO KIDS", "GEOX KIDS"]

    assert options(client, "ECCO KIDS").status_code == 200
    assert options(client, "CORSO").status_code == 403

    response = client.post("/transfers", json={"transfers": [
        {"brand_group": "BATABAMBINO", "quantity": 2, "from_store_id": source.id, "to_store_id": destination_store.id},
        {"brand_group": "CORSO", "quantity": 2, "from_store_id": source.id, "to_store_id": destination_store.id},
    ]})
    assert response.status_code == 207
    assert response.get_json()["errors"] == [{"index": 1, "error": "you can only plan your own brands"}]

    assert {t["brand_group"] for t in client.get("/transfers").get_json()} == {"BATABAMBINO", "GEOX KIDS"}
    assert {t["brand_group"] for t in client.get("/view-transfers").get_json()} == {"BATABAMBINO", "GEOX KIDS"}
    assert client.delete(f"/transfers/{corso_transfer.id}").status_code == 403
    assert client.delete(f"/transfers/{kids_transfer.id}").status_code == 200
    assert PlannedTransfer.query.filter_by(brand_group="CORSO").count() == 1
