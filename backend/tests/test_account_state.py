"""Unit tests of the State pattern on the account (2026 design, section "Patrones")."""
from datetime import date

import pytest

from app.services.access import check_access
from app.services.account import Account, Debtor, Enabled, NothingToPay, Restricted
from app.services.gateway import Card, card_errors

from test_fees import member, months

# The fee of each month is due on the 10th. Paid until January; February is due on Feb 10.
PAID = months((2026, 1))


def account(today: date, grace: int, paid=PAID) -> Account:
    return Account(member(), paid, today, grace_days=grace)


def test_up_to_date_account_is_enabled_and_has_nothing_to_pay():
    acc = account(date(2026, 1, 20), grace=10)
    assert isinstance(acc.state, Enabled) and acc.allows_entry()
    with pytest.raises(NothingToPay):
        acc.register_payment([])


def test_within_the_grace_days_the_account_is_debtor_and_can_come_in():
    acc = account(date(2026, 2, 13), grace=10)  # 3 days after the due date
    assert isinstance(acc.state, Debtor) and acc.allows_entry()
    assert acc.days_overdue == 3 and acc.last_day_allowed == date(2026, 2, 20)
    kind, text = acc.entry_notice()
    assert kind == 'warning' and 'Puede ingresar hasta el 20/02/2026' in text


def test_after_the_grace_days_the_account_is_restricted():
    assert isinstance(account(date(2026, 2, 20), grace=10).state, Debtor)      # last day allowed
    acc = account(date(2026, 2, 21), grace=10)
    assert isinstance(acc.state, Restricted) and not acc.allows_entry()
    assert acc.entry_notice()[0] == 'block'


def test_without_grace_days_any_overdue_fee_blocks_like_in_2025():
    acc = account(date(2026, 2, 11), grace=0)  # one day late
    assert isinstance(acc.state, Restricted)
    access = check_access(acc.member, acc, date(2026, 2, 11))
    assert not access.allowed and any('Cuota vencida' in b for b in access.blocks)


@pytest.mark.parametrize('today,grace', [(date(2026, 2, 13), 10), (date(2026, 3, 1), 10)])
def test_paying_the_whole_debt_enables_the_account(today, grace):
    acc = account(today, grace)
    assert isinstance(acc.state, (Debtor, Restricted))
    acc.register_payment(list(acc.fees.overdue))
    assert isinstance(acc.state, Enabled) and acc.allows_entry() and acc.amount_due == 0


def test_a_partial_payment_keeps_the_account_restricted():
    acc = account(date(2026, 3, 20), grace=0)  # February and March overdue
    assert isinstance(acc.state, Restricted) and len(acc.fees.overdue) == 2
    acc.register_payment([date(2026, 2, 1)])
    assert isinstance(acc.state, Restricted) and acc.fees.overdue == [date(2026, 3, 1)]


@pytest.mark.parametrize('state,allows_entry,name', [
    (Enabled, True, 'Habilitada'), (Debtor, True, 'Deudora'), (Restricted, False, 'Restringida')])
def test_states_match_the_design_table(state, allows_entry, name):
    assert state.allows_entry is allows_entry and state.name == name


# ---- step 10 of the use case: card checks -------------------------------------------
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
