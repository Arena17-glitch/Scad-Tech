# Django Address Book Pipeline (MongoDB → PostgreSQL)

A Django-based Address Book application that ingests incoming contact and address records into **MongoDB**, automatically detects new entries via an event-driven/polling pipeline, transforms semi-structured documents into normalized relational records, and shifts them into **PostgreSQL**.

## Architecture

```
Web UI / POST /api/incoming/
        │
        ▼
  [ MongoDB ]  collection: incoming_entries (pipeline_status: "pending")
        │
        ▼  Automated Detection (`python manage.py run_pipeline`)
        │  1. Real-time MongoDB Change Stream (`watch()`)
        │  2. Automatic polling fallback (`sweep_pending`) for standalone MongoDB
        │
        ▼  Transformation (`contacts/transformer.py`)
        │  Normalizes nested `addresses`, single `address`, flat street/city/zip,
        │  `name` dicts, tags, and preserves extra fields in `extra_metadata`.
        │
        ▼  Atomic Shift (`contacts/pipeline.py`)
  [ PostgreSQL ]  Contact, Address (FK), Tag (M2M), PipelineRunLog
        │
        └─► Deletes shifted document from MongoDB `incoming_entries` after commit
```

## Project Structure

- `addressbook_project/settings.py` — Django, PostgreSQL, MongoDB, and pipeline configuration.
- `contacts/models.py` — Relational PostgreSQL models: `Contact`, `Address`, `Tag`, `PipelineRunLog`.
- `contacts/mongo.py` — MongoDB repository with atomic claiming (`find_one_and_update`) and shift completion.
- `contacts/transformer.py` — Pure transformation engine converting document payloads into relational records.
- `contacts/pipeline.py` — `AddressPipelineService` supporting MongoDB Change Streams + polling fallback + in-process watcher option.
- `contacts/management/commands/run_pipeline.py` — Worker CLI (`python manage.py run_pipeline` or `--once`).
- `contacts/management/commands/seed_mongo.py` — Seeds sample semi-structured documents into MongoDB.
- `contacts/views.py` & `contacts/templates/contacts/` — Web dashboard, contact CRUD, and REST JSON API.

## Quickstart with Docker Compose (MongoDB Replica Set + PostgreSQL)

```bash
docker compose up --build
```

This starts:
1. `postgres` (PostgreSQL 16)
2. `mongo` (MongoDB 7 configured as replica set `rs0` for real-time Change Streams)
3. `web` (Django dashboard & API on `http://localhost:8000`)
4. `pipeline` (`python manage.py run_pipeline` watching MongoDB and shifting entries to PostgreSQL)

Optionally seed sample documents into MongoDB:

```bash
docker compose exec web python manage.py seed_mongo
```

## Local Development (Without Docker)

1. Activate the virtual environment and copy `.env.example` to `.env`:
   ```bash
   source .venv/bin/activate
   cp .env.example .env
   ```
2. Run PostgreSQL migrations:
   ```bash
   python manage.py migrate
   ```
3. Start the Django server and pipeline worker in two terminals:
   ```bash
   python manage.py runserver
   ```
   ```bash
   python manage.py run_pipeline
   ```
   *(Or set `PIPELINE_IN_PROCESS_WATCHER=True` to run the watcher thread inside `runserver`.)*

### Quick Local Demo Without External Databases

For offline testing/preview using SQLite + in-memory `mongomock`:

```bash
USE_SQLITE_FALLBACK=1 MONGO_USE_MOCK=1 PIPELINE_IN_PROCESS_WATCHER=True python manage.py migrate
USE_SQLITE_FALLBACK=1 MONGO_USE_MOCK=1 PIPELINE_IN_PROCESS_WATCHER=True python manage.py runserver
```

## REST API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/incoming/` | Stage a new contact/address document in MongoDB |
| `GET` | `/api/incoming/` | List documents currently in MongoDB staging |
| `GET` | `/api/contacts/` | List relational contacts & addresses from PostgreSQL (`?q=`, `?city=`, `?country=`, `?tag=`) |
| `GET` | `/api/contacts/<id>/` | Retrieve a single PostgreSQL contact with addresses |
| `GET` | `/api/pipeline/logs/` | View pipeline migration audit logs in PostgreSQL |
| `POST` | `/api/pipeline/trigger/` | Manually trigger a pipeline sweep |
| `POST` | `/api/pipeline/retry-failed/` | Reset failed MongoDB documents and retry |
| `GET` | `/api/health/` | Verify PostgreSQL & MongoDB connectivity |

## Running Tests

```bash
USE_SQLITE_FALLBACK=1 .venv/bin/python manage.py test contacts -v 2
```
