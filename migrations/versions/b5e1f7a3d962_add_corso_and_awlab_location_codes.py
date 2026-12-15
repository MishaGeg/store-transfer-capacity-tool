import sqlalchemy as sa
from alembic import op

revision = "b5e1f7a3d962"
down_revision = "a7d3e5b9c240"
branch_labels = None
depends_on = None

LOCATION_CODES = {
    "Awlab_1 TB_Galery": "AW1-0105",
    "Awlab_2 Sab_CityMall": "AW1-0186",
    "Corso_ Batu_3_Metro": "CI1-6002",
    "Corso_ Kutsi_1_Karvasla": "CI1-4601",
    "Corso_ Kutsi_2_Chavch": "CI1-4602",
    "Corso_ Kutsi_3_Carrefour": "CI1-4603",
    "Corso_ Rustavi_Mall": "CI1-3701",
    "Corso_ Telavi_2": "CI1-2200",
    "Corso_ Zugd_Mall": "CI1-2101",
    "Corso_10_Agmash": "CI1-0102",
    "Corso_11 Pekini": "CI1-0160",
    "Corso_12_Gld_Mall": "CI2-0167",
    "Corso_3 Karvasla": "CI1-0101",
    "Corso_4 East_Point": "CI1-0182",
    "Corso_5 TB_Mall": "CI1-0131",
    "Corso_6 Sab_CityMall": "CI1-0186",
    "Corso_7 Gld_CityMall": "CI1-0167",
    "Cosro_ Batu_2_Goodwill": "CI1-6003",
}


def upgrade():
    update = sa.text("UPDATE stores SET location_code = :code WHERE name = :name")
    for name, code in LOCATION_CODES.items():
        op.execute(update.bindparams(code=code, name=name))


def downgrade():
    clear = sa.text("UPDATE stores SET location_code = NULL WHERE name = :name AND location_code = :code")
    for name, code in LOCATION_CODES.items():
        op.execute(clear.bindparams(code=code, name=name))
