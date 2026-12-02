from decimal import Decimal

from sqlalchemy import text

from procedures.fixtures import account_with_role, add_expense, approval_fixture, fixture_id, leader
from .test_work import headers


def test_negative_workflows_remain_native_no_audit_or_mutation(auth_api):
    api=auth_api
    client=api.client()
    with api.db.begin() as db:
        match=api.manifest
        opportunity=fixture_id(db,match,"application_ready","opportunity_id")
        application=fixture_id(db,match,"application_ready","project_id")
        applicant=leader(db,application)
        coordinator=db.scalar(text("UPDATE public.opportunities SET status='closed' WHERE id=:id RETURNING coordinator_id"),
                              {"id":opportunity})
        spare=fixture_id(db,match,"spare_team","project_id")
        full=fixture_id(db,match,"full_team","project_id")
        candidate=fixture_id(db,match,"spare_team","candidate_id")
        inactive=db.scalar(text("SELECT id FROM public.users WHERE email='inactive-http@example.invalid'"))
        former=fixture_id(db,match,"advisor_without_sessions","advisor_id")
        db.execute(text("""
            INSERT INTO public.project_members(project_id,user_id,member_role,joined_at,ended_at)
            VALUES (:p,:u,'leader',statement_timestamp()-interval '1 day',statement_timestamp())
        """),{"p":spare,"u":former})
        spare_leader,full_leader=leader(db,spare),leader(db,full)
        independent=fixture_id(db,match,"empty_progress","project_id")
        independent_leader=leader(db,independent)
        independent_budget=db.scalar(text("""
            INSERT INTO public.budgets(project_id,allocated_amount,currency) VALUES (:p,10,'TRY') RETURNING id
        """),{"p":independent})
        independent_expense=add_expense(db,independent_budget,candidate,Decimal("1"))
        finance=approval_fixture(db,match)
        foreign=account_with_role(db,"coordinator",except_user=finance["actor"])
        self_expense=add_expense(db,finance["budget"],finance["actor"],Decimal("1"))
        overflow=fixture_id(db,match,"budget_overflow","expense_id")
        task_project=fixture_id(db,match,"fan_out","project_id")
        task,assignee,task_state=db.execute(text("""
            SELECT t.id,t.assignee_id,t.status FROM public.tasks AS t
            JOIN public.project_members AS m ON m.project_id=t.project_id AND m.user_id=t.assignee_id
            WHERE t.project_id=:p AND m.member_role='member' AND m.ended_at IS NULL
              AND t.status IN ('todo','in_progress','review') ORDER BY t.id LIMIT 1
        """),{"p":task_project}).one()
        task_leader=leader(db,task_project)
    payload={"title":"RH-013 deny fixture","summary":"Synthetic","starts_at":"2026-01-01T00:00:00Z"}
    def post(path,actor,body=None):
        return client.post("/api/v1"+path,json=body,headers=headers(api,actor))
    closed=post("/projects",api.user,{**payload,"opportunity_id":str(opportunity)})
    missing=post("/projects",api.user,{**payload,"opportunity_id":"9223372036854775807"})
    assert closed.status_code==missing.status_code==403 and closed.json()==missing.json()
    assert post("/projects",coordinator,{**payload,"opportunity_id":str(opportunity)}).status_code==409
    assert post(f"/projects/{spare}/members",spare_leader,{"candidate_id":str(inactive)}).status_code==404
    assert post(f"/projects/{spare}/members",former,{"candidate_id":str(candidate)}).status_code==403
    assert post(f"/projects/{full}/members",full_leader,{"candidate_id":str(candidate)}).status_code==409
    assert post(f"/projects/{application}/applications",applicant).status_code==409
    assert post(f"/projects/{independent}/applications",independent_leader).status_code==409
    with api.db.begin() as db:
        db.execute(text("UPDATE public.projects SET status='archived' WHERE id=:id"),{"id":application})
    assert post(f"/projects/{application}/applications",applicant).status_code==409
    for expense,actor,expected in ((finance["expense"],foreign,403),(self_expense,finance["actor"],403),
                                   (independent_expense,finance["actor"],403),(overflow,finance["actor"],409)):
        result=post(f"/expenses/{expense}/approve",actor)
        assert result.status_code==expected, result.text
        assert set(result.json())=={"code","message"}
    hidden=post(f"/expenses/{finance['expense']}/approve",foreign)
    missing=post("/expenses/9223372036854775807/approve",foreign)
    assert hidden.status_code==missing.status_code==403 and hidden.json()==missing.json()
    route=f"/api/v1/tasks/{task}/status"
    def patch(actor,expected,new):
        return client.patch(route,json={"expected_status":expected,"new_status":new},headers=headers(api,actor))
    assert patch(assignee,task_state,"cancelled").status_code==403
    assert patch(assignee,task_state,"archived").status_code==403
    with api.db.begin() as db:
        db.execute(text("UPDATE public.tasks SET status='cancelled' WHERE id=:id"),{"id":task})
    assert patch(task_leader,"cancelled","todo").status_code==409
    with api.db.begin() as db:
        db.execute(text("UPDATE public.projects SET status='archived' WHERE id=:id"),{"id":task_project})
    assert patch(task_leader,"cancelled","archived").status_code==409
    with api.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM public.audit_logs"))==0
        assert db.scalar(text("SELECT count(*) FROM public.applications WHERE project_id=:id"),{"id":application})==0
        assert db.scalar(text("SELECT status FROM public.expenses WHERE id=:id"),{"id":finance["expense"]})=="pending"
    print("RH013_AUTHZ hidden_unknown_equal=true closed=409 full_team=409 inactive_candidate=404 "
          "self_approval=403 independent_approval=403 insufficient=409 invalid_transition=409 audit=0")
