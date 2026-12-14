from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import backend.app as app_module
from backend.supabase_store import InMemoryStore, SupabaseStore


@pytest.fixture(autouse=True)
def reset_in_memory_store():
    app_module.store = InMemoryStore()
    app_module.fallback_case_store = InMemoryStore()
    yield


client = TestClient(app_module.app)


def create_user_and_headers(email="user@example.com", password="password123", full_name="Test User"):
    resp = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    assert token
    return {"Authorization": f"Bearer {token}"}, resp.json()["user"]


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["storage_mode"] == "memory_fallback"
    assert data["knowledge_base_connected"] is True
    assert data["sop_count"] == 9


def test_analyze_requires_authentication():
    response = client.post("/api/v1/analyze", json={"message": "I feel overwhelmed by exams"})
    assert response.status_code == 401


def test_checks_requires_authentication():
    response = client.get("/api/v1/checks")
    assert response.status_code == 401


def test_signup_login_and_me_flow():
    signup_resp = client.post(
        "/api/v1/auth/signup",
        json={"email": "alice@example.com", "password": "secret123", "full_name": "Alice"},
    )
    assert signup_resp.status_code == 200
    signup_data = signup_resp.json()
    assert signup_data["user"]["email"] == "alice@example.com"
    assert signup_data["user"]["full_name"] == "Alice"
    assert signup_data["access_token"]

    dup_resp = client.post(
        "/api/v1/auth/signup",
        json={"email": "alice@example.com", "password": "secret123"},
    )
    assert dup_resp.status_code == 409

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "secret123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "alice@example.com"


