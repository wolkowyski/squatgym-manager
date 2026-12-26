"""Unit tests of the fee rules (RU3, RSW 2.1.2) and of the entry check (RSW 2.1.3)."""
from datetime import date
from decimal import Decimal

from app.models import Activity, Member, MemberStatus, MemberStatusChange
from app.services.access import check_access
from app.services.account import Account
from app.services.fees import fee_status, last_months


def member(joined=date(2026, 1, 15), cert=date(2027, 1, 1), history=None) -> Member:
    m = Member(first_name='Ana', last_name='Pérez', dni='30111222', joined_on=joined, status=MemberStatus.ACTIVE,
               medical_certificate_until=cert, phone='362', email='a@example.com', birth_date=date(1990, 1, 1))
    m.activity = Activity(name='Musculación', kind='gym', monthly_fee=Decimal('28000'))
    m.status_history = history or [MemberStatusChange(status=MemberStatus.ACTIVE, at=joined)]
    return m


def months(*pairs):
    return {date(y, m, 1) for y, m in pairs}


def test_up_to_date_when_every_month_is_paid():
    fs = fee_status(member(), months((2026, 1), (2026, 2), (2026, 3)), date(2026, 3, 20))
    assert fs.up_to_date and fs.overdue == [] and fs.debt == 0
    assert fs.paid_until == date(2026, 3, 1)


def test_current_month_is_not_overdue_before_the_due_day():
    fs = fee_status(member(), months((2026, 1), (2026, 2)), date(2026, 3, 5))
    assert fs.up_to_date
    assert fs.pending == [date(2026, 3, 1)]
    assert fs.due_soon  # due on the 10th, within the 7-day warning


def test_the_last_months_one_by_one():
    m, paid, day = member(joined=date(2025, 11, 20)), months((2025, 11), (2025, 12), (2026, 1)), date(2026, 3, 5)
    strip = last_months(m, paid, fee_status(m, paid, day), day, n=6)
    assert [s['state'] for s in strip] == ['none', 'paid', 'paid', 'paid', 'overdue', 'pending']
    assert strip[-1]['period'] == date(2026, 3, 1)


def test_overdue_after_the_due_day_and_debt():
    fs = fee_status(member(), months((2026, 1)), date(2026, 3, 11))
    assert not fs.up_to_date
    assert fs.overdue == [date(2026, 2, 1), date(2026, 3, 1)]
    assert fs.debt == Decimal('56000')


def test_re_enrolment_starts_a_new_billing_period():
    history = [MemberStatusChange(status=MemberStatus.ACTIVE, at=date(2025, 3, 1)),
               MemberStatusChange(status=MemberStatus.INACTIVE, at=date(2025, 6, 1)),
               MemberStatusChange(status=MemberStatus.ACTIVE, at=date(2026, 2, 3))]
    fs = fee_status(member(joined=date(2025, 3, 1), history=history),
                    months((2025, 3), (2025, 4), (2025, 5), (2026, 2)), date(2026, 2, 20))
    assert fs.up_to_date  # the months while the member was "de baja" are not owed


def test_access_blocked_by_overdue_fee_and_expired_certificate():
    m = member(cert=date(2026, 2, 28))
    account = Account(m, months((2026, 1)), date(2026, 3, 11), grace_days=0)
    access = check_access(m, account, date(2026, 3, 11))
    assert not access.allowed
    assert any('Cuota vencida' in b for b in access.blocks)
    assert any('Certificado médico vencido' in b for b in access.blocks)


def test_access_allowed_with_warnings():
    m = member(cert=date(2026, 3, 12))
    m.email = None
    account = Account(m, months((2026, 1), (2026, 2)), date(2026, 3, 6), grace_days=0)
    access = check_access(m, account, date(2026, 3, 6))
    assert access.allowed
    assert any('certificado' in w for w in access.warnings)
    assert any('cuota vence' in w for w in access.warnings)
    assert any('Faltan datos' in w for w in access.warnings)


def test_no_certificate_blocks():
    m = member(cert=None)
    access = check_access(m, Account(m, months((2026, 1)), date(2026, 1, 20), grace_days=0), date(2026, 1, 20))
    assert access.blocks == ['No presentó el certificado médico']


def test_next_due_is_never_in_the_past():
    for paid in (months((2026, 1)), months((2026, 1), (2026, 2)), months((2026, 1), (2026, 2), (2026, 3))):
        assert fee_status(member(), paid, date(2026, 3, 20)).next_due == date(2026, 4, 10)
    in_advance = months((2026, 1), (2026, 2), (2026, 3), (2026, 4))
    assert fee_status(member(), in_advance, date(2026, 3, 20)).next_due == date(2026, 5, 10)
