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
    AcademicRecord,
    Achievement,
    Activity,
    AdmissionOutcome,
    AuditLog,
    Claim,
    DataProvenance,
    Evidence,
    ImportItem,
    ImportRun,
    Person,
    PersonActivity,
    Project,
    ResearchExperience,
)
from app.models.enums import (
    AdmissionStatus,
    EvidenceStatus,
    ImportItemStatus,
    ImportRunStatus,
    VerificationStatus,
)

SECRET = "s" * 48
PASSWORD = "synthetic-test-admin-password"
CLEANUP_TABLES = (
    "audit_logs, data_provenance, import_items, import_runs, review_queue_items, "
    "duplicate_candidates, evidence, claims, person_activities, admission_outcomes, "
    "academic_records, achievements, projects, research_experience, activities, "
    "people, source_revisions, raw_documents, sources"
)


@pytest.fixture
def clean_import_tables(db_engine: Engine) -> Iterator[None]:
    def truncate() -> None:
        with db_engine.begin() as connection:
            connection.execute(text(f"TRUNCATE TABLE {CLEANUP_TABLES} CASCADE"))

    truncate()
    try:
        yield
    finally:
        truncate()


@pytest.fixture
def import_settings(tmp_path: Path) -> Settings:
    return Settings(
        admin_username="operator",
        admin_password_hash=hash_password(PASSWORD),
        admin_session_secret=SECRET,
        admin_session_ttl_seconds=300,
        raw_storage_dir=str(tmp_path / "raw_documents"),
    )


@pytest.fixture
def import_client(
    clean_import_tables: None,
    db_engine: Engine,
    import_settings: Settings,
) -> Iterator[TestClient]:
    session_factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)

    def override_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_settings] = lambda: import_settings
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
    url: str = "https://official.example.test/import-source",
    publisher: str = "SYNTHETIC IMPORT PUBLISHER",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={
            "url": url,
            "title": "SYNTHETIC IMPORT SOURCE",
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
    display_name: str = "SYNTHETIC IMPORT PERSON",
) -> dict[str, Any]:
    identifier = public_identifier or f"synthetic-import-person-{uuid4().hex}"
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
    name: str,
    category: str = "STEM",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/activities",
        headers=headers,
        json={
            "name": name,
            "category": category,
            "description": "SYNTHETIC IMPORT ACTIVITY",
        },
    )
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def post_json_import(
    client: TestClient,
    headers: dict[str, str],
    payload: dict[str, Any],
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/imports/json",
        headers=headers,
        json=payload,
    )
    assert response.status_code in (200, 201), response.text
    return cast(dict[str, Any], response.json())


def post_csv_import(
    client: TestClient,
    headers: dict[str, str],
    payload: dict[str, Any],
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json=payload,
    )
    assert response.status_code in (200, 201), response.text
    return cast(dict[str, Any], response.json())


def test_import_endpoints_require_admin(import_client: TestClient) -> None:
    missing = uuid4()
    person_request = {
        "entity_type": "person",
        "mapping": {"public_identifier": "id", "display_name": "name"},
        "records": [{"id": "synthetic-anonymous", "name": "SYNTHETIC"}],
    }
    csv_request = {
        "entity_type": "person",
        "mapping": {"public_identifier": "id", "display_name": "name"},
        "csv_text": "id,name\nsynthetic-anonymous,SYNTHETIC\n",
    }
    requests: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/api/v1/admin/imports", None),
        ("POST", "/api/v1/admin/imports/json", person_request),
        ("POST", "/api/v1/admin/imports/csv", csv_request),
        ("GET", f"/api/v1/admin/imports/{missing}", None),
        ("GET", f"/api/v1/admin/imports/{missing}/items", None),
    ]
    for method, url, body in requests:
        response = import_client.request(method, url, json=body)
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}
        assert response.headers["www-authenticate"] == "Bearer"


