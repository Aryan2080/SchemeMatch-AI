from datetime import timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db
from app.models.user import User, UserRole
from app.models.profile import Establishment, EnterpriseProfileVersion, Applicant
from app.api.auth import create_access_token
from app.security import hash_password


def _setup_multi_user_client(session):
    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db

    user_a = User(
        id=10,
        email="applicant_a@example.com",
        hashed_password=hash_password("Pass@123"),
        full_name="Applicant A",
        role=UserRole.APPLICANT,
        is_active=True,
    )
    user_b = User(
        id=11,
        email="applicant_b@example.com",
        hashed_password=hash_password("Pass@123"),
        full_name="Applicant B",
        role=UserRole.APPLICANT,
        is_active=True,
    )
    analyst = User(
        id=12,
        email="analyst@schemematch.gov.in",
        hashed_password=hash_password("Pass@123"),
        full_name="Verifier Analyst",
        role=UserRole.ANALYST,
        is_active=True,
    )
    session.add_all([user_a, user_b, analyst])
    session.commit()

    est_a = Establishment(
        id=601,
        establishment_key="06010000001",
        owner_id=user_a.id,
        enterprise_name="Applicant A Works",
        state_code="PB",
        udyam_registered=True,
    )
    est_b = Establishment(
        id=602,
        establishment_key="06020000001",
        owner_id=user_b.id,
        enterprise_name="Applicant B Works",
        state_code="MH",
        udyam_registered=True,
    )
    session.add_all([est_a, est_b])
    session.commit()

    prof_a = EnterpriseProfileVersion(
        establishment_id=est_a.id,
        version_number=1,
        broad_sector="MANUFACTURING",
        is_new_enterprise=True,
    )
    prof_b = EnterpriseProfileVersion(
        establishment_id=est_b.id,
        version_number=1,
        broad_sector="SERVICES",
        is_new_enterprise=True,
    )
    session.add_all([prof_a, prof_b])
    session.commit()
    est_a.current_profile_version_id = prof_a.id
    est_b.current_profile_version_id = prof_b.id

    app_a = Applicant(establishment_id=est_a.id, full_name="Owner A", age=30, caste_certificate_verified=False)
    app_b = Applicant(establishment_id=est_b.id, full_name="Owner B", age=32, caste_certificate_verified=False)
    session.add_all([app_a, app_b])
    session.commit()

    client = TestClient(app)
    token_a = create_access_token(data={"sub": user_a.email, "role": "APPLICANT"})
    token_analyst = create_access_token(data={"sub": analyst.email, "role": "ANALYST"})
    token_admin = create_access_token(data={"sub": "admin@schemematch.gov.in", "role": "ADMIN"})
    expired_token = create_access_token(
        data={"sub": analyst.email, "role": "ANALYST"},
        expires_delta=timedelta(minutes=-5),
    )
    return client, est_a, est_b, app_a, token_a, token_analyst, token_admin, expired_token


