import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.ingestion.structured import (
    ImportDataError,
    ImportValidationError,
    RowValidationError,
    normalize_mapped_values,
    parse_csv_rows,
    parse_json_records,
    request_payload_hash,
    resolve_row_values,
    row_fingerprint,
    validate_mapping,
)
from app.schemas.imports import CsvImportRequest, JsonImportRequest
from app.schemas.people import (
    AcademicRecordCreate,
    AdmissionOutcomeCreate,
    PersonActivityUpdate,
    PersonUpdate,
    ProjectCreate,
)
from app.verification.policy import EvidenceClass

SOURCE_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def test_validate_mapping_normalizes_and_requires_fields() -> None:
    mapping = validate_mapping(
        "person",
        {" public_identifier ": " id ", "display_name": "name", "country": "country"},
    )
    assert mapping == {
        "public_identifier": "id",
        "display_name": "name",
        "country": "country",
    }

    academic = validate_mapping(
        "academic_record",
        {"public_identifier": "id", "gpa": "gpa"},
    )
    assert academic == {"public_identifier": "id", "gpa": "gpa"}


@pytest.mark.parametrize(
    ("entity_type", "mapping", "message"),
    [
        ("unknown", {"public_identifier": "id"}, "Unsupported import entity_type"),
        ("person", {}, "mapping must not be empty"),
        ("person", {"public_identifier": "id"}, "missing required field"),
        (
            "person",
            {"public_identifier": "id", "display_name": "display_name", "unknown": "x"},
            "Unsupported mapping field",
        ),
        (
            "person",
            {"public_identifier": "col", "display_name": "col"},
            "mapping column names must be unique",
        ),
        (
            "person",
            {"public_identifier": "id", "display_name": " "},
            "must not be blank",
        ),
        (
            "academic_record",
            {"public_identifier": "id"},
            "at least one academic field",
        ),
    ],
)
def test_validate_mapping_rejects_invalid_configuration(
    entity_type: str,
    mapping: dict[str, str],
    message: str,
) -> None:
    with pytest.raises(ImportValidationError, match=message):
        validate_mapping(entity_type, mapping)


def test_parse_json_records_numbers_rows_and_rejects_empty() -> None:
    rows = parse_json_records(
        [
            {"public_identifier": "synthetic-one", "display_name": "SYNTHETIC ONE"},
            {"public_identifier": "synthetic-two", "display_name": "SYNTHETIC TWO"},
        ]
    )
    assert [row.row_number for row in rows] == [1, 2]
    assert rows[0].values == {
        "public_identifier": "synthetic-one",
        "display_name": "SYNTHETIC ONE",
    }
    assert rows[0].parse_error is None

    with pytest.raises(ImportDataError, match="no rows"):
        parse_json_records([])


def test_parse_csv_rows_supports_bom_delimiter_and_row_numbers() -> None:
    mapping = {"public_identifier": "student_id", "display_name": "name"}
    rows = parse_csv_rows(
        "\ufeffstudent_id;name\nsynthetic-one;SYNTHETIC ONE\nsynthetic-two;SYNTHETIC TWO\n",
        ";",
        mapping,
    )
    assert [row.row_number for row in rows] == [2, 3]
    assert rows[0].values == {
        "student_id": "synthetic-one",
        "name": "SYNTHETIC ONE",
    }
    assert rows[0].parse_error is None


def test_parse_csv_rows_marks_extra_columns_as_row_parse_errors() -> None:
    mapping = {"public_identifier": "student_id", "display_name": "name"}
    rows = parse_csv_rows(
        "student_id,name\nsynthetic-one,SYNTHETIC ONE,extra\nsynthetic-two,SYNTHETIC TWO\n",
        ",",
        mapping,
    )
    assert len(rows) == 2
    assert rows[0].row_number == 2
    assert rows[0].values is None
    assert rows[0].parse_error == "CSV row has more columns than the header"
    assert rows[1].values == {
        "student_id": "synthetic-two",
        "name": "SYNTHETIC TWO",
    }


