# Database migrations

This project uses Alembic for schema management. The engine and session configuration live in `backend/app/db/` and the migration entry point is configured here.

Typical usage from the repository root:

```bash
cd backend
alembic -c migrations/alembic.ini upgrade head
```
