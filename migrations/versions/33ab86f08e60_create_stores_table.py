import sqlalchemy as sa
from alembic import op

revision = '33ab86f08e60'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():

    op.create_table('stores',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('type', sa.String(length=20), nullable=False),
    sa.CheckConstraint("type IN ('store', 'warehouse')", name='check_store_type'),
    sa.PrimaryKeyConstraint('id')
    )



def downgrade():

    op.drop_table('stores')