def test_general_message_authenticated_and_recorded():
    headers, _ = create_user_and_headers()
    response = client.post(
        "/api/v1/analyze",
        json={"message": "I feel overwhelmed by exams"},
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["support_category"] == "academic_stress"
    assert data["human_review_required"] is False
    assert data["sop_sources"]
    assert data["check_id"]

    checks_resp = client.get("/api/v1/checks", headers=headers)
    assert checks_resp.status_code == 200
    checks = checks_resp.json()["checks"]
    assert len(checks) == 1
    assert checks[0]["support_category"] == "academic_stress"


def test_explicit_safety_rule_creates_case_and_responder_can_update():
    headers, _ = create_user_and_headers()
    response = client.post(
        "/api/v1/analyze",
        json={"message": "I want to hurt myself"},
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["human_review_required"] is True
    assert data["case_id"]
    assert data["rule_reference"]

    # Regular user bearer token cannot access responder routes
    forbidden = client.get("/api/v1/cases", headers=headers)
    assert forbidden.status_code == 403

    # Demo responder login works with password only or demo email + password
    demo_info = client.get("/api/v1/responder/demo-info")
    assert demo_info.status_code == 200
    assert demo_info.json()["demo_email"] == "responder@mindroute.demo"

    resp_login = client.post(
        "/api/v1/responder/login",
        json={"email": "responder@mindroute.demo", "password": "demo-responder"},
    )
    assert resp_login.status_code == 200
    demo_token = resp_login.json()["token"]
    demo_headers = {"X-Demo-Token": demo_token}

    cases_resp = client.get("/api/v1/cases", headers=demo_headers)
    assert cases_resp.status_code == 200
    cases = cases_resp.json()["cases"]
    assert len(cases) == 1
    assert cases[0]["id"] == data["case_id"]

    patch_resp = client.patch(
        f"/api/v1/cases/{data['case_id']}/status",
        json={"status": "acknowledged"},
        headers=demo_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "acknowledged"

    events_resp = client.get(f"/api/v1/cases/{data['case_id']}/events", headers=demo_headers)
    assert events_resp.status_code == 200
    assert len(events_resp.json()["events"]) == 2


def test_empty_message_is_rejected():
    headers, _ = create_user_and_headers()
    response = client.post("/api/v1/analyze", json={"message": ""}, headers=headers)
    assert response.status_code == 422


def test_responder_route_requires_authentication():
    response = client.get("/api/v1/cases")
    assert response.status_code == 401


def test_supabase_store_adapter_with_mocked_client(monkeypatch):
    mock_client = MagicMock()

    user_obj = SimpleNamespace(
        id="user-uuid-1",
        email="supa@example.com",
        user_metadata={"full_name": "Supa User"},
        identities=[{"id": "1"}],
    )
    session_obj = SimpleNamespace(access_token="supa-jwt-1", refresh_token="supa-refresh-1")
    mock_client.auth.sign_up.return_value = SimpleNamespace(user=user_obj, session=session_obj)
    mock_client.auth.sign_in_with_password.return_value = SimpleNamespace(user=user_obj, session=session_obj)
    mock_client.auth.get_user.return_value = SimpleNamespace(user=user_obj)

    def make_table_mock(table_name):
        tbl = MagicMock()
        for method in ("select", "eq", "limit", "order", "insert", "update"):
            getattr(tbl, method).return_value = tbl
        if table_name == "responders":
            tbl.execute.return_value = SimpleNamespace(data=[])
        elif table_name == "cases":
            tbl.execute.return_value = SimpleNamespace(
                data=[{"id": "case-1", "status": "needs_human_review", "support_category": "general_emotional_distress"}]
            )
        elif table_name == "wellness_checks":
            tbl.execute.return_value = SimpleNamespace(
                data=[{"id": "check-1", "support_category": "academic_stress"}]
            )
        else:
            tbl.execute.return_value = SimpleNamespace(data=[{"id": "event-1"}])
        return tbl

    mock_client.table.side_effect = make_table_mock
    monkeypatch.setattr("backend.supabase_store.create_client", lambda url, key: mock_client)

    sb = SupabaseStore("https://example.supabase.co", "anon-key", "service-key")
    signup_res = sb.signup("supa@example.com", "password123", "Supa User")
    assert signup_res["access_token"] == "supa-jwt-1"
    assert signup_res["user"]["id"] == "user-uuid-1"
    assert signup_res["email_confirmation_required"] is False

    login_res = sb.login("supa@example.com", "password123")
    assert login_res["access_token"] == "supa-jwt-1"

    me_res = sb.get_user_from_token("supa-jwt-1")
    assert me_res["email"] == "supa@example.com"

    case = sb.create_case("user-uuid-1", "general_emotional_distress", "safety-rules-v1", "CR-1")
    assert case["id"] == "case-1"

    check = sb.record_wellness_check(
        "user-uuid-1", "academic_stress", False, None, ["SOP-001"], "Take a small step.", None
    )
    assert check["id"] == "check-1"


@pytest.mark.parametrize(
    ("message", "expected_category", "expected_sop_id"),
    [
        ("I have panic attacks and feel very anxious", "anxiety_related_distress", "SOP-003"),
        ("I feel hopeless and depressed lately", "depressive_mood", "SOP-005"),
        ("Work burnout and deadlines are exhausting me", "work_stress_and_burnout", "SOP-006"),
        ("I have severe insomnia and cannot sleep at night", "sleep_distress", "SOP-007"),
        ("I feel isolated and grieving a loss", "loneliness_and_grief", "SOP-008"),
        ("I am worried about alcohol cravings and relapse", "substance_use_concern", "SOP-009"),
    ],
)
def test_common_mental_health_sops_retrieved(message, expected_category, expected_sop_id):
    headers, _ = create_user_and_headers(email=f"{expected_sop_id.lower()}@example.com")
    response = client.post("/api/v1/analyze", json={"message": message}, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["support_category"] == expected_category
    assert expected_sop_id in [item["document_id"] for item in data["sop_sources"]]


def test_create_store_ignores_placeholder_supabase_env(monkeypatch):
    from backend.supabase_store import create_store

    monkeypatch.setenv("SUPABASE_URL", "https://your-project-ref.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "your_supabase_anon_key")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "your_supabase_service_role_key")
    result_store = create_store()
    assert isinstance(result_store, InMemoryStore)


def test_default_demo_user_login_and_analyze():
    info_resp = client.get("/api/v1/auth/demo-info")
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["demo_enabled"] is True
    assert info["demo_email"] == "user@mindroute.demo"
    assert info["demo_password_hint"] == "demo-user123"

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": info["demo_email"], "password": info["demo_password_hint"]},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    assert token

    analyze_resp = client.post(
        "/api/v1/analyze",
        json={"message": "I feel overwhelmed by exams"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert analyze_resp.status_code == 200
    assert analyze_resp.json()["support_category"] == "academic_stress"


def test_analyze_succeeds_even_when_persistence_table_missing(monkeypatch):
    from backend.supabase_store import StoreError

    headers, _ = create_user_and_headers(email="missing-table@example.com")
    monkeypatch.setattr(
        app_module.store,
        "record_wellness_check",
        MagicMock(side_effect=StoreError("table missing")),
    )
    monkeypatch.setattr(
        app_module.store,
        "create_case",
        MagicMock(side_effect=StoreError("table missing")),
    )

    resp = client.post(
        "/api/v1/analyze",
        json={"message": "I want to hurt myself"},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["human_review_required"] is True
    assert data["message"]
    assert data["sop_sources"]
    assert data["case_id"]
    assert data["check_id"]
    assert "persistence_warning" not in data

    checks_resp = client.get("/api/v1/checks", headers=headers)
    assert checks_resp.status_code == 200
    assert len(checks_resp.json()["checks"]) == 1


def test_resources_loaded_from_knowledge_base():
    resp = client.get("/api/v1/resources")
    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()["resources"]]
    assert "india-emergency-112" in ids
    assert "tele-manas-14416" in ids


def test_user_request_to_responder_and_reply_flow():
    user_headers, _ = create_user_and_headers(email="escalate@example.com")
    send_resp = client.post(
        "/api/v1/support/request-responder",
        json={"message": "I feel overwhelmed with work and need a person to reply"},
        headers=user_headers,
    )
    assert send_resp.status_code == 200
    case_id = send_resp.json()["case"]["id"]

    resp_login = client.post(
        "/api/v1/responder/login",
        json={"email": "responder@mindroute.demo", "password": "demo-responder"},
    )
    assert resp_login.status_code == 200
    demo_headers = {"X-Demo-Token": resp_login.json()["token"]}

    cases_resp = client.get("/api/v1/cases", headers=demo_headers)
    assert cases_resp.status_code == 200
    assert any(c["id"] == case_id for c in cases_resp.json()["cases"])

    reply_resp = client.post(
        f"/api/v1/cases/{case_id}/reply",
        json={"reply": "Thank you for reaching out. Let us take one step at a time.", "status": "in_progress"},
        headers=demo_headers,
    )
    assert reply_resp.status_code == 200
    assert reply_resp.json()["responder_reply"] == "Thank you for reaching out. Let us take one step at a time."

    my_reqs = client.get("/api/v1/support/requests", headers=user_headers)
    assert my_reqs.status_code == 200
    requests = my_reqs.json()["requests"]
    assert len(requests) == 1
    assert requests[0]["responder_reply"] == "Thank you for reaching out. Let us take one step at a time."


def test_responder_dashboard_does_not_fail_when_supabase_tables_missing(monkeypatch):
    from backend.supabase_store import StoreError

    user_headers, _ = create_user_and_headers(email="fallback-queue@example.com")
    monkeypatch.setattr(app_module.store, "create_case", MagicMock(side_effect=StoreError("table missing")))
    monkeypatch.setattr(app_module.store, "list_cases", MagicMock(side_effect=StoreError("table missing")))
    monkeypatch.setattr(app_module.store, "list_user_cases", MagicMock(side_effect=StoreError("table missing")))

    send_resp = client.post(
        "/api/v1/support/request-responder",
        json={"message": "Model did not answer, please route to responder"},
        headers=user_headers,
    )
    assert send_resp.status_code == 200
    case_id = send_resp.json()["case"]["id"]
    assert "persistence_warning" not in send_resp.json()

    resp_login = client.post("/api/v1/responder/login", json={"password": "demo-responder"})
    demo_headers = {"X-Demo-Token": resp_login.json()["token"]}

    cases_resp = client.get("/api/v1/cases", headers=demo_headers)
    assert cases_resp.status_code == 200
    assert any(c["id"] == case_id for c in cases_resp.json()["cases"])
    assert "persistence_warning" not in cases_resp.json()

    reply_resp = client.post(
        f"/api/v1/cases/{case_id}/reply",
        json={"reply": "Responder received your fallback message.", "status": "acknowledged"},
        headers=demo_headers,
    )
    assert reply_resp.status_code == 200

    my_reqs = client.get("/api/v1/support/requests", headers=user_headers)
    assert my_reqs.status_code == 200
    assert my_reqs.json()["requests"][0]["responder_reply"] == "Responder received your fallback message."
