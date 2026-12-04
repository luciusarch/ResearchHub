"""Allow reading library edit versions under the existing project RLS policy."""

from alembic import op

revision = "0029_library_version_read"
down_revision = "0028_mentor_session_commands"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("GRANT SELECT (edit_version) ON public.research_resources TO rh_app")


def downgrade():
    op.execute("REVOKE SELECT (edit_version) ON public.research_resources FROM rh_app")
