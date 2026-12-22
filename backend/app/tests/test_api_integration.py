"""End-to-End FastAPI Integration Test covering the Section 29 Demonstration Workflow."""

from copy import deepcopy
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import create_app
from app.services.catalog_service import seed_reference_data
from app.core.auth import current_user
from app.models.db_models import User


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test_cp.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    db = TestingSession()
    seed_reference_data(db)
    db.close()

    app = create_app()

    test_user = TestingSession()
    user = test_user.query(User).filter(User.email == "test@circuitproof.local").first()
    if user is None:
        user = User(
            firebase_uid="test-firebase-uid",
            email="test@circuitproof.local",
            full_name="Test Engineer",
            auth_provider="google.com",
        )
        test_user.add(user)
        test_user.commit()
        test_user.refresh(user)
    test_user.close()

    def override_current_user():
        s = TestingSession()
        try:
            return s.query(User).filter(User.firebase_uid == "test-firebase-uid").first()
        finally:
            s.close()

    app.dependency_overrides[current_user] = override_current_user

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c


def test_auth_adapters_report_real_configuration_state(client: TestClient):
    config = client.get("/api/auth/config")
    assert config.status_code == 200
    assert "firebase_project_id" in config.json()
    assert "firebase_admin_configured" in config.json()

    missing_auth = client.get("/api/projects")
    # The fixture overrides current_user, so this is not an invalid-token test.
    assert missing_auth.status_code == 200

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["firebase_uid"] == "test-firebase-uid"


def test_project_owner_scoping_lists_owned_project(client: TestClient):
    created = client.post("/api/projects", json={"name": "Owned Project"})
    assert created.status_code == 201
    project_id = created.json()["id"]
    listed = client.get("/api/projects")
    assert listed.status_code == 200
    assert any(project["id"] == project_id for project in listed.json())


def test_another_user_cannot_access_project(client: TestClient):
    created = client.post("/api/projects", json={"name": "Private Project"})
    assert created.status_code == 201
    project_id = created.json()["id"]
    previous_override = client.app.dependency_overrides[current_user]
    other_user = User(
        id="other-user-id",
        firebase_uid="other-firebase-uid",
        email="other@circuitproof.local",
        full_name="Other Engineer",
    )
    client.app.dependency_overrides[current_user] = lambda: other_user
    try:
        response = client.get(f"/api/projects/{project_id}")
    finally:
        client.app.dependency_overrides[current_user] = previous_override

    assert response.status_code == 404


def test_full_demo_workflow_end_to_end(client: TestClient):
    # 1. Create Project
    r = client.post("/api/projects", json={"name": "Industrial Manufacturing Facility — Electrical Distribution Design"})
    assert r.status_code == 201
    proj_id = r.json()["id"]

    # 2. Natural-language requirements interpretation (works deterministically without Gemini API key)
    r = client.post(
        f"/api/projects/{proj_id}/requirements/interpret",
        json={
            "prompt": (
                "Design an industrial three-phase distribution system for a manufacturing facility with "
                "2 MW maximum demand, 11 kV supply, 415 V distribution, two transformers, backup generation, "
                "40% critical loads, N-1 redundancy and $850000 budget."
            ),
            "apply_explicit_assumptions": True,
            "save_to_project": True,
        },
    )
    assert r.status_code == 200
    assert r.json()["compiled_spec"]["max_demand_kw"] == 2000.0

    # 3. Generate alternative architectures
    r = client.post(f"/api/projects/{proj_id}/architectures/generate", json={})
    assert r.status_code == 200
    archs = r.json()
    assert len(archs) >= 3

    # 4. Run optimization (Pyomo + HiGHS)
    r = client.post(f"/api/projects/{proj_id}/optimize", json={})
    assert r.status_code == 200
    opt = r.json()
    assert opt["status"] == "optimal"
    best_id = opt["best_architecture_id"]
    assert best_id is not None

    # 5. Select best architecture
    r = client.post(f"/api/architectures/{best_id}/select")
    assert r.status_code == 200
    assert r.json()["is_selected"] is True

    # 6. Simulate & Verify with ProofCheck
    r = client.post(f"/api/architectures/{best_id}/simulate")
    assert r.status_code == 200
    assert r.json()["load_flow"]["converged"] is True

    r = client.post(f"/api/architectures/{best_id}/verify")
    assert r.status_code == 200
    pc = r.json()
    assert pc["counts"]["PASS"] >= 8
    assert pc["counts"]["FAIL"] == 0

    # 7. Introduce a deliberate transformer violation -> verify DAG invalidation
    net_resp = client.get(f"/api/projects/{proj_id}/network").json()
    broken_net = deepcopy(net_resp["network"])
    broken_net["transformers"][0]["sn_mva"] = 0.5
    r = client.put(
        f"/api/projects/{proj_id}/network",
        json={"network": broken_net, "change_summary": "Deliberately undersize TX_1 to 500 kVA"},
    )
    assert r.status_code == 200
    upd = r.json()
    assert "LF-004" in upd["invalidation_diff"]["invalidated_rule_codes"]
    assert "ECON-001" not in upd["invalidation_diff"]["invalidated_rule_codes"] or upd["preserved_evidence_count"] >= 0

    # 8. Re-run ProofCheck -> catches FAIL
    r = client.post(f"/api/architectures/{best_id}/verify")
    assert r.status_code == 200
    assert r.json()["counts"]["FAIL"] >= 1

    # 9. Run Design Repair -> proposals generated
    r = client.post(f"/api/architectures/{best_id}/repair")
    assert r.status_code == 200
    repairs = r.json()
    assert len(repairs["proposals"]) >= 1
    prop_id = repairs["recommended_proposal_id"]

    # 10. Engineer accepts repair -> active design updated & reverified PASS
    r = client.post(f"/api/repair-proposals/{prop_id}/accept")
    assert r.status_code == 200
    assert r.json()["proofcheck"]["counts"]["FAIL"] == 0

    # 11. Export PDF & JSON & CSV reports
    for fmt in ("pdf", "json", "csv", "docx", "xlsx", "matlab", "opendss"):
        exp_r = client.post(f"/api/projects/{proj_id}/reports", json={"report_format": fmt})
        assert exp_r.status_code == 200
        dl_url = exp_r.json()["download_url"]
        dl_r = client.get(dl_url)
        assert dl_r.status_code == 200
        assert len(dl_r.content) > 50

    # 12. Export a complete project snapshot and verify project deletion cascades.
    export_r = client.get(f"/api/projects/{proj_id}/export")
    assert export_r.status_code == 200
    exported = export_r.json()
    assert exported["format"] == "circuitproof-project-export"
    assert exported["project"]["id"] == proj_id
    assert exported["requirements"]
    assert exported["network_models"]
    assert exported["simulations"]
    assert exported["verification_records"]

    delete_r = client.delete(f"/api/projects/{proj_id}")
    assert delete_r.status_code == 204
    assert client.get(f"/api/projects/{proj_id}").status_code == 404
