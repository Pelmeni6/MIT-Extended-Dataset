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
from app.models import (
    AuditLog,
    Claim,
    DataProvenance,
    Evidence,
    Person,
)
from app.models.enums import EvidenceStatus, VerificationStatus

SECRET = "s" * 48
PASSWORD = "synthetic-test-admin-password"
CLEANUP_TABLES = (
    "audit_logs, data_provenance, import_items, import_runs, review_queue_items, "
    "duplicate_candidates, evidence, claims, person_activities, admission_outcomes, "
    "academic_records, achievements, projects, research_experience, activities, "
    "people, source_revisions, raw_documents, sources"
)


@pytest.fixture
def clean_people_tables(db_engine: Engine) -> Iterator[None]:
    def truncate() -> None:
        with db_engine.begin() as connection:
            connection.execute(text(f"TRUNCATE TABLE {CLEANUP_TABLES} CASCADE"))

    truncate()
    try:
        yield
    finally:
        truncate()


@pytest.fixture
def people_settings(tmp_path: Path) -> Settings:
    return Settings(
        admin_username="operator",
        admin_password_hash=hash_password(PASSWORD),
        admin_session_secret=SECRET,
        admin_session_ttl_seconds=300,
        raw_storage_dir=str(tmp_path / "raw_documents"),
    )


@pytest.fixture
def people_client(
    clean_people_tables: None,
    db_engine: Engine,
    people_settings: Settings,
) -> Iterator[TestClient]:
    session_factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)

    def override_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_settings] = lambda: people_settings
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


