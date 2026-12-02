from decimal import Decimal

from sqlalchemy import text

from procedures.fixtures import account_with_role, add_expense, approval_fixture, fixture_id, leader
from .test_work import headers


def test_canonical_reports_exact_finance_and_empty_semantics(auth_api):
    api = auth_api
    client = api.client()
    with api.db.begin() as db:
        fan = fixture_id(db,api.manifest,"fan_out","project_id")
        owner = leader(db,fan)
        empty = fixture_id(db,api.manifest,"empty_progress","project_id")
        empty_owner = leader(db,empty)
        budget = db.scalar(text("SELECT id FROM public.budgets WHERE project_id=:id"),{"id":fan})
    owned = headers(api,owner)
    project = f"/api/v1/projects/{fan}"
    details = client.get(project,headers=owned).json()
    progress = client.get(project+"/progress",headers=owned).json()
    balance = client.get(project+"/budget",headers=owned).json()
    success = client.get(project+"/success",headers=owned).json()
    assert progress["progress_pct"] == details["progress_pct"] == "25.00"
    assert balance["remaining_amount"] == details["remaining_amount"] == "42.25"
    assert success["published_avg_score"] == details["published_avg_score"] == "85.00"
    assert balance["approved_amount"] == "57.75" and balance["pending_amount"] == "80.00"
    workload = client.get(project+"/workload",headers=owned).json()
    assert len(workload["items"]) == 3
    empty_path = f"/api/v1/projects/{empty}"
    empty_headers=headers(api,empty_owner)
    assert client.get(empty_path+"/progress",headers=empty_headers).json()["progress_pct"]=="0.00"
    assert client.get(empty_path+"/budget",headers=empty_headers).status_code==404
    assert client.get(empty_path+"/success",headers=empty_headers).json()["published_avg_score"] is None
    with api.db.begin() as db:
        add_expense(db,budget,owner,Decimal("999999999999.99"))
        add_expense(db,budget,owner,Decimal("999999999999.99"))
        db.execute(text("INSERT INTO public.budgets(project_id,currency,allocated_amount) VALUES (:id,'USD',0)"),{"id":empty})
    total = client.get(project+"/budget",headers=owned).json()
    assert total["pending_amount"]=="2000000000079.98"
    zero = client.get(empty_path+"/budget",headers=empty_headers).json()
    assert (zero["currency"],zero["remaining_amount"],zero["utilization_pct"])==("USD","0.00","0.00")
    other = client.post("/api/v1/projects",headers=owned,json={"title":"USD report fixture",
        "summary":"Synthetic","starts_at":"2026-01-01T00:00:00Z","independent_team_limit":2})
    assert other.status_code==201
    with api.db.begin() as db:
        db.execute(text("INSERT INTO public.budgets(project_id,currency,allocated_amount) VALUES (:id,'USD',20)"),
                   {"id":other.json()["project_id"]})
        expense=add_expense(db,budget,owner,Decimal("42.25"))
        finance=approval_fixture(db,api.manifest)["actor"]
    approved=client.post(f"/api/v1/expenses/{expense}/approve",headers=headers(api,finance))
    assert approved.status_code==200, approved.text
    full=client.get(project+"/budget",headers=owned).json()
    assert full["remaining_amount"]=="0.00" and full["utilization_pct"]=="100.00"
    desk = client.get("/api/v1/dashboard/summary",headers=owned)
    assert desk.status_code==200, desk.text
    assert len(desk.json()["upcoming_tasks"])<=5
    grouped={row["currency"]:row for row in desk.json()["budgets_by_currency"]}
    assert grouped["USD"]["allocated_amount"]=="20.00" and grouped["USD"]["approved_amount"]=="0.00"
    assert "TRY" in grouped
    print("RH013_REPORT fan_out_progress=25.00 approved=57.75 pending=80.00 remaining=42.25 score=85.00 large_pending=2000000000079.98 zero_allocation=0.00 fully_used=0.00 currencies=TRY,USD")


def test_privacy_limited_collections_dashboard_and_audit(auth_api):
    api=auth_api
    client=api.client()
    with api.db.connect() as db:
        admin=account_with_role(db,"admin")
        auditor=account_with_role(db,"auditor")
        advisor=fixture_id(db,api.manifest,"advisor_without_sessions","advisor_id")
        project=fixture_id(db,api.manifest,"fan_out","project_id")
        owner=leader(db,project)
    outsider=headers(api,api.user)
    response=client.get("/api/v1/students/masked",headers=outsider)
    assert response.status_code==200,response.text
    profiles=response.json()["items"]
    assert profiles==[{"user_id":str(api.user),"display_name":"Synthetic HTTP Actor",
                      "masked_email":"h***","masked_phone":None}]
    assert client.get("/api/v1/students/masked",headers=headers(api,admin)).json()["items"] == []
    assert client.get("/api/v1/me/skills",headers=outsider).json()["items"]==[]
    assert client.get("/api/v1/skills",headers=outsider).json()["items"]
    assert client.get("/api/v1/mentor/sessions?window=upcoming",headers=headers(api,advisor)).json()["items"]==[]
    assert client.get("/api/v1/mentor/workload",headers=headers(api,advisor)).status_code==200
    assert client.get(f"/api/v1/projects/{project}/resources",headers=headers(api,owner)).status_code==200
    assert client.get(f"/api/v1/projects/{project}/resources",headers=outsider).status_code==404
    assert client.get(f"/api/v1/projects/{project}/budget",headers=headers(api,admin)).status_code==404
    assert client.get("/api/v1/admin/audit-events",headers=headers(api,auditor)).status_code==403
    created=client.post("/api/v1/projects",headers=outsider,json={"title":"Audit projection fixture",
        "summary":"Synthetic","starts_at":"2026-01-01T00:00:00Z","independent_team_limit":2})
    assert created.status_code==201
    audit=client.get("/api/v1/admin/audit-events",headers=headers(api,admin),params={"action":"project_created"}).json()
    assert len(audit["items"])==1
    assert set(audit["items"][0])=={"id","actor_id","action","entity_type","entity_id","occurred_at"}
    assert client.get("/api/v1/admin/audit-events",headers=outsider).status_code==403
    print("RH013_AUTHZ masked_self=200 global_admin_scan=empty auditor_audit=403 unrelated_budget=404 masked_fields=4")
