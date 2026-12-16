import sqlalchemy as sa
from alembic import op

revision = "a4d7e2b9c351"
down_revision = "e7a1c3f5b902"
branch_labels = None
depends_on = None

CAPACITY_GROUP_PAIRS = {
    "BATABAMBINO": (("BATA", "ADULTS"), ("BAMB", "KIDS"), ("ECCO", "KIDS"), ("GEOX", "KIDS")),
    "CORSO": (("CORSO", "ADULTS"), ("CORSO", "KIDS")),
    "ECCO ADULTS": (("ECCO", "ADULTS"),),
    "GEOX ADULTS": (("GEOX", "ADULTS"),),
    "SCARPIERA": (("SCARPIERA", "ADULTS"),),
    "STUDIO": (("STUDIO", "ADULTS"),),
}

TRANSFER_GROUP_PAIRS = {
    "BATABAMBINO": (("BATA", "ADULTS"), ("BAMB", "KIDS")),
    "ECCO KIDS": (("ECCO", "KIDS"),),
    "GEOX KIDS": (("GEOX", "KIDS"),),
    "CORSO": (("CORSO", "ADULTS"), ("CORSO", "KIDS")),
    "ECCO ADULTS": (("ECCO", "ADULTS"),),
    "GEOX ADULTS": (("GEOX", "ADULTS"),),
    "SCARPIERA": (("SCARPIERA", "ADULTS"),),
    "STUDIO": (("STUDIO", "ADULTS"),),
}

CAPACITY_GROUP_CHECK = (
    "brand_group IN ('BATABAMBINO', 'CORSO', 'ECCO ADULTS', 'GEOX ADULTS', "
    "'SCARPIERA', 'STUDIO')"
)

TRANSFER_GROUP_CHECK = (
    "brand_group IN ('BATABAMBINO', 'ECCO KIDS', 'GEOX KIDS', 'CORSO', "
    "'ECCO ADULTS', 'GEOX ADULTS', 'SCARPIERA', 'STUDIO')"
)


def set_groups(table, group_pairs):
    for group, pairs in group_pairs.items():
        for brand, segment in pairs:
            op.execute(
                sa.text(
                    f"UPDATE {table} SET brand_group = :group "
                    "WHERE brand = :brand AND segment = :segment"
                ).bindparams(group=group, brand=brand, segment=segment)
            )
    op.execute(sa.text(f"DELETE FROM {table} WHERE brand_group IS NULL"))


def set_pairs(table, group_pairs):
    for group, pairs in group_pairs.items():
        brand, segment = pairs[0]
        op.execute(
            sa.text(
                f"UPDATE {table} SET brand = :brand, segment = :segment "
                "WHERE brand_group = :group"
            ).bindparams(group=group, brand=brand, segment=segment)
        )


def upgrade():
    op.add_column("capacities", sa.Column("brand_group", sa.String(length=20), nullable=True))
    set_groups("capacities", CAPACITY_GROUP_PAIRS)
    op.execute(
        sa.text(
            "UPDATE capacities SET capacity = merged.total "
            "FROM (SELECT MIN(id) AS keep_id, SUM(capacity) AS total "
            "FROM capacities GROUP BY store_id, brand_group) AS merged "
            "WHERE capacities.id = merged.keep_id"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM capacities WHERE id NOT IN "
            "(SELECT MIN(id) FROM capacities GROUP BY store_id, brand_group)"
        )
    )
    with op.batch_alter_table("capacities", schema=None) as batch_op:
        batch_op.drop_constraint("unique_brand_capacity_store_id_brand_segment", type_="unique")
        batch_op.drop_constraint("check_capacity_segment", type_="check")
        batch_op.drop_column("brand")
        batch_op.drop_column("segment")
        batch_op.alter_column("brand_group", existing_type=sa.String(length=20), nullable=False)
        batch_op.create_unique_constraint(
            "unique_capacity_store_id_brand_group", ["store_id", "brand_group"]
        )
        batch_op.create_check_constraint("check_capacity_brand_group", CAPACITY_GROUP_CHECK)

    op.add_column("transfers", sa.Column("brand_group", sa.String(length=20), nullable=True))
    set_groups("transfers", TRANSFER_GROUP_PAIRS)
    with op.batch_alter_table("transfers", schema=None) as batch_op:
        batch_op.drop_constraint("check_transfer_segment", type_="check")
        batch_op.drop_column("brand")
        batch_op.drop_column("segment")
        batch_op.alter_column("brand_group", existing_type=sa.String(length=20), nullable=False)
        batch_op.create_check_constraint("check_transfer_brand_group", TRANSFER_GROUP_CHECK)


def downgrade():
    op.add_column("transfers", sa.Column("brand", sa.String(length=50), nullable=True))
    op.add_column("transfers", sa.Column("segment", sa.String(length=10), nullable=True))
    set_pairs("transfers", TRANSFER_GROUP_PAIRS)
    with op.batch_alter_table("transfers", schema=None) as batch_op:
        batch_op.drop_constraint("check_transfer_brand_group", type_="check")
        batch_op.drop_column("brand_group")
        batch_op.alter_column("brand", existing_type=sa.String(length=50), nullable=False)
        batch_op.alter_column("segment", existing_type=sa.String(length=10), nullable=False)
        batch_op.create_check_constraint("check_transfer_segment", "segment IN ('ADULTS', 'KIDS')")

    op.add_column("capacities", sa.Column("brand", sa.String(length=50), nullable=True))
    op.add_column("capacities", sa.Column("segment", sa.String(length=10), nullable=True))
    set_pairs("capacities", CAPACITY_GROUP_PAIRS)
    with op.batch_alter_table("capacities", schema=None) as batch_op:
        batch_op.drop_constraint("check_capacity_brand_group", type_="check")
        batch_op.drop_constraint("unique_capacity_store_id_brand_group", type_="unique")
        batch_op.drop_column("brand_group")
        batch_op.alter_column("brand", existing_type=sa.String(length=50), nullable=False)
        batch_op.alter_column("segment", existing_type=sa.String(length=10), nullable=False)
        batch_op.create_unique_constraint(
            "unique_brand_capacity_store_id_brand_segment", ["store_id", "brand", "segment"]
        )
        batch_op.create_check_constraint("check_capacity_segment", "segment IN ('ADULTS', 'KIDS')")
