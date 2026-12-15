import sqlalchemy as sa
from alembic import op

revision = "e8b3d5f1a926"
down_revision = "c3f8a1d2e9b7"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("stores", schema=None) as batch_op:
        batch_op.add_column(sa.Column("total_capacity", sa.Integer(), nullable=True))
        batch_op.create_check_constraint("ck_stores_total_capacity_non_negative", "total_capacity >= 0")


def downgrade():
    with op.batch_alter_table("stores", schema=None) as batch_op:
        batch_op.drop_constraint("ck_stores_total_capacity_non_negative", type_="check")
        batch_op.drop_column("total_capacity")