def test_json_person_import_completed_items_list_and_audit(
    import_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(import_client)
    first_identifier = f"synthetic-import-one-{uuid4().hex}"
    second_identifier = f"synthetic-import-two-{uuid4().hex}"
    response = import_client.post(
        "/api/v1/admin/imports/json",
        headers=headers,
        json={
            "entity_type": "person",
            "mapping": {
                "public_identifier": "id",
                "display_name": "name",
                "country": "country",
            },
            "records": [
                {
                    "id": first_identifier,
                    "name": "SYNTHETIC IMPORT ONE",
                    "country": "Synthetic Country",
                },
                {
                    "id": second_identifier,
                    "name": "SYNTHETIC IMPORT TWO",
                    "country": None,
                },
            ],
        },
    )
    assert response.status_code == 201
    run = cast(dict[str, Any], response.json())
    run_id = str(run["id"])
    assert run["replayed"] is False
    assert run["import_type"] == "json"
    assert run["status"] == "completed"
    assert run["triggered_by"] == "operator"
    assert run["summary"] == {
        "total": 2,
        "imported": 2,
        "skipped": 0,
        "failed": 0,
    }
    assert run["error_summary"] is None
    assert run["started_at"] is not None
    assert run["finished_at"] is not None
    assert run["parameters"]["entity_type"] == "person"
    assert run["parameters"]["mapping"]["public_identifier"] == "id"
    assert len(run["parameters"]["payload_sha256"]) == 64
    assert "records" not in run["parameters"]

    fetched = import_client.get(f"/api/v1/admin/imports/{run_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == run_id
    assert fetched.json()["status"] == "completed"

    listed = import_client.get(
        "/api/v1/admin/imports",
        headers=headers,
        params={"status": "completed", "import_type": "json"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == run_id

    empty_filter = import_client.get(
        "/api/v1/admin/imports",
        headers=headers,
        params={"status": "failed"},
    )
    assert empty_filter.status_code == 200
    assert empty_filter.json()["total"] == 0
    invalid_filter = import_client.get(
        "/api/v1/admin/imports",
        headers=headers,
        params={"status": "not-a-status"},
    )
    assert invalid_filter.status_code == 422

    items_response = import_client.get(
        f"/api/v1/admin/imports/{run_id}/items",
        headers=headers,
    )
    assert items_response.status_code == 200
    items_body = items_response.json()
    assert items_body["total"] == 2
    items = items_body["items"]
    assert [item["row_number"] for item in items] == [1, 2]
    assert [item["status"] for item in items] == ["imported", "imported"]
    assert [item["item_reference"] for item in items] == [
        first_identifier,
        second_identifier,
    ]
    assert all(item["error_message"] is None for item in items)
    assert all(len(item["result"]["fingerprint"]) == 64 for item in items)
    assert [item["result"]["action"] for item in items] == ["created", "created"]
    assert items[0]["raw_payload"]["display_name"] == "SYNTHETIC IMPORT ONE"

    paged_items = import_client.get(
        f"/api/v1/admin/imports/{run_id}/items",
        headers=headers,
        params={"limit": 1, "offset": 1},
    )
    assert paged_items.status_code == 200
    assert paged_items.json()["total"] == 2
    assert len(paged_items.json()["items"]) == 1
    assert paged_items.json()["items"][0]["row_number"] == 2
    skipped_items = import_client.get(
        f"/api/v1/admin/imports/{run_id}/items",
        headers=headers,
        params={"status": "skipped"},
    )
    assert skipped_items.status_code == 200
    assert skipped_items.json()["total"] == 0

    missing_run = import_client.get(
        f"/api/v1/admin/imports/{uuid4()}",
        headers=headers,
    )
    assert missing_run.status_code == 404
    assert missing_run.json() == {"detail": "Import run not found"}
    missing_items = import_client.get(
        f"/api/v1/admin/imports/{uuid4()}/items",
        headers=headers,
    )
    assert missing_items.status_code == 404
    assert missing_items.json() == {"detail": "Import run not found"}

    people = import_client.get(
        "/api/v1/admin/people",
        headers=headers,
        params={"q": first_identifier},
    )
    assert people.status_code == 200
    assert people.json()["total"] == 1
    assert people.json()["items"][0]["display_name"] == "SYNTHETIC IMPORT ONE"

    with Session(db_engine) as session:
        stored_people = (
            session.query(Person)
            .filter(Person.public_identifier.in_((first_identifier, second_identifier)))
            .all()
        )
        assert len(stored_people) == 2
        stored_images = {person.public_identifier: person for person in stored_people}
        assert stored_images[second_identifier].country is None
        item_person_id = UUID(items[0]["result"]["person_id"])
        assert stored_images[first_identifier].id == item_person_id
        actions = [entry.action for entry in session.query(AuditLog).all()]
        assert actions.count("import_run.started") == 1
        assert actions.count("import_run.finished") == 1
        assert actions.count("person.created") == 2
        audit_entries = session.query(AuditLog).all()
        assert all(entry.actor == "operator" for entry in audit_entries)
        finished = next(entry for entry in audit_entries if entry.action == "import_run.finished")
        assert finished.entity_type == "import_run"
        assert str(finished.entity_id) == run_id
        assert finished.before is not None
        assert finished.before["status"] == "running"
        assert finished.after is not None
        assert finished.after["status"] == "completed"
        assert finished.after["summary"] == {
            "total": 2,
            "imported": 2,
            "skipped": 0,
            "failed": 0,
        }


def test_csv_import_partial_failures_provenance_and_parse_failures(
    import_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(import_client)
    person = create_person(import_client, headers)
    person_id = str(person["id"])
    identifier = str(person["public_identifier"])
    source = create_source(import_client, headers)
    source_id = str(source["id"])

    response = import_client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json={
            "entity_type": "admission_outcome",
            "mapping": {
                "public_identifier": "student_id",
                "institution": "institution",
                "entry_year": "year",
                "admission_status": "status",
            },
            "csv_text": (
                "student_id,institution,year,status\n"
                f"{identifier},SYNTHETIC UNIVERSITY,2025,admitted\n"
                f"{identifier},SYNTHETIC UNIVERSITY,not-a-year,admitted\n"
                "synthetic-missing,SYNTHETIC UNIVERSITY,2025,admitted\n"
                f"{identifier},SYNTHETIC INSTITUTE,2026,enrolled\n"
                f"{identifier},SYNTHETIC EXTRA,2026,enrolled,extra\n"
            ),
            "source_id": source_id,
            "evidence_class": "independent",
            "statement": "SYNTHETIC IMPORTED CLAIM",
            "locator": "SYNTHETIC IMPORT LOCATOR",
            "excerpt": "SYNTHETIC IMPORT EXCERPT",
        },
    )
    assert response.status_code == 201
    run = cast(dict[str, Any], response.json())
    run_id = str(run["id"])
    assert run["status"] == "partial"
    assert run["import_type"] == "csv"
    assert run["summary"] == {
        "total": 5,
        "imported": 2,
        "skipped": 0,
        "failed": 3,
    }
    assert run["error_summary"] == "3 row(s) failed"
    assert run["parameters"]["delimiter"] == ","

    items_response = import_client.get(
        f"/api/v1/admin/imports/{run_id}/items",
        headers=headers,
    )
    assert items_response.status_code == 200
    items = items_response.json()["items"]
    assert items_response.json()["total"] == 5
    assert [item["row_number"] for item in items] == [2, 3, 4, 5, 6]
    assert [item["status"] for item in items] == [
        "imported",
        "failed",
        "failed",
        "imported",
        "failed",
    ]
    assert items[1]["error_message"] is not None
    assert "entry_year" in items[1]["error_message"]
    assert "Person not found" in items[2]["error_message"]
    assert "more columns than the header" in items[4]["error_message"]
    assert items[1]["result"] is None
    assert items[2]["result"] is None
    assert items[4]["result"] is None
    assert items[2]["item_reference"] == "synthetic-missing"
    assert items[0]["result"]["person_id"] == person_id
    assert items[3]["result"]["person_id"] == person_id

    failed_items = import_client.get(
        f"/api/v1/admin/imports/{run_id}/items",
        headers=headers,
        params={"status": "failed"},
    )
    assert failed_items.status_code == 200
    assert failed_items.json()["total"] == 3
    assert all(item["status"] == "failed" for item in failed_items.json()["items"])

    with Session(db_engine) as session:
        outcomes = session.query(AdmissionOutcome).all()
        assert len(outcomes) == 2
        by_institution = {record.institution: record for record in outcomes}
        first = by_institution["SYNTHETIC UNIVERSITY"]
        second = by_institution["SYNTHETIC INSTITUTE"]
        assert first.entry_year == 2025
        assert first.admission_status == AdmissionStatus.ADMITTED
        assert second.entry_year == 2026
        assert second.admission_status == AdmissionStatus.ENROLLED
        assert first.id == UUID(items[0]["result"]["record_id"])
        assert second.id == UUID(items[3]["result"]["record_id"])
        claims = session.query(Claim).all()
        assert len(claims) == 2
        assert all(claim.verification_status == VerificationStatus.UNCONFIRMED for claim in claims)
        assert all(claim.claim_type.value == "admission_outcome" for claim in claims)
        assert all(claim.statement == "SYNTHETIC IMPORTED CLAIM" for claim in claims)
        evidence_rows = session.query(Evidence).all()
        assert len(evidence_rows) == 2
        assert all(row.status == EvidenceStatus.PENDING for row in evidence_rows)
        assert all(row.verified_at is None for row in evidence_rows)
        assert all(row.evidence_class == "independent" for row in evidence_rows)
        assert all(row.source_id == UUID(source_id) for row in evidence_rows)
        provenance = session.query(DataProvenance).all()
        assert len(provenance) == 2
        for item in (items[0], items[3]):
            entry = next(
                row for row in provenance if row.claim_id == UUID(item["result"]["claim_id"])
            )
            assert entry.import_run_id == UUID(run_id)
            assert entry.import_item_id == UUID(item["id"])
            assert entry.source_id == UUID(source_id)
            assert entry.evidence_id == UUID(item["result"]["evidence_id"])
            assert entry.extraction_method == "structured_import"
        actions = [entry.action for entry in session.query(AuditLog).all()]
        assert actions.count("admission_outcome.created") == 2
        assert actions.count("claim.created") == 2
        assert actions.count("evidence.created") == 2
        assert actions.count("person.created") == 1
        assert actions.count("import_run.started") == 1
        assert actions.count("import_run.finished") == 1

    parse_error = import_client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json={
            "entity_type": "admission_outcome",
            "mapping": {
                "public_identifier": "student_id",
                "institution": "institution",
                "admission_status": "status",
            },
            "csv_text": (f"student_id,institution\n{identifier},SYNTHETIC UNIVERSITY\n"),
            "source_id": source_id,
            "evidence_class": "official",
        },
    )
    assert parse_error.status_code == 201
    failed_run = cast(dict[str, Any], parse_error.json())
    assert failed_run["status"] == "failed"
    assert failed_run["summary"] == {
        "total": 0,
        "imported": 0,
        "skipped": 0,
        "failed": 0,
    }
    assert failed_run["error_summary"] == "CSV is missing mapped column(s): status"
    assert failed_run["finished_at"] is not None
    failed_run_items = import_client.get(
        f"/api/v1/admin/imports/{failed_run['id']}/items",
        headers=headers,
    )
    assert failed_run_items.status_code == 200
    assert failed_run_items.json()["total"] == 0


def test_import_all_related_entity_types_creates_pending_claims_and_provenance(
    import_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(import_client)
    person = create_person(import_client, headers)
    person_id = str(person["id"])
    identifier = str(person["public_identifier"])
    source = create_source(import_client, headers)
    source_id = str(source["id"])
    common = {
        "source_id": source_id,
        "evidence_class": "official",
        "statement": "SYNTHETIC IMPORTED RELATED CLAIM",
    }
    cases: list[tuple[str, dict[str, str], dict[str, Any]]] = [
        (
            "admission_outcome",
            {
                "public_identifier": "id",
                "institution": "institution",
                "entry_year": "year",
                "admission_status": "status",
            },
            {
                "id": identifier,
                "institution": "SYNTHETIC IMPORT UNIVERSITY",
                "year": 2025,
                "status": "admitted_and_enrolled",
            },
        ),
        (
            "academic_record",
            {
                "public_identifier": "id",
                "record_year": "year",
                "gpa": "gpa",
                "gpa_scale": "scale",
                "ap_results": "ap",
                "context": "context",
            },
            {
                "id": identifier,
                "year": 2025,
                "gpa": "3.950",
                "scale": "4.000",
                "ap": [{"subject": "Synthetic AP", "score": 5}],
                "context": {"source_note": "SYNTHETIC CONTEXT"},
            },
        ),
        (
            "person_activity",
            {
                "public_identifier": "id",
                "activity_name": "activity",
                "activity_category": "category",
                "role": "role",
                "start_date": "start",
                "end_date": "end",
                "hours_per_week": "hours",
            },
            {
                "id": identifier,
                "activity": "Synthetic Imported Activity",
                "category": "STEM",
                "role": "Synthetic Imported Role",
                "start": "2024-01-01",
                "end": "2024-12-31",
                "hours": "4.50",
            },
        ),
        (
            "achievement",
            {
                "public_identifier": "id",
                "title": "title",
                "year": "year",
                "description": "description",
            },
            {
                "id": identifier,
                "title": "SYNTHETIC IMPORTED ACHIEVEMENT",
                "year": 2024,
                "description": "SYNTHETIC ACHIEVEMENT DESCRIPTION",
            },
        ),
        (
            "project",
            {
                "public_identifier": "id",
                "title": "title",
                "technologies": "technologies",
                "public_url": "url",
                "start_date": "start",
                "end_date": "end",
            },
            {
                "id": identifier,
                "title": "SYNTHETIC IMPORTED PROJECT",
                "technologies": ["Python", "SQL"],
                "url": "https://example.test/imported-project",
                "start": "2024-01-01",
                "end": "2024-06-30",
            },
        ),
        (
            "research_experience",
            {
                "public_identifier": "id",
                "field": "field",
                "organization": "organization",
            },
            {
                "id": identifier,
                "field": "Synthetic Imported Research Field",
                "organization": "Synthetic Imported Organization",
            },
        ),
    ]

    run_ids: list[str] = []
    for entity_type, mapping, record in cases:
        response = import_client.post(
            "/api/v1/admin/imports/json",
            headers=headers,
            json={
                "entity_type": entity_type,
                "mapping": mapping,
                "records": [record],
                **common,
            },
        )
        assert response.status_code == 201, response.text
        run = cast(dict[str, Any], response.json())
        run_ids.append(str(run["id"]))
        assert run["status"] == "completed", (entity_type, run)
        assert run["summary"] == {
            "total": 1,
            "imported": 1,
            "skipped": 0,
            "failed": 0,
        }
        items = import_client.get(
            f"/api/v1/admin/imports/{run['id']}/items",
            headers=headers,
        )
        assert items.status_code == 200
        result = items.json()["items"][0]["result"]
        assert result["person_id"] == person_id
        assert result["claim_id"]
        assert result["evidence_id"]
        assert result["record_id"]

    detail = import_client.get(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
    )
    assert detail.status_code == 200
    detail_body = detail.json()
    assert len(detail_body["admission_outcomes"]) == 1
    assert detail_body["admission_outcomes"][0]["admission_status"] == "admitted_and_enrolled"
    assert len(detail_body["academic_records"]) == 1
    assert detail_body["academic_records"][0]["ap_results"] == [
        {"subject": "Synthetic AP", "score": 5}
    ]
    assert detail_body["academic_records"][0]["context"] == {"source_note": "SYNTHETIC CONTEXT"}
    assert len(detail_body["person_activities"]) == 1
    assert len(detail_body["achievements"]) == 1
    assert len(detail_body["projects"]) == 1
    assert detail_body["projects"][0]["technologies"] == ["Python", "SQL"]
    assert len(detail_body["research_experiences"]) == 1

    with Session(db_engine) as session:
        assert session.query(AdmissionOutcome).count() == 1
        assert session.query(AcademicRecord).count() == 1
        assert session.query(PersonActivity).count() == 1
        assert session.query(Achievement).count() == 1
        assert session.query(Project).count() == 1
        assert session.query(ResearchExperience).count() == 1
        activities = session.query(Activity).all()
        assert len(activities) == 1
        assert activities[0].name == "Synthetic Imported Activity"
        assert activities[0].category.value == "STEM"
        claims = session.query(Claim).all()
        assert len(claims) == 6
        assert {claim.claim_type.value for claim in claims} == {
            "admission_outcome",
            "academic_record",
            "activity",
            "achievement",
            "project",
            "research_experience",
        }
        assert all(claim.verification_status == VerificationStatus.UNCONFIRMED for claim in claims)
        evidence_rows = session.query(Evidence).all()
        assert len(evidence_rows) == 6
        assert all(row.status == EvidenceStatus.PENDING for row in evidence_rows)
        assert all(row.verified_at is None for row in evidence_rows)
        assert all(row.evidence_class == "official" for row in evidence_rows)
        assert session.query(DataProvenance).count() == 6
        runs = session.query(ImportRun).filter(ImportRun.id.in_([UUID(r) for r in run_ids]))
        assert runs.count() == 6
        actions = [entry.action for entry in session.query(AuditLog).all()]
        assert actions.count("person.created") == 1
        assert actions.count("activity.created") == 1
        assert actions.count("claim.created") == 6
        assert actions.count("evidence.created") == 6
        for action in (
            "admission_outcome.created",
            "academic_record.created",
            "person_activity.created",
            "achievement.created",
            "project.created",
            "research_experience.created",
        ):
            assert actions.count(action) == 1


def test_idempotency_and_duplicate_row_protection(
    import_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(import_client)
    identifier = f"synthetic-idempotent-{uuid4().hex}"
    mapping = {"public_identifier": "id", "display_name": "name", "country": "country"}
    base_payload = {
        "entity_type": "person",
        "mapping": mapping,
        "idempotency_key": "synthetic-idempotency-key",
        "records": [
            {
                "id": identifier,
                "name": "SYNTHETIC IDEMPOTENT PERSON",
                "country": "Synthetic Country",
            }
        ],
    }
    first = import_client.post(
        "/api/v1/admin/imports/json",
        headers=headers,
        json=base_payload,
    )
    assert first.status_code == 201
    first_run = cast(dict[str, Any], first.json())
    run_id = str(first_run["id"])
    assert first_run["replayed"] is False
    assert first_run["status"] == "completed"

    replay = import_client.post(
        "/api/v1/admin/imports/json",
        headers=headers,
        json=base_payload,
    )
    assert replay.status_code == 200
    replay_run = cast(dict[str, Any], replay.json())
    assert replay_run["replayed"] is True
    assert replay_run["id"] == run_id
    assert replay_run["status"] == "completed"

    conflict = import_client.post(
        "/api/v1/admin/imports/json",
        headers=headers,
        json={
            **base_payload,
            "records": [
                {
                    "id": identifier,
                    "name": "SYNTHETIC DIFFERENT PERSON",
                    "country": "Synthetic Country",
                }
            ],
        },
    )
    assert conflict.status_code == 409
    assert conflict.json() == {"detail": "Idempotency key already used with a different payload"}
    runs = import_client.get("/api/v1/admin/imports", headers=headers)
    assert runs.status_code == 200
    assert runs.json()["total"] == 1
    with Session(db_engine) as session:
        actions = [entry.action for entry in session.query(AuditLog).all()]
        assert actions.count("import_run.started") == 1
        assert actions.count("import_run.finished") == 1
        assert actions.count("person.created") == 1

    duplicate_skip = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person",
            "mapping": mapping,
            "idempotency_key": "synthetic-duplicate-skip-key",
            "records": [
                {
                    "id": identifier,
                    "name": "SYNTHETIC IDEMPOTENT PERSON",
                    "country": "Synthetic Country",
                }
            ],
        },
    )
    assert duplicate_skip["status"] == "completed"
    assert duplicate_skip["summary"] == {
        "total": 1,
        "imported": 0,
        "skipped": 1,
        "failed": 0,
    }
    duplicate_items = import_client.get(
        f"/api/v1/admin/imports/{duplicate_skip['id']}/items",
        headers=headers,
    )
    assert duplicate_items.status_code == 200
    duplicate_item = duplicate_items.json()["items"][0]
    assert duplicate_item["status"] == "skipped"
    assert duplicate_item["result"]["reason"] == "duplicate_row"
    assert duplicate_item["result"]["duplicate_of_import_run_id"] == run_id
    assert duplicate_item["result"]["duplicate_of_item_id"]

    duplicate_error = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person",
            "mapping": mapping,
            "idempotency_key": "synthetic-duplicate-error-key",
            "on_existing": "error",
            "records": [
                {
                    "id": identifier,
                    "name": "SYNTHETIC IDEMPOTENT PERSON",
                    "country": "Synthetic Country",
                }
            ],
        },
    )
    assert duplicate_error["status"] == "failed"
    assert duplicate_error["summary"] == {
        "total": 1,
        "imported": 0,
        "skipped": 0,
        "failed": 1,
    }
    duplicate_error_items = import_client.get(
        f"/api/v1/admin/imports/{duplicate_error['id']}/items",
        headers=headers,
    )
    assert duplicate_error_items.status_code == 200
    failed_item = duplicate_error_items.json()["items"][0]
    assert failed_item["status"] == "failed"
    assert failed_item["error_message"] == "Duplicate import row"
    assert failed_item["result"] is None

    update_run = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person",
            "mapping": mapping,
            "idempotency_key": "synthetic-existing-update-key",
            "on_existing": "update",
            "records": [
                {
                    "id": identifier,
                    "name": "SYNTHETIC UPDATED IMPORT PERSON",
                    "country": "Synthetic Updated Country",
                }
            ],
        },
    )
    assert update_run["status"] == "completed"
    assert update_run["summary"] == {
        "total": 1,
        "imported": 1,
        "skipped": 0,
        "failed": 0,
    }
    update_items = import_client.get(
        f"/api/v1/admin/imports/{update_run['id']}/items",
        headers=headers,
    )
    assert update_items.status_code == 200
    update_item = update_items.json()["items"][0]
    assert update_item["status"] == "imported"
    assert update_item["result"]["action"] == "updated"
    people = import_client.get(
        "/api/v1/admin/people",
        headers=headers,
        params={"q": identifier},
    )
    assert people.status_code == 200
    assert people.json()["total"] == 1
    assert people.json()["items"][0]["display_name"] == "SYNTHETIC UPDATED IMPORT PERSON"
    assert people.json()["items"][0]["country"] == "Synthetic Updated Country"

    skip_existing = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person",
            "mapping": mapping,
            "idempotency_key": "synthetic-existing-skip-key",
            "on_existing": "skip",
            "records": [
                {
                    "id": identifier,
                    "name": "SYNTHETIC SKIPPED IMPORT PERSON",
                    "country": "Synthetic Country",
                }
            ],
        },
    )
    assert skip_existing["status"] == "completed"
    assert skip_existing["summary"] == {
        "total": 1,
        "imported": 0,
        "skipped": 1,
        "failed": 0,
    }
    skip_items = import_client.get(
        f"/api/v1/admin/imports/{skip_existing['id']}/items",
        headers=headers,
    )
    assert skip_items.status_code == 200
    assert skip_items.json()["items"][0]["result"]["reason"] == ("existing_public_identifier")

    error_existing = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person",
            "mapping": mapping,
            "idempotency_key": "synthetic-existing-error-key",
            "on_existing": "error",
            "records": [
                {
                    "id": identifier,
                    "name": "SYNTHETIC ERROR IMPORT PERSON",
                    "country": "Synthetic Country",
                }
            ],
        },
    )
    assert error_existing["status"] == "failed"
    assert error_existing["summary"] == {
        "total": 1,
        "imported": 0,
        "skipped": 0,
        "failed": 1,
    }
    error_items = import_client.get(
        f"/api/v1/admin/imports/{error_existing['id']}/items",
        headers=headers,
    )
    assert error_items.status_code == 200
    assert error_items.json()["items"][0]["error_message"] == (
        "Person with this public_identifier already exists"
    )

    with Session(db_engine) as session:
        stored = session.query(Person).filter(Person.public_identifier == identifier).all()
        assert len(stored) == 1
        assert stored[0].display_name == "SYNTHETIC UPDATED IMPORT PERSON"
        assert stored[0].country == "Synthetic Updated Country"
        actions = [entry.action for entry in session.query(AuditLog).all()]
        assert actions.count("person.updated") == 1
        assert actions.count("person.created") == 1


