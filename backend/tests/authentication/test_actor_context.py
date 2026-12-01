"""Exercise representative RLS and genuine CALLs over HTTP without deploying test routes."""

from datetime import timedelta

from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.errors import AuthError
from app.auth.unit_of_work import AuthenticatedWork
from procedures.fixtures import account_with_role, fixture_id, leader
from .test_http import bearer


POOL_STATE = text("""
    SELECT current_user::text AS role, pg_catalog.pg_backend_pid() AS pid,
           pg_catalog.current_setting('researchhub.actor_id', true) AS subject
""")


def token(a, identity):
    return bearer(a.app.state.tokens.issue(identity))


def sample_sql(work, query, **params):
    return work.execute(text(query), params).scalar_one()


def add_test_routes(app):
    class TaskInput(BaseModel):
        model_config = ConfigDict(extra="forbid", strict=True)
        rollback: bool = False

    @app.get("/test/project/{project}")
    def project_scope(project: int, work: AuthenticatedWork):
        visible = sample_sql(work, "SELECT count(*) FROM public.projects WHERE id=:id", id=project)
        if visible != 1:
            raise AuthError(404, "not_found", "Resource not found.")
        state = dict(work.execute(POOL_STATE).mappings().one())
        progress = sample_sql(work, "SELECT public.fn_calculate_project_progress(:id)", id=project)
        budget = list(work.execute(text("""
            SELECT approved_amount, pending_amount, remaining_amount
            FROM public.v_project_budget_summary WHERE project_id=:id
        """), {"id": project}).one_or_none() or [])
        score = sample_sql(work, "SELECT public.fn_calculate_project_eval_score(:id)", id=project)
        return {
            **state, "actor":work.identity.id, "visible":visible, "progress":str(progress),
            "budget":list(map(str,budget)), "score":str(score),
        }

    @app.get("/test/profile/{identity}")
    def masked_profile(identity: int, work: AuthenticatedWork):
        count = sample_sql(work, "SELECT count(*) FROM public.v_masked_student_profiles WHERE user_id=:id", id=identity)
        return {"visible":count}

    @app.get("/test/audit")
    def audit(work: AuthenticatedWork):
        return {"visible":sample_sql(work, "SELECT count(*) FROM public.v_audit_events")}

    @app.post("/test/task/{task}")
    def task_command(task: int, params: TaskInput, work: AuthenticatedWork):
        result = sample_sql(work, """
            CALL public.sp_update_task_status(:id, 'todo', 'in_progress', NULL)
        """, id=task)
        if params.rollback:
            raise AuthError(409, "test_rollback", "Rollback requested by test.")
        return {"status":result}

    @app.get("/test/savepoint")
    def savepoint(work: AuthenticatedWork):
        try:
            with work.savepoint():
                work.execute(text("SELECT 1 / 0"))
        except DBAPIError as error:
            sqlstate = error.orig.sqlstate
        return dict(work.execute(POOL_STATE).mappings().one(), sqlstate=sqlstate)

    @app.get("/test/identity")
    def current(work: AuthenticatedWork):
        return dict(work.execute(POOL_STATE).mappings().one())


def pool_clean(a, expected_pid):
    with a.app.state.engine.connect() as db:
        role, pid, subject = db.execute(POOL_STATE).one()
        assert (role, pid) == ("rh_app", expected_pid) and subject in (None, "")
        assert db.scalar(text("SELECT count(*) FROM public.projects")) == 0


def test_http_project_aggregates_and_actor_spoofing(auth_api):
    a=auth_api
    add_test_routes(a.app)
    client=a.client()
    with a.db.connect() as db:
        project=fixture_id(db,a.manifest,"fan_out","project_id")
        project_leader=leader(db,project)
        foreign=fixture_id(db,a.manifest,"empty_progress","project_id")
    response=client.get(f"/test/project/{project}?actor_id={a.user}&role=admin",headers={
        **token(a,project_leader),"X-Actor-ID":str(a.user),"X-User-ID":str(a.user),"X-Role":"admin",
    })
    body=response.json()
    assert response.status_code==200 and body["actor"]==project_leader and body["subject"]==str(project_leader)
    assert (body["progress"],body["budget"],body["score"])==("25.00",["57.75","80.00","42.25"],"85.00")
    outsider=client.get(f"/test/project/{project}?actor_id={project_leader}",headers={
        **token(a,a.user),"X-Actor-ID":str(project_leader),"X-Role":"admin",
    })
    assert outsider.status_code==404 and client.get(f"/test/project/{foreign}",headers=token(a,project_leader)).status_code==404
    refused=client.post("/test/task/1",json={"actor_id":project_leader,"role":"admin"},headers=token(a,a.user))
    assert refused.status_code==422
    assert client.get(f"/test/profile/{a.user}",headers=token(a,a.user)).json()=={"visible":1}
    assert client.get(f"/test/profile/{project_leader}",headers=token(a,a.user)).json()=={"visible":0}
    pool_clean(a,body["pid"])
    print(f"RH012_HTTP fan_out progress={body['progress']} approved=57.75 pending=80.00 remaining=42.25 score=85.00 cross_scope=404 spoof_body=422")


