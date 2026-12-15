import sqlalchemy as sa
from alembic import op

revision = "a7d3e5b9c240"
down_revision = "f2a6c9d4b813"
branch_labels = None
depends_on = None

CORSO_STORES = (
    "Corso_ Batu_3_Metro",
    "Corso_ Kutsi_1_Karvasla",
    "Corso_ Kutsi_2_Chavch",
    "Corso_ Kutsi_3_Carrefour",
    "Corso_ Rustavi_Mall",
    "Corso_ Telavi_2",
    "Corso_ Zugd_Mall",
    "Corso_10_Agmash",
    "Corso_11 Pekini",
    "Corso_12_Gld_Mall",
    "Corso_3 Karvasla",
    "Corso_4 East_Point",
    "Corso_5 TB_Mall",
    "Corso_6 Sab_CityMall",
    "Corso_7 Gld_CityMall",
    "Cosro_ Batu_2_Goodwill",
)


def upgrade():
    insert = sa.text(
        "INSERT INTO stores (name, type) "
        "SELECT :name, 'store' WHERE NOT EXISTS (SELECT 1 FROM stores WHERE name = :name)"
    )
    for name in CORSO_STORES:
        op.execute(insert.bindparams(name=name))


def downgrade():
    names = sa.bindparam("names", value=list(CORSO_STORES), expanding=True)
    ids = sa.text("SELECT id FROM stores WHERE name IN :names").bindparams(names)
    for table, column in (
        ("capacities", "store_id"),
        ("stock_snapshots", "store_id"),
        ("transfers", "from_store_id"),
        ("transfers", "to_store_id"),
    ):
        op.execute(
            sa.text(f"DELETE FROM {table} WHERE {column} IN ({ids.text})").bindparams(names)
        )
    op.execute(sa.text("DELETE FROM stores WHERE name IN :names").bindparams(names))
