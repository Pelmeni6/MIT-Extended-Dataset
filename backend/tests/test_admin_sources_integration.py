import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.main import app as fastapi_app
from app.models import AuditLog, RawDocument, Source, SourceRevision

SECRET = "s" * 48
PASSWORD = "synthetic-test-admin-password"
CLEANUP_TABLES = "audit_logs, source_revisions, raw_documents, sources"


@pytest.fixture
def clean_admin_tables(db_engine: Engine) -> Iterator[None]:
    def truncate() -> None:
        with db_engine.begin() as connection:
            connection.execute(text(f"TRUNCATE TABLE {CLEANUP_TABLES} CASCADE"))

    truncate()
    try:
        yield
    finally:
        truncate()


@pytest.fixture
def admin_settings(tmp_path: Path) -> Settings:
    return Settings(
        admin_username="operator",
        admin_password_hash=hash_password(PASSWORD),
        admin_session_secret=SECRET,
        admin_session_ttl_seconds=300,
        raw_storage_dir=str(tmp_path / "raw_documents"),
    )


@pytest.fixture
def admin_client(
    clean_admin_tables: None,
    db_engine: Engine,
    admin_settings: Settings,
) -> Iterator[TestClient]:
    session_factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)

    def override_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_settings] = lambda: admin_settings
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
    url: str = "https://example.test/synthetic-source",
    title: str = "SYNTHETIC TEST SOURCE",
) -> dict[str, object]:
    response = client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={
            "url": url,
            "title": title,
            "publisher": "SYNTHETIC TEST PUBLISHER",
            "source_type": "synthetic_test_type",
            "published_at": "2026-01-15T10:00:00+00:00",
            "accessed_at": "2026-01-16T11:30:00+00:00",
            "reliability_level": "synthetic_test_level",
            "notes": "SYNTHETIC TEST NOTES",
        },
    )
    assert response.status_code == 201
    return cast(dict[str, object], response.json())


def parse_timestamp(value: object) -> datetime:
    assert isinstance(value, str)
    parsed = datetime.fromisoformat(value)
    assert parsed.tzinfo is not None
    return parsed


def test_admin_sources_require_authentication(admin_client: TestClient) -> None:
    anonymous_list = admin_client.get("/api/v1/admin/sources")
    anonymous_create = admin_client.post(
        "/api/v1/admin/sources",
        json={"url": "https://example.test/synthetic-source"},
    )
    anonymous_audit = admin_client.get("/api/v1/admin/audit-logs")

    assert anonymous_list.status_code == 401
    assert anonymous_list.json() == {"detail": "Authentication required"}
    assert anonymous_list.headers["www-authenticate"] == "Bearer"
    assert anonymous_create.status_code == 401
    assert anonymous_audit.status_code == 401


