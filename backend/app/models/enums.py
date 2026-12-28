from enum import StrEnum

from sqlalchemy import Enum as SAEnum


def enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


def enum_type[EnumType: StrEnum](enum_cls: type[EnumType], name: str) -> SAEnum:
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=enum_values,
        native_enum=True,
        create_constraint=False,
    )


class VerificationStatus(StrEnum):
    VERIFIED = "VERIFIED"
    SELF_REPORTED = "SELF_REPORTED"
    UNCONFIRMED = "UNCONFIRMED"


class AdmissionStatus(StrEnum):
    ADMITTED = "admitted"
    ENROLLED = "enrolled"
    ADMITTED_AND_ENROLLED = "admitted_and_enrolled"


class EvidenceStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class ClaimType(StrEnum):
    ADMISSION_OUTCOME = "admission_outcome"
    ACADEMIC_RECORD = "academic_record"
    ACTIVITY = "activity"
    ACHIEVEMENT = "achievement"
    PROJECT = "project"
    RESEARCH_EXPERIENCE = "research_experience"


class ActivityCategory(StrEnum):
    RESEARCH = "Research"
    STEM = "STEM"
    PROGRAMMING = "Programming"
    OLYMPIADS = "Olympiads"
    ENTREPRENEURSHIP = "Entrepreneurship"
    LEADERSHIP = "Leadership"
    COMMUNITY_IMPACT = "Community Impact"
    ARTS = "Arts"
    SPORTS = "Sports"
    WORK_EXPERIENCE = "Work Experience"
    OTHER = "Other"


class ImportRunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ImportItemStatus(StrEnum):
    PENDING = "pending"
    IMPORTED = "imported"
    SKIPPED = "skipped"
    FAILED = "failed"


class ReviewQueueStatus(StrEnum):
    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_INFO = "needs_info"


class DuplicateCandidateStatus(StrEnum):
    OPEN = "open"
    MERGED = "merged"
    REJECTED = "rejected"
