from collections.abc import Iterable
from enum import StrEnum
from urllib.parse import urlsplit

from app.models import Evidence, Source, VerificationStatus
from app.models.enums import EvidenceStatus


class EvidenceClass(StrEnum):
    OFFICIAL = "official"
    INDEPENDENT = "independent"
    SELF_REPORTED = "self_reported"
    DERIVATIVE = "derivative"


def _canonical_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    host = (parsed.hostname or "").lower()
    port = f":{parsed.port}" if parsed.port is not None else ""
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme.lower()}://{host}{port}{path}?{parsed.query}"


def _publisher_identity(source: Source) -> str:
    publisher = (source.publisher or "").strip().lower()
    if publisher:
        return publisher
    return (urlsplit(source.url).hostname or "").lower()


def sources_are_independent(first: Source, second: Source) -> bool:
    if first.id == second.id:
        return False
    if first.content_hash and second.content_hash and first.content_hash == second.content_hash:
        return False
    if _canonical_url(first.url) == _canonical_url(second.url):
        return False
    first_identity = _publisher_identity(first)
    second_identity = _publisher_identity(second)
    if not first_identity or not second_identity:
        return False
    return first_identity != second_identity


def _has_independent_pair(items: list[tuple[Evidence, Source]]) -> bool:
    if len(items) < 2:
        return False
    parents = list(range(len(items)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(first: int, second: int) -> None:
        first_root = find(first)
        second_root = find(second)
        if first_root != second_root:
            parents[second_root] = first_root

    for first_index, (_, first_source) in enumerate(items):
        for second_index in range(first_index + 1, len(items)):
            second_source = items[second_index][1]
            if not sources_are_independent(first_source, second_source):
                union(first_index, second_index)
    return len({find(index) for index in range(len(items))}) >= 2


def aggregate_verification_status(
    evidence_items: Iterable[tuple[Evidence, Source]],
) -> VerificationStatus:
    accepted = [
        (evidence, source)
        for evidence, source in evidence_items
        if evidence.status == EvidenceStatus.ACCEPTED
    ]
    if not accepted:
        return VerificationStatus.UNCONFIRMED
    if any(evidence.evidence_class == EvidenceClass.OFFICIAL for evidence, _ in accepted):
        return VerificationStatus.VERIFIED
    independent_items = [
        (evidence, source)
        for evidence, source in accepted
        if evidence.evidence_class == EvidenceClass.INDEPENDENT
    ]
    if _has_independent_pair(independent_items):
        return VerificationStatus.VERIFIED
    if any(evidence.evidence_class == EvidenceClass.SELF_REPORTED for evidence, _ in accepted):
        return VerificationStatus.SELF_REPORTED
    return VerificationStatus.UNCONFIRMED
