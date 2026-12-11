import pytest
from sqlalchemy.exc import IntegrityError

from models import Store, db
from seed import LOCATION_CODES, STORES, seed_stores


def test_stores_endpoint_returns_location_codes(logged_in_client):
    db.session.add(Store(name="Bata_1 Chavch", type="store", location_code="BB1-0179"))
    db.session.add(Store(name="Store without code", type="store"))
    db.session.commit()

    response = logged_in_client.get("/stores")

    assert response.status_code == 200
    codes = {store["name"]: store["location_code"] for store in response.get_json()}
    assert codes == {"Bata_1 Chavch": "BB1-0179", "Store without code": None}


def test_seed_gives_every_store_its_location_code(client):
    db.session.add(Store(name="WH_Gamarj", type="warehouse"))
    db.session.commit()

    seed_stores()

    stores = {store.name: store.location_code for store in Store.query.all()}
    assert len(stores) == len(STORES)
    assert stores == LOCATION_CODES


def test_seed_keeps_an_existing_code_it_has_no_value_for(client, monkeypatch):
    db.session.add(Store(name="Bata_1 Chavch", type="store", location_code="BB1-0179"))
    db.session.commit()
    codes_without_bata_1 = {k: v for k, v in LOCATION_CODES.items() if k != "Bata_1 Chavch"}
    monkeypatch.setattr("seed.LOCATION_CODES", codes_without_bata_1)

    seed_stores()

    assert Store.query.filter_by(name="Bata_1 Chavch").one().location_code == "BB1-0179"


def test_location_code_must_be_unique(client):
    db.session.add(Store(name="First", type="store", location_code="BB1-0179"))
    db.session.add(Store(name="Second", type="store", location_code="BB1-0179"))

    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
