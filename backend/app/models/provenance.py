import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    DuplicateCandidateStatus,
    ImportItemStatus,
    ImportRunStatus,
    ReviewQueueStatus,
    enum_type,
)


class RawDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "raw_documents"
    __table_args__ = (
        CheckConstraint(
            "url ~ '^https?://'",
            name="ck_raw_documents_url_http",
        ),
        CheckConstraint(
            "content_hash ~ '^[0-9a-f]{64}$'",
            name="ck_raw_documents_content_hash",
        ),
        CheckConstraint(
            "byte_size IS NULL OR byte_size >= 0",
            name="ck_raw_documents_byte_size",
        ),
        Index("ix_raw_documents_source_id", "source_id"),
        Index("ix_raw_documents_content_hash", "content_hash"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(150), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    byte_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SourceRevision(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "source_revisions"
    __table_args__ = (
        CheckConstraint(
            "content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'",
            name="ck_source_revisions_content_hash",
        ),
        Index("ix_source_revisions_source_id", "source_id"),
        Index("ix_source_revisions_changed_at", "changed_at"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    raw_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    change_type: Mapped[str] = mapped_column(String(100), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ImportRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_runs"
    __table_args__ = (
        CheckConstraint(
            "finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at",
            name="ck_import_runs_time_range",
        ),
        Index("ix_import_runs_status", "status"),
        Index("ix_import_runs_import_type", "import_type"),
    )

    import_type: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[ImportRunStatus] = mapped_column(
        enum_type(ImportRunStatus, "import_run_status"),
        nullable=False,
        default=ImportRunStatus.PENDING,
        server_default=text("'pending'"),
    )
    triggered_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    parameters: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    summary: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ImportItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_items"
    __table_args__ = (
        CheckConstraint(
            "row_number IS NULL OR row_number >= 0",
            name="ck_import_items_row_number",
        ),
        Index("ix_import_items_import_run_id", "import_run_id"),
        Index("ix_import_items_status", "status"),
    )

    import_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("import_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    item_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[ImportItemStatus] = mapped_column(
        enum_type(ImportItemStatus, "import_item_status"),
        nullable=False,
        default=ImportItemStatus.PENDING,
        server_default=text("'pending'"),
    )
    raw_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    result: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class DuplicateCandidate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "duplicate_candidates"
    __table_args__ = (
        CheckConstraint(
            "primary_entity_id <> candidate_entity_id",
            name="ck_duplicate_candidates_distinct_entities",
        ),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 1)",
            name="ck_duplicate_candidates_score_range",
        ),
        CheckConstraint(
            "(status IN ('merged', 'rejected') AND decided_at IS NOT NULL) OR status = 'open'",
            name="ck_duplicate_candidates_decided_at",
        ),
        UniqueConstraint(
            "entity_type",
            "primary_entity_id",
            "candidate_entity_id",
            name="uq_duplicate_candidates_pair",
        ),
        Index("ix_duplicate_candidates_status", "status"),
        Index("ix_duplicate_candidates_primary_entity_id", "primary_entity_id"),
        Index("ix_duplicate_candidates_candidate_entity_id", "candidate_entity_id"),
    )

    entity_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="person",
        server_default=text("'person'"),
    )
    primary_entity_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    candidate_entity_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    reasons: Mapped[list[dict[str, object]] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[DuplicateCandidateStatus] = mapped_column(
        enum_type(DuplicateCandidateStatus, "duplicate_candidate_status"),
        nullable=False,
        default=DuplicateCandidateStatus.OPEN,
        server_default=text("'open'"),
    )
    decision: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReviewQueueItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "review_queue_items"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('claim', 'evidence', 'duplicate')",
            name="ck_review_queue_items_item_type",
        ),
        CheckConstraint(
            "priority BETWEEN 1 AND 5",
            name="ck_review_queue_items_priority",
        ),
        CheckConstraint(
            "(status IN ('approved', 'rejected') AND resolved_at IS NOT NULL) "
            "OR status NOT IN ('approved', 'rejected')",
            name="ck_review_queue_items_resolved_at",
        ),
        Index("ix_review_queue_items_status", "status"),
        Index("ix_review_queue_items_priority", "priority"),
        Index("ix_review_queue_items_assignee", "assignee"),
        Index("ix_review_queue_items_claim_id", "claim_id"),
        Index("ix_review_queue_items_evidence_id", "evidence_id"),
    )

    item_type: Mapped[str] = mapped_column(String(50), nullable=False)
    claim_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("claims.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("evidence.id", ondelete="SET NULL"),
        nullable=True,
    )
    duplicate_candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("duplicate_candidates.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[ReviewQueueStatus] = mapped_column(
        enum_type(ReviewQueueStatus, "review_queue_status"),
        nullable=False,
        default=ReviewQueueStatus.PENDING,
        server_default=text("'pending'"),
    )
    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=3,
        server_default=text("3"),
    )
    assignee: Mapped[str | None] = mapped_column(String(200), nullable=True)
    decision: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DataProvenance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "data_provenance"
    __table_args__ = (
        Index("ix_data_provenance_import_run_id", "import_run_id"),
        Index("ix_data_provenance_import_item_id", "import_item_id"),
        Index("ix_data_provenance_raw_document_id", "raw_document_id"),
        Index("ix_data_provenance_source_id", "source_id"),
        Index("ix_data_provenance_claim_id", "claim_id"),
        Index("ix_data_provenance_evidence_id", "evidence_id"),
        Index("ix_data_provenance_cohort_id", "cohort_id"),
        Index("ix_data_provenance_statistic_id", "admission_statistic_id"),
        Index("ix_data_provenance_distribution_id", "academic_distribution_id"),
    )

    import_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("import_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    import_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("import_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    raw_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    claim_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("claims.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("evidence.id", ondelete="SET NULL"),
        nullable=True,
    )
    cohort_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cohorts.id", ondelete="SET NULL"),
        nullable=True,
    )
    admission_statistic_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admission_statistics.id", ondelete="SET NULL"),
        nullable=True,
    )
    academic_distribution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_distributions.id", ondelete="SET NULL"),
        nullable=True,
    )
    extraction_method: Mapped[str | None] = mapped_column(String(150), nullable=True)


class AuditLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(actor)) > 0",
            name="ck_audit_logs_actor_not_blank",
        ),
        CheckConstraint(
            "char_length(btrim(action)) > 0",
            name="ck_audit_logs_action_not_blank",
        ),
        Index("ix_audit_logs_entity_type_entity_id", "entity_type", "entity_id"),
        Index("ix_audit_logs_actor", "actor"),
        Index("ix_audit_logs_created_at", "created_at"),
    )

    actor: Mapped[str] = mapped_column(String(200), nullable=False)
    action: Mapped[str] = mapped_column(String(200), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    before: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    after: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
