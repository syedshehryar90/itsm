# ITSM Pro (Service Desk Plus inspired)

A comprehensive ITSM web app inspired by ManageEngine ServiceDesk Plus, implementing core service desk capabilities in a single deployable package.

## Included modules

- Authentication + roles (Admin, Agent, Requester)
- Incident/Service Request ticketing
  - Create/update tickets
  - Priority and SLA due times
  - Assignment and work notes
- Problem Management
- Change Management
- Asset Management (CMDB-lite)
- Knowledge Base
- Operational dashboard with service metrics

## Tech stack

- Flask 3
- SQLAlchemy
- SQLite (default, replaceable)
- Jinja templates + CSS
- Pytest for smoke tests

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m flask --app itsm_app.app:create_app init-db
python -m flask --app itsm_app.app:create_app run --host 0.0.0.0 --port 5000
```

Default admin after `init-db`:

- email: `admin@itsm.local`
- password: `admin123`

## Notes

This project is a robust foundation and can be extended to parity-level enterprise features like workflow automation designer, procurement, contract lifecycle, discovery integrations, and advanced reporting.
