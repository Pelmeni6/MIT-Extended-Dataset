from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core.security import AdminIdentity
from app.models import Evidence, Source
from app.models.enums import ClaimType, VerificationStatus
from app.schemas.verification import (
    ClaimCreate,
    ClaimDetailRead,
    ClaimEvidenceRead,
    ClaimListResponse,
    ClaimRead,
    EvidenceCreate,
    EvidenceDecision,
    EvidenceDecisionResponse,
    EvidenceRead,
)
from app.services import verification as verification_service
from app.services.sources import SourceNotFoundError

router = APIRouter(prefix="/admin", tags=["admin"])

AdminDep = Annotated[AdminIdentity, Depends(require_admin)]
SessionDep = Annotated[Session, Depends(get_db)]


def _claim_evidence_read(evidence: Evidence, source: Source) -> ClaimEvidenceRead:
    return ClaimEvidenceRead(
        id=evidence.id,
        claim_id=evidence.claim_id,
        source_id=evidence.source_id,
        evidence_class=evidence.evidence_class,
        locator=evidence.locator,
        excerpt=evidence.excerpt,
        status=evidence.status,
        verified_at=evidence.verified_at,
        created_at=evidence.created_at,
        updated_at=evidence.updated_at,
        source_url=source.url,
        source_title=source.title,
        source_publisher=source.publisher,
        source_type=source.source_type,
        source_reliability_level=source.reliability_level,
    )


def _claim_detail(
    session: Session,
    claim_id: UUID,
) -> ClaimDetailRead:
    claim = verification_service.get_claim(session, claim_id)
    evidence_items = verification_service.list_claim_evidence(session, claim_id)
    base = ClaimRead.model_validate(claim)
    return ClaimDetailRead(
        **base.model_dump(),
        evidence=[_claim_evidence_read(evidence, source) for evidence, source in evidence_items],
    )


@router.post(
    "/claims",
    response_model=ClaimRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_claim(
    payload: ClaimCreate,
    admin: AdminDep,
    session: SessionDep,
) -> ClaimRead:
    try:
        claim = verification_service.create_claim(session, payload, actor=admin.subject)
    except verification_service.PersonNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Person not found",
        ) from exc
    return ClaimRead.model_validate(claim)


@router.get("/claims", response_model=ClaimListResponse)
def admin_list_claims(
    admin: AdminDep,
    session: SessionDep,
    person_id: UUID | None = None,
    verification_status: VerificationStatus | None = None,
    claim_type: ClaimType | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ClaimListResponse:
    items, total = verification_service.list_claims(
        session,
        limit=limit,
        offset=offset,
        person_id=person_id,
        verification_status=verification_status,
        claim_type=claim_type.value if claim_type is not None else None,
    )
    return ClaimListResponse(
        items=[ClaimRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/claims/{claim_id}", response_model=ClaimDetailRead)
def admin_get_claim(claim_id: UUID, admin: AdminDep, session: SessionDep) -> ClaimDetailRead:
    try:
        return _claim_detail(session, claim_id)
    except verification_service.ClaimNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Claim not found",
        ) from exc


@router.post(
    "/claims/{claim_id}/evidence",
    response_model=EvidenceRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_add_evidence(
    claim_id: UUID,
    payload: EvidenceCreate,
    admin: AdminDep,
    session: SessionDep,
) -> EvidenceRead:
    try:
        evidence = verification_service.add_evidence(
            session,
            claim_id,
            payload,
            actor=admin.subject,
        )
    except verification_service.ClaimNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Claim not found",
        ) from exc
    except SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    return EvidenceRead.model_validate(evidence)


@router.post(
    "/evidence/{evidence_id}/decision",
    response_model=EvidenceDecisionResponse,
)
def admin_decide_evidence(
    evidence_id: UUID,
    payload: EvidenceDecision,
    admin: AdminDep,
    session: SessionDep,
) -> EvidenceDecisionResponse:
    try:
        evidence, claim, source = verification_service.decide_evidence(
            session,
            evidence_id,
            payload,
            actor=admin.subject,
        )
    except verification_service.EvidenceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence not found",
        ) from exc
    except verification_service.ClaimNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Claim not found",
        ) from exc
    except SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    return EvidenceDecisionResponse(
        evidence=EvidenceRead.model_validate(evidence),
        claim=ClaimRead.model_validate(claim),
    )
