"""Add account credentials and persistent project messages."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_0002"
down_revision = "20261220_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {item["name"] for item in inspector.get_columns("users")}
    if "password_salt" not in user_columns:
        op.add_column("users", sa.Column("password_salt", sa.String(64), nullable=True))
    if "password_hash" not in user_columns:
        op.add_column("users", sa.Column("password_hash", sa.String(128), nullable=True))
    tables = set(inspector.get_table_names())
    if "project_messages" not in tables:
        op.create_table(
            "project_messages",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role", sa.String(16), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_project_messages_project_id", "project_messages", ["project_id"])
    if "project_attachments" not in tables:
        op.create_table(
            "project_attachments",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("original_name", sa.String(255), nullable=False),
            sa.Column("stored_name", sa.String(255), nullable=False, unique=True),
            sa.Column("media_type", sa.String(128), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False),
            sa.Column("sha256", sa.String(64), nullable=False),
            sa.Column("status", sa.String(32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_project_attachments_project_id", "project_attachments", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_project_messages_project_id", table_name="project_messages")
    op.drop_table("project_messages")
    op.drop_index("ix_project_attachments_project_id", table_name="project_attachments")
    op.drop_table("project_attachments")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "password_salt")
