"""Reports and the management dashboard (RU8, RU13): filters, CSV and PDF export, history."""
import csv
import io
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..db import today
from ..deps import DB, get_or_404, require
from ..models import Branch, GeneratedReport, User
from ..permissions import can
from ..services import dashboard as dashboards, pdf
from ..services.reports import REPORTS, Filters, Report, build

router = APIRouter(prefix='/reports', tags=['informes'])
Reader = Annotated[User, Depends(require('reports.read'))]
Kind = Literal['attendance', 'payments', 'debtors', 'sales', 'purchase_trends', 'transfers', 'classes', 'machines',
               'staff', 'sales_by_branch', 'monthly_classes']


def filters(user: Reader, since: date | None = None, until: date | None = None, branch_id: int | None = None,
            activity_id: int | None = None) -> Filters:
    """The last 30 days if there are no dates. A branch manager sees their own branch; management can choose or see
    all (RSW 13.1.3)."""
    until = until or today()
    if not can(user.role, 'dashboard.all_branches') and user.branch_id:
        branch_id = user.branch_id
    return Filters(since or until - timedelta(days=29), until, branch_id, activity_id)


Period = Annotated[Filters, Depends(filters)]


@router.get('/dashboard', response_model=dashboards.Dashboard)
def dashboard(db: DB, f: Period):
    """RSW 13.1.1 / 13.1.3: consolidated indicators, comparing branches and periods."""
    return dashboards.build(db, f)


@router.get('/history', response_model=list[dict])
def history(db: DB, _: Reader, limit: Annotated[int, Query(le=200)] = 50):
    """RI 8.1.2: reports generated, by whom and with which filters."""
    rows = db.scalars(select(GeneratedReport).options(selectinload(GeneratedReport.user))
                      .order_by(GeneratedReport.at.desc()).limit(limit))
    return [{'id': r.id, 'at': r.at, 'kind': r.kind, 'title': REPORTS[r.kind][0], 'params': r.params,
             'format': r.format, 'user': r.user.full_name} for r in rows]


def _csv(report: Report) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=';')  # ';' so Excel in Spanish opens it in columns
    writer.writerow(report.columns)
    writer.writerows(report.rows)
    if report.totals:
        writer.writerow(report.totals)
    return buffer.getvalue().encode('utf-8-sig')


@router.get('/{kind}', response_model=Report)
def report(kind: Kind, db: DB, user: Reader, f: Period, format: Literal['json', 'csv', 'pdf'] = 'json'):
    """RSW 8.1.1–8.1.3: reports filtered by dates, branch and activity, exported to CSV (Excel) or PDF."""
    branch = get_or_404(db, Branch, f.branch_id, 'la sucursal').name if f.branch_id else 'todas las sucursales'
    result = build(db, kind, f, branch)
    db.add(GeneratedReport(kind=kind, format=format, user_id=user.id, params={
        'since': f.since.isoformat(), 'until': f.until.isoformat(), 'branch_id': f.branch_id,
        'activity_id': f.activity_id}))
    db.commit()
    if format == 'json':
        return result
    if format == 'csv':
        content, media_type = _csv(result), 'text/csv; charset=utf-8'
    else:
        content, media_type = pdf.table(result.title, result.subtitle, result.columns, result.rows, result.totals,
                                        result.emphasis), 'application/pdf'
    filename = f'{kind}-{f.since:%Y%m%d}-{f.until:%Y%m%d}.{format}'
    return Response(content, media_type=media_type,
                    headers={'Content-Disposition': f'attachment; filename="{filename}"'})
