"""Keep historical rows intact. New observations need not represent tests."""
from alembic import op
import sqlalchemy as sa

revision = "e51b44134f05"
down_revision = "d41b44134f03"
branch_labels = depends_on = None


def upgrade():
    for table in ("health_records", "mastitis_records"):
        op.add_column(table, sa.Column("request_id", sa.UUID(), sa.ForeignKey("doctor_requests.id")))
        op.add_column(table, sa.Column("previous_id", sa.UUID(), sa.ForeignKey(table + ".id")))
        op.add_column(table, sa.Column("revisions", sa.JSON()))
        for field in ("treatment_start_date", "treatment_end_date"):
            op.add_column(table, sa.Column(field, sa.Date()))
    op.add_column("health_records", sa.Column("vaccination_date", sa.Date()))
    op.add_column("health_records", sa.Column("vaccination_completed", sa.Boolean()))
    op.add_column("mastitis_records", sa.Column("observed_date", sa.Date()))
    op.add_column("mastitis_records", sa.Column("recurrence", sa.Boolean()))
    op.alter_column("mastitis_records", "test_date", nullable=True)
    op.add_column("notifications", sa.Column("submission_id", sa.UUID()))
    op.add_column("notifications", sa.Column("case_id", sa.UUID(), sa.ForeignKey("mastitis_records.id")))
    op.add_column("notifications", sa.Column("health_id", sa.UUID(), sa.ForeignKey("health_records.id")))
    op.create_unique_constraint("uq_reminder_retry", "notifications", ["user_id", "submission_id"])


def downgrade():
    # Refuse to discard recorded clinical data or fabricate test dates.
    for table, fields in (
        ("notifications", ["submission_id", "case_id", "health_id"]),
        ("health_records", ["vaccination_date", "vaccination_completed"]),
        ("mastitis_records", ["observed_date", "recurrence"]),
    ):
        if table != "notifications":
            fields += ["previous_id", "request_id", "revisions", "treatment_start_date", "treatment_end_date"]
        populated = " OR ".join(field + " IS NOT NULL" for field in fields)
        if op.get_bind().scalar(sa.text(f"SELECT EXISTS (SELECT FROM {table} WHERE {populated})")):
            raise RuntimeError("Preserve clinical data by restoring the pre-upgrade backup.")
        for field in fields:
            op.drop_column(table, field)
    op.alter_column("mastitis_records", "test_date", nullable=False)
