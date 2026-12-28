from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.main import app as fastapi_app
from app.models import AuditLog, Claim, Evidence, Person
from app.models.enums import EvidenceStatus, VerificationStatus

SECRET = "s" * 48
PASSWORD = "synthetic-test-admin-password"
CLEANUP_TABLES = "audit_logs, evidence, claims, people, sources, source_revisions, raw_documents"


@pytest.fixture
def clean_verification_tables(db_engine: Engine) -> Iterator[None]:
    def truncate() -> None:
        with db_engine.begin() as connection:
            connection.execute(text(f"TRUNCATE TABLE {CLEANUP_TABLES} CASCADE"))

    truncate()
    try:
        yield
    finally:
        truncate()


@pytest.fixture
def verification_settings(tmp_path: Path) -> Settings:
    return Settings(
        admin_username="operator",
        admin_password_hash=hash_password(PASSWORD),
        admin_session_secret=SECRET,
        admin_session_ttl_seconds=300,
        raw_storage_dir=str(tmp_path / "raw_documents"),
    )


@pytest.fixture
def verification_client(
    clean_verification_tables: None,
    db_engine: Engine,
    verification_settings: Settings,
) -> Iterator[TestClient]:
    session_factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)

    def override_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_settings] = lambda: verification_settings
    fastapi_app.dependency_overrides[get_db] = override_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


def login_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "operator", "password": PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_person(db_engine: Engine) -> UUID:
    with Session(db_engine) as session:
        person = Person(
            public_identifier=f"synthetic-test-person-{uuid4().hex}",
            display_name="SYNTHETIC TEST PERSON",
        )
        session.add(person)
        session.commit()
        return person.id