def test_admin_source_create_read_list_and_duplicate_conflict(
    admin_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(admin_client)

    created = create_source(admin_client, headers)
    source_id = created["id"]
    assert created["url"] == "https://example.test/synthetic-source"
    assert created["title"] == "SYNTHETIC TEST SOURCE"
    assert created["publisher"] == "SYNTHETIC TEST PUBLISHER"
    assert created["source_type"] == "synthetic_test_type"
    assert parse_timestamp(created["published_at"]) == datetime(2026, 1, 15, 10, tzinfo=UTC)
    assert parse_timestamp(created["accessed_at"]) == datetime(2026, 1, 16, 11, 30, tzinfo=UTC)
    assert created["reliability_level"] == "synthetic_test_level"
    assert created["notes"] == "SYNTHETIC TEST NOTES"
    assert created["content_hash"] is None
    assert created["created_at"]
    assert created["updated_at"]

    duplicate = admin_client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={"url": "https://example.test/synthetic-source"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "A source with this URL already exists"}

    fetched = admin_client.get(f"/api/v1/admin/sources/{source_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == source_id

    listed = admin_client.get("/api/v1/admin/sources", headers=headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 1
    assert body["limit"] == 50
    assert body["offset"] == 0
    assert [item["id"] for item in body["items"]] == [source_id]

    missing = admin_client.get(f"/api/v1/admin/sources/{uuid4()}", headers=headers)
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Source not found"}

    with Session(db_engine) as session:
        audit_entries = session.query(AuditLog).order_by(AuditLog.created_at).all()
        assert len(audit_entries) == 1
        entry = audit_entries[0]
        assert entry.actor == "operator"
        assert entry.action == "source.created"
        assert entry.entity_type == "source"
        assert str(entry.entity_id) == source_id
        assert entry.before is None
        assert entry.after is not None
        assert entry.after["url"] == "https://example.test/synthetic-source"


def test_admin_source_validation_and_update_conflicts(admin_client: TestClient) -> None:
    headers = login_headers(admin_client)
    first = create_source(admin_client, headers, url="https://example.test/first")
    second = create_source(admin_client, headers, url="https://example.test/second")

    invalid_url = admin_client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={"url": "ftp://example.test/not-http"},
    )
    assert invalid_url.status_code == 422

    invalid_hash = admin_client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={
            "url": "https://example.test/third",
            "content_hash": "not-a-sha256",
        },
    )
    assert invalid_hash.status_code == 422

    naive_timestamp = admin_client.post(
        "/api/v1/admin/sources",
        headers=headers,
        json={
            "url": "https://example.test/fourth",
            "published_at": "2026-01-15T10:00:00",
        },
    )
    assert naive_timestamp.status_code == 422

    empty_patch = admin_client.patch(
        f"/api/v1/admin/sources/{first['id']}",
        headers=headers,
        json={},
    )
    assert empty_patch.status_code == 422

    updated = admin_client.patch(
        f"/api/v1/admin/sources/{first['id']}",
        headers=headers,
        json={
            "title": "UPDATED SYNTHETIC TEST SOURCE",
            "notes": None,
            "content_hash": "a" * 64,
        },
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["title"] == "UPDATED SYNTHETIC TEST SOURCE"
    assert updated_body["notes"] is None
    assert updated_body["content_hash"] == "a" * 64
    assert updated_body["url"] == "https://example.test/first"

    duplicate_url = admin_client.patch(
        f"/api/v1/admin/sources/{first['id']}",
        headers=headers,
        json={"url": second["url"]},
    )
    assert duplicate_url.status_code == 409
    assert duplicate_url.json() == {"detail": "A source with this URL already exists"}

    missing_patch = admin_client.patch(
        f"/api/v1/admin/sources/{uuid4()}",
        headers=headers,
        json={"title": "SYNTHETIC"},
    )
    assert missing_patch.status_code == 404


def test_admin_source_snapshot_storage_revisions_and_audit(
    admin_client: TestClient,
    admin_settings: Settings,
    db_engine: Engine,
) -> None:
    headers = login_headers(admin_client)
    source = create_source(admin_client, headers)
    source_id = str(source["id"])
    first_content = "SYNTHETIC TEST SNAPSHOT ONE"
    second_content = "SYNTHETIC TEST SNAPSHOT TWO"
    first_fetched_at = "2026-02-01T08:00:00+00:00"

    first_snapshot = admin_client.post(
        f"/api/v1/admin/sources/{source_id}/snapshots",
        headers=headers,
        json={
            "content": first_content,
            "content_type": "text/html; charset=utf-8",
            "fetched_at": first_fetched_at,
            "notes": "SYNTHETIC FIRST SNAPSHOT",
        },
    )
    assert first_snapshot.status_code == 201
    first_body = first_snapshot.json()
    first_hash = hashlib.sha256(first_content.encode("utf-8")).hexdigest()
    assert "storage_path" not in first_body["raw_document"]
    assert "storage_path" not in first_snapshot.text
    assert first_body["raw_document"]["source_id"] == source_id
    assert first_body["raw_document"]["url"] == source["url"]
    assert first_body["raw_document"]["content_type"] == "text/html; charset=utf-8"
    assert first_body["raw_document"]["content_hash"] == first_hash
    assert first_body["raw_document"]["byte_size"] == len(first_content.encode("utf-8"))
    assert parse_timestamp(first_body["raw_document"]["fetched_at"]) == datetime(
        2026,
        2,
        1,
        8,
        tzinfo=UTC,
    )
    assert first_body["revision"]["source_id"] == source_id
    assert first_body["revision"]["raw_document_id"] == first_body["raw_document"]["id"]
    assert first_body["revision"]["content_hash"] == first_hash
    assert first_body["revision"]["change_type"] == "snapshot_added"
    assert first_body["revision"]["notes"] == "SYNTHETIC FIRST SNAPSHOT"
    assert first_body["source"]["content_hash"] == first_hash
    assert parse_timestamp(first_body["source"]["accessed_at"]) == datetime(
        2026,
        2,
        1,
        8,
        tzinfo=UTC,
    )

    stored_file = admin_settings.raw_storage_path / "sources" / source_id / f"{first_hash}.html"
    assert stored_file.read_bytes() == first_content.encode("utf-8")

    second_snapshot = admin_client.post(
        f"/api/v1/admin/sources/{source_id}/snapshots",
        headers=headers,
        json={
            "content": second_content,
            "content_type": "text/plain",
            "url": "https://example.test/synthetic-source-v2",
            "notes": "SYNTHETIC SECOND SNAPSHOT",
        },
    )
    assert second_snapshot.status_code == 201
    second_body = second_snapshot.json()
    second_hash = hashlib.sha256(second_content.encode("utf-8")).hexdigest()
    assert "storage_path" not in second_body["raw_document"]
    assert "storage_path" not in second_snapshot.text
    assert second_body["raw_document"]["url"] == "https://example.test/synthetic-source-v2"
    assert second_body["raw_document"]["content_hash"] == second_hash
    assert second_body["raw_document"]["fetched_at"] != first_fetched_at
    assert second_body["revision"]["change_type"] == "content_updated"
    assert second_body["source"]["content_hash"] == second_hash
    assert parse_timestamp(second_body["source"]["accessed_at"]) == parse_timestamp(
        second_body["raw_document"]["fetched_at"]
    )
    second_stored_file = (
        admin_settings.raw_storage_path / "sources" / source_id / f"{second_hash}.txt"
    )
    assert second_stored_file.read_bytes() == second_content.encode("utf-8")

    revisions = admin_client.get(
        f"/api/v1/admin/sources/{source_id}/revisions",
        headers=headers,
    )
    assert revisions.status_code == 200
    revisions_body = revisions.json()
    assert revisions_body["total"] == 2
    assert [item["change_type"] for item in revisions_body["items"]] == [
        "content_updated",
        "snapshot_added",
    ]
    paged = admin_client.get(
        f"/api/v1/admin/sources/{source_id}/revisions",
        headers=headers,
        params={"limit": 1, "offset": 1},
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 2
    assert paged.json()["limit"] == 1
    assert paged.json()["offset"] == 1
    assert [item["change_type"] for item in paged.json()["items"]] == ["snapshot_added"]

    missing_snapshot = admin_client.post(
        f"/api/v1/admin/sources/{uuid4()}/snapshots",
        headers=headers,
        json={"content": "SYNTHETIC TEST"},
    )
    assert missing_snapshot.status_code == 404
    missing_revisions = admin_client.get(
        f"/api/v1/admin/sources/{uuid4()}/revisions",
        headers=headers,
    )
    assert missing_revisions.status_code == 404

    invalid_snapshot = admin_client.post(
        f"/api/v1/admin/sources/{source_id}/snapshots",
        headers=headers,
        json={"content": ""},
    )
    assert invalid_snapshot.status_code == 422
    invalid_snapshot_url = admin_client.post(
        f"/api/v1/admin/sources/{source_id}/snapshots",
        headers=headers,
        json={"content": "SYNTHETIC TEST", "url": "file:///etc/passwd"},
    )
    assert invalid_snapshot_url.status_code == 422

    audit = admin_client.get("/api/v1/admin/audit-logs", headers=headers)
    assert audit.status_code == 200
    audit_body = audit.json()
    assert audit_body["total"] == 3
    actions = [item["action"] for item in audit_body["items"]]
    assert actions.count("source.created") == 1
    assert actions.count("source.snapshot_recorded") == 2
    assert all(item["actor"] == "operator" for item in audit_body["items"])
    snapshot_audit = [
        item for item in audit_body["items"] if item["action"] == "source.snapshot_recorded"
    ]
    assert all(item["after"]["content_hash"] for item in snapshot_audit)
    assert all("storage_path" not in item["after"] for item in snapshot_audit)

    paged_audit = admin_client.get(
        "/api/v1/admin/audit-logs",
        headers=headers,
        params={"limit": 2, "offset": 1},
    )
    assert paged_audit.status_code == 200
    assert paged_audit.json()["total"] == 3
    assert len(paged_audit.json()["items"]) == 2

    with Session(db_engine) as session:
        source_row = session.get(Source, UUID(source_id))
        assert source_row is not None
        assert source_row.content_hash == second_hash
        raw_documents = (
            session.query(RawDocument)
            .filter(RawDocument.source_id == source_row.id)
            .order_by(RawDocument.created_at)
            .all()
        )
        assert len(raw_documents) == 2
        assert all(document.storage_path for document in raw_documents)
        assert all(not Path(document.storage_path).is_absolute() for document in raw_documents)
        revisions_count = (
            session.query(SourceRevision).filter(SourceRevision.source_id == source_row.id).count()
        )
        assert revisions_count == 2
        audit_actions = [entry.action for entry in session.query(AuditLog).all()]
        assert audit_actions.count("source.snapshot_recorded") == 2


def test_admin_source_update_creates_audit_with_before_and_after(
    admin_client: TestClient,
    db_engine: Engine,
) -> None:
    headers = login_headers(admin_client)
    source = create_source(admin_client, headers)

    response = admin_client.patch(
        f"/api/v1/admin/sources/{source['id']}",
        headers=headers,
        json={"title": "SYNTHETIC RENAMED SOURCE"},
    )
    assert response.status_code == 200

    with Session(db_engine) as session:
        updated_entries = session.query(AuditLog).filter(AuditLog.action == "source.updated").all()
        assert len(updated_entries) == 1
        entry = updated_entries[0]
        assert entry.actor == "operator"
        assert entry.before is not None
        assert entry.after is not None
        assert entry.before["title"] == "SYNTHETIC TEST SOURCE"
        assert entry.after["title"] == "SYNTHETIC RENAMED SOURCE"
        assert entry.before["url"] == entry.after["url"]


def test_admin_source_responses_include_timezone_aware_timestamps(
    admin_client: TestClient,
) -> None:
    headers = login_headers(admin_client)
    source = create_source(admin_client, headers)
    before_update = admin_client.get(
        f"/api/v1/admin/sources/{source['id']}",
        headers=headers,
    ).json()
    assert parse_timestamp(before_update["updated_at"]).tzinfo is not None

    snapshot = admin_client.post(
        f"/api/v1/admin/sources/{source['id']}/snapshots",
        headers=headers,
        json={
            "content": "SYNTHETIC TEST SNAPSHOT",
            "fetched_at": datetime.now(UTC).isoformat(),
        },
    )
    assert snapshot.status_code == 201
    assert snapshot.json()["revision"]["changed_at"]
