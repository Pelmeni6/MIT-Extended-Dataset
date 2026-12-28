import csv
import hashlib
import io
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

IMPORT_ENTITY_TYPES = (
    "person",
    "admission_outcome",
    "academic_record",
    "person_activity",
    "achievement",
    "project",
    "research_experience",
)

ENTITY_FIELDS: dict[str, frozenset[str]] = {
    "person": frozenset(
        {
            "public_identifier",
            "display_name",
            "normalized_name",
            "public_bio",
            "country",
            "region",
            "school_type",
        }
    ),
    "admission_outcome": frozenset(
        {
            "public_identifier",
            "institution",
            "entry_year",
            "application_round",
            "admission_status",
        }
    ),
    "academic_record": frozenset(
        {
            "public_identifier",
            "record_year",
            "gpa",
            "gpa_scale",
            "sat_math",
            "sat_ebrw",
            "sat_version",
            "act_composite",
            "ap_results",
            "ib_results",
            "context",
        }
    ),
    "person_activity": frozenset(
        {
            "public_identifier",
            "activity_name",
            "activity_category",
            "role",
            "start_date",
            "end_date",
            "duration_months",
            "hours_per_week",
            "contribution",
            "leadership_level",
        }
    ),
    "achievement": frozenset(
        {
            "public_identifier",
            "title",
            "category",
            "competition",
            "level",
            "award",
            "year",
            "description",
        }
    ),
    "project": frozenset(
        {
            "public_identifier",
            "title",
            "description",
            "technical_area",
            "technologies",
            "public_url",
            "impact",
            "start_date",
            "end_date",
        }
    ),
    "research_experience": frozenset(
        {
            "public_identifier",
            "field",
            "role",
            "publication",
            "organization",
            "description",
            "start_date",
            "end_date",
        }
    ),
}

REQUIRED_MAPPING_FIELDS: dict[str, frozenset[str]] = {
    "person": frozenset({"public_identifier", "display_name"}),
    "admission_outcome": frozenset({"public_identifier", "institution"}),
    "academic_record": frozenset({"public_identifier"}),
    "person_activity": frozenset({"public_identifier", "activity_name", "activity_category"}),
    "achievement": frozenset({"public_identifier", "title"}),
    "project": frozenset({"public_identifier", "title"}),
    "research_experience": frozenset({"public_identifier", "field"}),
}

ACADEMIC_FIELDS = frozenset(
    {
        "record_year",
        "gpa",
        "gpa_scale",
        "sat_math",
        "sat_ebrw",
        "sat_version",
        "act_composite",
        "ap_results",
        "ib_results",
        "context",
    }
)

JSON_ENCODED_FIELDS = frozenset({"ap_results", "ib_results", "context", "technologies"})


class ImportValidationError(ValueError):
    pass


class ImportDataError(ValueError):
    pass


class RowValidationError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class SourceRow:
    row_number: int
    values: dict[str, Any] | None
    parse_error: str | None = None


def validate_mapping(entity_type: str, mapping: Mapping[str, str]) -> dict[str, str]:
    if entity_type not in ENTITY_FIELDS:
        raise ImportValidationError("Unsupported import entity_type")
    if not mapping:
        raise ImportValidationError("mapping must not be empty")
    allowed = ENTITY_FIELDS[entity_type]
    normalized: dict[str, str] = {}
    for raw_field, raw_column in mapping.items():
        canonical = raw_field.strip()
        column = raw_column.strip()
        if not canonical or not column:
            raise ImportValidationError("mapping field and column names must not be blank")
        if canonical not in allowed:
            raise ImportValidationError(f"Unsupported mapping field: {canonical}")
        normalized[canonical] = column
    if len(set(normalized.values())) != len(normalized):
        raise ImportValidationError("mapping column names must be unique")
    missing = sorted(REQUIRED_MAPPING_FIELDS[entity_type] - normalized.keys())
    if missing:
        raise ImportValidationError("mapping is missing required field(s): " + ", ".join(missing))
    if entity_type == "academic_record" and not (normalized.keys() & ACADEMIC_FIELDS):
        raise ImportValidationError("mapping must include at least one academic field")
    return normalized


def parse_json_records(records: list[dict[str, Any]]) -> list[SourceRow]:
    if not records:
        raise ImportDataError("Import contains no rows")
    return [
        SourceRow(row_number=index, values=dict(record))
        for index, record in enumerate(records, start=1)
    ]


def parse_csv_rows(
    csv_text: str,
    delimiter: str,
    mapping: Mapping[str, str],
) -> list[SourceRow]:
    text = csv_text.lstrip("\ufeff")
    if not text.strip():
        raise ImportDataError("CSV content is empty")
    rows: list[SourceRow] = []
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ImportDataError("CSV header is missing")
        if any(not name.strip() for name in fieldnames):
            raise ImportDataError("CSV header contains a blank column name")
        if len(set(fieldnames)) != len(fieldnames):
            raise ImportDataError("CSV header contains duplicate columns")
        missing = sorted({column for column in mapping.values() if column not in fieldnames})
        if missing:
            raise ImportDataError("CSV is missing mapped column(s): " + ", ".join(missing))
        for index, record in enumerate(reader, start=2):
            if None in record:
                rows.append(
                    SourceRow(
                        row_number=index,
                        values=None,
                        parse_error="CSV row has more columns than the header",
                    )
                )
                continue
            cleaned: dict[str, Any] = {
                str(key): value for key, value in record.items() if key is not None
            }
            if all(
                value is None or (isinstance(value, str) and not value.strip())
                for value in cleaned.values()
            ):
                continue
            rows.append(SourceRow(row_number=index, values=cleaned))
    except csv.Error as exc:
        raise ImportDataError("CSV could not be parsed") from exc
    if not rows:
        raise ImportDataError("CSV contains no data rows")
    return rows


def resolve_row_values(
    values: Mapping[str, Any],
    mapping: Mapping[str, str],
) -> dict[str, Any]:
    return {canonical: values.get(source_column) for canonical, source_column in mapping.items()}


def normalize_mapped_values(resolved: Mapping[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for key, raw_value in resolved.items():
        value = raw_value
        if isinstance(value, str):
            stripped = value.strip()
            value = None if stripped == "" else stripped
        if key in JSON_ENCODED_FIELDS and isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError as exc:
                raise RowValidationError(f"{key} must contain valid JSON") from exc
        normalized[key] = value
    return normalized


def row_fingerprint(
    entity_type: str,
    payload: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> str:
    body: dict[str, object] = {"entity_type": entity_type, "payload": payload}
    if context:
        body["context"] = context
    encoded = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def request_payload_hash(body: Mapping[str, object]) -> str:
    encoded = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
