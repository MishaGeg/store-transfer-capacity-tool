import sqlalchemy as sa
from alembic import op

revision = "d3f8b2c6a14e"
down_revision = "c9e2a4f6b718"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("brand_scope", sa.String(length=20), nullable=True))
        batch_op.create_check_constraint(
            "check_user_brand_scope",
            "brand_scope IS NULL OR (role = 'supply_chain' AND brand_scope IN "
            "('AWLAB', 'BAMBINO', 'BATA', 'CORSO', 'SCARPIERA', 'STUDIO'))",
        )

    op.execute(sa.text(
        "UPDATE users SET brand_scope = UPPER(username) "
        "WHERE role = 'supply_chain' "
        "AND username IN ('awlab', 'bambino', 'bata', 'corso', 'scarpiera', 'studio')"
    ))


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("check_user_brand_scope", type_="check")
        batch_op.drop_column("brand_scope")
