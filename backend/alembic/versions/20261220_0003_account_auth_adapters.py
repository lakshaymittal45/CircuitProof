"""Add Google and phone account fields plus phone OTP challenges."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_0003"
down_revision = "20261220_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {item["name"] for item in inspector.get_columns("users")}
    if "phone" not in columns:
        op.add_column("users", sa.Column("phone", sa.String(32), nullable=True))
    if "google_subject" not in columns:
        op.add_column("users", sa.Column("google_subject", sa.String(255), nullable=True))
    if "auth_provider" not in columns:
        op.add_column("users", sa.Column("auth_provider", sa.String(32), nullable=False, server_default="password"))
    if "avatar_url" not in columns:
        op.add_column("users", sa.Column("avatar_url", sa.String(512), nullable=True))

    tables = set(inspector.get_table_names())
    if "phone_otp_challenges" not in tables:
        op.create_table(
            "phone_otp_challenges",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("phone", sa.String(32), nullable=False),
            sa.Column("code_hash", sa.String(64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("verified", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_phone_otp_challenges_phone", "phone_otp_challenges", ["phone"])


def downgrade() -> None:
    op.drop_index("ix_phone_otp_challenges_phone", table_name="phone_otp_challenges")
    op.drop_table("phone_otp_challenges")
    op.drop_column("users", "avatar_url")
    op.drop_column("users", "auth_provider")
    op.drop_column("users", "google_subject")
    op.drop_column("users", "phone")
