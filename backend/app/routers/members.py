"""Members (RU1): registration, search, updates with history, status and documents."""
import secrets
import unicodedata
from datetime import date, timedelta
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import today
from ..deps import DB, CurrentUser, conflict, get_or_404, not_found, require
from ..models import Activity, AuditLog, Branch, CheckIn, Member, MemberDocument, MemberStatus, Role, User
from ..schemas import (AccessOut, AccountStateOut, ActivityIn, ActivityOut, AuditOut, BranchOut, DocumentOut,
                       FeeStatusOut, MemberCreate, MemberDetail, MemberListItem, MemberOut, MemberUpdate, Page,
                       PortalAccess, StatusChange, StatusHistoryOut)
from ..security import hash_password
from ..services import health
from ..services.access import AccessCheck, check_access
from ..services.account import Account
from ..services.fees import paid_periods, record_status_change

router = APIRouter(tags=['socios'])
Reader = Annotated[User, Depends(require('members.read'))]
Writer = Annotated[User, Depends(require('members.write'))]
ActivityWriter = Annotated[User, Depends(require('classes.write'))]
FIELDS = ['first_name', 'last_name', 'dni', 'birth_date', 'address', 'phone', 'email', 'activity_id', 'branch_id',
          'medical_certificate_until', 'notes']
MAX_DOCUMENT = 5 * 1024 * 1024
DOCUMENT_TYPES = {'application/pdf', 'image/jpeg', 'image/png'}

Filter = Literal['activos', 'bajas', 'morosos', 'por_vencer', 'sin_certificado', 'habilitados', 'bloqueados',
                 'ausentes']
ABSENT_DAYS = 30  # RSW 11.1.1 "inasistencias"


@router.get('/branches', response_model=list[BranchOut])
def branches(db: DB, _: CurrentUser):
    return db.scalars(select(Branch).order_by(Branch.id)).all()


@router.get('/activities', response_model=list[ActivityOut])
def activities(db: DB, _: Annotated[User, Depends(require('classes.read'))]):
    return db.scalars(select(Activity).order_by(Activity.name)).all()


def _name_is_free(db: Session, name: str, activity_id: int | None = None) -> None:
    same = func.lower(Activity.name) == name.lower()
    if db.scalar(select(Activity.id).where(same, Activity.id.is_distinct_from(activity_id))):
        raise conflict(f'Ya existe la actividad {name}')


@router.post('/activities', response_model=ActivityOut, status_code=201)
def create_activity(body: ActivityIn, db: DB, user: ActivityWriter):
    """"Catálogo de clases" of the prototype: what the gym offers and how much it costs."""
    _name_is_free(db, body.name)
    activity = Activity(**body.model_dump())
    db.add(activity)
    db.flush()
    audit.record(db, user, 'create', 'activity', activity.id, body.model_dump())
    db.commit()
    return activity


@router.put('/activities/{activity_id}', response_model=ActivityOut)
def update_activity(activity_id: int, body: ActivityIn, db: DB, user: ActivityWriter):
    """A new fee counts from now on, also for the months that are owed; the payments keep what was charged."""
    activity = get_or_404(db, Activity, activity_id, 'la actividad')
    _name_is_free(db, body.name, activity.id)
    before = audit.snapshot(activity, body.model_fields_set)
    for key, value in body.model_dump().items():
        setattr(activity, key, value)
    audit.record(db, user, 'update', 'activity', activity.id,
                 audit.diff(before, audit.snapshot(activity, body.model_fields_set)))
    db.commit()
    return activity


def _plain(text: str) -> str:
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()


def _load(db: Session, member_id: int) -> Member:
    member = db.scalar(select(Member).where(Member.id == member_id)
                       .options(selectinload(Member.status_history), selectinload(Member.activity),
                                selectinload(Member.branch)))
    if member is None:
        raise not_found('el socio')
    return member