def test_applicant_ownership_isolation_across_endpoints(temp_db):
    session, _ = temp_db
    client, est_a, est_b, _, token_a, token_analyst, token_admin, _ = _setup_multi_user_client(session)
    try:
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # 1. Applicant A can access and update own establishment (est_a)
        assert client.get(f"/api/profiles/{est_a.id}/applicant", headers=headers_a).status_code == 200
        assert client.put(f"/api/profiles/{est_a.id}/applicant", headers=headers_a, json={"age": 31}).status_code == 200
        assert client.get(f"/api/profiles/{est_a.id}/active-profile", headers=headers_a).status_code == 200
        assert client.patch(f"/api/profiles/{est_a.id}/active-profile", headers=headers_a, json={"project_cost_rs": 500000.0}).status_code == 200
        assert client.get(f"/api/eligibility/recommendations/{est_a.id}", headers=headers_a).status_code == 200

        # 2. Applicant A is BLOCKED (403) from reading or modifying Applicant B's establishment (est_b)
        assert client.get(f"/api/profiles/{est_b.id}/applicant", headers=headers_a).status_code == 403
        assert client.put(f"/api/profiles/{est_b.id}/applicant", headers=headers_a, json={"age": 40}).status_code == 403
        assert client.get(f"/api/profiles/{est_b.id}/active-profile", headers=headers_a).status_code == 403
        assert client.patch(f"/api/profiles/{est_b.id}/active-profile", headers=headers_a, json={"project_cost_rs": 900000.0}).status_code == 403
        assert client.get(f"/api/profiles/{est_b.id}/history", headers=headers_a).status_code == 403
        assert client.get(f"/api/eligibility/recommendations/{est_b.id}", headers=headers_a).status_code == 403
        assert client.get(f"/api/eligibility/history/{est_b.id}", headers=headers_a).status_code == 403

        # 3. Invalid establishment ID returns 404
        assert client.get("/api/profiles/999999/active-profile", headers=headers_a).status_code == 404
        assert client.get("/api/eligibility/recommendations/999999", headers=headers_a).status_code == 404

        # 4. ADMIN and ANALYST can view est_b per policy
        assert client.get(f"/api/profiles/{est_b.id}/active-profile", headers={"Authorization": f"Bearer {token_analyst}"}).status_code == 200
        assert client.get(f"/api/eligibility/recommendations/{est_b.id}", headers={"Authorization": f"Bearer {token_admin}"}).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_verifier_jwt_validation_and_provenance_history(temp_db):
    session, _ = temp_db
    client, est_a, _, app_a, token_a, token_analyst, token_admin, expired_token = _setup_multi_user_client(session)
    try:
        # 1. No JWT / Invalid JWT / Expired JWT -> 401
        assert client.post(f"/api/profiles/{est_a.id}/verify-evidence", json={"caste_certificate_verified": True}).status_code == 401
        assert client.post(f"/api/profiles/{est_a.id}/verify-evidence", headers={"Authorization": "Bearer invalid.jwt.token"}, json={"caste_certificate_verified": True}).status_code == 401
        assert client.post(f"/api/profiles/{est_a.id}/verify-evidence", headers={"Authorization": f"Bearer {expired_token}"}, json={"caste_certificate_verified": True}).status_code == 401

        # 2. APPLICANT JWT -> 403
        assert client.post(f"/api/profiles/{est_a.id}/verify-evidence", headers={"Authorization": f"Bearer {token_a}"}, json={"caste_certificate_verified": True}).status_code == 403

        # 3. ANALYST verifies -> provenance records previous_status=False -> new_status=True
        r1 = client.post(
            f"/api/profiles/{est_a.id}/verify-evidence",
            headers={"Authorization": f"Bearer {token_analyst}"},
            json={"caste_certificate_verified": True, "verification_notes": "Checked Tehsildar cert #101"},
        )
        assert r1.status_code == 200

        # 4. ADMIN updates -> provenance appends second entry (True -> False)
        r2 = client.post(
            f"/api/profiles/{est_a.id}/verify-evidence",
            headers={"Authorization": f"Bearer {token_admin}"},
            json={"caste_certificate_verified": False, "verification_notes": "Revoked after re-audit"},
        )
        assert r2.status_code == 200

        session.refresh(app_a)
        hist = app_a.verification_records["history"]
        assert len(hist) == 2
        assert hist[0]["verifier_user_id"] == 12
        assert hist[0]["establishment_id"] == est_a.id
        assert hist[0]["field_verified"] == "caste_certificate_verified"
        assert hist[0]["previous_status"] is False
        assert hist[0]["new_status"] is True
        assert hist[0]["verification_notes"] == "Checked Tehsildar cert #101"
        assert "verified_at" in hist[0]

        assert hist[1]["verifier_user_id"] == 1
        assert hist[1]["previous_status"] is True
        assert hist[1]["new_status"] is False

        # 5. Applicant cannot modify or delete verification_records -> 403
        r_del = client.put(
            f"/api/profiles/{est_a.id}/applicant",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"verification_records": {}},
        )
        assert r_del.status_code == 403
    finally:
        app.dependency_overrides.clear()
