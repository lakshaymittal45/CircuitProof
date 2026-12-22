"""Create the initial CircuitProof schema.

Revision ID: 20261220_0001
"""
from alembic import op
from app.database.session import Base
from app.models import db_models  # noqa: F401

revision = "20261220_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
