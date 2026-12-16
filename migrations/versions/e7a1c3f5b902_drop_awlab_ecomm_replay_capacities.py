import sqlalchemy as sa
from alembic import op

revision = "e7a1c3f5b902"
down_revision = "d3f8b2c6a14e"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(sa.text("DELETE FROM capacities WHERE brand IN ('AWLAB', 'ECOMM', 'REPLAY')"))
    op.execute(sa.text("DELETE FROM users WHERE brand_scope = 'AWLAB'"))

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("check_user_brand_scope", type_="check")
        batch_op.create_check_constraint(
            "check_user_brand_scope",
            "brand_scope IS NULL OR (role = 'supply_chain' AND brand_scope IN "
            "('BAMBINO', 'BATA', 'CORSO', 'SCARPIERA', 'STUDIO'))",
        )


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("check_user_brand_scope", type_="check")
        batch_op.create_check_constraint(
            "check_user_brand_scope",
            "brand_scope IS NULL OR (role = 'supply_chain' AND brand_scope IN "
            "('AWLAB', 'BAMBINO', 'BATA', 'CORSO', 'SCARPIERA', 'STUDIO'))",
        )
