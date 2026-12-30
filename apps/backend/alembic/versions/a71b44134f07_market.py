"""Preserve originals when reversing expenses and confirming animal sales."""
from alembic import op
import sqlalchemy as sa

revision = "a71b44134f07"
down_revision = "f61b44134f06"
branch_labels = depends_on = None


def common():
    return [sa.Column("id", sa.UUID(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())]


def ref(key, table, nullable=True):
    return sa.Column(key, sa.UUID(), sa.ForeignKey(table + ".id"), nullable=nullable)


def upgrade():
    op.create_table("market_listings", *common(), ref("animal_id","animals",False),
                    ref("seller_id","farmer_profiles",False), ref("reviewed_by","users"),
                    ref("farm_id","farms"), ref("pan_id","pans"),
                    sa.Column("asking_price", sa.Numeric(12,2), nullable=False),
                    sa.Column("capacity", sa.Numeric(8,2)), sa.Column("lactation", sa.Integer()),
                    sa.Column("status", sa.String(20), nullable=False),
                    sa.Column("sale_date", sa.Date()), sa.Column("sale_amount", sa.Numeric(12,2)))
    op.create_index("uq_live_market_animal", "market_listings", ["animal_id"], unique=True,
                    postgresql_where=sa.text("status IN ('PENDING','APPROVED','SOLD')"))
    op.create_table("market_products", *common(), sa.Column("name", sa.String(150), nullable=False),
                    sa.Column("description", sa.Text()), sa.Column("category", sa.String(50), nullable=False),
                    sa.Column("active", sa.Boolean(), nullable=False))
    op.create_table("market_enquiries", *common(), ref("listing_id","market_listings"),
                    ref("product_id","market_products"), ref("farmer_id","farmer_profiles",False),
                    sa.Column("message", sa.Text(), nullable=False),
                    sa.CheckConstraint("num_nonnulls(listing_id, product_id) = 1"))
    for column in (ref("farm_id","farms"),ref("pan_id","pans"),sa.Column("reversal_date",sa.Date()),
                   sa.Column("reversal_reason",sa.Text()),sa.Column("submission_id",sa.UUID())):
        op.add_column("farm_expenses",column)
    op.create_unique_constraint("uq_expense_retry","farm_expenses",["farmer_id","submission_id"])


def downgrade():
    raise RuntimeError("Restore the pre-upgrade backup to retain marketplace and expense history.")
