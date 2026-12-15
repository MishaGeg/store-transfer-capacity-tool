import sqlalchemy as sa
from alembic import op

revision = "f2a6c9d4b813"
down_revision = "e8b3d5f1a926"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("DELETE FROM capacities")
    with op.batch_alter_table("capacities") as batch:
        batch.drop_constraint("unique_brand_capacity_store_id_brand", type_="unique")
        batch.add_column(sa.Column("segment", sa.String(length=10), nullable=False))
        batch.create_unique_constraint(
            "unique_brand_capacity_store_id_brand_segment",
            ["store_id", "brand", "segment"],
        )
        batch.create_check_constraint(
            "check_capacity_segment", "segment IN ('ADULTS', 'KIDS')"
        )


def downgrade():
    op.execute("DELETE FROM capacities")
    with op.batch_alter_table("capacities") as batch:
        batch.drop_constraint("check_capacity_segment", type_="check")
        batch.drop_constraint("unique_brand_capacity_store_id_brand_segment", type_="unique")
        batch.drop_column("segment")
        batch.create_unique_constraint(
            "unique_brand_capacity_store_id_brand", ["store_id", "brand"]
        )