def detail(db: Session, member: Member) -> MemberDetail:
    account = Account(member, paid_periods(db, [member.id])[member.id], today())
    fees = account.fees
    declaration = health.latest(db, member.id)
    access = check_access(member, account, today(), health.local_day(declaration.submitted_at) if declaration else None)
    documents = db.scalars(select(MemberDocument).where(MemberDocument.member_id == member.id)
                           .order_by(MemberDocument.uploaded_at.desc()))
    return MemberDetail(
        member=MemberOut.model_validate(member), fees=FeeStatusOut(**fees.__dict__),
        account_state=AccountStateOut(**account.summary()), months=account.months(),
        access=AccessOut(**access.__dict__),
        portal_username=db.scalar(select(User.username).where(User.member_id == member.id)),
        health_declaration=health.declaration_out(declaration, today()) if declaration else None,
        status_history=[StatusHistoryOut.model_validate(c) for c in member.status_history],
        documents=[DocumentOut.model_validate(d) for d in documents])


def _found(db: Session, q: str, conditions: list) -> list[int]:
    """Ids of the members, by surname. Compared here and not in SQL so accents do not count: "alvarez" finds Álvarez,
    in any order ("Ana Paz" or "Paz Ana"), and both sort together."""
    q = _plain(q.strip())
    rows = []
    for id_, first, last, dni in db.execute(select(Member.id, Member.first_name, Member.last_name, Member.dni)
                                            .where(*conditions)):
        first, last = _plain(first), _plain(last)
        if q in dni or q in f'{first} {last} {first}':
            rows.append((last, first, id_))
    return [id_ for *_, id_ in sorted(rows)]


def _last_visits(db: Session, member_ids: list[int]) -> dict[int, date]:
    last = select(CheckIn.member_id, func.max(func.date(CheckIn.at))).where(
        CheckIn.member_id.in_(member_ids), CheckIn.allowed)
    return dict(db.execute(last.group_by(CheckIn.member_id)).all())


def _matches(estado: Filter, account: Account, access: AccessCheck, last_visit: date | None) -> bool:
    """The filters that depend on the payments, the certificate and the entries."""
    if estado == 'ausentes':
        since = last_visit or account.member.joined_on
        return since < account.today - timedelta(days=ABSENT_DAYS)
    if estado == 'morosos':
        return bool(account.fees.overdue)
    if estado == 'por_vencer':
        return account.fees.due_soon and not account.fees.overdue
    if estado == 'sin_certificado':  # missing, expired or about to expire
        return any('certificado' in notice.lower() for notice in [*access.blocks, *access.warnings])
    return access.allowed == (estado == 'habilitados')


@router.get('/members', response_model=Page[MemberListItem])
def list_members(db: DB, user: Reader, q: str | None = None, branch_id: int | None = None,
                 activity_id: int | None = None, estado: Filter | None = None,
                 limit: Annotated[int, Query(ge=1, le=200)] = 50, offset: Annotated[int, Query(ge=0)] = 0):
    conditions = []
    if branch_id:
        conditions.append(Member.branch_id == branch_id)
    if activity_id:
        conditions.append(Member.activity_id == activity_id)
    if estado:
        conditions.append(Member.status == (MemberStatus.INACTIVE if estado == 'bajas' else MemberStatus.ACTIVE))
    ids = _found(db, q or '', conditions)
    if q:
        # RSW 1.1.4: historial de búsquedas.
        audit.record(db, user, 'search', 'member', None, {'q': q, 'branch_id': branch_id})
        db.commit()

    # The accounts are worked out only for the page, unless the filter needs all of them.
    by_account = estado not in (None, 'activos', 'bajas')
    page = ids if by_account else ids[offset:offset + limit]
    # A long list of ids is slower than the conditions they came from.
    wanted = conditions if by_account and not q else [Member.id.in_(page)]
    members = {m.id: m for m in db.scalars(select(Member).where(*wanted).options(
        selectinload(Member.status_history), selectinload(Member.activity), selectinload(Member.branch)))}
    paid = paid_periods(db, page)
    declared = health.latest_dates(db, page)
    visits = _last_visits(db, page)
    rows, day = [], today()
    for id_ in page:
        m = members[id_]
        account = Account(m, paid[m.id], day)
        access = check_access(m, account, day, declared.get(m.id))
        if by_account and not _matches(estado, account, access, visits.get(id_)):
            continue
        rows.append(MemberListItem(
            id=m.id, first_name=m.first_name, last_name=m.last_name, dni=m.dni, activity=m.activity.name,
            branch=m.branch.name, status=m.status, fee_up_to_date=account.fees.up_to_date, debt=account.fees.debt,
            account_state=account.state.name, medical_certificate_until=m.medical_certificate_until,
            access=AccessOut(**access.__dict__), last_visit=visits.get(id_)))
    if by_account:
        return Page[MemberListItem](total=len(rows), items=rows[offset:offset + limit])
    return Page[MemberListItem](total=len(ids), items=rows)