def test_import_validation_mapping_source_activity_mismatch_and_failed_replay(
    import_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(import_client)
    person = create_person(import_client, headers)
    person_id = str(person["id"])
    identifier = str(person["public_identifier"])
    source = create_source(import_client, headers)
    source_id = str(source["id"])
    existing_activity_name = f"synthetic-existing-activity-{uuid4().hex[:8]}"
    existing_activity = create_activity(
        import_client,
        headers,
        name=existing_activity_name,
        category="STEM",
    )
    existing_activity_id = str(existing_activity["id"])
    mapping = {"public_identifier": "id", "display_name": "name"}
    base_records = [{"id": f"synthetic-new-{uuid4().hex}", "name": "SYNTHETIC NEW"}]

    missing_source = import_client.post(
        "/api/v1/admin/imports/json",
        headers=headers,
        json={
            "entity_type": "achievement",
            "mapping": {"public_identifier": "id", "title": "title"},
            "records": [{"id": identifier, "title": "SYNTHETIC TITLE"}],
            "source_id": str(uuid4()),
            "evidence_class": "official",
        },
    )
    assert missing_source.status_code == 404
    assert missing_source.json() == {"detail": "Source not found"}

    invalid_mapping_cases: list[dict[str, Any]] = [
        {
            "entity_type": "person",
            "mapping": {"public_identifier": "id", "unknown": "name"},
            "records": base_records,
        },
        {
            "entity_type": "person",
            "mapping": {"public_identifier": "id"},
            "records": base_records,
        },
        {
            "entity_type": "person",
            "mapping": {"public_identifier": "same", "display_name": "same"},
            "records": base_records,
        },
        {
            "entity_type": "academic_record",
            "mapping": {"public_identifier": "id"},
            "records": [{"id": identifier}],
            "source_id": source_id,
            "evidence_class": "official",
        },
    ]
    for mapping_payload in invalid_mapping_cases:
        response = import_client.post(
            "/api/v1/admin/imports/json",
            headers=headers,
            json=mapping_payload,
        )
        assert response.status_code == 422, response.text

    invalid_requests: list[dict[str, Any]] = [
        {
            "entity_type": "achievement",
            "mapping": {"public_identifier": "id", "title": "title"},
            "records": [{"id": identifier, "title": "SYNTHETIC TITLE"}],
        },
        {
            "entity_type": "achievement",
            "mapping": {"public_identifier": "id", "title": "title"},
            "records": [{"id": identifier, "title": "SYNTHETIC TITLE"}],
            "source_id": source_id,
            "evidence_class": "official",
            "verification_status": "VERIFIED",
        },
        {
            "entity_type": "person",
            "mapping": mapping,
            "records": [],
        },
        {
            "entity_type": "person",
            "mapping": mapping,
            "records": base_records,
            "on_existing": "merge",
        },
        {
            "entity_type": "person",
            "mapping": mapping,
            "records": base_records,
            "status": "completed",
        },
    ]
    for invalid_payload in invalid_requests:
        response = import_client.post(
            "/api/v1/admin/imports/json",
            headers=headers,
            json=invalid_payload,
        )
        assert response.status_code == 422, response.text

    invalid_csv = import_client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json={
            "entity_type": "person",
            "mapping": mapping,
            "csv_text": "id,name\nsynthetic-one,SYNTHETIC\n",
            "delimiter": "ab",
        },
    )
    assert invalid_csv.status_code == 422

    runs_before = import_client.get("/api/v1/admin/imports", headers=headers)
    assert runs_before.status_code == 200
    assert runs_before.json()["total"] == 0

    failed_key = "synthetic-failed-csv-replay-key"
    failed_csv_payload = {
        "entity_type": "person",
        "mapping": mapping,
        "csv_text": "   ",
        "idempotency_key": failed_key,
    }
    failed_first = import_client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json=failed_csv_payload,
    )
    assert failed_first.status_code == 201
    failed_run = cast(dict[str, Any], failed_first.json())
    assert failed_run["status"] == "failed"
    assert failed_run["error_summary"] == "CSV content is empty"
    assert failed_run["replayed"] is False
    failed_replay = import_client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json=failed_csv_payload,
    )
    assert failed_replay.status_code == 200
    failed_replay_run = cast(dict[str, Any], failed_replay.json())
    assert failed_replay_run["replayed"] is True
    assert failed_replay_run["id"] == failed_run["id"]
    assert failed_replay_run["status"] == "failed"
    failed_conflict = import_client.post(
        "/api/v1/admin/imports/csv",
        headers=headers,
        json={
            **failed_csv_payload,
            "csv_text": "id,name\nsynthetic-one,SYNTHETIC\n",
        },
    )
    assert failed_conflict.status_code == 409

    activity_mapping = {
        "public_identifier": "id",
        "activity_name": "activity",
        "activity_category": "category",
    }
    mismatched_category = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person_activity",
            "mapping": activity_mapping,
            "records": [
                {
                    "id": identifier,
                    "activity": existing_activity_name,
                    "category": "Arts",
                }
            ],
            "source_id": source_id,
            "evidence_class": "official",
        },
    )
    assert mismatched_category["status"] == "failed"
    mismatch_items = import_client.get(
        f"/api/v1/admin/imports/{mismatched_category['id']}/items",
        headers=headers,
    )
    assert mismatch_items.status_code == 200
    mismatch_item = mismatch_items.json()["items"][0]
    assert mismatch_item["status"] == "failed"
    assert "does not match the existing catalog entry" in mismatch_item["error_message"]

    reused_activity = post_json_import(
        import_client,
        headers,
        {
            "entity_type": "person_activity",
            "mapping": activity_mapping,
            "records": [
                {
                    "id": identifier,
                    "activity": existing_activity_name,
                    "category": "STEM",
                }
            ],
            "source_id": source_id,
            "evidence_class": "official",
        },
    )
    assert reused_activity["status"] == "completed"
    reused_items = import_client.get(
        f"/api/v1/admin/imports/{reused_activity['id']}/items",
        headers=headers,
    )
    assert reused_items.status_code == 200
    assert reused_items.json()["items"][0]["status"] == "imported"
    detail = import_client.get(
        f"/api/v1/admin/people/{person_id}",
        headers=headers,
    )
    assert detail.status_code == 200
    assert detail.json()["person_activities"][0]["activity_id"] == existing_activity_id

    with Session(db_engine) as session:
        activities = session.query(Activity).all()
        assert len(activities) == 1
        assert activities[0].id == UUID(existing_activity_id)
        assert activities[0].category.value == "STEM"
        assert session.query(PersonActivity).count() == 1
        claims = session.query(Claim).all()
        assert len(claims) == 1
        assert claims[0].claim_type.value == "activity"
        assert claims[0].verification_status == VerificationStatus.UNCONFIRMED
        evidence_rows = session.query(Evidence).all()
        assert len(evidence_rows) == 1
        assert evidence_rows[0].status == EvidenceStatus.PENDING
        assert session.query(DataProvenance).count() == 1
        runs = session.query(ImportRun).all()
        assert len(runs) == 3
        statuses = {run.status for run in runs}
        assert ImportRunStatus.FAILED in statuses
        assert ImportRunStatus.COMPLETED in statuses
        items = session.query(ImportItem).all()
        assert any(item.status == ImportItemStatus.FAILED for item in items)
        assert any(item.status == ImportItemStatus.IMPORTED for item in items)
