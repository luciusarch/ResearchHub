from authentication.test_http import bearer
from procedures.fixtures import fixture_id, leader


def test_analytics_matches_canonical_reports(auth_api):
    api = auth_api
    with api.db.connect() as db:
        project = fixture_id(db, api.manifest, "fan_out", "project_id")
        owner = leader(db, project)
    client = api.client()
    headers = bearer(api.app.state.tokens.issue(owner))
    rows = client.get("/api/v1/analytics/projects", headers=headers).json()["items"]
    item = next(row for row in rows if row["id"] == str(project))
    for endpoint, fields in (
        ("progress", ("progress_pct", "eligible_count", "done_count")),
        ("success", ("application_count", "accepted_count", "published_avg_score")),
        ("budget", ("remaining_amount", "pending_amount", "approved_amount")),
    ):
        canonical = client.get(f"/api/v1/projects/{project}/{endpoint}", headers=headers)
        assert canonical.status_code == 200
        assert {key: item[key] for key in fields} == {key: canonical.json()[key] for key in fields}
    assert (item["progress_pct"], item["published_avg_score"], item["remaining_amount"]) == ("25.00", "85.00", "42.25")
    summary = client.get("/api/v1/analytics/summary", headers=headers)
    assert summary.status_code == 200
    payload = summary.json()
    assert sum(payload["projects_by_status"].values()) == payload["project_count"]
    assert sum(row["project_count"] for row in payload["finance_by_currency"]) == payload["finance_project_count"]
    assert client.get("/api/v1/analytics/projects").status_code == 401


def test_analytics_pagination_and_scope(auth_api):
    api = auth_api
    with api.db.connect() as db:
        project = fixture_id(db, api.manifest, "fan_out", "project_id")
    client = api.client()
    headers = bearer(api.app.state.tokens.issue(api.user))
    results = client.get("/api/v1/analytics/projects", headers=headers).json()["items"]
    assert str(project) not in {row["id"] for row in results}
    for suffix in ("limit=0", "status=invalid", "sort=title"):
        assert client.get("/api/v1/analytics/projects?" + suffix, headers=headers).status_code == 422
    first = client.get("/api/v1/analytics/projects?limit=1", headers=headers).json()
    if first["has_more"]:
        following = client.get(f"/api/v1/analytics/projects?limit=1&offset={first['next_offset']}", headers=headers).json()
        assert int(following["items"][0]["id"]) > int(first["items"][0]["id"])
    assert client.get("/api/v1/analytics/projects?q=absent-rh021-title", headers=headers).json()["items"] == []


def test_weighted_totals_and_exact_currency_coverage(auth_api):
    from decimal import Decimal

    from integrity.fixtures import add_expense, add_project, add_task, execute

    api = auth_api
    with api.db.begin() as db:
        project = fixture_id(db, api.manifest, "fan_out", "project_id")
        owner = leader(db, project)
        budget = execute(db, "SELECT id FROM budgets WHERE project_id=:p", p=project).scalar_one()
        for _ in range(2):
            add_expense(db, budget, owner, Decimal("999999999999.99"))
        other = add_project(db, owner, state="active")
        add_task(db, other)
        execute(db, "INSERT INTO budgets (project_id,allocated_amount,currency) VALUES (:p,0,'USD')", p=other)
    client = api.client()
    auth = bearer(api.app.state.tokens.issue(owner))
    summary = client.get("/api/v1/analytics/summary", headers=auth).json()
    projects = client.get("/api/v1/analytics/projects?limit=100", headers=auth).json()["items"]
    eligible = sum(row["eligible_count"] or 0 for row in projects)
    done = sum(row["done_count"] or 0 for row in projects)
    assert (summary["eligible_count"], summary["done_count"]) == (eligible, done)
    assert summary["progress_pct"] == f"{Decimal(100) * done / eligible:.2f}"
    currencies = {row["currency"]: row for row in summary["finance_by_currency"]}
    assert currencies["TRY"]["pending_amount"] == "2000000000079.98"
    assert currencies["USD"]["allocated_amount"] == "0.00"
    assert next(row for row in projects if row["id"] == str(other))["published_avg_score"] is None


def test_member_report_scope_changes_under_existing_token(auth_api):
    from integrity.fixtures import LATER, add_member, add_project, add_task, execute
    from procedures.fixtures import account_with_role

    api = auth_api
    client = api.client()
    with api.db.begin() as db:
        fan = fixture_id(db, api.manifest, "fan_out", "project_id")
        project = add_project(db, leader(db, fan), state="active")
        add_task(db, project)
        admin = account_with_role(db, "admin")
        member = api.user
        add_member(db, project, member)
    auth = bearer(api.app.state.tokens.issue(member))

    def visible(headers):
        return client.get("/api/v1/analytics/projects?limit=100", headers=headers).json()["items"]

    projection = next(row for row in visible(auth) if row["id"] == str(project))
    assert projection["progress_pct"] == "0.00" and projection["eligible_count"] == 1
    assert projection["remaining_amount"] is None
    assert projection["application_count"] is None
    admin_auth = bearer(api.app.state.tokens.issue(admin))
    assert all(row["id"] != str(project) for row in visible(admin_auth))
    empty = client.get("/api/v1/analytics/summary", headers=admin_auth).json()
    assert empty["acceptance_pct"] is None and empty["progress_pct"] is None
    with api.db.begin() as db:
        execute(db, "INSERT INTO user_roles (user_id,role_id) SELECT :u,id FROM roles WHERE code='admin'", u=member)
    assert next(row for row in visible(auth) if row["id"] == str(project)) == projection
    with api.db.begin() as db:
        execute(db, "UPDATE project_members SET ended_at=:end WHERE project_id=:p AND user_id=:u",
                end=LATER, p=project, u=member)
    assert all(row["id"] != str(project) for row in visible(auth))