def create_source(
    client: TestClient,
    headers: dict[str, str],
    *,
    url: str,
    publisher: str,
    content_hash: str | None = None,
    source_type: str = "synthetic_test_type",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={
            "url": url,
            "title": "SYNTHETIC TEST SOURCE",
            "publisher": publisher,
            "source_type": source_type,
            "content_hash": content_hash,
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def create_claim(
    client: TestClient,
    headers: dict[str, str],
    person_id: UUID,
    *,
    claim_type: str = "admission_outcome",
    statement: str | None = "SYNTHETIC TEST CLAIM STATEMENT",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/claims",
        headers=headers,
        json={
            "person_id": str(person_id),
            "claim_type": claim_type,
            "statement": statement,
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def add_evidence(
    client: TestClient,
    headers: dict[str, str],
    claim_id: str,
    source_id: str,
    *,
    evidence_class: str = "official",
    locator: str = "SYNTHETIC TEST LOCATOR",
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/admin/claims/{claim_id}/evidence",
        headers=headers,
        json={
            "source_id": source_id,
            "evidence_class": evidence_class,
            "locator": locator,
            "excerpt": "SYNTHETIC TEST EXCERPT",
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def decide_evidence(
    client: TestClient,
    headers: dict[str, str],
    evidence_id: str,
    decision: str,
    *,
    reviewer_notes: str | None = "SYNTHETIC REVIEWER NOTE",
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/admin/evidence/{evidence_id}/decision",
        headers=headers,
        json={"decision": decision, "reviewer_notes": reviewer_notes},
    )
    assert response.status_code == 200
    return cast(dict[str, Any], response.json())


def test_verification_endpoints_require_admin(verification_client: TestClient) -> None:
    missing = uuid4()
    responses = [
        verification_client.get("/api/v1/admin/claims"),
        verification_client.post(
            "/api/v1/admin/claims",
            json={
                "person_id": str(missing),
                "claim_type": "admission_outcome",
            },
        ),
        verification_client.get(f"/api/v1/admin/claims/{missing}"),
        verification_client.post(
            f"/api/v1/admin/claims/{missing}/evidence",
            json={"source_id": str(missing), "evidence_class": "official"},
        ),
        verification_client.post(
            f"/api/v1/admin/evidence/{missing}/decision",
            json={"decision": "accept"},
        ),
    ]

    for response in responses:
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}
        assert response.headers["www-authenticate"] == "Bearer"


def test_claim_create_read_list_validation_and_audit(
    verification_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(verification_client)
    person_id = create_person(db_engine)

    created = create_claim(verification_client, headers, person_id)
    claim_id = str(created["id"])
    assert created["person_id"] == str(person_id)
    assert created["claim_type"] == "admission_outcome"
    assert created["verification_status"] == "UNCONFIRMED"
    assert created["statement"] == "SYNTHETIC TEST CLAIM STATEMENT"
    assert created["created_at"]

    fetched = verification_client.get(
        f"/api/v1/admin/claims/{claim_id}",
        headers=headers,
    )
    assert fetched.status_code == 200
    assert fetched.json()["id"] == claim_id
    assert fetched.json()["evidence"] == []

    listed = verification_client.get(
        "/api/v1/admin/claims",
        headers=headers,
        params={"person_id": str(person_id), "claim_type": "admission_outcome"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert [item["id"] for item in listed.json()["items"]] == [claim_id]

    empty_filter = verification_client.get(
        "/api/v1/admin/claims",
        headers=headers,
        params={"verification_status": "VERIFIED"},
    )
    assert empty_filter.status_code == 200
    assert empty_filter.json()["total"] == 0

    invalid_filter = verification_client.get(
        "/api/v1/admin/claims",
        headers=headers,
        params={"verification_status": "verified"},
    )
    assert invalid_filter.status_code == 422

    missing_person = verification_client.post(
        "/api/v1/admin/claims",
        headers=headers,
        json={
            "person_id": str(uuid4()),
            "claim_type": "admission_outcome",
        },
    )
    assert missing_person.status_code == 404
    assert missing_person.json() == {"detail": "Person not found"}

    forged_status = verification_client.post(
        "/api/v1/admin/claims",
        headers=headers,
        json={
            "person_id": str(person_id),
            "claim_type": "admission_outcome",
            "verification_status": "VERIFIED",
        },
    )
    assert forged_status.status_code == 422

    blank_statement = verification_client.post(
        "/api/v1/admin/claims",
        headers=headers,
        json={
            "person_id": str(person_id),
            "claim_type": "admission_outcome",
            "statement": "   ",
        },
    )
    assert blank_statement.status_code == 422

    invalid_type = verification_client.post(
        "/api/v1/admin/claims",
        headers=headers,
        json={
            "person_id": str(person_id),
            "claim_type": "not_a_claim_type",
        },
    )
    assert invalid_type.status_code == 422

    missing_claim = verification_client.get(
        f"/api/v1/admin/claims/{uuid4()}",
        headers=headers,
    )
    assert missing_claim.status_code == 404
    assert missing_claim.json() == {"detail": "Claim not found"}

    with Session(db_engine) as session:
        audit_entries = session.query(AuditLog).filter(AuditLog.action == "claim.created").all()
        assert len(audit_entries) == 1
        entry = audit_entries[0]
        assert entry.actor == "operator"
        assert entry.entity_type == "claim"
        assert str(entry.entity_id) == claim_id
        assert entry.before is None
        assert entry.after is not None
        assert entry.after["verification_status"] == "UNCONFIRMED"


def test_evidence_creation_is_pending_and_cannot_auto_verify(
    verification_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(verification_client)
    person_id = create_person(db_engine)
    claim = create_claim(verification_client, headers, person_id)
    claim_id = str(claim["id"])
    source = create_source(
        verification_client,
        headers,
        url="https://official.example.test/admissions-profile",
        publisher="SYNTHETIC OFFICIAL PUBLISHER",
        source_type="official",
    )

    evidence = add_evidence(
        verification_client,
        headers,
        claim_id,
        str(source["id"]),
        evidence_class="official",
    )
    assert evidence["status"] == "pending"
    assert evidence["verified_at"] is None
    assert evidence["evidence_class"] == "official"
    assert "reviewer_notes" not in evidence

    detail = verification_client.get(
        f"/api/v1/admin/claims/{claim_id}",
        headers=headers,
    )
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["verification_status"] == "UNCONFIRMED"
    assert len(detail_body["evidence"]) == 1
    evidence_item = detail_body["evidence"][0]
    assert evidence_item["status"] == "pending"
    assert evidence_item["source_url"] == "https://official.example.test/admissions-profile"
    assert evidence_item["source_publisher"] == "SYNTHETIC OFFICIAL PUBLISHER"
    assert "reviewer_notes" not in evidence_item
    assert "storage_path" not in detail.text

    forged_acceptance = verification_client.post(
        f"/api/v1/admin/claims/{claim_id}/evidence",
        headers=headers,
        json={
            "source_id": str(source["id"]),
            "evidence_class": "official",
            "status": "accepted",
            "verified_at": "2026-01-01T00:00:00+00:00",
        },
    )
    assert forged_acceptance.status_code == 422

    forged_claim_status = verification_client.post(
        f"/api/v1/admin/claims/{claim_id}/evidence",
        headers=headers,
        json={
            "source_id": str(source["id"]),
            "evidence_class": "official",
            "verification_status": "VERIFIED",
        },
    )
    assert forged_claim_status.status_code == 422

    invalid_class = verification_client.post(
        f"/api/v1/admin/claims/{claim_id}/evidence",
        headers=headers,
        json={
            "source_id": str(source["id"]),
            "evidence_class": "not_a_class",
        },
    )
    assert invalid_class.status_code == 422

    missing_claim = verification_client.post(
        f"/api/v1/admin/claims/{uuid4()}/evidence",
        headers=headers,
        json={"source_id": str(source["id"]), "evidence_class": "official"},
    )
    assert missing_claim.status_code == 404
    assert missing_claim.json() == {"detail": "Claim not found"}

    missing_source = verification_client.post(
        f"/api/v1/admin/claims/{claim_id}/evidence",
        headers=headers,
        json={"source_id": str(uuid4()), "evidence_class": "official"},
    )
    assert missing_source.status_code == 404
    assert missing_source.json() == {"detail": "Source not found"}

    with Session(db_engine) as session:
        stored = session.get(Evidence, UUID(str(evidence["id"])))
        assert stored is not None
        assert stored.status == EvidenceStatus.PENDING
        assert stored.verified_at is None
        stored_claim = session.get(Claim, UUID(claim_id))
        assert stored_claim is not None
        assert stored_claim.verification_status == VerificationStatus.UNCONFIRMED
        created_audit = session.query(AuditLog).filter(AuditLog.action == "evidence.created").all()
        assert len(created_audit) == 1
        assert created_audit[0].actor == "operator"
        assert created_audit[0].before is None


def test_accepting_official_evidence_verifies_claim_and_audits_decision(
    verification_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(verification_client)
    person_id = create_person(db_engine)
    claim = create_claim(verification_client, headers, person_id)
    claim_id = str(claim["id"])
    source = create_source(
        verification_client,
        headers,
        url="https://official.example.test/admissions-profile",
        publisher="SYNTHETIC OFFICIAL PUBLISHER",
        source_type="official",
    )
    evidence = add_evidence(
        verification_client,
        headers,
        claim_id,
        str(source["id"]),
        evidence_class="official",
    )

    decision = decide_evidence(
        verification_client,
        headers,
        str(evidence["id"]),
        "accept",
        reviewer_notes="SYNTHETIC REVIEWER INTERNAL NOTE",
    )
    decided_evidence = decision["evidence"]
    decided_claim = decision["claim"]
    assert decided_evidence["status"] == "accepted"
    assert decided_evidence["verified_at"] is not None
    assert "reviewer_notes" not in decided_evidence
    assert decided_claim["verification_status"] == "VERIFIED"
    assert "SYNTHETIC REVIEWER INTERNAL NOTE" not in str(decision)

    detail = verification_client.get(
        f"/api/v1/admin/claims/{claim_id}",
        headers=headers,
    )
    assert detail.status_code == 200
    assert detail.json()["verification_status"] == "VERIFIED"
    assert detail.json()["evidence"][0]["status"] == "accepted"

    filtered = verification_client.get(
        "/api/v1/admin/claims",
        headers=headers,
        params={"verification_status": "VERIFIED"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == claim_id

    audit_response = verification_client.get(
        "/api/v1/admin/audit-logs",
        headers=headers,
    )
    assert audit_response.status_code == 200
    actions = [item["action"] for item in audit_response.json()["items"]]
    assert actions.count("evidence.accepted") == 1
    assert actions.count("claim.verification_status_changed") == 1
    assert "SYNTHETIC REVIEWER INTERNAL NOTE" not in audit_response.text
    change_entry = next(
        item
        for item in audit_response.json()["items"]
        if item["action"] == "claim.verification_status_changed"
    )
    assert change_entry["actor"] == "operator"
    assert change_entry["entity_type"] == "claim"
    assert change_entry["entity_id"] == claim_id
    assert change_entry["before"] == {"verification_status": "UNCONFIRMED"}
    assert change_entry["after"] == {"verification_status": "VERIFIED"}

    with Session(db_engine) as session:
        stored_evidence = session.get(Evidence, UUID(str(evidence["id"])))
        assert stored_evidence is not None
        assert stored_evidence.status == EvidenceStatus.ACCEPTED
        assert stored_evidence.verified_at is not None
        assert stored_evidence.reviewer_notes == "SYNTHETIC REVIEWER INTERNAL NOTE"
        stored_claim = session.get(Claim, UUID(claim_id))
        assert stored_claim is not None
        assert stored_claim.verification_status == VerificationStatus.VERIFIED


def test_self_reported_acceptance_and_rejected_evidence_is_excluded(
    verification_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(verification_client)
    person_id = create_person(db_engine)
    claim = create_claim(verification_client, headers, person_id)
    claim_id = str(claim["id"])
    self_source = create_source(
        verification_client,
        headers,
        url="https://self.example.test/post",
        publisher="SYNTHETIC TEST AUTHOR",
        source_type="self_reported",
    )
    official_source = create_source(
        verification_client,
        headers,
        url="https://official.example.test/admissions-profile",
        publisher="SYNTHETIC OFFICIAL PUBLISHER",
        source_type="official",
    )
    self_evidence = add_evidence(
        verification_client,
        headers,
        claim_id,
        str(self_source["id"]),
        evidence_class="self_reported",
    )
    official_evidence = add_evidence(
        verification_client,
        headers,
        claim_id,
        str(official_source["id"]),
        evidence_class="official",
    )

    accepted = decide_evidence(
        verification_client,
        headers,
        str(self_evidence["id"]),
        "accept",
    )
    assert accepted["claim"]["verification_status"] == "SELF_REPORTED"

    rejected = decide_evidence(
        verification_client,
        headers,
        str(official_evidence["id"]),
        "reject",
        reviewer_notes="SYNTHETIC REJECTION NOTE",
    )
    assert rejected["evidence"]["status"] == "rejected"
    assert rejected["evidence"]["verified_at"] is None
    assert rejected["claim"]["verification_status"] == "SELF_REPORTED"

    detail = verification_client.get(
        f"/api/v1/admin/claims/{claim_id}",
        headers=headers,
    )
    assert detail.status_code == 200
    statuses = {item["id"]: item["status"] for item in detail.json()["evidence"]}
    assert statuses[str(self_evidence["id"])] == "accepted"
    assert statuses[str(official_evidence["id"])] == "rejected"

    audit_response = verification_client.get(
        "/api/v1/admin/audit-logs",
        headers=headers,
    )
    actions = [item["action"] for item in audit_response.json()["items"]]
    assert actions.count("evidence.accepted") == 1
    assert actions.count("evidence.rejected") == 1
    assert "SYNTHETIC REJECTION NOTE" not in audit_response.text

    with Session(db_engine) as session:
        stored_official = session.get(Evidence, UUID(str(official_evidence["id"])))
        assert stored_official is not None
        assert stored_official.status == EvidenceStatus.REJECTED
        assert stored_official.verified_at is None
        assert stored_official.reviewer_notes == "SYNTHETIC REJECTION NOTE"


def test_independent_combination_requires_distinct_independent_sources(
    verification_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(verification_client)
    person_id = create_person(db_engine)

    independent_claim = create_claim(verification_client, headers, person_id)
    source_a = create_source(
        verification_client,
        headers,
        url="https://first.example.test/report",
        publisher="SYNTHETIC PUBLISHER A",
        content_hash="a" * 64,
    )
    source_b = create_source(
        verification_client,
        headers,
        url="https://second.example.test/report",
        publisher="SYNTHETIC PUBLISHER B",
        content_hash="b" * 64,
    )
    first_independent = add_evidence(
        verification_client,
        headers,
        str(independent_claim["id"]),
        str(source_a["id"]),
        evidence_class="independent",
    )
    second_independent = add_evidence(
        verification_client,
        headers,
        str(independent_claim["id"]),
        str(source_b["id"]),
        evidence_class="independent",
    )

    first_decision = decide_evidence(
        verification_client,
        headers,
        str(first_independent["id"]),
        "accept",
    )
    assert first_decision["claim"]["verification_status"] == "UNCONFIRMED"
    second_decision = decide_evidence(
        verification_client,
        headers,
        str(second_independent["id"]),
        "accept",
    )
    assert second_decision["claim"]["verification_status"] == "VERIFIED"

    duplicate_claim = create_claim(verification_client, headers, person_id)
    duplicate_a = create_source(
        verification_client,
        headers,
        url="https://copy-a.example.test/report",
        publisher="SYNTHETIC REPRINT PUBLISHER",
        content_hash="c" * 64,
    )
    duplicate_b = create_source(
        verification_client,
        headers,
        url="https://copy-b.example.test/report",
        publisher="SYNTHETIC REPRINT PUBLISHER",
        content_hash="d" * 64,
    )
    duplicate_evidence_a = add_evidence(
        verification_client,
        headers,
        str(duplicate_claim["id"]),
        str(duplicate_a["id"]),
        evidence_class="independent",
    )
    duplicate_evidence_b = add_evidence(
        verification_client,
        headers,
        str(duplicate_claim["id"]),
        str(duplicate_b["id"]),
        evidence_class="independent",
    )
    decide_evidence(
        verification_client,
        headers,
        str(duplicate_evidence_a["id"]),
        "accept",
    )
    duplicate_decision = decide_evidence(
        verification_client,
        headers,
        str(duplicate_evidence_b["id"]),
        "accept",
    )
    assert duplicate_decision["claim"]["verification_status"] == "UNCONFIRMED"

    same_source_claim = create_claim(verification_client, headers, person_id)
    same_source_evidence_one = add_evidence(
        verification_client,
        headers,
        str(same_source_claim["id"]),
        str(source_a["id"]),
        evidence_class="independent",
        locator="SYNTHETIC LOCATOR ONE",
    )
    same_source_evidence_two = add_evidence(
        verification_client,
        headers,
        str(same_source_claim["id"]),
        str(source_a["id"]),
        evidence_class="independent",
        locator="SYNTHETIC LOCATOR TWO",
    )
    decide_evidence(
        verification_client,
        headers,
        str(same_source_evidence_one["id"]),
        "accept",
    )
    same_source_decision = decide_evidence(
        verification_client,
        headers,
        str(same_source_evidence_two["id"]),
        "accept",
    )
    assert same_source_decision["claim"]["verification_status"] == "UNCONFIRMED"


def test_rejecting_accepted_evidence_recomputes_status_and_bad_decisions_fail(
    verification_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(verification_client)
    person_id = create_person(db_engine)
    claim = create_claim(verification_client, headers, person_id)
    claim_id = str(claim["id"])
    source = create_source(
        verification_client,
        headers,
        url="https://official.example.test/admissions-profile",
        publisher="SYNTHETIC OFFICIAL PUBLISHER",
        source_type="official",
    )
    evidence = add_evidence(
        verification_client,
        headers,
        claim_id,
        str(source["id"]),
        evidence_class="official",
    )
    accepted = decide_evidence(
        verification_client,
        headers,
        str(evidence["id"]),
        "accept",
    )
    assert accepted["claim"]["verification_status"] == "VERIFIED"

    rejected = decide_evidence(
        verification_client,
        headers,
        str(evidence["id"]),
        "reject",
    )
    assert rejected["claim"]["verification_status"] == "UNCONFIRMED"

    audit_response = verification_client.get(
        "/api/v1/admin/audit-logs",
        headers=headers,
    )
    status_changes = [
        item
        for item in audit_response.json()["items"]
        if item["action"] == "claim.verification_status_changed"
    ]
    assert len(status_changes) == 2
    transitions = {
        (item["before"]["verification_status"], item["after"]["verification_status"])
        for item in status_changes
    }
    assert transitions == {
        ("UNCONFIRMED", "VERIFIED"),
        ("VERIFIED", "UNCONFIRMED"),
    }

    invalid_decision = verification_client.post(
        f"/api/v1/admin/evidence/{evidence['id']}/decision",
        headers=headers,
        json={"decision": "approve"},
    )
    assert invalid_decision.status_code == 422

    extra_field = verification_client.post(
        f"/api/v1/admin/evidence/{evidence['id']}/decision",
        headers=headers,
        json={"decision": "accept", "status": "accepted"},
    )
    assert extra_field.status_code == 422

    blank_notes = verification_client.post(
        f"/api/v1/admin/evidence/{evidence['id']}/decision",
        headers=headers,
        json={"decision": "accept", "reviewer_notes": "   "},
    )
    assert blank_notes.status_code == 422

    missing_evidence = verification_client.post(
        f"/api/v1/admin/evidence/{uuid4()}/decision",
        headers=headers,
        json={"decision": "accept"},
    )
    assert missing_evidence.status_code == 404
    assert missing_evidence.json() == {"detail": "Evidence not found"}
