"""Members (RU1): registration, search, updates with history, status and documents."""
import unicodedata
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import today
from ..deps import DB, conflict, get_or_404, require
from ..models import Activity, AuditLog, Branch, Member, MemberDocument, MemberStatus, User
from ..schemas import (AccessOut, ActivityOut, AuditOut, BranchOut, DocumentOut, FeeStatusOut, MemberCreate, MemberDetail,
                       MemberListItem, MemberOut, MemberUpdate, Page, StatusChange, StatusHistoryOut)
from ..services.access import check_access
from ..services.fees import fee_status, paid_periods, record_status_change

router = APIRouter(tags=['socios'])
Reader = Annotated[User, Depends(require('members.read'))]
Writer = Annotated[User, Depends(require('members.write'))]
FIELDS = ['first_name', 'last_name', 'dni', 'birth_date', 'address', 'phone', 'email', 'activity_id', 'branch_id',
          'medical_certificate_until', 'notes']
MAX_DOCUMENT = 5 * 1024 * 1024
DOCUMENT_TYPES = {'application/pdf', 'image/jpeg', 'image/png'}

Filter = Literal['activos', 'bajas', 'morosos', 'por_vencer', 'sin_certificado', 'habilitados', 'bloqueados']


@router.get('/branches', response_model=list[BranchOut])
def branches(db: DB, _: Annotated[User, Depends(require('classes.read'))]):
    return db.scalars(select(Branch).order_by(Branch.id)).all()


@router.get('/activities', response_model=list[ActivityOut])
def activities(db: DB, _: Annotated[User, Depends(require('classes.read'))]):
    return db.scalars(select(Activity).order_by(Activity.name)).all()


def _plain(text: str) -> str:
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()


def _load(db: Session, member_id: int) -> Member:
    member = db.scalar(select(Member).where(Member.id == member_id)
                       .options(selectinload(Member.status_history), selectinload(Member.activity),
                                selectinload(Member.branch)))
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Socio no encontrado')
    return member


def detail(db: Session, member: Member) -> MemberDetail:
    fees = fee_status(member, paid_periods(db, [member.id])[member.id], today())
    access = check_access(member, fees, today())
    documents = db.scalars(select(MemberDocument).where(MemberDocument.member_id == member.id)
                           .order_by(MemberDocument.uploaded_at.desc()))
    return MemberDetail(
        member=MemberOut.model_validate(member), fees=FeeStatusOut(**fees.__dict__),
        access=AccessOut(**access.__dict__),
        status_history=[StatusHistoryOut.model_validate(c) for c in member.status_history],
        documents=[DocumentOut.model_validate(d) for d in documents])


@router.get('/members', response_model=Page[MemberListItem])
def list_members(db: DB, user: Reader, q: str | None = None, branch_id: int | None = None,
                 activity_id: int | None = None, estado: Filter | None = None,
                 limit: Annotated[int, Query(le=200)] = 50, offset: int = 0):
    query = select(Member).options(selectinload(Member.status_history), selectinload(Member.activity),
                                   selectinload(Member.branch))
    if q:
        term = f'%{q.strip()}%'
        query = query.where(or_(Member.dni.like(term), Member.first_name.ilike(term), Member.last_name.ilike(term),
                                func.concat(Member.first_name, ' ', Member.last_name).ilike(term)))
        # RSW 1.1.4: historial de búsquedas.
        audit.record(db, user, 'search', 'member', None, {'q': q, 'branch_id': branch_id})
        db.commit()
    if branch_id:
        query = query.where(Member.branch_id == branch_id)
    if activity_id:
        query = query.where(Member.activity_id == activity_id)
    if estado == 'bajas':
        query = query.where(Member.status == MemberStatus.INACTIVE)
    elif estado:
        query = query.where(Member.status == MemberStatus.ACTIVE)
    # Sorted in Python so accented surnames (Álvarez) sort like the unaccented ones.
    members = sorted(db.scalars(query), key=lambda m: (_plain(m.last_name), _plain(m.first_name)))
    paid = paid_periods(db, [m.id for m in members]) if members else {}
    rows = []
    day = today()
    for m in members:
        fees = fee_status(m, paid[m.id], day)
        access = check_access(m, fees, day)
        cert_ok = m.medical_certificate_until is not None and m.medical_certificate_until >= day
        keep = {
            None: True, 'activos': True, 'bajas': True,
            'morosos': bool(fees.overdue), 'por_vencer': fees.due_soon and not fees.overdue,
            'sin_certificado': not cert_ok or any('certificado' in w for w in access.warnings),
            'habilitados': access.allowed, 'bloqueados': not access.allowed,
        }[estado]
        if keep:
            rows.append(MemberListItem(
                id=m.id, first_name=m.first_name, last_name=m.last_name, dni=m.dni, activity=m.activity.name,
                branch=m.branch.name, status=m.status, fee_up_to_date=fees.up_to_date, debt=fees.debt,
                medical_certificate_until=m.medical_certificate_until, access=AccessOut(**access.__dict__)))
    return Page[MemberListItem](total=len(rows), items=rows[offset:offset + limit])