@pytest.mark.parametrize(
    ("csv_text", "mapping", "message"),
    [
        ("   ", {"public_identifier": "id"}, "CSV content is empty"),
        (
            "student_id,name\nsynthetic-one,SYNTHETIC ONE\n",
            {"public_identifier": "missing", "display_name": "name"},
            "missing mapped column",
        ),
        (
            "student_id,student_id\nsynthetic-one,synthetic-one\n",
            {"public_identifier": "student_id"},
            "duplicate columns",
        ),
        (
            "student_id,\nsynthetic-one,\n",
            {"public_identifier": "student_id"},
            "blank column name",
        ),
        (
            "student_id,name\n",
            {"public_identifier": "student_id", "display_name": "name"},
            "no data rows",
        ),
    ],
)
def test_parse_csv_rows_rejects_invalid_input(
    csv_text: str,
    mapping: dict[str, str],
    message: str,
) -> None:
    with pytest.raises(ImportDataError, match=message):
        parse_csv_rows(csv_text, ",", mapping)


def test_resolve_and_normalize_values_trims_and_parses_json_fields() -> None:
    mapping = {
        "public_identifier": "id",
        "display_name": "name",
        "technologies": "technologies",
        "context": "context",
    }
    resolved = resolve_row_values(
        {
            "id": " synthetic-one ",
            "name": "  ",
            "technologies": '["Python", "SQL"]',
            "context": '{"cohort": "SYNTHETIC"}',
            "ignored": "value",
        },
        mapping,
    )
    assert resolved == {
        "public_identifier": " synthetic-one ",
        "display_name": "  ",
        "technologies": '["Python", "SQL"]',
        "context": '{"cohort": "SYNTHETIC"}',
    }
    normalized = normalize_mapped_values(resolved)
    assert normalized == {
        "public_identifier": "synthetic-one",
        "display_name": None,
        "technologies": ["Python", "SQL"],
        "context": {"cohort": "SYNTHETIC"},
    }

    with pytest.raises(RowValidationError, match="context must contain valid JSON"):
        normalize_mapped_values(
            {
                "public_identifier": "synthetic-one",
                "context": "{broken",
            }
        )


def test_fingerprint_and_payload_hash_are_deterministic() -> None:
    first_payload: dict[str, Any] = {
        "public_identifier": "synthetic-one",
        "display_name": "SYNTHETIC ONE",
    }
    reordered_payload: dict[str, Any] = {
        "display_name": "SYNTHETIC ONE",
        "public_identifier": "synthetic-one",
    }
    other_payload = {
        "public_identifier": "synthetic-one",
        "display_name": "SYNTHETIC TWO",
    }
    first = row_fingerprint("person", first_payload)
    assert first == row_fingerprint("person", reordered_payload)
    assert first != row_fingerprint("person", other_payload)
    assert first != row_fingerprint("achievement", first_payload)
    assert first != row_fingerprint("person", first_payload, {"source": "SYNTHETIC"})
    assert len(first) == 64

    body: dict[str, object] = {"entity_type": "person", "mapping": {"a": "b"}}
    reordered_body: dict[str, object] = {"mapping": {"a": "b"}, "entity_type": "person"}
    assert request_payload_hash(body) == request_payload_hash(reordered_body)
    assert request_payload_hash(body) != request_payload_hash({"entity_type": "person"})


