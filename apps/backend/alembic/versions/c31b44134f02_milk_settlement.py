"""Keep sales and receipts separate from production."""
from alembic import op
import sqlalchemy as sa

revision = "c31b44134f02"
down_revision = "b20aa903dc18"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("milk_supplies",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("record_id", sa.UUID(), sa.ForeignKey("milk_records.id"), nullable=False, index=True),
        sa.Column("center_id", sa.UUID(), sa.ForeignKey("milk_centers.id"), nullable=False, index=True),
        sa.Column("supply_date", sa.Date(), nullable=False),
        sa.Column("litres", sa.Numeric(10, 2), nullable=False),
        sa.Column("rate", sa.Numeric(10, 2), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.CheckConstraint("litres > 0 AND rate >= 0 AND amount = round(litres * rate, 2)"))
    op.create_table("milk_receipts",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("supply_id", sa.UUID(), sa.ForeignKey("milk_supplies.id"), nullable=False, index=True),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.CheckConstraint("amount > 0"))


def downgrade():
    op.drop_table("milk_receipts")
    op.drop_table("milk_supplies")