def create_source(
    client: TestClient,
    headers: dict[str, str],
    *,
    url: str = "https://official.example.test/synthetic-profile",
    publisher: str = "SYNTHETIC OFFICIAL PUBLISHER",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={
            "url": url,
            "title": "SYNTHETIC TEST SOURCE",
            "publisher": publisher,
            "source_type": "official",
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def create_person(
    client: TestClient,
    headers: dict[str, str],
    *,
    public_identifier: str | None = None,
    display_name: str = "SYNTHETIC TEST PERSON",
) -> dict[str, Any]:
    identifier = public_identifier or f"synthetic-person-{uuid4().hex}"
    response = client.post(
        "/api/v1/admin/people",
        headers=headers,
        json={
            "public_identifier": identifier,
            "display_name": display_name,
            "country": "Synthetic Country",
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def create_activity(
    client: TestClient,
    headers: dict[str, str],
    *,
    name: str | None = None,
    category: str = "Research",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/activities",
        headers=headers,
        json={
            "name": name or f"synthetic-activity-{uuid4().hex[:12]}",
            "category": category,
            "description": "SYNTHETIC ACTIVITY DESCRIPTION",
            "domain": "Synthetic Domain",
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def related_payloads(
    source_id: str,
    activity_id: str,
) -> list[tuple[str, str, dict[str, Any], str, str]]:
    return [
        (
            "admission-outcomes",
            "admission_outcome",
            {
                "institution": "SYNTHETIC UNIVERSITY",
                "entry_year": 2025,
                "application_round": "Regular",
                "admission_status": "admitted",
            },
            "SYNTHETIC ADMISSION CLAIM",
            "admitted",
        ),
        (
            "academic-records",
            "academic_record",
            {
                "record_year": 2025,
                "gpa": "3.900",
                "gpa_scale": "4.000",
                "sat_math": 750,
                "sat_ebrw": 730,
                "sat_version": "synthetic_version",
                "act_composite": 32,
                "ap_results": [{"subject": "Synthetic Subject", "score": 5}],
                "ib_results": [{"subject": "Synthetic IB", "score": 6}],
                "context": {"note": "SYNTHETIC CONTEXT"},
            },
            "SYNTHETIC ACADEMIC CLAIM",
            "academic_record",
        ),
        (
            "person-activities",
            "activity",
            {
                "activity_id": activity_id,
                "role": "SYNTHETIC ROLE",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "duration_months": 12,
                "hours_per_week": "5.50",
                "contribution": "SYNTHETIC CONTRIBUTION",
                "leadership_level": "SYNTHETIC LEADERSHIP",
            },
            "SYNTHETIC ACTIVITY CLAIM",
            "activity",
        ),
        (
            "achievements",
            "achievement",
            {
                "title": "SYNTHETIC ACHIEVEMENT TITLE",
                "category": "Synthetic Category",
                "competition": "Synthetic Competition",
                "level": "International",
                "award": "Synthetic Award",
                "year": 2024,
                "description": "SYNTHETIC ACHIEVEMENT DESCRIPTION",
            },
            "SYNTHETIC ACHIEVEMENT CLAIM",
            "achievement",
        ),
        (
            "projects",
            "project",
            {
                "title": "SYNTHETIC PROJECT TITLE",
                "description": "SYNTHETIC PROJECT DESCRIPTION",
                "technical_area": "Synthetic Technical Area",
                "technologies": ["Python", "SQL"],
                "public_url": "https://example.test/synthetic-project",
                "impact": "SYNTHETIC IMPACT",
                "start_date": "2024-01-01",
                "end_date": "2024-06-30",
            },
            "SYNTHETIC PROJECT CLAIM",
            "project",
        ),
        (
            "research-experiences",
            "research_experience",
            {
                "field": "Synthetic Research Field",
                "role": "Synthetic Research Role",
                "publication": "Synthetic Publication",
                "organization": "Synthetic Organization",
                "description": "SYNTHETIC RESEARCH DESCRIPTION",
                "start_date": "2024-01-01",
                "end_date": "2024-08-31",
            },
            "SYNTHETIC RESEARCH CLAIM",
            "research_experience",
        ),
    ]


def test_people_and_activity_endpoints_require_admin(people_client: TestClient) -> None:
    missing = str(uuid4())
    source_id = str(uuid4())
    requests: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/api/v1/admin/people", None),
        (
            "POST",
            "/api/v1/admin/people",
            {"public_identifier": "synthetic-anonymous", "display_name": "SYNTHETIC"},
        ),
        ("GET", f"/api/v1/admin/people/{missing}", None),
        ("PATCH", f"/api/v1/admin/people/{missing}", {"display_name": "SYNTHETIC"}),
        ("GET", "/api/v1/admin/activities", None),
        ("POST", "/api/v1/admin/activities", {"name": "Synthetic", "category": "Research"}),
    ]
    for suffix, _, body, _, _ in related_payloads(source_id, missing):
        requests.append(("POST", f"/api/v1/admin/people/{missing}/{suffix}", body))
    requests.extend(
        [
            (
                "PATCH",
                f"/api/v1/admin/admission-outcomes/{missing}",
                {"entry_year": 2025},
            ),
            ("PATCH", f"/api/v1/admin/academic-records/{missing}", {"gpa": "3.9"}),
            (
                "PATCH",
                f"/api/v1/admin/person-activities/{missing}",
                {"role": "Synthetic"},
            ),
            ("PATCH", f"/api/v1/admin/achievements/{missing}", {"title": "Synthetic"}),
            ("PATCH", f"/api/v1/admin/projects/{missing}", {"title": "Synthetic"}),
            (
                "PATCH",
                f"/api/v1/admin/research-experiences/{missing}",
                {"field": "Synthetic"},
            ),
        ]
    )
    for method, url, request_body in requests:
        response = people_client.request(method, url, json=request_body)
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}
        assert response.headers["www-authenticate"] == "Bearer"


def test_person_create_read_update_list_conflict_and_audit(
    people_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(people_client)
    identifier = f"synthetic-person-{uuid4().hex}"
    created_response = people_client.post(
        "/api/v1/admin/people",
        headers=headers,
        json={
            "public_identifier": identifier,
            "display_name": "SYNTHETIC PERSON",
            "public_bio": "SYNTHETIC BIO",
            "country": "Synthetic Country",
            "region": "Synthetic Region",
            "school_type": "Synthetic School",
        },
    )
    assert created_response.status_code == 201
    created = cast(dict[str, Any], created_response.json())
    person_id = str(created["id"])
    assert created["public_identifier"] == identifier
    assert created["display_name"] == "SYNTHETIC PERSON"
    assert created["public_bio"] == "SYNTHETIC BIO"
    assert created["normalized_name"] is None
    assert created["created_at"]

    duplicate = people_client.post(
        "/api/v1/admin/people",
        headers=headers,
        json={"public_identifier": identifier, "display_name": "SYNTHETIC OTHER"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "A person with this public identifier already exists"}

    detail = people_client.get(f"/api/v1/admin/people/{person_id}", headers=headers)
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["id"] == person_id
    assert detail_body["admission_outcomes"] == []
    assert detail_body["academic_records"] == []
    assert detail_body["person_activities"] == []
    assert detail_body["achievements"] == []
    assert detail_body["projects"] == []
    assert detail_body["research_experiences"] == []

    listed = people_client.get(
        "/api/v1/admin/people",
        headers=headers,
        params={"q": identifier},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == person_id

    wildcard = people_client.get(
        "/api/v1/admin/people",
        headers=headers,
        params={"q": "%"},
    )
    assert wildcard.status_code == 200
    assert wildcard.json()["total"] == 0

    updated_response = people_client.patch(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
        json={"display_name": "SYNTHETIC PERSON UPDATED", "country": None},
    )
    assert updated_response.status_code == 200
    updated = cast(dict[str, Any], updated_response.json())
    assert updated["display_name"] == "SYNTHETIC PERSON UPDATED"
    assert updated["country"] is None
    assert updated["region"] == "Synthetic Region"

    second = create_person(people_client, headers)
    second_id = str(second["id"])
    conflict_update = people_client.patch(
        f"/api/v1/admin/people/{second_id}",
        headers=headers,
        json={"public_identifier": identifier},
    )
    assert conflict_update.status_code == 409
    assert conflict_update.json() == {
        "detail": "A person with this public identifier already exists"
    }

    empty_update = people_client.patch(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
        json={},
    )
    assert empty_update.status_code == 422
    extra_update = people_client.patch(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
        json={"display_name": "SYNTHETIC", "reviewer_notes": "SYNTHETIC NOTE"},
    )
    assert extra_update.status_code == 422
    blank_update = people_client.patch(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
        json={"display_name": "   "},
    )
    assert blank_update.status_code == 422
    missing_update = people_client.patch(
        f"/api/v1/admin/people/{uuid4()}",
        headers=headers,
        json={"display_name": "SYNTHETIC"},
    )
    assert missing_update.status_code == 404
    assert missing_update.json() == {"detail": "Person not found"}
    missing_get = people_client.get(
        f"/api/v1/admin/people/{uuid4()}",
        headers=headers,
    )
    assert missing_get.status_code == 404
    assert missing_get.json() == {"detail": "Person not found"}

    with Session(db_engine) as session:
        created_audit = session.query(AuditLog).filter(AuditLog.action == "person.created").all()
        assert len(created_audit) == 2
        assert all(entry.actor == "operator" for entry in created_audit)
        assert all(entry.entity_type == "person" for entry in created_audit)
        entry = next(item for item in created_audit if str(item.entity_id) == person_id)
        assert entry.before is None
        assert entry.after is not None
        assert entry.after["public_identifier"] == identifier
        assert entry.after["display_name"] == "SYNTHETIC PERSON"

        updated_audit = session.query(AuditLog).filter(AuditLog.action == "person.updated").all()
        assert len(updated_audit) == 1
        assert updated_audit[0].actor == "operator"
        assert str(updated_audit[0].entity_id) == person_id
        assert updated_audit[0].before is not None
        assert updated_audit[0].before["display_name"] == "SYNTHETIC PERSON"
        assert updated_audit[0].before["country"] == "Synthetic Country"
        assert updated_audit[0].after is not None
        assert updated_audit[0].after["display_name"] == "SYNTHETIC PERSON UPDATED"
        assert updated_audit[0].after["country"] is None

        stored = session.get(Person, UUID(person_id))
        assert stored is not None
        assert stored.display_name == "SYNTHETIC PERSON UPDATED"


def test_manual_related_records_create_claims_evidence_and_provenance(
    people_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(people_client)
    person = create_person(people_client, headers)
    person_id = str(person["id"])
    source = create_source(people_client, headers)
    source_id = str(source["id"])
    activity = create_activity(people_client, headers)
    activity_id = str(activity["id"])
    assert activity["category"] == "Research"

    duplicate_activity = people_client.post(
        "/api/v1/admin/activities",
        headers=headers,
        json={"name": activity["name"], "category": "Research"},
    )
    assert duplicate_activity.status_code == 409
    assert duplicate_activity.json() == {"detail": "An activity with this name already exists"}
    activities = people_client.get("/api/v1/admin/activities", headers=headers)
    assert activities.status_code == 200
    assert activities.json()["total"] == 1
    assert activities.json()["items"][0]["id"] == activity_id

    created_claims: dict[str, dict[str, Any]] = {}
    for suffix, claim_type, body, statement, _ in related_payloads(source_id, activity_id):
        response = people_client.post(
            f"/api/v1/admin/people/{person_id}/{suffix}",
            headers=headers,
            json={
                **body,
                "source_id": source_id,
                "evidence_class": "official",
                "statement": statement,
                "locator": f"SYNTHETIC LOCATOR {claim_type}",
                "excerpt": f"SYNTHETIC EXCERPT {claim_type}",
            },
        )
        assert response.status_code == 201, response.text
        assert "storage_path" not in response.text
        assert "reviewer_notes" not in response.text
        created = cast(dict[str, Any], response.json())
        assert created["person_id"] == person_id
        assert created["claim_id"]
        created_claims[claim_type] = created

    detail = people_client.get(f"/api/v1/admin/people/{person_id}", headers=headers)
    assert detail.status_code == 200
    detail_body = detail.json()
    assert [item["id"] for item in detail_body["admission_outcomes"]] == [
        created_claims["admission_outcome"]["id"]
    ]
    assert detail_body["admission_outcomes"][0]["admission_status"] == "admitted"
    assert len(detail_body["academic_records"]) == 1
    assert len(detail_body["person_activities"]) == 1
    assert len(detail_body["achievements"]) == 1
    assert len(detail_body["projects"]) == 1
    assert detail_body["projects"][0]["technologies"] == ["Python", "SQL"]
    assert len(detail_body["research_experiences"]) == 1
    assert detail_body["research_experiences"][0]["field"] == "Synthetic Research Field"

    other_person = create_person(people_client, headers)
    other_detail = people_client.get(
        f"/api/v1/admin/people/{other_person['id']}",
        headers=headers,
    )
    assert other_detail.status_code == 200
    assert other_detail.json()["admission_outcomes"] == []
    assert other_detail.json()["projects"] == []

    claim_types = {
        "admission_outcome": "admission_outcome",
        "academic_record": "academic_record",
        "activity": "activity",
        "achievement": "achievement",
        "project": "project",
        "research_experience": "research_experience",
    }
    with Session(db_engine) as session:
        for claim_type, created in created_claims.items():
            claim = session.get(Claim, UUID(created["claim_id"]))
            assert claim is not None
            assert claim.verification_status == VerificationStatus.UNCONFIRMED
            assert claim.claim_type.value == claim_types[claim_type]
            assert claim.person_id == UUID(person_id)
            evidence_rows = session.query(Evidence).filter(Evidence.claim_id == claim.id).all()
            assert len(evidence_rows) == 1
            evidence = evidence_rows[0]
            assert evidence.status == EvidenceStatus.PENDING
            assert evidence.verified_at is None
            assert evidence.evidence_class == "official"
            assert evidence.source_id == UUID(source_id)
            assert evidence.locator == f"SYNTHETIC LOCATOR {claim_type}"
            assert evidence.excerpt == f"SYNTHETIC EXCERPT {claim_type}"
            assert evidence.reviewer_notes is None
            provenance = (
                session.query(DataProvenance).filter(DataProvenance.claim_id == claim.id).all()
            )
            assert len(provenance) == 1
            assert provenance[0].source_id == UUID(source_id)
            assert provenance[0].evidence_id == evidence.id
            assert provenance[0].extraction_method == "manual_entry"
            assert provenance[0].import_run_id is None
            assert provenance[0].import_item_id is None

        actions = [entry.action for entry in session.query(AuditLog).all()]
        assert actions.count("claim.created") == 6
        assert actions.count("evidence.created") == 6
        assert actions.count("person.created") == 2
        assert actions.count("activity.created") == 1
        for action in (
            "admission_outcome.created",
            "academic_record.created",
            "person_activity.created",
            "achievement.created",
            "project.created",
            "research_experience.created",
        ):
            assert actions.count(action) == 1
        audit_entries = session.query(AuditLog).all()
        assert all(entry.actor == "operator" for entry in audit_entries)
        assert all("reviewer_notes" not in str(entry.after) for entry in audit_entries)


def test_manual_related_records_patch_validation_and_error_mapping(
    people_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(people_client)
    person = create_person(people_client, headers)
    person_id = str(person["id"])
    source = create_source(people_client, headers)
    source_id = str(source["id"])
    activity = create_activity(people_client, headers)
    activity_id = str(activity["id"])

    created: dict[str, dict[str, Any]] = {}
    for suffix, claim_type, body, statement, _ in related_payloads(source_id, activity_id):
        response = people_client.post(
            f"/api/v1/admin/people/{person_id}/{suffix}",
            headers=headers,
            json={
                **body,
                "source_id": source_id,
                "evidence_class": "self_reported",
                "statement": statement,
            },
        )
        assert response.status_code == 201, response.text
        created[claim_type] = cast(dict[str, Any], response.json())

    admission_update = people_client.patch(
        f"/api/v1/admin/admission-outcomes/{created['admission_outcome']['id']}",
        headers=headers,
        json={
            "entry_year": 2026,
            "application_round": "Early",
            "admission_status": "enrolled",
        },
    )
    assert admission_update.status_code == 200
    assert admission_update.json()["entry_year"] == 2026
    assert admission_update.json()["admission_status"] == "enrolled"

    academic_id = created["academic_record"]["id"]
    academic_update = people_client.patch(
        f"/api/v1/admin/academic-records/{academic_id}",
        headers=headers,
        json={"gpa": "3.500", "sat_math": None},
    )
    assert academic_update.status_code == 200
    assert academic_update.json()["sat_math"] is None
    assert academic_update.json()["gpa"] == "3.500"

    minimal_academic_response = people_client.post(
        f"/api/v1/admin/people/{person_id}/academic-records",
        headers=headers,
        json={
            "source_id": source_id,
            "evidence_class": "official",
            "gpa": "3.750",
        },
    )
    assert minimal_academic_response.status_code == 201
    minimal_academic = cast(dict[str, Any], minimal_academic_response.json())
    clear_last_metric = people_client.patch(
        f"/api/v1/admin/academic-records/{minimal_academic['id']}",
        headers=headers,
        json={"gpa": None},
    )
    assert clear_last_metric.status_code == 422
    assert clear_last_metric.json() == {"detail": "At least one academic field must be provided"}
    unchanged_academic = people_client.get(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
    )
    assert unchanged_academic.status_code == 200
    stored_minimal = next(
        item
        for item in unchanged_academic.json()["academic_records"]
        if item["id"] == minimal_academic["id"]
    )
    assert stored_minimal["gpa"] == "3.750"

    activity_id_record = created["activity"]["id"]
    bad_activity_dates = people_client.patch(
        f"/api/v1/admin/person-activities/{activity_id_record}",
        headers=headers,
        json={"start_date": "2025-01-01"},
    )
    assert bad_activity_dates.status_code == 422
    assert bad_activity_dates.json() == {"detail": "end_date must not be earlier than start_date"}
    missing_activity_update = people_client.patch(
        f"/api/v1/admin/person-activities/{activity_id_record}",
        headers=headers,
        json={"activity_id": str(uuid4())},
    )
    assert missing_activity_update.status_code == 404
    assert missing_activity_update.json() == {"detail": "Activity not found"}
    activity_role_update = people_client.patch(
        f"/api/v1/admin/person-activities/{activity_id_record}",
        headers=headers,
        json={"role": "SYNTHETIC UPDATED ROLE"},
    )
    assert activity_role_update.status_code == 200
    assert activity_role_update.json()["role"] == "SYNTHETIC UPDATED ROLE"
    assert activity_role_update.json()["activity_id"] == activity_id

    achievement_update = people_client.patch(
        f"/api/v1/admin/achievements/{created['achievement']['id']}",
        headers=headers,
        json={"title": "SYNTHETIC UPDATED TITLE", "year": 2023},
    )
    assert achievement_update.status_code == 200
    assert achievement_update.json()["title"] == "SYNTHETIC UPDATED TITLE"
    assert achievement_update.json()["year"] == 2023
    blank_achievement = people_client.patch(
        f"/api/v1/admin/achievements/{created['achievement']['id']}",
        headers=headers,
        json={"title": "   "},
    )
    assert blank_achievement.status_code == 422

    project_id = created["project"]["id"]
    invalid_project_url = people_client.patch(
        f"/api/v1/admin/projects/{project_id}",
        headers=headers,
        json={"public_url": "not-a-url"},
    )
    assert invalid_project_url.status_code == 422
    invalid_project_dates = people_client.patch(
        f"/api/v1/admin/projects/{project_id}",
        headers=headers,
        json={"end_date": "2023-12-31"},
    )
    assert invalid_project_dates.status_code == 422
    project_update = people_client.patch(
        f"/api/v1/admin/projects/{project_id}",
        headers=headers,
        json={"title": "SYNTHETIC UPDATED PROJECT"},
    )
    assert project_update.status_code == 200
    assert project_update.json()["title"] == "SYNTHETIC UPDATED PROJECT"

    research_id = created["research_experience"]["id"]
    research_update = people_client.patch(
        f"/api/v1/admin/research-experiences/{research_id}",
        headers=headers,
        json={"field": "Synthetic Updated Research Field"},
    )
    assert research_update.status_code == 200
    assert research_update.json()["field"] == "Synthetic Updated Research Field"
    blank_research = people_client.patch(
        f"/api/v1/admin/research-experiences/{research_id}",
        headers=headers,
        json={"field": "   "},
    )
    assert blank_research.status_code == 422

    for path, body in (
        ("admission-outcomes", {"entry_year": 2025}),
        ("academic-records", {"gpa": "3.9"}),
        ("person-activities", {"role": "Synthetic"}),
        ("achievements", {"title": "Synthetic"}),
        ("projects", {"title": "Synthetic"}),
        ("research-experiences", {"field": "Synthetic"}),
    ):
        missing_record = people_client.patch(
            f"/api/v1/admin/{path}/{uuid4()}",
            headers=headers,
            json=body,
        )
        assert missing_record.status_code == 404
        assert missing_record.json() == {"detail": "Record not found"}

    missing_person_create = people_client.post(
        f"/api/v1/admin/people/{uuid4()}/admission-outcomes",
        headers=headers,
        json={
            "institution": "SYNTHETIC UNIVERSITY",
            "source_id": source_id,
            "evidence_class": "official",
        },
    )
    assert missing_person_create.status_code == 404
    assert missing_person_create.json() == {"detail": "Person not found"}

    missing_source_create = people_client.post(
        f"/api/v1/admin/people/{person_id}/achievements",
        headers=headers,
        json={
            "title": "SYNTHETIC TITLE",
            "source_id": str(uuid4()),
            "evidence_class": "official",
        },
    )
    assert missing_source_create.status_code == 404
    assert missing_source_create.json() == {"detail": "Source not found"}

    missing_activity_create = people_client.post(
        f"/api/v1/admin/people/{person_id}/person-activities",
        headers=headers,
        json={
            "activity_id": str(uuid4()),
            "source_id": source_id,
            "evidence_class": "official",
        },
    )
    assert missing_activity_create.status_code == 404
    assert missing_activity_create.json() == {"detail": "Activity not found"}

    forged_status = people_client.post(
        f"/api/v1/admin/people/{person_id}/achievements",
        headers=headers,
        json={
            "title": "SYNTHETIC TITLE",
            "source_id": source_id,
            "evidence_class": "official",
            "verification_status": "VERIFIED",
        },
    )
    assert forged_status.status_code == 422
    forged_evidence = people_client.post(
        f"/api/v1/admin/people/{person_id}/projects",
        headers=headers,
        json={
            "title": "SYNTHETIC PROJECT",
            "source_id": source_id,
            "evidence_class": "official",
            "status": "accepted",
            "verified_at": "2026-01-01T00:00:00+00:00",
        },
    )
    assert forged_evidence.status_code == 422
    missing_evidence = people_client.post(
        f"/api/v1/admin/people/{person_id}/projects",
        headers=headers,
        json={"title": "SYNTHETIC PROJECT"},
    )
    assert missing_evidence.status_code == 422
    invalid_class = people_client.post(
        f"/api/v1/admin/people/{person_id}/projects",
        headers=headers,
        json={
            "title": "SYNTHETIC PROJECT",
            "source_id": source_id,
            "evidence_class": "not-a-class",
        },
    )
    assert invalid_class.status_code == 422
    invalid_range = people_client.post(
        f"/api/v1/admin/people/{person_id}/projects",
        headers=headers,
        json={
            "title": "SYNTHETIC PROJECT",
            "source_id": source_id,
            "evidence_class": "official",
            "start_date": "2025-02-01",
            "end_date": "2025-01-01",
        },
    )
    assert invalid_range.status_code == 422
    patch_forbidden_fields = people_client.patch(
        f"/api/v1/admin/projects/{project_id}",
        headers=headers,
        json={"title": "SYNTHETIC", "source_id": source_id},
    )
    assert patch_forbidden_fields.status_code == 422

    with Session(db_engine) as session:
        updated_actions = [
            entry.action
            for entry in session.query(AuditLog).filter(AuditLog.action.like("%.updated")).all()
        ]
        assert updated_actions.count("admission_outcome.updated") == 1
        assert updated_actions.count("academic_record.updated") == 1
        assert updated_actions.count("person_activity.updated") == 1
        assert updated_actions.count("achievement.updated") == 1
        assert updated_actions.count("project.updated") == 1
        assert updated_actions.count("research_experience.updated") == 1
        claims = session.query(Claim).all()
        assert len(claims) == 7
        assert all(claim.verification_status == VerificationStatus.UNCONFIRMED for claim in claims)
        evidence_rows = session.query(Evidence).all()
        assert len(evidence_rows) == 7
        assert all(row.status == EvidenceStatus.PENDING for row in evidence_rows)
