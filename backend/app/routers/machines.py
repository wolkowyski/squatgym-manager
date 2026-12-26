"""Machines and equipment: inventory, incidents and maintenance (RU7, RU15)."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import now
from ..deps import DB, conflict, get_or_404, require
from ..models import Branch, Incident, Machine, MachineStatus, Maintenance, Role, User
from ..schemas import (IncidentIn, IncidentOut, IncidentResolve, MachineDetail, MachineIn, MachineOut, MachineUpdate,
                       MaintenanceIn, MaintenanceOut)
from ..services.notifications import notify

router = APIRouter(tags=['máquinas'])
Reader = Annotated[User, Depends(require('machines.read'))]
Writer = Annotated[User, Depends(require('machines.write'))]
FIELDS = ['code', 'kind', 'brand', 'model', 'branch_id', 'location', 'purchased_on', 'warranty_until',
          'next_service_on', 'status', 'technical_notes']


def incident_out(i: Incident) -> IncidentOut:
    return IncidentOut(id=i.id, machine_id=i.machine_id, machine=f'{i.machine.code} · {i.machine.kind}',
                       branch=i.machine.branch.name, reported_at=i.reported_at, reported_by=i.reported_by.full_name,
                       description=i.description, resolved=i.resolved, resolved_at=i.resolved_at,
                       resolution=i.resolution)


def _machines_out(db, machines: list[Machine]) -> list[MachineOut]:
    count = dict(db.execute(select(Incident.machine_id, func.count()).where(
        Incident.machine_id.in_([m.id for m in machines]), Incident.resolved.is_(False))
        .group_by(Incident.machine_id)).all())
    return [MachineOut.model_validate(m).model_copy(update={'open_incidents': count.get(m.id, 0)}) for m in machines]


@router.get('/machines', response_model=list[MachineOut])
def list_machines(db: DB, _: Reader, branch_id: int | None = None, status: MachineStatus | None = None):
    query = select(Machine).options(selectinload(Machine.branch))
    if branch_id:
        query = query.where(Machine.branch_id == branch_id)
    if status:
        query = query.where(Machine.status == status)
    return _machines_out(db, list(db.scalars(query.order_by(Machine.branch_id, Machine.code))))


@router.post('/machines', response_model=MachineOut, status_code=201)
def create_machine(body: MachineIn, db: DB, user: Writer):
    """RSW 7.1.1."""
    if db.scalar(select(Machine.id).where(Machine.code == body.code)):
        raise conflict(f'Ya existe una máquina con el código {body.code}')
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
    machine = Machine(**body.model_dump())
    db.add(machine)
    db.flush()
    audit.record(db, user, 'create', 'machine', machine.id, audit.snapshot(machine, FIELDS))
    db.commit()
    db.refresh(machine)
    return _machines_out(db, [machine])[0]


@router.patch('/machines/{machine_id}', response_model=MachineOut)
def update_machine(machine_id: int, body: MachineUpdate, db: DB, user: Writer):
    """RSW 7.1.4: technical notes, status and data of the machine."""
    machine = get_or_404(db, Machine, machine_id, 'la máquina')
    before = audit.snapshot(machine, FIELDS)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(machine, key, value)
    audit.record(db, user, 'update', 'machine', machine.id, audit.diff(before, audit.snapshot(machine, FIELDS)))
    db.commit()
    return _machines_out(db, [machine])[0]


@router.get('/machines/{machine_id}', response_model=MachineDetail)
def machine_detail(machine_id: int, db: DB, _: Reader):
    """RSW 7.1.5: maintenance and incident history."""
    machine = get_or_404(db, Machine, machine_id, 'la máquina')
    incidents = db.scalars(select(Incident).options(selectinload(Incident.reported_by))
                           .where(Incident.machine_id == machine_id)
                           .order_by(Incident.reported_at.desc()))
    maintenances = db.scalars(select(Maintenance).where(Maintenance.machine_id == machine_id)
                              .order_by(Maintenance.done_on.desc()))
    return MachineDetail(machine=_machines_out(db, [machine])[0], incidents=[incident_out(i) for i in incidents],
                         maintenances=[MaintenanceOut.model_validate(m) for m in maintenances])


@router.get('/incidents', response_model=list[IncidentOut])
def list_incidents(db: DB, _: Reader, branch_id: int | None = None, resolved: bool | None = None):
    """RSW 15.1.3: incidents in the gym room."""
    query = select(Incident).join(Machine).options(selectinload(Incident.machine).selectinload(Machine.branch),
                                                   selectinload(Incident.reported_by))
    if branch_id:
        query = query.where(Machine.branch_id == branch_id)
    if resolved is not None:
        query = query.where(Incident.resolved.is_(resolved))
    return [incident_out(i) for i in db.scalars(query.order_by(Incident.reported_at.desc()))]


@router.post('/incidents', response_model=IncidentOut, status_code=201)
def report_incident(body: IncidentIn, db: DB, user: Annotated[User, Depends(require('incidents.write'))]):
    """RSW 7.1.2 / RSW 15.1.3: an advisor or the maintenance staff reports a problem."""
    machine = get_or_404(db, Machine, body.machine_id, 'la máquina')
    incident = Incident(machine_id=machine.id, reported_at=now(), reported_by_id=user.id,
                        description=body.description)
    if body.out_of_service:
        machine.status = MachineStatus.OUT_OF_SERVICE
    db.add(incident)
    db.flush()
    notify(db, 'incident', f'Incidencia en {machine.code} ({machine.kind})', body=body.description,
           link=f'/maquinas/{machine.id}',
           roles=[Role.BRANCH_MANAGER.value, Role.MAINTENANCE.value, Role.MANAGER.value],
           branch_id=machine.branch_id)
    audit.record(db, user, 'create', 'incident', incident.id, {'machine_id': machine.id, **body.model_dump()})
    db.commit()
    db.refresh(incident)
    return incident_out(incident)


@router.post('/incidents/{incident_id}/resolve', response_model=IncidentOut)
def resolve_incident(incident_id: int, body: IncidentResolve, db: DB, user: Writer):
    incident = get_or_404(db, Incident, incident_id, 'la incidencia')
    if incident.resolved:
        raise conflict('La incidencia ya estaba resuelta')
    incident.resolved, incident.resolved_at, incident.resolution = True, now(), body.resolution
    machine = incident.machine
    still_open = db.scalar(select(func.count(Incident.id)).where(Incident.machine_id == machine.id,
                                                                 Incident.resolved.is_(False),
                                                                 Incident.id != incident.id))
    if not still_open and machine.status != MachineStatus.OPERATIONAL:
        machine.status = MachineStatus.OPERATIONAL
    audit.record(db, user, 'resolve', 'incident', incident.id, {'resolution': body.resolution})
    db.commit()
    return incident_out(incident)


@router.post('/maintenances', response_model=MaintenanceOut, status_code=201)
def register_maintenance(body: MaintenanceIn, db: DB, user: Writer):
    """RSW 7.1.2: service or repair; updates the next service date."""
    machine = get_or_404(db, Machine, body.machine_id, 'la máquina')
    maintenance = Maintenance(**body.model_dump(exclude={'next_service_on'}), registered_by_id=user.id)
    if body.next_service_on:
        machine.next_service_on = body.next_service_on
    db.add(maintenance)
    db.flush()
    audit.record(db, user, 'create', 'maintenance', maintenance.id, body.model_dump())
    db.commit()
    return maintenance
