"""Exercise authenticated product visibility and input redaction."""

import re
from time import time

from pydantic import SecretStr
from sqlalchemy import text
import jwt

from app.auth.tokens import ALGORITHM, AUDIENCE, ISSUER, TYPE
from app.core.config import Settings
from app.main import create_app
from procedures.fixtures import account_with_role, fixture_id, leader
from .test_work import headers


def test_actual_product_inventory_and_header_boundaries(auth_api):
    api=auth_api
    client=api.client()
    schema=api.app.openapi()
    products = {}
    for url, methods in schema["paths"].items():
        if url.startswith("/api/v1/") and url not in ("/api/v1/auth/login","/api/v1/auth/me","/api/v1/info"):
            products[url]=methods
    expected_product_count = 58
    assert sum(len(methods) for methods in products.values()) == expected_product_count
    assert sum(len(methods) for methods in schema["paths"].values()) == 63
    assert all("/test/" not in url for url in schema["paths"])
    assert schema["components"]["securitySchemes"]["BearerAuth"]=={"type":"http","scheme":"bearer","bearerFormat":"JWT"}
    assert "security" not in schema["paths"]["/api/v1/auth/login"]["post"]
    assert schema["paths"]["/api/v1/auth/me"]["get"]["security"]==[{"BearerAuth":[]}]
    assert not any(url in create_app(Settings(postgres_password=SecretStr("fixture"))).openapi()["paths"]
                   for url in products)
    operation_ids=set()
    for path,methods in products.items():
        for method,contract in methods.items():
            operation_ids.add(contract["operationId"])
            assert contract["security"]==[{"BearerAuth":[]}]
            assert client.request(method,re.sub(r"{[^}]+}","1",path)).status_code==401
    assert len(operation_ids) == expected_product_count
    login=client.post("/api/v1/auth/login",json={"email":api.email,"password":api.password})
    assert login.status_code==200
    token=login.json()["access_token"]
    target="/api/v1/opportunities"
    assert client.get(target,headers={"Authorization":"Bearer "+token}).status_code==200
    now=int(time())
    old=jwt.encode(dict(iss=ISSUER,aud=AUDIENCE,sub=str(api.user),iat=now-120,nbf=now-120,exp=now-60,token_use="access"),
                   api.app.state.tokens.key,algorithm=ALGORITHM,headers={"typ":TYPE})
    assert client.get(target,headers={"Authorization":"Bearer "+old}).status_code==401
    assert client.get(target,headers={"Authorization":"Bearer invalid"}).status_code==401
    with api.db.begin() as db:
        db.execute(text("UPDATE public.users SET is_active=false WHERE id=:id"),{"id":api.user})
    assert client.get(target,headers={"Authorization":"Bearer "+token}).status_code==401
    print(f"RH013_SECURITY product_routes={expected_product_count} "
          f"protected={len(operation_ids)} malformed=401 expired=401 inactive=401 bootstrap_routes=0")


def test_mass_assignment_and_bounded_input_do_not_write(auth_api):
    api=auth_api
    client=api.client()
    body={"title":"RH-013 bad input fixture","summary":"Synthetic",
          "starts_at":"2026-01-01T00:00:00Z","independent_team_limit":4}
    actor=headers(api,api.user)
    for key in ("actor_id","created_by","decided_by","submitted_by","requester_id","role","is_admin","password_hash"):
        rejected=client.post("/api/v1/projects",json={**body,key:"project-only-fixture"},headers=actor)
        assert rejected.status_code==422 and "project-only-fixture" not in rejected.text
    for key,value in (("opportunity_id",True),("opportunity_id",1),("opportunity_id","-1"),
                      ("opportunity_id","9223372036854775808"),("starts_at",1),("starts_at","2026-01-01"),("starts_at","1700000000"),
                      ("independent_team_limit",2.5),("independent_team_limit",True)):
        assert client.post("/api/v1/projects",json={**body,key:value},headers=actor).status_code==422
    huge=client.post("/api/v1/projects",headers={**actor,"Content-Type":"application/json"},content=b" "*65537)
    assert huge.status_code==413
    literal=client.get("/api/v1/projects",headers=actor,params={"q":"synthetic'%_"})
    assert literal.status_code==200 and literal.json()["items"]==[]
    for params in ({"q":"x"*121},{"sort":"title;?"},{"limit":-1},{"offset":10001},{"status":"other"}):
        assert client.get("/api/v1/projects",headers=actor,params=params).status_code==422
    assert client.get("/api/v1/projects",headers=actor,params={"limit":100}).status_code==200
    with api.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM public.audit_logs"))==0
    print("RH013_SECURITY mass_assignment=422 body_limit=413 exact_id=true literal_search=true audit=0")


