from authorization.conftest import actor
from procedures.fixtures import PROJECT_INPUTS, approval_fixture, call, execute, fixture_id, leader

EVENTS_SQL = """
    SELECT actor_id, action, entity_type, entity_id, old_data, new_data
    FROM public.audit_logs ORDER BY id
"""


def command_specs(db, manifest):
    project = fixture_id(db, manifest, "application_ready", "project_id")
    opportunity = fixture_id(db, manifest, "application_ready", "opportunity_id")
    candidate = fixture_id(db, manifest, "spare_team", "candidate_id")
    applicant = leader(db, project)
    task = fixture_id(db, manifest, "task_update", "task_id")
    assignee = execute(db, "SELECT assignee_id FROM public.tasks WHERE id=:t", t=task).scalar_one()
    expense = approval_fixture(db, manifest)
    return (
        ("sp_create_project", candidate, PROJECT_INPUTS, "project_created", "project", "project_id", None,
         None, {"status": "planning", "opportunity_id": None}),
        ("sp_submit_application", applicant, {"project_id": project}, "application_submitted", "application",
         "application_id", None, None, {"project_id": project, "opportunity_id": opportunity, "status": "submitted"}),
        ("sp_add_project_member", applicant, {"project_id": project, "candidate_id": candidate},
         "member_added", "project", None, project, None, {"member_user_id": candidate, "reactivated": False}),
        ("sp_update_task_status", assignee, {"task_id": task, "expected_status": "todo", "new_status": "in_progress"},
         "task_status_changed", "task", None, task, {"status": "todo"}, {"status": "in_progress"}),
        ("sp_approve_expense", expense["actor"], {"expense_id": expense["expense"]},
         "expense_approved", "expense", None, expense["expense"], {"status": "pending"},
         {"status": "approved", "budget_id": expense["budget"]}),
    )


def invoke(db, spec):
    procedure, subject, args, action, kind, out_key, entity, before, after = spec
    actor(db, subject)
    result = call(db, procedure, **args)
    return (subject, action, kind, result[out_key] if out_key is not None else entity, before, after), result


def committed_events(engine, manifest):
    with engine.connect() as observer:
        specs = command_specs(observer, manifest)
        observer_pid = observer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
        results = []
        for spec in specs:
            with engine.begin() as writer:
                assert writer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one() != observer_pid
                event, out = invoke(writer, spec)
                results.append(event)
            assert observer.exec_driver_sql(EVENTS_SQL).all() == results
            print(f"AUDIT action={event[1]} actor={event[0]} entity={event[3]} old={event[4]} new={event[5]} out={out}")
    return results
