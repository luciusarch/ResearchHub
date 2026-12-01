from time import time
import logging
import secrets

import jwt
import pytest
from sqlalchemy import text

from app.auth.tokens import ALGORITHM, AUDIENCE, ISSUER, TYPE, signing_key
from app.main import create_app


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_uses_live_postgresql_credential_and_safe_projection(auth_api, caplog):
    a = auth_api
    with caplog.at_level(logging.INFO):
        client = a.client()
        result = client.post("/api/v1/auth/login", json={"email": f"  {a.email.upper()} ", "password": a.password})
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        token = result.json()["access_token"]
        assert result.json().keys() == {"access_token", "token_type", "expires_in"}
        expected = {"id": a.user, "display_name": "Synthetic HTTP Actor", "is_active": True, "roles": ["student"]}
        assert client.get("/api/v1/auth/me", headers=bearer(token)).json() == expected
        with a.app.state.engine.connect() as db:
            assert db.exec_driver_sql("SELECT session_user, current_user").one() == ("rh_app", "rh_app")
        with a.app.state.credentials_engine.connect() as db:
            assert db.exec_driver_sql("SELECT session_user, current_user").one() == (
                "rh_credential_reader", "rh_credential_reader")
        with a.db.begin() as db:
            db.execute(text("""
                INSERT INTO public.user_roles(user_id,role_id)
                SELECT :user, id FROM public.roles WHERE code='advisor'
            """), {"user": a.user})
        assert client.get("/api/v1/auth/me", headers=bearer(token)).json()["roles"] == ["advisor", "student"]
        with a.db.begin() as db:
            db.execute(text("DELETE FROM public.user_roles WHERE user_id=:user"), {"user": a.user})
        assert client.get("/api/v1/auth/me", headers=bearer(token)).json()["roles"] == []
        with a.db.begin() as db:
            db.execute(text("UPDATE public.users SET is_active=false WHERE id=:user"), {"user": a.user})
        assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401
    assert "auth_login_accepted" in caplog.text
    assert a.password not in caplog.text and token not in caplog.text and a.email not in caplog.text
    print("RH012_HTTP login=200 me=200 runtime=rh_app credential=rh_credential_reader inactive=401 live_roles=true")


def test_generic_failures_validation_and_login_throttling(auth_api):
    a = auth_api
    client = a.client()
    with a.db.connect() as db:
        marker = db.scalar(text("SELECT email FROM public.users WHERE id<>:user ORDER BY id LIMIT 1"), {"user":a.user})
    values = [
        ("missing@example.invalid", a.password), (a.email, a.password.strip()),
        ("inactive-http@example.invalid", a.password), ("bad-hash-http@example.invalid", a.password),
        (marker, a.password),
    ]
    failures = [client.post("/api/v1/auth/login", json={"email":email,"password":password}) for email,password in values]
    expected = {"code":"invalid_credentials","message":"Authentication required or credentials invalid."}
    assert all(r.status_code == 401 and r.json() == expected and
               r.headers["www-authenticate"] == "Bearer" and r.headers["cache-control"] == "no-store" for r in failures)
    for body in ({"email":a.email}, {"email":a.email,"password":1},
                 {"email":a.email,"password":"ö"*513}, {"email":a.email,"password":a.password,"role":"admin"}):
        response = client.post("/api/v1/auth/login",json=body)
        assert response.status_code == 422 and a.password not in response.text
    malformed = client.post("/api/v1/auth/login",content=b"{",headers={"Content-Type":"application/json"})
    assert malformed.status_code == 422
    assert client.post("/api/v1/auth/login",json={"email":a.email,"password":a.password},
                       headers={"X-Forwarded-For":"198.51.100.2"}).status_code == 429
    print("RH012_HTTP generic_failures=5 status=401 validation=422 limit=429")


