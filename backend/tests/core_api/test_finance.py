from decimal import Decimal

from sqlalchemy import text

from procedures.fixtures import approval_fixture, fixture_id, leader
from .test_work import event, headers


def test_application_submission_commits_native_actor_and_audit(auth_api):
    api = auth_api
    client = api.client()
    with api.db.connect() as db:
        project = fixture_id(db, api.manifest, "application_ready", "project_id")
        opportunity = fixture_id(db, api.manifest, "application_ready", "opportunity_id")
        student = leader(db, project)
    route = f"/api/v1/projects/{project}/applications"
    own = headers(api, student)
    assert client.post(route, json={"submitted_by":str(api.user)}, headers=own).status_code==422
    assert client.post(route, headers=headers(api,api.user)).status_code==403
    submitted=client.post(route,headers=own)
    assert submitted.status_code==201, submitted.text
    application=submitted.json()["application_id"]
    result=client.get(submitted.headers["location"],headers=own).json()
    assert (result["project_id"],result["opportunity_id"],result["status"])==(str(project),str(opportunity),"submitted")
    assert client.get("/api/v1/applications", params={"status":"submitted"},headers=own).status_code==200
    assert client.get(submitted.headers["location"],headers=headers(api,api.user)).status_code==404
    assert client.post(route,headers=own).status_code==409
    with api.db.connect() as db:
        assert db.execute(text("SELECT submitted_by,opportunity_id,status FROM public.applications WHERE id=:id"),
                          {"id":application}).one()==(student,opportunity,"submitted")
        assert event(db,"application_submitted",application)==[student]
    print("RH013_COMMAND application_submitted=201 duplicate=409 cross_scope=404 audit=1")


def test_expense_decision_updates_complete_canonical_budget(auth_api):
    api=auth_api
    client=api.client()
    with api.db.connect() as db:
        fixture=approval_fixture(db,api.manifest)
        project=db.scalar(text("SELECT project_id FROM public.budgets WHERE id=:id"),{"id":fixture["budget"]})
    route=f"/api/v1/expenses/{fixture['expense']}/approve"
    finance=headers(api,fixture["actor"])
    read=f"/api/v1/projects/{project}/budget"
    before=client.get(read,headers=finance).json()
    assert before["remaining_amount"]=="42.25"
    assert client.get(read,headers=headers(api,api.user)).status_code==404
    assert client.post(route,headers=headers(api,api.user)).status_code==403
    assert client.post(route,json={"decided_by":str(api.user)},headers=finance).status_code==422
    result=client.post(route,headers=finance)
    assert result.status_code==200, result.text
    assert result.json()=={"expense_status":"approved","remaining_amount":"22.25"}
    after=client.get(read,headers=finance).json()
    assert (after["currency"],after["approved_amount"],after["remaining_amount"])==("TRY","77.75","22.25")
    detail=client.get(f"/api/v1/projects/{project}/expenses?status=approved",headers=finance)
    assert detail.status_code==200, detail.text
    assert all(item["status"]=="approved" for item in detail.json()["items"])
    assert client.post(route,headers=finance).status_code==409
    with api.db.connect() as db:
        assert db.execute(text("SELECT decided_by,status FROM public.expenses WHERE id=:id"),
                          {"id":fixture["expense"]}).one()==(fixture["actor"],"approved")
        assert db.scalar(text("SELECT remaining_amount FROM public.v_project_budget_summary WHERE project_id=:id"),
                         {"id":project})==Decimal("22.25")
        assert event(db,"expense_approved",fixture["expense"])==[fixture["actor"]]
    print("RH013_COMMAND expense_approved=200 approved=77.75 remaining=22.25 audit=1")
