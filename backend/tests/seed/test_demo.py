from app.seed.dataset import generate

from .support import assert_inventory, reference_time


def test_demo_dataset_full_inventory_on_postgresql(migrated_db):
    with migrated_db.engine.connect() as connection:
        dataset = generate("demo", 42, reference_time(connection))
    manifest = migrated_db.run(dataset)
    assert_inventory(migrated_db, dataset, manifest)
    assert manifest["observed_counts"] == {
        "roles": 6,
        "users": 310,
        "user_roles": 313,
        "skills": 60,
        "user_skills": 1250,
        "opportunities": 40,
        "projects": 100,
        "project_members": 350,
        "project_skills": 300,
        "project_advisors": 80,
        "milestones": 250,
        "tasks": 1000,
        "research_resources": 300,
        "mentor_sessions": 180,
        "budgets": 80,
        "expenses": 500,
        "applications": 60,
        "application_evaluations": 100,
        "recommendation_profiles": 0,
        "audit_logs": 0,
    }
