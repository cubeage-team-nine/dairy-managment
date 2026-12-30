"""Preserve existing access and record successful offline operations."""
from alembic import op
import sqlalchemy as sa

revision = "b81b44134f08"
down_revision = "a71b44134f07"


def upgrade():
    op.add_column("farmer_profiles", sa.Column("plan", sa.String(12), nullable=False,
                                              server_default="UNLIMITED"))
    op.alter_column("farmer_profiles", "plan", server_default="FREE")
    op.create_check_constraint("ck_farmer_plan", "farmer_profiles",
                               "plan IN ('FREE', 'UNLIMITED')")
    op.create_table("offline_receipts",
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("operation_id", sa.UUID(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False))


def downgrade():
    op.drop_table("offline_receipts")
    op.drop_column("farmer_profiles", "plan")
