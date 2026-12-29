import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("repo", sa.String, nullable=False),
        sa.Column("pr", sa.Integer, nullable=False),
        sa.Column("sha", sa.String, nullable=False),
        sa.Column("installation", sa.BigInteger, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("error", sa.String),
        sa.Column("findings", sa.JSON),
        sa.UniqueConstraint("repo", "pr", "sha"),
    )


def downgrade() -> None:
    op.drop_table("jobs")
