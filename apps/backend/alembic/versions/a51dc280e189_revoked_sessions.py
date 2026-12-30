"""Store only token fingerprints until expiration."""
from alembic import op
import sqlalchemy as sa

revision = "a51dc280e189"
down_revision = "c9301a8be214"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "revoked_sessions",
        sa.Column("fingerprint", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
    )


def downgrade():
    op.drop_table("revoked_sessions")
