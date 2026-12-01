import pytest


@pytest.mark.parametrize('cookie,scope,retained', [('staff','customer',True),('customer','staff',True),('customer','customer',False),('staff','staff',False)])
def test_logout_clears_only_its_account_scope(client, cookie, scope, retained):
    with client.session_transaction() as session:
        session.update(user_id=1,user_type=cookie,auth_version=1)
    assert client.post('/api/auth/logout',json={'scope':scope}).status_code == 200
    with client.session_transaction() as session:
        assert bool(session.get('user_id')) == retained