@router.get('/members/{member_id}', response_model=MemberDetail)
def get_member(member_id: int, db: DB, _: Reader):
    return detail(db, _load(db, member_id))


@router.post('/members', response_model=MemberDetail, status_code=201)
def create_member(body: MemberCreate, db: DB, user: Writer):
    """RSW 1.1.1 and RSW 1.1.2: required fields and no duplicated DNI."""
    if db.scalar(select(Member.id).where(Member.dni == body.dni)):
        raise conflict(f'Ya existe un socio con DNI {body.dni}')
    get_or_404(db, Activity, body.activity_id, 'Actividad')
    get_or_404(db, Branch, body.branch_id, 'Sucursal')
    member = Member(**body.model_dump(exclude={'joined_on'}), joined_on=body.joined_on or today())
    db.add(member)
    record_status_change(db, member, MemberStatus.ACTIVE, member.joined_on, 'Alta')
    db.flush()
    audit.record(db, user, 'create', 'member', member.id, audit.snapshot(member, FIELDS))
    db.commit()
    return detail(db, _load(db, member.id))


@router.patch('/members/{member_id}', response_model=MemberDetail)
def update_member(member_id: int, body: MemberUpdate, db: DB, user: Writer):
    """RSW 1.1.3: every change is saved in the audit history."""
    member = _load(db, member_id)
    changes = body.model_dump(exclude_unset=True)
    if 'dni' in changes and changes['dni'] != member.dni and db.scalar(
            select(Member.id).where(Member.dni == changes['dni'])):
        raise conflict(f'Ya existe un socio con DNI {changes["dni"]}')
    before = audit.snapshot(member, FIELDS)
    for key, value in changes.items():
        setattr(member, key, value)
    after = audit.snapshot(member, FIELDS)
    if before != after:
        audit.record(db, user, 'update', 'member', member.id, audit.diff(before, after))
    db.commit()
    return detail(db, _load(db, member.id))


@router.post('/members/{member_id}/status', response_model=MemberDetail)
def change_status(member_id: int, body: StatusChange, db: DB, user: Writer):
    """Baja y reinscripción (RI 1.1.1: historial de inscripciones y bajas)."""
    member = _load(db, member_id)
    if member.status == body.status:
        raise conflict('El socio ya está en ese estado')
    record_status_change(db, member, body.status, today(), body.reason)
    audit.record(db, user, 'status', 'member', member.id, {'status': body.status, 'reason': body.reason})
    db.commit()
    db.expire(member)
    return detail(db, _load(db, member.id))


@router.get('/members/{member_id}/history', response_model=list[AuditOut])
def member_history(member_id: int, db: DB, _: Reader):
    """Audit trail of one member (who changed what)."""
    rows = db.scalars(select(AuditLog).where(AuditLog.entity.in_(['member', 'member_document']),
                                             AuditLog.entity_id == member_id).order_by(AuditLog.at.desc()))
    return [AuditOut(id=r.id, at=r.at, user=r.user.full_name if r.user else None, action=r.action, entity=r.entity,
                     entity_id=r.entity_id, detail=r.detail) for r in rows]


# ---- documents (RSW 1.1.6) --------------------------------------------------
@router.post('/members/{member_id}/documents', response_model=DocumentOut, status_code=201)
async def upload_document(member_id: int, db: DB, user: Writer, file: Annotated[UploadFile, File()],
                          kind: Annotated[Literal['certificate', 'authorization', 'other'], Form()] = 'other'):
    get_or_404(db, Member, member_id, 'Socio')
    if file.content_type not in DOCUMENT_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, 'Solo se aceptan PDF, JPG o PNG')
    content = await file.read(MAX_DOCUMENT + 1)
    if len(content) > MAX_DOCUMENT:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, 'El archivo supera los 5 MB')
    doc = MemberDocument(member_id=member_id, kind=kind, filename=file.filename or 'documento',
                         content_type=file.content_type, size=len(content), content=content, uploaded_by_id=user.id)
    db.add(doc)
    db.flush()
    audit.record(db, user, 'create', 'member_document', member_id, {'document_id': doc.id, 'filename': doc.filename})
    db.commit()
    return doc


@router.get('/members/{member_id}/documents/{doc_id}')
def download_document(member_id: int, doc_id: int, db: DB, _: Reader):
    doc = db.get(MemberDocument, doc_id)
    if doc is None or doc.member_id != member_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Documento no encontrado')
    return Response(doc.content, media_type=doc.content_type,
                    headers={'Content-Disposition': f'inline; filename="{doc.filename}"'})


@router.delete('/members/{member_id}/documents/{doc_id}', status_code=204)
def delete_document(member_id: int, doc_id: int, db: DB, user: Writer):
    doc = db.get(MemberDocument, doc_id)
    if doc is None or doc.member_id != member_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Documento no encontrado')
    audit.record(db, user, 'delete', 'member_document', member_id, {'document_id': doc.id, 'filename': doc.filename})
    db.delete(doc)
    db.commit()
