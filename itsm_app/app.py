from __future__ import annotations

import os
from datetime import datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from itsm_app.models import (
    Asset,
    ChangeRequest,
    KnowledgeArticle,
    Priority,
    Problem,
    Role,
    Ticket,
    TicketComment,
    TicketStatus,
    User,
    db,
)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///itsm.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view = "login"

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        return db.session.get(User, int(user_id))

    def role_required(*allowed_roles: str):
        def decorator(fn):
            @wraps(fn)
            def wrapper(*args, **kwargs):
                if current_user.role not in allowed_roles:
                    flash("Insufficient permissions.", "danger")
                    return redirect(url_for("dashboard"))
                return fn(*args, **kwargs)

            return wrapper

        return decorator

    @app.route("/")
    def home():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return render_template("home.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            email = request.form["email"].strip().lower()
            if User.query.filter_by(email=email).first():
                flash("Email already registered.", "danger")
                return redirect(url_for("register"))

            user = User(
                name=request.form["name"].strip(),
                email=email,
                password=generate_password_hash(request.form["password"]),
                role=request.form.get("role", Role.REQUESTER.value),
                department=request.form.get("department", "").strip() or None,
            )
            db.session.add(user)
            db.session.commit()
            flash("Registration complete. Please log in.", "success")
            return redirect(url_for("login"))

        return render_template("register.html", roles=Role)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form["email"].strip().lower()
            user = User.query.filter_by(email=email).first()
            if not user or not check_password_hash(user.password, request.form["password"]):
                flash("Invalid credentials.", "danger")
                return redirect(url_for("login"))
            login_user(user)
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("home"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        tickets_query = Ticket.query
        if current_user.role == Role.REQUESTER.value:
            tickets_query = tickets_query.filter_by(requester_id=current_user.id)
        tickets = tickets_query.order_by(Ticket.created_at.desc()).all()

        overdue = [t for t in tickets if t.due_at < datetime.utcnow() and t.status not in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value}]
        stats = {
            "total_tickets": len(tickets),
            "open_tickets": len([t for t in tickets if t.status == TicketStatus.OPEN.value]),
            "in_progress": len([t for t in tickets if t.status == TicketStatus.IN_PROGRESS.value]),
            "overdue": len(overdue),
            "assets": Asset.query.count(),
            "problems": Problem.query.count(),
            "changes": ChangeRequest.query.count(),
        }
        return render_template("dashboard.html", tickets=tickets[:8], stats=stats)

    @app.route("/tickets", methods=["GET", "POST"])
    @login_required
    def tickets():
        if request.method == "POST":
            ticket = Ticket(
                subject=request.form["subject"].strip(),
                description=request.form["description"].strip(),
                category=request.form.get("category", "General"),
                priority=request.form.get("priority", Priority.MEDIUM.value),
                requester_id=current_user.id,
                due_at=Ticket.calculate_due_at(request.form.get("priority", Priority.MEDIUM.value)),
            )
            db.session.add(ticket)
            db.session.commit()
            flash("Ticket created.", "success")
            return redirect(url_for("tickets"))

        query = Ticket.query
        if current_user.role == Role.REQUESTER.value:
            query = query.filter_by(requester_id=current_user.id)
        rows = query.order_by(Ticket.created_at.desc()).all()
        agents = User.query.filter(User.role.in_([Role.ADMIN.value, Role.AGENT.value])).all()
        return render_template("tickets.html", tickets=rows, priorities=Priority, statuses=TicketStatus, agents=agents, roles=Role)

    @app.post("/tickets/<int:ticket_id>/update")
    @login_required
    def update_ticket(ticket_id: int):
        ticket = db.session.get(Ticket, ticket_id)
        if not ticket:
            flash("Ticket not found.", "danger")
            return redirect(url_for("tickets"))

        if current_user.role in [Role.ADMIN.value, Role.AGENT.value]:
            ticket.status = request.form.get("status", ticket.status)
            assignee_id = request.form.get("assignee_id")
            ticket.assignee_id = int(assignee_id) if assignee_id else None
            if ticket.status in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value}:
                ticket.resolved_at = datetime.utcnow()

        comment = request.form.get("comment", "").strip()
        if comment:
            db.session.add(TicketComment(ticket_id=ticket.id, author_id=current_user.id, body=comment))

        db.session.commit()
        flash("Ticket updated.", "success")
        return redirect(url_for("tickets"))

    @app.route("/assets", methods=["GET", "POST"])
    @login_required
    @role_required(Role.ADMIN.value, Role.AGENT.value)
    def assets():
        if request.method == "POST":
            asset = Asset(
                name=request.form["name"].strip(),
                asset_type=request.form["asset_type"].strip(),
                owner=request.form.get("owner", "").strip() or None,
                status=request.form.get("status", "in_use"),
                serial_number=request.form["serial_number"].strip(),
            )
            db.session.add(asset)
            db.session.commit()
            flash("Asset saved.", "success")
            return redirect(url_for("assets"))
        return render_template("assets.html", assets=Asset.query.order_by(Asset.id.desc()).all())

    @app.route("/knowledge", methods=["GET", "POST"])
    @login_required
    def knowledge():
        if request.method == "POST" and current_user.role in [Role.ADMIN.value, Role.AGENT.value]:
            article = KnowledgeArticle(
                title=request.form["title"].strip(),
                category=request.form.get("category", "General"),
                content=request.form["content"].strip(),
                created_by=current_user.id,
            )
            db.session.add(article)
            db.session.commit()
            flash("Article published.", "success")
            return redirect(url_for("knowledge"))
        articles = KnowledgeArticle.query.order_by(KnowledgeArticle.created_at.desc()).all()
        return render_template("knowledge.html", articles=articles)

    @app.route("/problems", methods=["GET", "POST"])
    @login_required
    @role_required(Role.ADMIN.value, Role.AGENT.value)
    def problems():
        if request.method == "POST":
            row = Problem(
                title=request.form["title"].strip(),
                impact=request.form.get("impact", "medium"),
                root_cause=request.form.get("root_cause", "").strip() or None,
                status=request.form.get("status", "investigating"),
            )
            db.session.add(row)
            db.session.commit()
            flash("Problem record saved.", "success")
            return redirect(url_for("problems"))
        return render_template("problems.html", problems=Problem.query.order_by(Problem.created_at.desc()).all())

    @app.route("/changes", methods=["GET", "POST"])
    @login_required
    @role_required(Role.ADMIN.value, Role.AGENT.value)
    def changes():
        if request.method == "POST":
            row = ChangeRequest(
                title=request.form["title"].strip(),
                risk=request.form.get("risk", "medium"),
                implementation_plan=request.form["implementation_plan"].strip(),
                backout_plan=request.form["backout_plan"].strip(),
                status=request.form.get("status", "awaiting_approval"),
                approved_by=current_user.id if request.form.get("status") == "approved" else None,
            )
            db.session.add(row)
            db.session.commit()
            flash("Change request saved.", "success")
            return redirect(url_for("changes"))
        return render_template("changes.html", changes=ChangeRequest.query.order_by(ChangeRequest.created_at.desc()).all())

    @app.cli.command("init-db")
    def init_db_command():
        db.create_all()
        if not User.query.filter_by(email="admin@itsm.local").first():
            admin = User(
                name="Admin",
                email="admin@itsm.local",
                password=generate_password_hash("admin123"),
                role=Role.ADMIN.value,
                department="IT",
            )
            db.session.add(admin)
            db.session.commit()
        print("Database initialized. Default admin: admin@itsm.local / admin123")

    return app


if __name__ == "__main__":
    flask_app = create_app()
    with flask_app.app_context():
        db.create_all()
    flask_app.run(host="0.0.0.0", port=5000, debug=True)
