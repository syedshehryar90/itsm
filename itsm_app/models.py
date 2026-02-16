from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


class Role(str, Enum):
    ADMIN = "admin"
    AGENT = "agent"
    REQUESTER = "requester"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


SLA_HOURS = {
    Priority.LOW.value: 72,
    Priority.MEDIUM.value: 24,
    Priority.HIGH.value: 8,
    Priority.CRITICAL.value: 4,
}


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False, default=Role.REQUESTER.value)
    department = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(100), nullable=False, default="General")
    status = db.Column(db.String(50), nullable=False, default=TicketStatus.OPEN.value)
    priority = db.Column(db.String(50), nullable=False, default=Priority.MEDIUM.value)
    requester_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    assignee_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    due_at = db.Column(db.DateTime, nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)

    requester = db.relationship("User", foreign_keys=[requester_id], lazy="joined")
    assignee = db.relationship("User", foreign_keys=[assignee_id], lazy="joined")

    @staticmethod
    def calculate_due_at(priority: str) -> datetime:
        hours = SLA_HOURS.get(priority, 24)
        return datetime.utcnow() + timedelta(hours=hours)


class TicketComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    ticket = db.relationship("Ticket", backref=db.backref("comments", lazy=True, cascade="all, delete-orphan"))
    author = db.relationship("User", lazy="joined")


class Asset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    asset_type = db.Column(db.String(100), nullable=False)
    owner = db.Column(db.String(120), nullable=True)
    status = db.Column(db.String(100), nullable=False, default="in_use")
    serial_number = db.Column(db.String(120), unique=True, nullable=False)
    purchase_date = db.Column(db.Date, nullable=True)


class KnowledgeArticle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(120), nullable=False, default="General")
    content = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    author = db.relationship("User", lazy="joined")


class Problem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    impact = db.Column(db.String(120), nullable=False)
    root_cause = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(100), nullable=False, default="investigating")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ChangeRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    risk = db.Column(db.String(120), nullable=False, default="medium")
    implementation_plan = db.Column(db.Text, nullable=False)
    backout_plan = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(100), nullable=False, default="awaiting_approval")
    approved_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    approver = db.relationship("User", lazy="joined")
