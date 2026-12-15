import sqlalchemy as sa
from alembic import op

revision = "c9e2a4f6b718"
down_revision = "b5e1f7a3d962"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("check_user_role", type_="check")
        batch_op.create_check_constraint(
            "check_user_role",
            "role IN ('admin', 'supply_chain', 'store_manager')",
        )


def downgrade():
    op.execute(sa.text("UPDATE users SET role = 'supply_chain' WHERE role = 'admin'"))

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("check_user_role", type_="check")
        batch_op.create_check_constraint(
            "check_user_role",
            "role IN ('supply_chain', 'store_manager')",
        )
