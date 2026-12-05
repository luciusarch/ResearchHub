"""Allow the restricted runtime to read only the installed revision value."""

from alembic import op

revision = "0031_observatory_revision_read"
down_revision = "0030_library_runtime_contract"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("GRANT SELECT (version_num) ON public.alembic_version TO rh_app")


def downgrade():
    op.execute("REVOKE SELECT (version_num) ON public.alembic_version FROM rh_app")
