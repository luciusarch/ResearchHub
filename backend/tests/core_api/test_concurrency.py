"""Observe two real HTTP writers waiting on PostgreSQL before releasing the fixture lock."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Event
from time import monotonic

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from app.main import create_app
from procedures.fixtures import add_expense, approval_fixture, fixture_id, leader
from .test_work import headers


@pytest.mark.parametrize("scenario,success_status,event_name", [
    ("application",201,"application_submitted"),("member",200,"member_added"),
    ("task",200,"task_status_changed"),("expense",200,"expense_approved"),
])
def test_http_writers_share_native_lock_and_commit_one(auth_api, scenario, success_status, event_name):
    api=auth_api
    with api.db.begin() as db:
        if scenario=="application":
            project=fixture_id(db,api.manifest,"application_ready","project_id")
            owner=leader(db,project)
            lock=db.scalar(text("SELECT opportunity_id FROM public.projects WHERE id=:id"),{"id":project})
            lock_sql="SELECT id FROM public.opportunities WHERE id=:id FOR NO KEY UPDATE"
            requests=[("POST",f"/api/v1/projects/{project}/applications",None)]*2
        elif scenario=="member":
            project=fixture_id(db,api.manifest,"spare_team","project_id")
            candidate=fixture_id(db,api.manifest,"spare_team","candidate_id")
            owner=leader(db,project)
            lock=db.scalar(text("SELECT opportunity_id FROM public.projects WHERE id=:id"),{"id":project})
            db.execute(text("UPDATE public.opportunities SET max_team_size=:limit WHERE id=:id"),
                       {"id":lock,"limit":api.manifest["fixtures"]["spare_team"]["active_members"]+1})
            lock_sql="SELECT id FROM public.opportunities WHERE id=:id FOR NO KEY UPDATE"
            requests=[("POST",f"/api/v1/projects/{project}/members",{"candidate_id":str(user)})
                      for user in (candidate,api.user)]
        elif scenario=="task":
            task=fixture_id(db,api.manifest,"task_update","task_id")
            lock=db.scalar(text("SELECT project_id FROM public.tasks WHERE id=:id"),{"id":task})
            owner=leader(db,lock)
            lock_sql="SELECT id FROM public.projects WHERE id=:id FOR NO KEY UPDATE"
            requests=[("PATCH",f"/api/v1/tasks/{task}/status",{"expected_status":"todo","new_status":status})
                      for status in ("in_progress","done")]
        else:
            finance=approval_fixture(db,api.manifest)
            owner=finance["actor"]
            lock=finance["budget"]
            requester=db.scalar(text("SELECT requester_id FROM public.expenses WHERE id=:id"),{"id":finance["expense"]})
            other=add_expense(db,lock,requester,Decimal("25.00"))
            lock_sql="SELECT id FROM public.budgets WHERE id=:id FOR NO KEY UPDATE"
            requests=[("POST",f"/api/v1/expenses/{expense}/approve",None) for expense in (finance["expense"],other)]

    app=create_app(api.settings.model_copy(update={"postgres_pool_size":3}))
    with TestClient(app,raise_server_exceptions=False) as client, ThreadPoolExecutor(max_workers=2) as workers:
        def send(spec):
            method,path,body=spec
            return client.request(method,path,json=body,headers={"Authorization":f"Bearer {app.state.tokens.issue(owner)}"})

        with api.db.connect() as observer, api.db.begin() as locker:
            locker_pid=locker.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            locker.execute(text(lock_sql),{"id":lock}).one()
            pending=[workers.submit(send,request) for request in requests]
            deadline=monotonic()+1.6
            blocked=[]
            while monotonic()<deadline:
                observer.exec_driver_sql("SELECT pg_stat_clear_snapshot()")
                blocked=observer.execute(text("""
                    SELECT pid,pg_blocking_pids(pid) FROM pg_stat_activity
                    WHERE datname=current_database() AND usename='rh_app' AND wait_event_type='Lock'
                """)).all()
                if len(blocked)==2 and any(locker_pid in row[1] for row in blocked):
                    break
                Event().wait(.008)
            assert len(blocked)==2 and any(locker_pid in row[1] for row in blocked)
        statuses=sorted(x.result(timeout=8).status_code for x in pending)
        assert statuses==[success_status,409]
    with api.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM public.audit_logs WHERE action=:event"),{"event":event_name})==1
        assert db.scalar(text("SELECT count(*) FROM public.audit_logs"))==1
        if scenario=="application":
            assert db.scalar(text("SELECT count(*) FROM public.applications WHERE project_id=:id"),{"id":project})==1
        elif scenario=="member":
            assert db.scalar(text("""
                SELECT count(*) FROM public.project_members WHERE project_id=:id AND ended_at IS NULL
            """),{"id":project})==api.manifest["fixtures"]["spare_team"]["active_members"]+1
        elif scenario=="task":
            assert db.scalar(text("SELECT status FROM public.tasks WHERE id=:id"),{"id":task}) in ("in_progress","done")
        else:
            assert db.scalar(text("SELECT count(*) FROM public.expenses WHERE id IN (:a,:b) AND status='approved'"),
                             {"a":finance["expense"],"b":other})==1
            assert db.scalar(text("SELECT sum(amount) FROM public.expenses WHERE budget_id=:id AND status='approved'"),
                             {"id":lock}) in (Decimal("77.75"),Decimal("82.75"))
    print(f"RH013_CONCURRENCY scenario={scenario} blocked=2 writer_pids={blocked[0][0]},{blocked[1][0]} "
          f"http={statuses[0]},{statuses[1]} audit=1")
