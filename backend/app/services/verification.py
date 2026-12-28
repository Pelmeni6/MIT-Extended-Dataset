import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Claim, Evidence, Person, Source
from app.models.enums import EvidenceStatus, VerificationStatus
from app.schemas.verification import ClaimCreate, EvidenceCreate, EvidenceDecision
from app.services.audit import record_audit
from app.services.sources import SourceNotFoundError
from app.verification.policy import aggregate_verification_status


class ClaimNotFoundError(Exception):
    pass


class EvidenceNotFoundError(Exception):
    pass


class PersonNotFoundError(Exception):
    pass


def claim_snapshot(claim: Claim) -> dict[str, object]:
    return {
        "person_id": claim.person_id,
        "claim_type": claim.claim_type,
        "verification_status": claim.verification_status,
        "statement": claim.statement,
    }


def evidence_snapshot(evidence: Evidence) -> dict[str, object]:
    return {
        "claim_id": evidence.claim_id,
        "source_id": evidence.source_id,
        "evidence_class": evidence.evidence_class,
        "locator": evidence.locator,
        "excerpt": evidence.excerpt,
        "status": evidence.status,
        "verified_at": evidence.verified_at,
    }


def create_claim(
    session: Session,
    payload: ClaimCreate,
    *,
    actor: str,
) -> Claim:
    person = session.get(Person, payload.person_id)
    if person is None:
        raise PersonNotFoundError("Person not found")
    claim = Claim(
        person_id=payload.person_id,
        claim_type=payload.claim_type,
        statement=payload.statement,
        verification_status=VerificationStatus.UNCONFIRMED,
    )
    session.add(claim)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="claim.created",
        entity_type="claim",
        entity_id=claim.id,
        before=None,
        after=claim_snapshot(claim),
    )
    session.commit()
    session.refresh(claim)
    return claim


def get_claim(session: Session, claim_id: uuid.UUID) -> Claim:
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise ClaimNotFoundError("Claim not found")
    return claim


def list_claims(
    session: Session,
    *,
    limit: int,
    offset: int,
    person_id: uuid.UUID | None = None,
    verification_status: VerificationStatus | None = None,
    claim_type: str | None = None,
) -> tuple[list[Claim], int]:
    conditions = []
    if person_id is not None:
        conditions.append(Claim.person_id == person_id)
    if verification_status is not None:
        conditions.append(Claim.verification_status == verification_status)
    if claim_type is not None:
        conditions.append(Claim.claim_type == claim_type)
    count_statement = select(func.count()).select_from(Claim)
    items_statement = select(Claim)
    if conditions:
        count_statement = count_statement.where(*conditions)
        items_statement = items_statement.where(*conditions)
    total = session.scalar(count_statement) or 0
    items = list(
        session.scalars(
            items_statement.order_by(Claim.created_at.desc(), Claim.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total


def list_claim_evidence(
    session: Session,
    claim_id: uuid.UUID,
) -> list[tuple[Evidence, Source]]:
    get_claim(session, claim_id)
    rows = session.execute(
        select(Evidence, Source)
        .join(Source, Evidence.source_id == Source.id)
        .where(Evidence.claim_id == claim_id)
        .order_by(Evidence.created_at.asc(), Evidence.id.asc())
    )
    return [(row[0], row[1]) for row in rows]


def add_evidence(
    session: Session,
    claim_id: uuid.UUID,
    payload: EvidenceCreate,
    *,
    actor: str,
) -> Evidence:
    get_claim(session, claim_id)
    source = session.get(Source, payload.source_id)
    if source is None:
        raise SourceNotFoundError("Source not found")
    evidence = Evidence(
        claim_id=claim_id,
        source_id=payload.source_id,
        evidence_class=payload.evidence_class.value,
        locator=payload.locator,
        excerpt=payload.excerpt,
        status=EvidenceStatus.PENDING,
        verified_at=None,
    )
    session.add(evidence)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="evidence.created",
        entity_type="evidence",
        entity_id=evidence.id,
        before=None,
        after=evidence_snapshot(evidence),
    )
    session.commit()
    session.refresh(evidence)
    return evidence


def decide_evidence(
    session: Session,
    evidence_id: uuid.UUID,
    payload: EvidenceDecision,
    *,
    actor: str,
) -> tuple[Evidence, Claim, Source]:
    evidence = session.get(Evidence, evidence_id)
    if evidence is None:
        raise EvidenceNotFoundError("Evidence not found")
    claim = session.get(Claim, evidence.claim_id, with_for_update=True)
    if claim is None:
        raise ClaimNotFoundError("Claim not found")
    source = session.get(Source, evidence.source_id)
    if source is None:
        raise SourceNotFoundError("Source not found")
    before_evidence = evidence_snapshot(evidence)
    before_claim_status = claim.verification_status
    if payload.decision == "accept":
        evidence.status = EvidenceStatus.ACCEPTED
        evidence.verified_at = datetime.now(UTC)
        action = "evidence.accepted"
    else:
        evidence.status = EvidenceStatus.REJECTED
        evidence.verified_at = None
        action = "evidence.rejected"
    evidence.reviewer_notes = payload.reviewer_notes
    session.flush()
    rows = session.execute(
        select(Evidence, Source)
        .join(Source, Evidence.source_id == Source.id)
        .where(Evidence.claim_id == claim.id)
    )
    new_status = aggregate_verification_status([(row[0], row[1]) for row in rows])
    status_changed = new_status != claim.verification_status
    if status_changed:
        claim.verification_status = new_status
        session.flush()
    record_audit(
        session,
        actor=actor,
        action=action,
        entity_type="evidence",
        entity_id=evidence.id,
        before=before_evidence,
        after={
            **evidence_snapshot(evidence),
            "decision": payload.decision,
        },
    )
    if status_changed:
        record_audit(
            session,
            actor=actor,
            action="claim.verification_status_changed",
            entity_type="claim",
            entity_id=claim.id,
            before={"verification_status": before_claim_status},
            after={"verification_status": new_status},
        )
    session.commit()
    session.refresh(evidence)
    session.refresh(claim)
    return evidence, claim, source