def test_actual_role_scope_and_live_membership_revocation(auth_api):
    api=auth_api
    client=api.client()
    with api.db.begin() as db:
        project=fixture_id(db,api.manifest,"fan_out","project_id")
        outside=fixture_id(db,api.manifest,"cross_project_access","outside_project_id")
        owner=leader(db,project)
        member=db.scalar(text("""
            SELECT user_id FROM public.project_members
            WHERE project_id=:p AND member_role='member' AND ended_at IS NULL ORDER BY user_id LIMIT 1
        """),{"p":project})
        evaluator=account_with_role(db,"evaluator")
        coordinator=db.scalar(text("""
            SELECT o.coordinator_id FROM public.projects p JOIN public.opportunities o ON p.opportunity_id=o.id
            WHERE p.id=:p
        """),{"p":project})
        other_coordinator=account_with_role(db,"coordinator",except_user=coordinator)
        advisor=fixture_id(db,api.manifest,"advisor_without_sessions","advisor_id")
        db.execute(text("""
            INSERT INTO public.project_advisors(project_id,advisor_id,assigned_at)
            VALUES (:p,:subject,statement_timestamp()-interval '1 day')
            ON CONFLICT (project_id,advisor_id) DO UPDATE SET ended_at=NULL
        """),{"p":project,"subject":advisor})
        application=db.scalar(text("SELECT id FROM public.applications WHERE project_id=:p"),{"p":project})
        db.execute(text("""
            INSERT INTO public.user_roles(user_id,role_id) SELECT :u,id FROM public.roles WHERE code='evaluator'
            ON CONFLICT DO NOTHING
        """),{"u":member})
        db.execute(text("""
            INSERT INTO public.application_evaluations(application_id,evaluator_id,score,feedback)
            VALUES (:a,:u,17.00,'synthetic private draft')
        """),{"a":application,"u":member})
    path=f"/api/v1/projects/{project}"
    calls=lambda actor: client.get(path,headers=headers(api,actor))
    assert all(calls(actor).status_code==200 for actor in (owner,member,advisor,coordinator))
    assert calls(other_coordinator).status_code==404
    assert client.get(f"/api/v1/projects/{outside}",headers=headers(api,advisor)).status_code==404
    everyone=client.get(path+"/tasks",headers=headers(api,owner)).json()["items"]
    members=client.get(path+"/tasks",headers=headers(api,member)).json()["items"]
    assert len(members)<len(everyone) and all(x["assignee_id"]==str(member) for x in members)
    assert client.get(path+"/progress",headers=headers(api,member)).json()["progress_pct"]=="25.00"
    assert client.get(path+"/budget",headers=headers(api,member)).status_code==404
    held=headers(api,member)
    app=client.get(f"/api/v1/applications/{application}",headers=held)
    assert app.status_code==200 and "synthetic private draft" not in app.text and "score" not in app.json()
    assert client.get("/api/v1/applications",headers=headers(api,evaluator)).status_code==200
    by_advisor=headers(api,advisor)
    page=client.get(path+"/tasks",headers=by_advisor,params={"limit":1}).json()
    assert page["next_cursor"]
    with api.db.begin() as db:
        db.execute(text("""
            DELETE FROM public.user_roles WHERE user_id=:u AND role_id=(SELECT id FROM public.roles WHERE code='evaluator')
        """),{"u":member})
        db.execute(text("""
            UPDATE public.tasks SET assignee_id=NULL
            WHERE project_id=:p AND assignee_id=:u AND status IN ('todo','in_progress','review')
        """),{"p":project,"u":member})
        db.execute(text("""
            UPDATE public.project_members SET ended_at=statement_timestamp() WHERE project_id=:p AND user_id=:u
        """),{"p":project,"u":member})
        db.execute(text("""
            UPDATE public.project_advisors SET ended_at=statement_timestamp() WHERE project_id=:p AND advisor_id=:u
        """),{"p":project,"u":advisor})
    assert client.get(path,headers=held).status_code==404
    assert client.get(f"/api/v1/applications/{application}",headers=held).status_code==404
    assert client.get(path+"/tasks",headers=by_advisor,params={"cursor":page["next_cursor"]}).status_code==404
    print(f"RH013_AUTHZ leader_tasks={len(everyone)} member_tasks={len(members)} full_progress=25.00 "
          "coordinator_own=200 unrelated=404 advisor_ended=404 member_ended=404 evaluator_role_removed=404")