def test_same_physical_connection_commit_rollback_savepoint_and_audit(auth_api):
    a=auth_api
    add_test_routes(a.app)
    client=a.client()
    with a.db.connect() as db:
        task=fixture_id(db,a.manifest,"task_update","task_id")
        assignee=db.scalar(text("SELECT assignee_id FROM public.tasks WHERE id=:id"),{"id":task})
        admin=account_with_role(db,"admin")
        auditor=account_with_role(db,"auditor")
    states=[]
    def identity(user):
        result=client.get("/test/identity",headers=token(a,user))
        assert result.status_code==200
        state=result.json()
        assert state["role"]=="rh_app" and int(state["subject"])==user
        states.append((user,state["pid"]))
        pool_clean(a,state["pid"])
        return state
    first=identity(assignee)
    identity(a.user)
    result=client.post("/api/v1/auth/login",json={"email":a.email,"password":"invalid"})
    assert result.status_code==401
    pool_clean(a,first["pid"])
    denied=client.post(f"/test/task/{task}",headers=token(a,a.user),json={})
    assert denied.status_code==403 and "SQL" not in denied.text
    failed=client.post(f"/test/task/{task}",headers=token(a,assignee),json={"rollback":True})
    assert failed.status_code==409
    with a.db.connect() as db:
        assert db.scalar(text("SELECT status FROM public.tasks WHERE id=:id"),{"id":task})=="todo"
        assert db.scalar(text("SELECT count(*) FROM public.audit_logs WHERE entity_type='task' AND entity_id=:id"),{"id":task})==0
    identity(a.user)
    saved=client.get("/test/savepoint",headers=token(a,assignee)).json()
    assert saved=={**first,"sqlstate":"22012"}
    pool_clean(a,first["pid"])
    done=client.post(f"/test/task/{task}",headers=token(a,assignee),json={})
    assert done.status_code==200 and done.json()=={"status":"in_progress"}
    with a.db.connect() as db:
        assert db.scalar(text("SELECT status FROM public.tasks WHERE id=:id"),{"id":task})=="in_progress"
        audit=db.execute(text("""
            SELECT actor_id, action FROM public.audit_logs
            WHERE entity_type='task' AND entity_id=:id
        """),{"id":task}).all()
        assert audit==[(assignee,"task_status_changed")]
    assert client.get("/test/audit",headers=token(a,admin)).json()=={"visible":1}
    assert client.get("/test/audit",headers=token(a,auditor)).json()=={"visible":0}
    assert client.get("/test/audit",headers=token(a,a.user)).json()=={"visible":0}
    bad=client.get("/test/identity",headers=token(a,9223372036854775807))
    assert bad.status_code==401
    assert client.get("/test/identity").status_code==401
    identity(a.user)
    assert len({pid for _,pid in states})==1
    print(f"RH012_POOL pid={first['pid']} role=rh_app actor_a={assignee} actor_b={a.user} "
          "rollback=409 persisted_audit=0 success=200 committed_audit=1 savepoint=22012 "
          "reused=true actor_leftover=false admin_rows=1 auditor_rows=0 student_rows=0")


def test_current_membership_advisor_assignment_and_nonmember_application_roles(auth_api):
    a=auth_api
    add_test_routes(a.app)
    client=a.client()
    with a.db.begin() as db:
        target=fixture_id(db,a.manifest,"empty_progress","project_id")
        advisor=fixture_id(db,a.manifest,"advisor_without_sessions","advisor_id")
        evaluator=account_with_role(db,"evaluator")
        coordinator=account_with_role(db,"coordinator")
        admin=account_with_role(db,"admin")
        ended=db.scalar(text("SELECT pg_catalog.clock_timestamp()"))
        db.execute(text("""
            INSERT INTO public.project_advisors(project_id,advisor_id,assigned_at)
            VALUES (:p,:actor,:start)
        """),{"p":target,"actor":advisor,"start":ended-timedelta(minutes=1)})
        db.execute(text("""
            INSERT INTO public.project_members(project_id,user_id,member_role,joined_at)
            VALUES (:p,:actor,'member',:start)
        """),{"p":target,"actor":a.user,"start":ended-timedelta(minutes=1)})
    for actor in (a.user,advisor):
        assert client.get(f"/test/project/{target}",headers=token(a,actor)).status_code==200
    for actor in (evaluator,coordinator,admin):
        assert client.get(f"/test/project/{target}",headers=token(a,actor)).status_code==404
    with a.db.begin() as db:
        db.execute(text("UPDATE public.project_members SET ended_at=:ended WHERE project_id=:p AND user_id=:actor"),
                   {"ended":ended,"p":target,"actor":a.user})
        db.execute(text("UPDATE public.project_advisors SET ended_at=:ended WHERE project_id=:p AND advisor_id=:actor"),
                   {"ended":ended,"p":target,"actor":advisor})
    for actor in (a.user,advisor):
        assert client.get(f"/test/project/{target}",headers=token(a,actor)).status_code==404
    print("RH012_HTTP member_closed=404 advisor_closed=404 evaluator=404 coordinator=404 admin=404")


def test_dirty_pool_connection_fails_closed_and_is_replaced(auth_api):
    a = auth_api
    add_test_routes(a.app)
    client = a.client()
    with a.app.state.engine.begin() as db:
        previous = db.execute(POOL_STATE).one().pid
        db.execute(text("SELECT pg_catalog.set_config('researchhub.actor_id', :actor, false)"),
                   {"actor": str(a.user)})
    assert client.get("/test/identity", headers=token(a, a.user)).status_code == 503
    fresh = client.get("/test/identity", headers=token(a, a.user)).json()
    assert fresh["pid"] != previous and int(fresh["subject"]) == a.user
    pool_clean(a, fresh["pid"])
    print(f"RH012_POOL dirty_pid={previous} rejected=503 replacement_pid={fresh['pid']} actor_leftover=false")
