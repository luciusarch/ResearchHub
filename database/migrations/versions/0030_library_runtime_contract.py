"""Mark the required library read capability for restricted runtime startup."""

from alembic import op

revision = "0030_library_runtime_contract"
down_revision = "0029_library_version_read"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("COMMENT ON COLUMN public.research_resources.edit_version IS 'RH-020 required runtime read'")


def downgrade():
    op.execute("COMMENT ON COLUMN public.research_resources.edit_version IS NULL")
