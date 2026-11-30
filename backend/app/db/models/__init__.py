"""Register all ResearchHub mappings on the shared metadata."""

from app.db.models import identity, projects, assignments, project_work, records, profiles

__all__ = ['identity', 'projects', 'assignments', 'project_work', 'records', 'profiles']
