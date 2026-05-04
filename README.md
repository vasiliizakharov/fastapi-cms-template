# FastAPI CMS Template

Lightweight content management system: FastAPI + SQLite + Jinja2 + cookie auth. Single-file admin, drop-in deployable.

## Features

- **Pages CRUD** — slug-based routing, draft/published, sort order, multiple templates
- **SEO per-page** — title override, description, keywords, OG image, tags
- **Image gallery** — upload, copy URL one-click, organized by date
- **Settings** — site title, logo, footer, contact info, favicon upload
- **Auth** — Argon2 hash + cookie sessions, 24h TTL
- **Themes** — dark + light with localStorage persistence
- **Mobile-first** — responsive admin and public

## Quick start

```bash
git clone https://github.com/your_github/fastapi-cms-template.git
cd fastapi-cms-template
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env — set ADMIN_PASSWORD
uvicorn app:app --host 127.0.0.1 --port 8001
```

Open http://localhost:8001/admin/login

## Production

- nginx reverse-proxy
- systemd unit included (`deployment/cms.service`)
- Argon2 for password hashing
- IP-allowlist support (configure in nginx)

## Stack

- FastAPI 0.115+
- SQLAlchemy 2.0
- SQLite (or PostgreSQL via DATABASE_URL)
- Jinja2 templates (server-side rendering)
- Argon2 password hashing
- Cookie-based sessions

## License

MIT
