"""Unit tests of the State pattern on the account (final TPI2, section 4) and of the card
checks of the simulated financial entity (alternative 12.a)."""
from datetime import date
from decimal import Decimal

import pytest

from app.services.access import check_access
from app.services.account import Account, InArrears, UpToDate
from app.services.gateway import Card, SimulatedFinancialEntity, card_errors

from test_fees import member, months

# The fee of each month is due on the 10th. Paid until January; February is due on Feb 10.
PAID = months((2026, 1))


def account(today: date, grace: int, paid=PAID) -> Account:
    return Account(member(), paid, today, grace_days=grace)


def test_up_to_date_account_allows_entry_and_owes_nothing():
    acc = account(date(2026, 1, 20), grace=10)
    assert isinstance(acc.state, UpToDate) and acc.state.name == 'Al día'
    assert acc.allows_entry() and acc.amount_due == 0


def test_verificar_vencimiento_moves_an_unpaid_account_to_moroso():
    acc = account(date(2026, 2, 11), grace=10)  # one day after the due date
    assert isinstance(acc.state, InArrears) and acc.state.name == 'Moroso'


def test_within_the_grace_days_a_member_in_arrears_can_come_in():
    acc = account(date(2026, 2, 13), grace=10)  # 3 days after the due date
    assert isinstance(acc.state, InArrears) and acc.allows_entry()
    assert acc.days_overdue == 3 and acc.last_day_allowed == date(2026, 2, 20)
    kind, text = acc.entry_notice()
    assert kind == 'warning' and 'Puede ingresar hasta el 20/02/2026' in text


def test_after_the_grace_days_permite_ingreso_is_false():
    assert account(date(2026, 2, 20), grace=10).allows_entry()      # last day allowed
    acc = account(date(2026, 2, 21), grace=10)
    assert isinstance(acc.state, InArrears) and not acc.allows_entry()
    assert acc.entry_notice()[0] == 'block'


def test_without_grace_days_any_overdue_fee_blocks_like_in_2025():
    acc = account(date(2026, 2, 11), grace=0)  # one day late
    assert not acc.allows_entry()
    access = check_access(acc.member, acc, date(2026, 2, 11))
    assert not access.allowed and any('Cuota vencida' in b for b in access.blocks)


@pytest.mark.parametrize('today,grace', [(date(2026, 2, 13), 10), (date(2026, 3, 1), 10)])
def test_evaluar_pago_paying_the_whole_debt_puts_the_account_al_dia(today, grace):
    acc = account(today, grace)
    assert isinstance(acc.state, InArrears)
    acc.register_payment(list(acc.fees.overdue))
    assert isinstance(acc.state, UpToDate) and acc.allows_entry() and acc.amount_due == 0


def test_evaluar_pago_a_partial_payment_keeps_the_account_moroso():
    acc = account(date(2026, 3, 20), grace=0)  # February and March overdue
    assert isinstance(acc.state, InArrears) and len(acc.fees.overdue) == 2
    acc.register_payment([date(2026, 2, 1)])
    assert isinstance(acc.state, InArrears) and acc.fees.overdue == [date(2026, 3, 1)]


def test_evaluar_pago_al_dia_stays_al_dia():
    acc = account(date(2026, 1, 20), grace=0)
    acc.register_payment([date(2026, 2, 1)])  # an advance payment
    assert isinstance(acc.state, UpToDate)


# ---- alternative 12.a: the financial entity checks the card -------------------------------------------
TODAY = date(2026, 12, 1)


@pytest.mark.parametrize('number', ['4242 4242 4242 4242', '5555 5555 5555 4444', '4000 0000 0000 0002',
                                    '4000 0000 0000 9995'])
def test_documented_test_cards_are_valid(number):
    assert card_errors(Card(number, 'Ana Pérez', '12/30', '123'), TODAY) == {}


def test_invalid_card_data_names_each_field():
    errors = card_errors(Card('4242 4242 4242 4241', 'A', '11/26', '12'), TODAY)
    assert set(errors) == {'number', 'holder', 'expiry', 'cvv'}
    assert errors['expiry'] == 'La tarjeta está vencida'
    assert card_errors(Card('4242424242424242', 'Ana Pérez', '13/30', '123'), TODAY)['expiry'].startswith('El venc')


def test_the_entity_reports_invalid_data_and_rejected_cards():
    entity = SimulatedFinancialEntity(clock=lambda: TODAY)
    invalid = entity.charge(Card('1234', 'Ana Pérez', '12/30', '123'), Decimal(100), 'cuota')
    assert not invalid.approved and set(invalid.invalid_fields) == {'number'}
    rejected = entity.charge(Card('4000 0000 0000 0002', 'Ana Pérez', '12/30', '123'), Decimal(100), 'cuota')
    assert not rejected.approved and rejected.invalid_fields is None and rejected.reason
    approved = entity.charge(Card('4242 4242 4242 4242', 'Ana Pérez', '12/30', '123'), Decimal(100), 'cuota')
    assert approved.approved and approved.transaction_id.startswith('TX') and len(approved.authorization_code) == 6
