"""One durable inbox offer per Doctor and request."""
from alembic import op
import sqlalchemy as sa

revision = "f61b44134f06"
down_revision = "e51b44134f05"
branch_labels = depends_on = None


def upgrade():
    op.execute("ALTER TYPE request_status ADD VALUE IF NOT EXISTS 'UNAVAILABLE'")
    for key in ("latitude", "longitude"):
        op.add_column("doctor_profiles", sa.Column(key, sa.Numeric(10, 7)))
    op.add_column("doctor_requests", sa.Column("submission_id", sa.UUID()))
    op.create_unique_constraint("uq_dispatch_submission", "doctor_requests", ["farmer_id", "submission_id"])
    op.create_table(
        "doctor_offers",
        sa.Column("request_id", sa.UUID(), sa.ForeignKey("doctor_requests.id"), primary_key=True),
        sa.Column("doctor_id", sa.UUID(), sa.ForeignKey("doctor_profiles.id"), primary_key=True),
        sa.Column("distance_km", sa.Float()),
        sa.Column("offered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True)),
        sa.Column("responded_at", sa.DateTime(timezone=True)),
        sa.Column("outcome", sa.String(20), nullable=False),
    )
    op.create_index("uq_open_offer", "doctor_offers", ["request_id"], unique=True,
                    postgresql_where=sa.text("outcome = 'PENDING'"))
    op.create_index("ix_offer_inbox", "doctor_offers", ["doctor_id", "outcome"])
    op.execute("""INSERT INTO doctor_offers(request_id,doctor_id,offered_at,outcome)
                  SELECT id,doctor_id,requested_at,'PENDING' FROM doctor_requests
                  WHERE status='PENDING' AND doctor_id IS NOT NULL""")


def downgrade():
    raise RuntimeError("Restore the pre-dispatch backup to retain response history.")