@pytest.mark.parametrize("auth_api", [None, 15127], indirect=True, ids=["default-origins", "inherited-port-15127"])
def test_body_limit_and_explicit_cors(auth_api):
    client=auth_api.client()
    huge = client.post("/api/v1/auth/login",content=b" " * 8193,headers={"Content-Type":"application/json"})
    assert huge.status_code == 413
    request_headers = {"Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"authorization,content-type"}
    allowed = client.options("/api/v1/auth/login",headers={**request_headers,"Origin":"http://localhost:5173"})
    denied = client.options("/api/v1/auth/login",headers={**request_headers,"Origin":"https://different.example.invalid"})
    assert allowed.status_code == 200 and allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in allowed.headers
    assert denied.status_code == 400 and "access-control-allow-origin" not in denied.headers
    deployment = client.options(
        "/api/v1/auth/login", headers={**request_headers, "Origin": "http://localhost:15127"},
    )
    assert deployment.status_code == 400 and "access-control-allow-origin" not in deployment.headers
    assert client.get("/health/live").json() == {"status":"alive"}


def test_http_checks_jwt_claim_types_purpose_and_signature(auth_api):
    a=auth_api
    client=a.client()
    key=signing_key(a.settings.auth_signing_key.get_secret_value())
    now=int(time())
    good=dict(iss=ISSUER,aud=AUDIENCE,sub=str(a.user),iat=now-10,nbf=now-10,exp=now+60,token_use="access")
    def signed(payload, *, algorithm=ALGORITHM, material=key, typ=TYPE):
        return jwt.encode(payload, material, algorithm=algorithm, headers={"typ":typ})
    assert client.get("/api/v1/auth/me",headers=bearer(signed({**good,"roles":["admin"]}))).json()["roles"]==["student"]
    invalid_headers = ({},{"Authorization":"Basic malformed"},{"Authorization":"Bearer"},
                       {"Authorization":"Bearer  extra"},{"Authorization":"Bearer x"})
    for headers in invalid_headers:
        assert client.get("/api/v1/auth/me",headers=headers).status_code==401
    invalid_claims = (
        {"iss":"wrong"}, {"aud":"wrong"}, {"aud":[AUDIENCE]}, {"iat":now-90,"nbf":now-90,"exp":now-20},
        {"nbf":now+30}, {"iat":now+30,"nbf":now+30}, {"iat":True}, {"nbf":123.0},
        {"exp":float(good["exp"])}, {"exp":now+99999}, {"sub":"0001"}, {"sub":str(a.user).rjust(4,"0")},
        {"sub":"-1"}, {"sub":"0"}, {"sub":"9223372036854775808"}, {"sub":a.user},
        {"sub":True}, {"sub":float(a.user)}, {"sub":"9223372036854775807"}, {"token_use":"refresh"},
    )
    for changes in invalid_claims:
        assert client.get("/api/v1/auth/me",headers=bearer(signed({**good,**changes}))).status_code==401
    tokens = [
        signed(good,algorithm="none",material=None),
        signed(good,algorithm="HS512",material=secrets.token_bytes(64)),
        signed(good,material=secrets.token_bytes(32)), signed(good,typ="JWT"),
        *[signed({k:v for k,v in good.items() if k!=missing}) for missing in good],
    ]
    for token in tokens:
        assert client.get("/api/v1/auth/me",headers=bearer(token)).status_code==401
    total = len(invalid_headers) + len(invalid_claims) + len(tokens)
    print(f"RH012_HTTP invalid_bearers={total} rejection=401 stale_roles_ignored=true")


def test_production_requires_restricted_logins_and_safe_secrets(auth_api):
    settings=auth_api.settings
    with pytest.raises(ValueError,match="restricted rh_app"):
        create_app(settings.model_copy(update={"postgres_user":"researchhub"}))
    with pytest.raises(ValueError,match="explicit browser origins"):
        create_app(settings.model_copy(update={"allowed_origins":["*"]}))
    with pytest.raises(ValueError,match="distinct credentials"):
        create_app(settings.model_copy(update={"auth_credentials_password":settings.postgres_password}))
    with pytest.raises(ValueError,match="base64url"):
        signing_key("A"*43)