@router.get('/members/{member_id}', response_model=MemberDetail)
def get_member(member_id: int, db: DB, _: Reader):
    return detail(db, _load(db, member_id))


@router.post('/members', response_model=MemberDetail, status_code=201)
def create_member(body: MemberCreate, db: DB, user: Writer):
    """RSW 1.1.1 and RSW 1.1.2: required fields and no duplicated DNI."""
    if db.scalar(select(Member.id).where(Member.dni == body.dni)):
        raise conflict(f'Ya existe un socio con DNI {body.dni}')
    get_or_404(db, Activity, body.activity_id, 'la actividad')
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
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
    get_or_404(db, Member, member_id, 'el socio')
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


def _document(db: Session, member_id: int, doc_id: int) -> MemberDocument:
    doc = db.get(MemberDocument, doc_id)
    if doc is None or doc.member_id != member_id:
        raise not_found('el documento')
    return doc


@router.get('/members/{member_id}/documents/{doc_id}')
def download_document(member_id: int, doc_id: int, db: DB, _: Reader):
    doc = _document(db, member_id, doc_id)
    # The type is the one declared when it was uploaded: nosniff keeps the browser from guessing another.
    return Response(doc.content, media_type=doc.content_type, headers={
        'Content-Disposition': f"inline; filename*=UTF-8''{quote(doc.filename)}", 'X-Content-Type-Options': 'nosniff'})


@router.delete('/members/{member_id}/documents/{doc_id}', status_code=204)
def delete_document(member_id: int, doc_id: int, db: DB, user: Writer):
    doc = _document(db, member_id, doc_id)
    audit.record(db, user, 'delete', 'member_document', member_id, {'document_id': doc.id, 'filename': doc.filename})
    db.delete(doc)
    db.commit()


@router.post('/members/{member_id}/portal-access', response_model=PortalAccess)
def grant_portal_access(member_id: int, db: DB, user: Writer):
    """2026 design: the member (actor Alumno) logs in to see the account and pay online.
    The username is the DNI; the temporary password must be changed at the first login.
    Calling it again resets the password."""
    member = get_or_404(db, Member, member_id, 'el socio')
    temporary = secrets.token_urlsafe(9)
    account = db.scalar(select(User).where(User.member_id == member.id))
    if account is None:
        if db.scalar(select(User.id).where(User.username == member.dni)):
            raise conflict(f'Ya existe un usuario {member.dni}')
        account = User(username=member.dni, full_name=f'{member.first_name} {member.last_name}', role=Role.MEMBER,
                       member_id=member.id, branch_id=member.branch_id, password_hash='')
        db.add(account)
    account.password_hash = hash_password(temporary)
    account.must_change_password = True
    account.is_active = True
    db.flush()
    audit.record(db, user, 'portal_access', 'member', member.id, {'username': account.username})
    db.commit()
    return PortalAccess(username=account.username, temporary_password=temporary)
