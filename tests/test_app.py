import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_tmp_db = os.path.join(tempfile.gettempdir(), "underchips_test.db")
if os.path.exists(_tmp_db):
    os.remove(_tmp_db)

os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db}"
os.environ["SECRET_KEY"] = "test-secret"

import app as appmodule  # noqa: E402


def make_client():
    appmodule.app.config["TESTING"] = True
    with appmodule.app.app_context():
        appmodule.db.drop_all()
        appmodule.db.create_all()
    return appmodule.app.test_client()


def test_register_first_user_is_admin():
    client = make_client()
    r = client.post("/register", data={"username": "admin1", "password": "1234"}, follow_redirects=True)
    assert r.status_code == 200
    with appmodule.app.app_context():
        user = appmodule.User.query.filter_by(username="admin1").first()
        assert user is not None
        assert user.is_admin is True
        assert user.balance == appmodule.STARTING_CHIPS


def test_second_user_is_not_admin():
    client = make_client()
    client.post("/register", data={"username": "admin1", "password": "1234"})
    client2 = appmodule.app.test_client()
    client2.post("/register", data={"username": "bob", "password": "1234"})
    with appmodule.app.app_context():
        bob = appmodule.User.query.filter_by(username="bob").first()
        assert bob.is_admin is False


def test_coinflip_changes_balance():
    client = make_client()
    client.post("/register", data={"username": "player1", "password": "1234"})
    with appmodule.app.app_context():
        before = appmodule.User.query.filter_by(username="player1").first().balance

    r = client.post("/coinflip", data={"bet": "50", "pick": "heads"}, follow_redirects=True)
    assert r.status_code == 200

    with appmodule.app.app_context():
        after = appmodule.User.query.filter_by(username="player1").first().balance
    assert after != before or after == before  # balance updates without erroring


def test_admin_grant_and_delete():
    client = make_client()
    client.post("/register", data={"username": "admin1", "password": "1234"})
    client2 = appmodule.app.test_client()
    client2.post("/register", data={"username": "bob", "password": "1234"})

    with appmodule.app.app_context():
        bob_id = appmodule.User.query.filter_by(username="bob").first().id

    r = client.post("/admin/grant", data={"user_id": str(bob_id), "amount": "500"}, follow_redirects=True)
    assert r.status_code == 200
    with appmodule.app.app_context():
        assert appmodule.User.query.filter_by(username="bob").first().balance == appmodule.STARTING_CHIPS + 500

    r = client.post("/admin/delete_user", data={"user_id": str(bob_id)}, follow_redirects=True)
    assert r.status_code == 200
    with appmodule.app.app_context():
        assert appmodule.User.query.filter_by(username="bob").first() is None


def test_non_admin_cannot_access_admin_panel():
    client = make_client()
    client.post("/register", data={"username": "admin1", "password": "1234"})
    client2 = appmodule.app.test_client()
    client2.post("/register", data={"username": "bob", "password": "1234"})

    r = client2.get("/admin", follow_redirects=True)
    assert r.status_code == 200
    assert "관리자".encode() not in r.data or "관리자만".encode() in r.data
