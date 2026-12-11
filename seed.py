from app import app
from models import Store, db

STORES = [
    ("ShoeGal_ Chavch", "store"),
    ("ICR_Shoes", "store"),
    ("WH_Gamarj", "warehouse"),
    ("ICR_Shoes East_Point", "store"),
    ("ICR_Shoes_ Batu_GR_Mall", "store"),
    ("Ecco_Geox_Out", "store"),
    ("ICR_Shoes TB_Mall", "store"),
    ("ShoeGal_9 Sab_CityMall", "store"),
    ("ShoeGal_10 Vazha", "store"),
    ("ShoeGal_ Batu_Gamsax", "store"),
    ("ICR_Shoes_2", "store"),
    ("ICR_Shoes TB_Galery", "store"),
    ("Bambino_2 EastPoint", "store"),
    ("Bata_ Batu_2_Metro", "store"),
    ("Bata_ Batu_Gamsax", "store"),
    ("Bata_ Kutsi", "store"),
    ("Bata_ Zugd_Mall", "store"),
    ("Bata_1 Chavch", "store"),
    ("Bata_2 Vazha", "store"),
    ("Bata_7 EastPoint", "store"),
    ("Bata_9 Sab_CityMall", "store"),
    ("BataScarp Gld_CityMall", "store"),
    ("Replay Sab_CityMall", "store"),
    ("Replay_Outlet", "store"),
    ("Scar_ Bat_Gamsax", "store"),
    ("Scar_2 Sab_CityMall", "store"),
    ("WH_Konserv", "warehouse"),
]

LOCATION_CODES = {
    "ShoeGal_ Chavch": "ST1-0179",
    "ICR_Shoes": "IC1-0131",
    "WH_Gamarj": "WH-GAMARJ",
    "ICR_Shoes East_Point": "IC1-0182",
    "ICR_Shoes_ Batu_GR_Mall": "IC1-6004",
    "Ecco_Geox_Out": "ST1-1300",
    "ICR_Shoes TB_Mall": "IC2-0131",
    "ShoeGal_9 Sab_CityMall": "ST1-0186",
    "ShoeGal_10 Vazha": "ST1-0177",
    "ShoeGal_ Batu_Gamsax": "ST1-6001",
    "ICR_Shoes_2": "IC1-0101",
    "ICR_Shoes TB_Galery": "IC1-0105",
    "Bambino_2 EastPoint": "BM1-0182",
    "Bata_ Batu_2_Metro": "BB1-6002",
    "Bata_ Batu_Gamsax": "BB1-6001",
    "Bata_ Kutsi": "BB1-4601",
    "Bata_ Zugd_Mall": "BB1-2101",
    "Bata_1 Chavch": "BB1-0179",
    "Bata_2 Vazha": "BB1-0177",
    "Bata_7 EastPoint": "BB1-0182",
    "Bata_9 Sab_CityMall": "BB1-0186",
    "BataScarp Gld_CityMall": "BB1-0167",
    "Replay Sab_CityMall": "RE1-0186",
    "Replay_Outlet": "RE1-0101",
    "Scar_ Bat_Gamsax": "SC1-6010",
    "Scar_2 Sab_CityMall": "SC1-0186",
    "WH_Konserv": "WH-KONSERV",
}


def seed_stores():
    created = 0
    updated = 0

    for name, store_type in STORES:
        existing = Store.query.filter_by(name=name).first()
        code = LOCATION_CODES.get(name)
        if code is None:
            print(f"Warning: no location code for {name!r}; NAV files cannot reach it.")

        if existing:
            existing.type = store_type
            if code is not None:
                existing.location_code = code
            updated += 1
        else:
            db.session.add(Store(name=name, type=store_type, location_code=code))
            created += 1

    db.session.commit()
    print(f"Done. Created: {created}, Updated: {updated}")


if __name__ == "__main__":
    with app.app_context():
        seed_stores()