def test_import_request_schemas_validate_entities_and_source_requirements() -> None:
    person_request = JsonImportRequest(
        entity_type="person",
        mapping={"public_identifier": " id ", "display_name": "name"},
        records=[{"id": "synthetic-one", "name": "SYNTHETIC ONE"}],
    )
    assert person_request.mapping == {
        "public_identifier": "id",
        "display_name": "name",
    }

    with pytest.raises(ValidationError, match="source_id is required"):
        JsonImportRequest(
            entity_type="achievement",
            mapping={"public_identifier": "id", "title": "title"},
            records=[{"id": "synthetic-one", "title": "SYNTHETIC TITLE"}],
        )

    with pytest.raises(ValidationError, match="evidence_class is required"):
        JsonImportRequest(
            entity_type="achievement",
            mapping={"public_identifier": "id", "title": "title"},
            source_id=SOURCE_ID,
            records=[{"id": "synthetic-one", "title": "SYNTHETIC TITLE"}],
        )

    with pytest.raises(ValidationError):
        JsonImportRequest.model_validate(
            {
                "entity_type": "person",
                "mapping": {"public_identifier": "id", "display_name": "name"},
                "records": [{"id": "synthetic-one", "name": "SYNTHETIC ONE"}],
                "verification_status": "VERIFIED",
            }
        )

    with pytest.raises(ValidationError, match="delimiter"):
        CsvImportRequest(
            entity_type="person",
            mapping={"public_identifier": "id", "display_name": "name"},
            csv_text="id,name\nsynthetic-one,SYNTHETIC ONE\n",
            delimiter="ab",
        )

    with pytest.raises(ValidationError, match="idempotency_key must not be blank"):
        JsonImportRequest(
            entity_type="person",
            mapping={"public_identifier": "id", "display_name": "name"},
            records=[{"id": "synthetic-one", "name": "SYNTHETIC ONE"}],
            idempotency_key="   ",
        )


def test_manual_schemas_reject_forged_fields_and_invalid_ranges() -> None:
    with pytest.raises(ValidationError):
        PersonUpdate()
    with pytest.raises(ValidationError):
        PersonUpdate(display_name="   ")
    with pytest.raises(ValidationError):
        PersonUpdate.model_validate(
            {
                "display_name": "SYNTHETIC PERSON",
                "reviewer_notes": "SYNTHETIC NOTE",
            }
        )
    assert PersonUpdate(country=None).country is None

    with pytest.raises(ValidationError):
        PersonActivityUpdate()
    with pytest.raises(ValidationError):
        PersonActivityUpdate(start_date=date(2025, 2, 1), end_date=date(2025, 1, 1))
    assert PersonActivityUpdate(role="SYNTHETIC ROLE").role == "SYNTHETIC ROLE"

    with pytest.raises(ValidationError):
        AcademicRecordCreate(
            source_id=SOURCE_ID,
            evidence_class=EvidenceClass.OFFICIAL,
        )
    academic = AcademicRecordCreate(
        source_id=SOURCE_ID,
        evidence_class=EvidenceClass.OFFICIAL,
        gpa=Decimal("3.900"),
        gpa_scale=Decimal("4.000"),
    )
    assert academic.gpa == Decimal("3.900")
    with pytest.raises(ValidationError):
        AcademicRecordCreate(
            source_id=SOURCE_ID,
            evidence_class=EvidenceClass.OFFICIAL,
            gpa=Decimal("100.000"),
        )

    with pytest.raises(ValidationError):
        AdmissionOutcomeCreate(
            source_id=SOURCE_ID,
            evidence_class=EvidenceClass.OFFICIAL,
            institution="   ",
        )
    with pytest.raises(ValidationError):
        AdmissionOutcomeCreate.model_validate(
            {
                "source_id": str(SOURCE_ID),
                "evidence_class": "official",
                "institution": "SYNTHETIC UNIVERSITY",
                "verification_status": "VERIFIED",
            }
        )

    with pytest.raises(ValidationError):
        ProjectCreate(
            source_id=SOURCE_ID,
            evidence_class=EvidenceClass.OFFICIAL,
            title="SYNTHETIC PROJECT",
            public_url="not-a-url",
        )
    with pytest.raises(ValidationError):
        ProjectCreate(
            source_id=SOURCE_ID,
            evidence_class=EvidenceClass.OFFICIAL,
            title="SYNTHETIC PROJECT",
            start_date=date(2025, 2, 1),
            end_date=date(2025, 1, 1),
        )
