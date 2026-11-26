from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db
from app.models.user import User, UserRole
from app.models.profile import Establishment, EnterpriseProfileVersion, Applicant
from app.api.auth import create_access_token
from app.security import hash_password


def _setup_roles_client(session):
    """Creates an isolated TestClient WITHOUT overriding get_current_active_user, so real JWT & role checks run."""
    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db

    applicant_user = User(
        id=2,
        email="applicant@schemematch.gov.in",
        hashed_password=hash_password("Pass@123"),
        full_name="Applicant User",
        role=UserRole.APPLICANT,
        is_active=True,
    )
    verifier_user = User(
        id=3,
        email="verifier@schemematch.gov.in",
        hashed_password=hash_password("Pass@123"),
        full_name="DIC Verifier",
        role=UserRole.ANALYST,
        is_active=True,
    )
    session.add_all([applicant_user, verifier_user])
    session.commit()

    est = Establishment(
        id=501,
        establishment_key="05556667778",
        owner_id=applicant_user.id,
        enterprise_name="Deccan Agro Processing",
        state_code="MH",
        udyam_registered=True,
    )
    session.add(est)
    session.commit()

    prof = EnterpriseProfileVersion(
        establishment_id=est.id,
        version_number=1,
        broad_sector="MIXED",
        ownership_form="PARTNERSHIP",
        is_new_enterprise=True,
        project_cost_rs=1200000.0,
    )
    session.add(prof)
    session.commit()
    est.current_profile_version_id = prof.id

    app_rec = Applicant(
        establishment_id=est.id,
        full_name="Rohan Patil",
        age=31,
        caste_certificate_verified=False,
    )
    session.add(app_rec)
    session.commit()

    client = TestClient(app)
    app_token = create_access_token(data={"sub": applicant_user.email, "role": "APPLICANT"})
    ver_token = create_access_token(data={"sub": verifier_user.email, "role": "ANALYST"})
    return client, est, prof, app_rec, app_token, ver_token


def test_applicant_declarations_allowed_but_self_verification_blocked(temp_db):
    session, _ = temp_db
    client, est, prof, app_rec, app_token, ver_token = _setup_roles_client(session)
    try:
        app_headers = {"Authorization": f"Bearer {app_token}"}

        # 1. Applicant CAN submit own declarations
        resp_decl = client.patch(
            f"/api/profiles/{est.id}/active-profile",
            headers=app_headers,
            json={
                "sclcss_major_activity": "MANUFACTURING",
                "sc_st_shareholding_pct": 60.0,
                "sc_st_controlling_stake": True,
                "pmegp_activity_category": "MANUFACTURING",
            },
        )
        assert resp_decl.status_code == 200
        body = resp_decl.json()
        assert body["sclcss_major_activity"] == "MANUFACTURING"
        assert body["sc_st_shareholding_pct"] == 60.0
        # Verifier fields remain unverified (None)
        assert body["sc_st_ownership_evidence_verified"] is None
        assert body["sclcss_mixed_activity_undertaking_verified"] is None
        assert body["pmegp_activity_evidence_verified"] is None

        # 2. Applicant CANNOT set verifier-controlled fields on active-profile -> 403
        for field in (
            "sc_st_ownership_evidence_verified",
            "sclcss_mixed_activity_undertaking_verified",
            "pmegp_activity_evidence_verified",
        ):
            r_forbid = client.patch(
                f"/api/profiles/{est.id}/active-profile",
                headers=app_headers,
                json={field: True},
            )
            assert r_forbid.status_code == 403

        # 3. Applicant CANNOT set caste_certificate_verified on /applicant -> 403
        r_app_forbid = client.put(
            f"/api/profiles/{est.id}/applicant",
            headers=app_headers,
            json={"caste_certificate_verified": True},
        )
        assert r_app_forbid.status_code == 403
        session.refresh(app_rec)
        assert app_rec.caste_certificate_verified is False

        # 4. Unauthenticated caller CANNOT access /verify-evidence -> 401
        r_unauth = client.post(
            f"/api/profiles/{est.id}/verify-evidence",
            json={"caste_certificate_verified": True},
        )
        assert r_unauth.status_code == 401

        # 5. Applicant JWT CANNOT access /verify-evidence -> 403
        r_app_ver = client.post(
            f"/api/profiles/{est.id}/verify-evidence",
            headers=app_headers,
            json={"caste_certificate_verified": True},
        )
        assert r_app_ver.status_code == 403

        # 6. Authorized ANALYST/ADMIN with valid JWT CAN verify evidence -> 200
        ver_headers = {"Authorization": f"Bearer {ver_token}"}
        r_ver_ok = client.post(
            f"/api/profiles/{est.id}/verify-evidence",
            headers=ver_headers,
            json={
                "caste_certificate_verified": True,
                "sc_st_ownership_evidence_verified": True,
                "sclcss_mixed_activity_undertaking_verified": True,
                "pmegp_activity_evidence_verified": True,
                "verification_notes": "Verified against original partnership deed & caste certificate.",
            },
        )
        assert r_ver_ok.status_code == 200
        session.refresh(app_rec)
        session.refresh(prof)
        assert app_rec.caste_certificate_verified is True
        assert prof.sc_st_ownership_evidence_verified is True
        assert prof.sclcss_mixed_activity_undertaking_verified is True
        assert prof.pmegp_activity_evidence_verified is True
        assert app_rec.verification_records["last_verified_by"] == "verifier@schemematch.gov.in"

        # 7. Applicant CANNOT overwrite existing verified status -> 403 and status stays True
        r_overwrite = client.put(
            f"/api/profiles/{est.id}/applicant",
            headers=app_headers,
            json={"caste_certificate_verified": False},
        )
        assert r_overwrite.status_code == 403
        session.refresh(app_rec)
        assert app_rec.caste_certificate_verified is True
    finally:
        app.dependency_overrides.clear()
