import uuid
from datetime import UTC, datetime

from app.models import Evidence, Source, VerificationStatus
from app.models.enums import EvidenceStatus
from app.verification.policy import (
    EvidenceClass,
    aggregate_verification_status,
    sources_are_independent,
)

SOURCE_A_URL = "https://official.example.test/admissions-profile"
SOURCE_B_URL = "https://independent.example.test/report"
SOURCE_C_URL = "https://other.example.test/article"


def make_source(
    url: str = SOURCE_A_URL,
    *,
    publisher: str | None = "SYNTHETIC TEST PUBLISHER A",
    content_hash: str | None = None,
) -> Source:
    return Source(
        id=uuid.uuid4(),
        url=url,
        title="SYNTHETIC TEST SOURCE",
        publisher=publisher,
        content_hash=content_hash,
    )


def make_evidence(
    source: Source,
    *,
    evidence_class: str | None = EvidenceClass.OFFICIAL,
    status: EvidenceStatus = EvidenceStatus.ACCEPTED,
) -> tuple[Evidence, Source]:
    evidence = Evidence(
        id=uuid.uuid4(),
        claim_id=uuid.uuid4(),
        source_id=source.id,
        evidence_class=evidence_class,
        status=status,
        verified_at=datetime.now(UTC) if status == EvidenceStatus.ACCEPTED else None,
    )
    return evidence, source


def test_sources_are_independent_by_publisher_content_and_url() -> None:
    first = make_source(content_hash="a" * 64)
    same_id = Source(id=first.id, url="https://another.example.test/x", publisher="OTHER")
    same_content = make_source(content_hash="a" * 64)
    same_url_different_publisher = make_source(publisher="OTHER PUBLISHER")
    same_publisher = make_source(SOURCE_B_URL)
    independent = make_source(
        SOURCE_B_URL,
        publisher="SYNTHETIC TEST PUBLISHER B",
        content_hash="b" * 64,
    )

    assert not sources_are_independent(first, same_id)
    assert not sources_are_independent(first, same_content)
    assert not sources_are_independent(first, same_url_different_publisher)
    assert not sources_are_independent(first, same_publisher)
    assert sources_are_independent(first, independent)
    assert sources_are_independent(
        make_source(SOURCE_A_URL, publisher=None),
        make_source(SOURCE_B_URL, publisher=None),
    )
    assert not sources_are_independent(
        make_source("https://same.example.test/a", publisher=None),
        make_source("https://same.example.test/b", publisher=None),
    )


def test_trailing_slash_and_fragment_do_not_create_independence() -> None:
    first = make_source("https://news.example.test/story", publisher="PUBLISHER A")
    second = make_source(
        "https://news.example.test/story/#section",
        publisher="PUBLISHER B",
    )

    assert not sources_are_independent(first, second)


def test_no_accepted_evidence_is_unconfirmed() -> None:
    source = make_source()

    assert (
        aggregate_verification_status(
            [
                make_evidence(source, status=EvidenceStatus.PENDING),
                make_evidence(source, status=EvidenceStatus.REJECTED),
            ]
        )
        == VerificationStatus.UNCONFIRMED
    )
    assert aggregate_verification_status([]) == VerificationStatus.UNCONFIRMED


def test_accepted_official_evidence_is_verified() -> None:
    source = make_source()

    assert (
        aggregate_verification_status([make_evidence(source, evidence_class="official")])
        == VerificationStatus.VERIFIED
    )


def test_accepted_self_reported_evidence_is_self_reported() -> None:
    source = make_source(publisher="SYNTHETIC TEST AUTHOR")

    assert (
        aggregate_verification_status(
            [make_evidence(source, evidence_class=EvidenceClass.SELF_REPORTED)]
        )
        == VerificationStatus.SELF_REPORTED
    )


