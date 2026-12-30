"""Snapshot feed percentages and versioned calculator inputs."""
import sqlalchemy as sa
from alembic import op

revision = "d41b44134f03"
down_revision = "c31b44134f02"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("feed_types", "feed_records"):
        op.add_column(table, sa.Column("dry_matter_percent", sa.Numeric(5, 2)))
        op.create_check_constraint("ck_" + table + "_dry_matter", table,
                                   "dry_matter_percent BETWEEN 0 AND 100")
    op.create_table("dmi_calculations",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("farmer_id", sa.UUID(), sa.ForeignKey("farmer_profiles.id"), nullable=False, index=True),
        sa.Column("animal_id", sa.UUID(), sa.ForeignKey("animals.id")),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("version", sa.String(60), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))


def downgrade():
    op.drop_table("dmi_calculations")
    for table in ("feed_records", "feed_types"):
        op.drop_constraint("ck_" + table + "_dry_matter", table, type_="check")
        op.drop_column(table, "dry_matter_percent")
