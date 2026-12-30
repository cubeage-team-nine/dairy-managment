"""Archive PANs and retain existing animal identifiers."""
from alembic import op
import sqlalchemy as sa

revision = "b20aa903dc18"
down_revision = "a51dc280e189"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    if conn.execute(sa.text("""
        SELECT 1 FROM pans GROUP BY farm_id, lower(btrim(name)) HAVING count(*) > 1 LIMIT 1
    """)).first():
        raise RuntimeError("Duplicate PAN names found. Resolve with the owner before migrating.")
    op.add_column("pans", sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("animals", sa.Column("category", sa.String(40)))
    op.create_index("uq_pan_name_per_farm", "pans", ["farm_id", sa.text("lower(btrim(name))")], unique=True)


def downgrade():
    op.drop_index("uq_pan_name_per_farm", table_name="pans")
    op.drop_column("animals", "category")
    op.drop_column("pans", "archived")