def test_accepted_derivative_or_single_independent_evidence_is_unconfirmed() -> None:
    source = make_source(publisher="SYNTHETIC TEST PUBLISHER A")

    assert (
        aggregate_verification_status(
            [make_evidence(source, evidence_class=EvidenceClass.DERIVATIVE)]
        )
        == VerificationStatus.UNCONFIRMED
    )
    assert (
        aggregate_verification_status(
            [make_evidence(source, evidence_class=EvidenceClass.INDEPENDENT)]
        )
        == VerificationStatus.UNCONFIRMED
    )


def test_unclassified_accepted_evidence_does_not_verify() -> None:
    source = make_source()

    assert (
        aggregate_verification_status([make_evidence(source, evidence_class=None)])
        == VerificationStatus.UNCONFIRMED
    )
    assert (
        aggregate_verification_status([make_evidence(source, evidence_class="unknown")])
        == VerificationStatus.UNCONFIRMED
    )


def test_two_independent_accepted_sources_verify() -> None:
    first = make_source(
        SOURCE_A_URL,
        publisher="SYNTHETIC TEST PUBLISHER A",
        content_hash="a" * 64,
    )
    second = make_source(
        SOURCE_B_URL,
        publisher="SYNTHETIC TEST PUBLISHER B",
        content_hash="b" * 64,
    )

    assert (
        aggregate_verification_status(
            [
                make_evidence(first, evidence_class=EvidenceClass.INDEPENDENT),
                make_evidence(second, evidence_class=EvidenceClass.INDEPENDENT),
            ]
        )
        == VerificationStatus.VERIFIED
    )


def test_non_independent_sources_do_not_reach_verified() -> None:
    first = make_source(
        SOURCE_A_URL,
        publisher="SYNTHETIC TEST PUBLISHER A",
        content_hash="a" * 64,
    )
    same_content = make_source(
        SOURCE_B_URL,
        publisher="SYNTHETIC TEST PUBLISHER B",
        content_hash="a" * 64,
    )
    same_publisher = make_source(
        SOURCE_C_URL,
        publisher="SYNTHETIC TEST PUBLISHER A",
        content_hash="c" * 64,
    )

    assert (
        aggregate_verification_status(
            [
                make_evidence(first, evidence_class=EvidenceClass.INDEPENDENT),
                make_evidence(same_content, evidence_class=EvidenceClass.INDEPENDENT),
                make_evidence(same_publisher, evidence_class=EvidenceClass.INDEPENDENT),
            ]
        )
        == VerificationStatus.UNCONFIRMED
    )


def test_self_reported_without_independent_confirmation_stays_self_reported() -> None:
    self_source = make_source(
        "https://self.example.test/post",
        publisher="SYNTHETIC TEST AUTHOR",
    )
    rejected_official = make_source()
    single_independent = make_source(SOURCE_B_URL, publisher="PUBLISHER B")

    assert (
        aggregate_verification_status(
            [
                make_evidence(
                    self_source,
                    evidence_class=EvidenceClass.SELF_REPORTED,
                    status=EvidenceStatus.ACCEPTED,
                ),
                make_evidence(
                    rejected_official,
                    evidence_class=EvidenceClass.OFFICIAL,
                    status=EvidenceStatus.REJECTED,
                ),
                make_evidence(
                    single_independent,
                    evidence_class=EvidenceClass.INDEPENDENT,
                    status=EvidenceStatus.ACCEPTED,
                ),
            ]
        )
        == VerificationStatus.SELF_REPORTED
    )


def test_three_sources_with_an_independent_pair_verify() -> None:
    first = make_source(SOURCE_A_URL, publisher="PUBLISHER A")
    duplicate = make_source(SOURCE_B_URL, publisher="PUBLISHER A")
    independent = make_source(SOURCE_C_URL, publisher="PUBLISHER C")

    assert (
        aggregate_verification_status(
            [
                make_evidence(first, evidence_class=EvidenceClass.INDEPENDENT),
                make_evidence(duplicate, evidence_class=EvidenceClass.INDEPENDENT),
                make_evidence(independent, evidence_class=EvidenceClass.INDEPENDENT),
            ]
        )
        == VerificationStatus.VERIFIED
    )
