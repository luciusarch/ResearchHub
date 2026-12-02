import pytest
from pydantic import BaseModel
from sqlalchemy import event as sql_event, text

from app.api.product import projects
from .test_work import headers


PROJECT = {"title":"RH-013 atomic fixture","summary":"Synthetic",
           "starts_at":"2026-01-01T00:00:00Z","independent_team_limit":3}


@pytest.mark.parametrize("failure,expected", [("deferred",422),("audit",422),("response",500),("disconnect",503)])
def test_product_transaction_failure_rolls_back_before_success(auth_api, monkeypatch, failure, expected):
    api=auth_api
    client=api.client()
    with api.app.state.engine.connect() as connection:
        initial_pid=connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
    with api.db.begin() as db:
        if failure == "deferred":
            db.exec_driver_sql("""
                CREATE FUNCTION public.rh013_fixture_reject() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'fixture private detail' USING ERRCODE='23514'; END
                $$;
                CREATE CONSTRAINT TRIGGER rh013_fixture_reject AFTER INSERT ON public.projects
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.rh013_fixture_reject()
            """)
        elif failure == "audit":
            db.exec_driver_sql("""
                CREATE FUNCTION public.rh013_fixture_bad_audit() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN NEW.new_data := NEW.new_data || '{"fixture_marker": true}'::jsonb; RETURN NEW; END
                $$;
                CREATE TRIGGER fixture_rh013_bad_audit BEFORE INSERT ON public.audit_logs
                FOR EACH ROW EXECUTE FUNCTION public.rh013_fixture_bad_audit()
            """)
    if failure == "response":
        class BrokenProjection(BaseModel):
            missing: str
        monkeypatch.setattr(projects, "ProjectCreated", BrokenProjection)

    def disconnect(conn, cursor, statement, parameters, context, executemany):
        if statement.strip().startswith("CALL public.sp_create_project"):
            with api.db.begin() as db:
                assert db.scalar(text("SELECT pg_terminate_backend(:pid)"),{"pid":initial_pid})

    if failure == "disconnect":
        sql_event.listen(api.app.state.engine, "before_cursor_execute", disconnect)
    try:
        result=client.post("/api/v1/projects", headers=headers(api,api.user), json=PROJECT)
    finally:
        if failure == "disconnect":
            sql_event.remove(api.app.state.engine, "before_cursor_execute", disconnect)
    assert result.status_code==expected, result.text
    assert set(result.json())=={"code","message"}
    assert all(value not in result.text for value in ("23514","fixture","CALL","pg_terminate_backend"))
    with api.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM public.projects WHERE title=:title"),{"title":PROJECT["title"]})==0
        assert db.scalar(text("SELECT count(*) FROM public.audit_logs"))==0
    with api.app.state.engine.connect() as connection:
        pid, scope=connection.exec_driver_sql("""
            SELECT pg_backend_pid(),current_setting('researchhub.actor_id',true)
        """).one()
        assert scope in (None,"")
    assert (pid!=initial_pid)==(failure=="disconnect")
    assert client.get("/api/v1/projects",headers=headers(api,api.user)).json()["items"]==[]
    print(f"RH013_TRANSACTION failure={failure} http={expected} business=0 audit=0 clean=true replacement={pid!=initial_pid}")
