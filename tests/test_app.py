from app import app
from models import db


def test_home_redirects_to_login():
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"

def test_app_uses_test_database():
    assert app.config["SQLALCHEMY_DATABASE_URI"].endswith("store_transfer_test")

def test_unexpected_error_returns_json_and_logs_traceback(client, monkeypatch, caplog):
    def broken_connect():
        raise RuntimeError("private internal details")

    with monkeypatch.context() as patch:
        patch.setattr(db.engine, "connect", broken_connect)
        response = client.get("/ready")

    assert response.status_code == 500
    assert response.get_json() == {"error": "Something went wrong on the server. Please try again."}
    assert "private internal details" not in response.get_data(as_text=True)
    records = [record for record in caplog.records if record.getMessage() == "Exception on /ready [GET]"]
    assert len(records) == 1
    assert records[0].exc_info is not None

def test_database_connections_are_checked_before_use():
    assert app.config["SQLALCHEMY_ENGINE_OPTIONS"]["pool_pre_ping"] is True
