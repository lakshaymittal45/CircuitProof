"""Add Firebase stable identity and login tracking."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_0004"
down_revision = "20261220_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {item["name"] for item in inspector.get_columns("users")}
    if "firebase_uid" not in columns:
        op.add_column("users", sa.Column("firebase_uid", sa.String(128), nullable=True))
        op.create_index("ix_users_firebase_uid", "users", ["firebase_uid"], unique=True)
    if "last_login_at" not in columns:
        op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    indexes = {item["name"] for item in inspector.get_indexes("users")}
    if "ix_users_firebase_uid" in indexes:
        op.drop_index("ix_users_firebase_uid", table_name="users")
    columns = {item["name"] for item in inspector.get_columns("users")}
    if "last_login_at" in columns:
        op.drop_column("users", "last_login_at")
    if "firebase_uid" in columns:
        op.drop_column("users", "firebase_uid")
