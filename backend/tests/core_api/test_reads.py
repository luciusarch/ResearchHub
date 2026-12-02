from authentication.test_http import bearer
from procedures.fixtures import fixture_id, leader


def test_project_scope_and_native_read_projections(auth_api):
    api = auth_api
    client = api.client()
    with api.db.connect() as db:
        project = fixture_id(db, api.manifest, "fan_out", "project_id")
        owner = leader(db, project)
    headers = bearer(api.app.state.tokens.issue(owner))
    response = client.get(f"/api/v1/projects/{project}", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["id"] == str(project)
    assert response.json()["progress_pct"] == "25.00"
    assert response.json()["remaining_amount"] == "42.25"
    assert response.json()["published_avg_score"] == "85.00"
    for child in ("members", "skills", "milestones"):
        result = client.get(f"/api/v1/projects/{project}/{child}", headers=headers)
        assert result.status_code == 200, result.text
        assert set(result.json()) == {"items", "has_more", "next_offset", "next_cursor"}
    outside = bearer(api.app.state.tokens.issue(api.user))
    hidden = client.get(f"/api/v1/projects/{project}", headers=outside)
    missing = client.get("/api/v1/projects/9223372036854775807", headers=outside)
    assert hidden.status_code == missing.status_code == 404 and hidden.json() == missing.json()
    assert client.get(f"/api/v1/projects/{project}/members", headers=outside).status_code == 404


def test_opportunity_projection_and_pagination(auth_api):
    api = auth_api
    client = api.client()
    headers = bearer(api.app.state.tokens.issue(api.user))
    res = client.get("/api/v1/opportunities?limit=1", headers=headers)
    assert res.status_code == 200, res.text
    page = res.json()
    assert len(page["items"]) == 1
    item = page["items"][0]
    assert item["eligibility_text"] is None and item["opens_at"] is None
    assert client.get(f"/api/v1/opportunities/{item['opportunity_id']}", headers=headers).json() == item
    if page["has_more"]:
        page_two = client.get("/api/v1/opportunities?limit=1&offset=1", headers=headers).json()
        assert page_two["items"][0]["opportunity_id"] != item["opportunity_id"]
    assert client.get("/api/v1/opportunities?scope=owned", headers=headers).json()["items"] == []
    for url in ("/api/v1/opportunities?limit=0", "/api/v1/opportunities?limit=101",
                "/api/v1/opportunities?sort=unapproved", "/api/v1/projects/01",
                "/api/v1/projects/9223372036854775808"):
        assert client.get(url, headers=headers).status_code == 422, url
    assert client.get("/api/v1/projects").status_code == 401
    print("RH013_HTTP project_detail=200 child_pages=200 opportunity=200 cross_scope=404")
