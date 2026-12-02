from sqlalchemy import event as sql_event, text

from app.auth.unit_of_work import bind_actor

from authentication.test_http import bearer
from procedures.fixtures import account_with_role, fixture_id, leader


def headers(api, actor):
    return bearer(api.app.state.tokens.issue(actor))


def event(db, action, entity):
    return db.execute(text("""
        SELECT actor_id FROM public.audit_logs WHERE action=:action AND entity_id=:entity ORDER BY id
    """), {"action": action, "entity": entity}).scalars().all()


def test_create_project_and_add_member_commit(auth_api):
    api = auth_api
    client = api.client()
    body = {"title":"RH-013 API project", "summary":"Synthetic acceptance",
            "starts_at":"2026-01-01T00:00:00Z", "independent_team_limit":4}
    response = client.post("/api/v1/projects", json=body, headers=headers(api, api.user))
    assert response.status_code == 201, response.text
    project = response.json()["project_id"]
    assert response.headers["location"] == f"/api/v1/projects/{project}"
    assert client.get(response.headers["location"], headers=headers(api, api.user)).status_code == 200
    with api.db.begin() as db:
        assert leader(db, project) == api.user
        assert event(db, "project_created", project) == [api.user]
        spare = fixture_id(db, api.manifest, "spare_team", "project_id")
        candidate = fixture_id(db, api.manifest, "spare_team", "candidate_id")
        owner = leader(db, spare)
        outsider = account_with_role(db,"auditor")
    response = client.post(f"/api/v1/projects/{spare}/members",
                           json={"candidate_id":str(candidate)}, headers=headers(api, owner))
    assert response.status_code == 200, response.text
    assert response.json() == {"member_user_id":str(candidate)}
    members = client.get(f"/api/v1/projects/{spare}/members", headers=headers(api,owner)).json()["items"]
    assert any(r["user_id"]==str(candidate) and r["member_role"]=="member" for r in members)
    with api.db.connect() as db:
        assert event(db,"member_added",spare) == [owner]
    invalid_dates = {**body,"target_end_at":"2025-01-01T00:00:00Z"}
    assert client.post("/api/v1/projects",json=invalid_dates,headers=headers(api,api.user)).status_code==400
    assert client.post("/api/v1/projects",json=body,headers=headers(api,outsider)).status_code==403
    assert client.post("/api/v1/projects",json={**body,"independent_team_limit":0},
                       headers=headers(api,api.user)).status_code==422
    wrong_role = client.post(f"/api/v1/projects/{spare}/members",json={"candidate_id":str(candidate)},
                             headers=headers(api, api.user))
    assert wrong_role.status_code==403
    duplicate = client.post(f"/api/v1/projects/{spare}/members",json={"candidate_id":str(candidate)},
                            headers=headers(api, owner))
    assert duplicate.status_code==409 and "constraint" not in duplicate.text
    print("RH013_COMMAND project_created=201 member_added=200 persisted=true audit=2")


def test_task_transition_and_measured_cursor(auth_api):
    api = auth_api
    client = api.client()
    with api.db.connect() as db:
        task = fixture_id(db, api.manifest, "task_update", "task_id")
        project, assignee = db.execute(text("SELECT project_id,assignee_id FROM public.tasks WHERE id=:id"),
                                       {"id":task}).one()
        fan = fixture_id(db, api.manifest, "fan_out", "project_id")
        owner = leader(db, fan)
    path = f"/api/v1/tasks/{task}/status"
    held = headers(api, assignee)
    outsider = client.patch(path,json={"expected_status":"todo","new_status":"in_progress"},headers=headers(api,api.user))
    assert outsider.status_code==403
    for before,after in (("todo","in_progress"),("in_progress","review"),("review","done")):
        result=client.patch(path,json={"expected_status":before,"new_status":after},headers=held)
        assert result.status_code==200, result.text
        assert result.json()=={"applied_status":after}
    with api.db.connect() as db:
        status, completed=db.execute(text("SELECT status,completed_at FROM public.tasks WHERE id=:id"),{"id":task}).one()
        assert status=="done" and completed is not None
        assert event(db,"task_status_changed",task)==[assignee]*3
    assert client.get(f"/api/v1/tasks/{task}",headers=held).json()["completed_at"] is not None
    assert client.patch(path,json={"expected_status":"todo","new_status":"in_progress"},headers=held).status_code==409
    source=f"/api/v1/projects/{fan}/tasks"
    response=client.get(source,params={"limit":2},headers=headers(api,owner))
    assert response.status_code==200,response.text
    first=response.json()
    assert first["has_more"] and len(first["items"])==2
    statements=[]
    def capture(connection,cursor,sql,parameters,context,executemany):
        if " FROM public.tasks" in sql and "ORDER BY updated_at DESC, id DESC LIMIT" in sql:
            statements.append((sql,parameters))
    sql_event.listen(api.app.state.engine,"before_cursor_execute",capture)
    try:
        second=client.get(source,params={"limit":2,"cursor":first["next_cursor"]},headers=headers(api,owner))
    finally:
        sql_event.remove(api.app.state.engine,"before_cursor_execute",capture)
    assert len(statements)==1
    sql,parameters=statements[0]
    with api.app.state.engine.begin() as db:
        bind_actor(db,owner)
        plan=db.exec_driver_sql("EXPLAIN (FORMAT JSON) "+sql,parameters).scalar_one()[0]["Plan"]
    assert plan["Node Type"]=="Limit"
    print(f"RH013_REPORT task_keyset_plan={plan['Node Type']} child={plan['Plans'][0]['Node Type']} scope=rh_app")
    assert second.status_code==200, second.text
    assert {x["id"] for x in first["items"]}.isdisjoint(x["id"] for x in second.json()["items"])
    for cursor in ("malformed",first["next_cursor"][:-1]+("a" if not first["next_cursor"].endswith("a") else "b")):
        assert client.get(source,params={"cursor":cursor},headers=headers(api,owner)).status_code==422
    assert client.get(source,params={"status":"done","cursor":first["next_cursor"]},headers=headers(api,owner)).status_code==422
    print("RH013_COMMAND task_update=200 completion_timestamp=true stale=409 audit=3 keyset=true")
