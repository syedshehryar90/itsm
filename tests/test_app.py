from itsm_app.app import create_app
from itsm_app.models import Ticket, User, db


def test_registration_login_and_ticket_flow():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "test",
        }
    )

    with app.app_context():
        db.create_all()

    client = app.test_client()

    reg = client.post(
        "/register",
        data={
            "name": "Alice",
            "email": "alice@example.com",
            "password": "password123",
            "role": "requester",
            "department": "Operations",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200

    login = client.post(
        "/login",
        data={"email": "alice@example.com", "password": "password123"},
        follow_redirects=True,
    )
    assert b"Dashboard" in login.data

    create_ticket = client.post(
        "/tickets",
        data={
            "subject": "Cannot access VPN",
            "description": "VPN auth fails with timeout.",
            "category": "Network",
            "priority": "high",
        },
        follow_redirects=True,
    )
    assert b"Ticket created" in create_ticket.data

    with app.app_context():
        user = User.query.filter_by(email="alice@example.com").first()
        assert user is not None
        ticket = Ticket.query.filter_by(requester_id=user.id).first()
        assert ticket is not None
        assert ticket.priority == "high"
