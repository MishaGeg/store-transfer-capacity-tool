"""Add store location codes

Revision ID: c3f8a1d2e9b7
Revises: 27db4bdd6a21
Create Date: 2026-12-11 12:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

revision = "c3f8a1d2e9b7"
down_revision = "27db4bdd6a21"
branch_labels = None
depends_on = None

# A fixed copy of the company's code list (2026-12-11). Migrations must not
# import app code, so a later change to seed.py cannot change this step.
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


def upgrade():
    with op.batch_alter_table("stores", schema=None) as batch_op:
        batch_op.add_column(sa.Column("location_code", sa.String(length=20), nullable=True))
        batch_op.create_unique_constraint("uq_stores_location_code", ["location_code"])

    # Fill codes for stores that already exist, matched by name. On an empty
    # database this updates nothing; seed.py sets the codes when it creates stores.
    update = sa.text("UPDATE stores SET location_code = :code WHERE name = :name")
    for name, code in LOCATION_CODES.items():
        op.execute(update.bindparams(code=code, name=name))


def downgrade():
    with op.batch_alter_table("stores", schema=None) as batch_op:
        batch_op.drop_constraint("uq_stores_location_code", type_="unique")
        batch_op.drop_column("location_code")
