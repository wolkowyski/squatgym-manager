"""API tests of the member portal: CU "Consultar Estado de Cuenta" and CU "Realizar Pago"
(final TPI2), including the alternative paths 12.a and 12.b."""
from sqlalchemy import select

from app.config import get_settings
from app.models import AuditLog, Payment, User

GOOD = {'number': '4242 4242 4242 4242', 'holder': 'Socio Demo', 'expiry': '12/30', 'cvv': '123'}


def pay(client, h, **card):
    return client.post('/api/portal/payments', headers=h, json={'method': 'debit', 'card': {**GOOD, **card}})


def portal_member_id(db) -> int:
    return db.scalar(select(User.member_id).where(User.username == 'socio'))


def test_member_sees_only_the_portal(client, login):
    h = login('socio')
    me = client.get('/api/auth/me', headers=h).json()
    assert me['role'] == 'member' and me['permissions'] == ['portal.use']
    assert client.get('/api/members', headers=h).status_code == 403
    assert client.get('/api/payments', headers=h).status_code == 403
    assert client.get('/api/portal/account', headers=login('secretaria')).status_code == 403


def test_consultar_estado_de_cuenta(client, login):
    body = client.get('/api/portal/account', headers=login('socio')).json()
    # The demo member owes at least one month and, without grace days, cannot come in.
    assert float(body['amount_due']) > 0 and body['fees']['overdue']
    assert body['account_state']['name'] == 'Moroso' and body['account_state']['allows_entry'] is False


def test_12a_invalid_card_data_is_reported_by_field_and_nothing_is_charged(client, login, db):
    before = db.scalar(select(Payment.id).order_by(Payment.id.desc()).limit(1))
    r = pay(client, login('socio'), number='1234 5678', expiry='01/20')
    assert r.status_code == 422
    assert set(r.json()['detail']['fields']) == {'number', 'expiry'}
    assert '1234' not in r.text  # the card number is never echoed
    assert db.scalar(select(Payment.id).order_by(Payment.id.desc()).limit(1)) == before


def test_12b_rejected_payment_keeps_the_account_as_it_was(client, login, db):
    h = login('socio')
    r = pay(client, h, number='4000 0000 0000 9995')
    assert r.status_code == 402 and 'Fondos insuficientes' in r.json()['detail']
    assert client.get('/api/portal/account', headers=h).json()['account_state']['name'] == 'Moroso'
    log = db.scalar(select(AuditLog).where(AuditLog.action == 'payment_rejected').order_by(AuditLog.id.desc()))
    assert log.detail['card_last4'] == '9995'
    assert '4000000000009995' not in str(log.detail)


def test_realizar_pago_puts_the_account_al_dia_and_lets_the_member_in(client, login, db):
    h = login('socio')
    owed = client.get('/api/portal/account', headers=h).json()
    r = pay(client, h)
    assert r.status_code == 201, r.text
    result = r.json()
    assert result['account_state']['name'] == 'Al día'
    assert float(result['amount']) == float(owed['amount_due'])
    assert [p['period'] for p in result['payments']] == owed['fees']['overdue']
    assert {p['transaction_id'] for p in result['payments']} == {result['transaction_id']}
    assert all(p['card_last4'] == '4242' for p in result['payments'])

    # The staff sees the same account as "Al día", and the entry control lets the member in
    # unless something else (like the medical certificate) blocks it.
    member_id = portal_member_id(db)
    staff = client.get(f'/api/members/{member_id}/account', headers=login('secretaria')).json()
    assert staff['account_state']['name'] == 'Al día' and not staff['fees']['overdue']
    checkin = client.post('/api/checkins', headers=login('asesor'),
                          json={'member_id': member_id, 'branch_id': 1}).json()
    assert not any('Cuota vencida' in reason for reason in checkin['reasons'])

    # Step 14: the payment and its receipt, only for the member's own payments.
    receipt = client.get(f'/api/portal/payments/{result["payments"][0]["id"]}/receipt', headers=h)
    assert receipt.status_code == 200 and receipt.content.startswith(b'%PDF')
    other = db.scalar(select(Payment.id).where(Payment.member_id != member_id).limit(1))
    assert client.get(f'/api/portal/payments/{other}/receipt', headers=h).status_code == 404

    # Once the account is "Al día" there is nothing to pay.
    again = pay(client, h)
    assert again.status_code == 409 and 'al día' in again.json()['detail']


def test_within_grace_days_a_member_in_arrears_comes_in_with_a_warning(client, login, db, monkeypatch):
    monkeypatch.setattr(get_settings(), 'debt_grace_days', 400)
    member_id = portal_member_id(db)
    state = client.get('/api/portal/account', headers=login('socio')).json()['account_state']
    assert state['name'] == 'Moroso' and state['allows_entry'] is True
    r = client.post('/api/checkins', headers=login('asesor'), json={'member_id': member_id, 'branch_id': 1}).json()
    detail = client.get(f'/api/members/{member_id}', headers=login('asesor')).json()
    assert any('Puede ingresar hasta' in w for w in detail['access']['warnings'])
    assert not any('Cuota vencida' in reason for reason in r['reasons'])


def test_front_desk_grants_portal_access(client, login, db):
    member_id = db.scalar(select(Payment.member_id).where(Payment.member_id != portal_member_id(db)).limit(1))
    assert client.post(f'/api/members/{member_id}/portal-access', headers=login('asesor')).status_code == 403
    r = client.post(f'/api/members/{member_id}/portal-access', headers=login('secretaria'))
    access = r.json()
    token = client.post('/api/auth/token', data={'username': access['username'],
                                                 'password': access['temporary_password']})
    assert token.status_code == 200
    me = client.get('/api/auth/me', headers={'Authorization': f'Bearer {token.json()["access_token"]}'}).json()
    assert me['member_id'] == member_id and me['must_change_password'] is True
    detail = client.get(f'/api/members/{member_id}', headers=login('secretaria')).json()
    assert detail['portal_username'] == access['username']


def test_portal_accounts_are_not_created_as_staff_users(client, login):
    r = client.post('/api/users', headers=login('gerencia'), json={
        'username': 'otro.socio', 'full_name': 'Otro Socio', 'role': 'member', 'password': 'una-clave-larga'})
    assert r.status_code == 422
