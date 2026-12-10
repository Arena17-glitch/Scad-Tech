# Address Book Application — Project Document

**Project Type:** Dual-Database Contact & Address Management System  
**Architecture Pattern:** MongoDB Document Intake → Automated ETL Pipeline → PostgreSQL Relational Store  
**Framework:** Django 6 (`>=6.0,<7.0`), PyMongo (`>=4.10,<5.0`), Psycopg 3 (`>=3.2,<4.0`)  

---

## Table of Contents

1. [Executive Summary & Problem Statement](#1-executive-summary--problem-statement)
2. [Project Objectives & Scope](#2-project-objectives--scope)
3. [System Requirements](#3-system-requirements)
4. [System Architecture & Data Flow](#4-system-architecture--data-flow)
5. [Technology Stack & Infrastructure](#5-technology-stack--infrastructure)
6. [Configuration & Environment Reference](#6-configuration--environment-reference)
7. [Database Design](#7-database-design)
8. [Automated ETL Pipeline Specification](#8-automated-etl-pipeline-specification)
9. [REST API & Web Dashboard Specification](#9-rest-api--web-dashboard-specification)
10. [Engineering Design Decisions & Trade-offs](#10-engineering-design-decisions--trade-offs)
11. [Codebase Structure & Module Ownership](#11-codebase-structure--module-ownership)
12. [Setup, Deployment & Operations Runbook](#12-setup-deployment--operations-runbook)
13. [Testing & Verification Strategy](#13-testing--verification-strategy)
14. [Security, Limitations & Next Steps](#14-security-limitations--next-steps)

---

## 1. Executive Summary & Problem Statement

### 1.1 Problem Statement
Contact and address data arrives from heterogeneous upstream sources—web forms, external integrations, legacy flat imports, and multi-address JSON payloads—with varying field names, inconsistent formatting, and occasional missing attributes. Writing unvalidated or structurally inconsistent payloads directly into a strict relational schema couples intake availability to schema rigidity and makes partial failures difficult to inspect or replay.

### 1.2 Solution Overview
The **Address Book Application** solves this by implementing a **staged, dual-database ETL architecture** in Django:

1. **Schema-Flexible Intake (MongoDB):** All incoming contact and address records—whether submitted through the web dashboard form, posted to the JSON intake API, or inserted directly into MongoDB by external clients—are staged first as JSON/BSON documents in MongoDB (`address_book_intake.incoming_addresses`).
2. **Automated Detection & Transformation (Python ETL Worker):** An automated pipeline detects new MongoDB entries in real time using **MongoDB Change Streams** (on replica sets) with automatic fallback to **atomic polling** (on standalone instances). It normalizes names, emails, phone numbers, tags, address labels, postal codes, and ISO countries, raising structured validation errors for malformed records.
3. **Transactional Relational Persistence (PostgreSQL):** Validated payloads are committed atomically into normalized PostgreSQL tables (`Contact`, `Tag`, `Address`, `PipelineSyncLog`) with email-based contact merging, idempotency via `source_mongo_id`, and post-commit cleanup (`delete` or `archive` mode) in MongoDB.

---

## 2. Project Objectives & Scope

### 2.1 Core Objectives
- **Decoupled Ingestion:** Never reject valid JSON intake due to minor schema variations (nested vs. flat, alias keys, comma-separated vs. array tags).
- **Zero-Touch Synchronization:** Automatically detect both API-submitted and externally inserted MongoDB documents without manual intervention.
- **Data Hygiene & Normalization:** Enforce consistent casing, country codes, label vocabularies, primary-address uniqueness per contact, and email-based deduplication.
- **Guaranteed Consistency & Idempotency:** Ensure relational writes succeed or roll back atomically inside `transaction.atomic()`, preventing duplicate `Address` rows on worker restarts or document replays.
- **Full Observability & Recovery:** Provide a live web dashboard, audit log (`PipelineSyncLog`), Django Admin views, and one-click retry for failed intake documents.

### 2.2 In Scope vs. Out of Scope
| In Scope | Out of Scope |
| :--- | :--- |
| Staging JSON/BSON contact & address documents in MongoDB | User authentication / multi-tenant RBAC on public API routes |
| Automated Change Stream + polling ETL worker & CLI (`run_pipeline`) | External geocoding or third-party postal verification APIs |
| Normalized PostgreSQL storage with contact email merging & tags | Distributed message brokers (e.g., Celery/RabbitMQ/Kafka) |
| Live monitoring dashboard, search/tag filtering, and retry workflow | Full contact edit/PATCH endpoints (updates occur via email merge or address staging) |

---

## 3. System Requirements

### 3.1 Functional Requirements
- **FR-1 (Document Staging):** Accept contact/address payloads via `POST /api/intake/` and `POST /api/contacts/<id>/addresses/`, persisting them only to MongoDB with `pipeline_status="pending"`.
- **FR-2 (Automated Detection):** Monitor MongoDB continuously via Change Streams (`operationType: insert`) or atomic polling (`find_one_and_update`), including external documents inserted without `pipeline_status`.
- **FR-3 (Schema Normalization):** Support nested single-address (`contact` + `address`), nested multi-address (`contact` + `addresses`), and flat legacy documents; normalize names, emails, tags, address labels, postal codes, and countries.
- **FR-4 (Deduplication & Merging):** Match incoming records to existing `Contact` rows by case-insensitive email, enriching empty `phone`, `company`, and `notes` fields and appending new `Tag` associations.
- **FR-5 (Idempotent Shifting & Archival):** Enforce unique `source_mongo_id` keys (`<mongo_id>` or `<mongo_id>:<idx>`) on `Address` rows and either delete or archive (`pipeline_status="shifted"`) MongoDB source documents after commit.
- **FR-6 (Failure Handling & Retry):** Mark invalid documents as `failed` in MongoDB with `error_message`, log a `PipelineSyncLog(status="failed")` row, and support requeuing via `POST /api/intake/<mongo_id>/retry/`.
- **FR-7 (Querying & Management UI):** Provide full-text search (`?q=`), tag filtering (`?tag=`), country filtering (`?country=`), contact deletion (`DELETE /api/contacts/<id>/`), manual sweep trigger, and Django Admin inspection.

### 3.2 Non-Functional Requirements
- **NFR-1 (Atomicity):** All relational writes for a single MongoDB document execute inside Django's `transaction.atomic()`; MongoDB is updated only after the relational transaction commits.
- **NFR-2 (Concurrency Safety):** Workers claim documents atomically using MongoDB `find_one_and_update` (`pending`/missing → `processing`) to prevent two workers from processing the same document simultaneously.
- **NFR-3 (Fault Tolerance):** The worker persists Change Stream resume tokens in `PipelineState` (`change_stream_resume_token`), automatically falls back to polling on standalone MongoDB (`OperationFailure` codes `40573`/`136`), and enters `reconnecting` state on transient `PyMongoError`.
- **NFR-4 (Observability):** Structured console logging (`addressbook` logger) combined with a 2-second live dashboard polling endpoint (`/api/pipeline/status/`).

---

## 4. System Architecture & Data Flow

### 4.1 High-Level Component Architecture

```mermaid
flowchart LR
    subgraph Clients["Intake Sources"]
        UI["Web Dashboard UI\n(Form & Raw JSON)"]
        API["REST API Clients\n(/api/intake/)"]
        EXT["External MongoDB Inserts\n(Direct Collection Writes)"]
    end

    UI -->|"POST JSON"| IntakeView["Django Intake View\n(addressbook/views.py)"]
    API -->|"POST JSON"| IntakeView
    IntakeView -->|"insert_one(pending)"| Mongo[("MongoDB\naddress_book_intake.incoming_addresses")]
    EXT -->|"insert_one(no status / pending)"| Mongo

    Mongo -->|"Change Stream (rs0)\nor Atomic Poll"| Worker["Pipeline Worker\n(watch_loop / run_pipeline)"]
    Worker -->|"transform_document()"| Transformer["Document Transformer\n(transformer.py)"]

    Transformer -->|"TransformationError"| Failed["mark_failed() in MongoDB\n+ PipelineSyncLog(failed)"]
    Transformer -->|"NormalizedContactPayload"| Loader["Transactional Loader\n(loader.py)"]

    Loader -->|"transaction.atomic()"| PG[("PostgreSQL\nContact, Tag, Address,\nPipelineSyncLog, PipelineState")]
    Loader -->|"Post-Commit mark_shifted()\n(delete or archive)"| Mongo

    PG -->|"Query & Telemetry APIs"| Dashboard["Live Dashboard & Django Admin"]
```

### 4.2 End-to-End Pipeline Sequence

```mermaid
sequenceDiagram
    participant Client as Client / Web UI
    participant Views as Django Views (/api/intake/)
    participant Mongo as MongoDB (incoming_addresses)
    participant Worker as Pipeline Worker (worker.py)
    participant Trans as Transformer (transformer.py)
    participant PG as PostgreSQL (Django ORM)

    Client->>Views: POST contact + address JSON
    Views->>Mongo: insert_one(doc, pipeline_status="pending", created_at=UTC)
    Views-->>Client: 201 Created (mongo_id)

    alt Replica Set (Change Stream)
        Mongo-->>Worker: insert event (documentKey._id)
        Worker->>Mongo: find_one_and_update(_id, pending/missing -> processing)
    else Standalone / Backlog Sweep
        Worker->>Mongo: find_one_and_update(pending/missing -> processing, sort created_at)
    end

    Worker->>Trans: transform_document(doc)
    alt Validation Fails (TransformationError)
        Trans-->>Worker: raise TransformationError
        Worker->>Mongo: update_one(status="failed", error_message)
        Worker->>PG: Insert PipelineSyncLog(status="failed", raw_snapshot)
    else Validation Succeeds
        Trans-->>Worker: NormalizedContactPayload
        Worker->>PG: BEGIN transaction.atomic()
        Worker->>PG: Match Contact by email__iexact or create; enrich blanks; sync Tags
        Worker->>PG: For each address: check source_mongo_id, demote primary if needed, create Address
        Worker->>PG: Insert PipelineSyncLog(status="shifted" or "skipped", raw_snapshot)
        Worker->>PG: COMMIT
        Worker->>Mongo: delete_one(_id) OR update_one(status="shifted")
    end
```

---

## 5. Technology Stack & Infrastructure

| Layer | Technology / Package | Version / Image | Role in System |
| :--- | :--- | :--- | :--- |
| **Web & ORM Framework** | Django | `>=6.0,<7.0` (6.1.4) | Routing, ORM, migrations, Django Admin, templates, management commands |
| **Document Staging DB** | MongoDB + `pymongo` | `mongo:8` / `>=4.10,<5.0` | Flexible document staging, compound indexing, atomic claims, Change Streams |
| **Relational Target DB** | PostgreSQL + `psycopg[binary]` | `postgres:16-alpine` / `>=3.2,<4.0` | Normalized contact/address persistence, constraints, transactions, audit logs |
| **Local Dev Fallback DB** | SQLite | Built-in (`db.sqlite3`) | Optional relational fallback (`DB_ENGINE=sqlite`) for local dev/testing |
| **Configuration** | `python-dotenv` | `>=1.0,<2.0` | Loads `.env` variables at startup in `config/settings.py` |
| **Container Orchestration** | Docker Compose | `docker-compose.yml` | Runs `postgres:16-alpine` (5432) and `mongo:8` with replica set `rs0` (27017) |
| **Frontend UI** | Django Templates + Vanilla JS | HTML5 / CSS3 / ES6 | Single-page dashboard with 2-second auto-refresh polling and modals |

---

## 6. Configuration & Environment Reference

All runtime settings are configured via environment variables (loaded from `.env` via `python-dotenv` in `config/settings.py`; see `.env.example`).

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Insecure dev fallback | Django cryptographic signing key (must be overridden in production) |
| `DJANGO_DEBUG` | `True` | Enables debug mode (`1`, `true`, `yes` are truthy) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hostnames |
| `MONGO_URI` | `mongodb://127.0.0.1:27017` | MongoDB connection URI |
| `MONGO_DB_NAME` | `address_book_intake` | MongoDB database name for staged intake records |
| `MONGO_COLLECTION_NAME` | `incoming_addresses` | MongoDB collection name for staged intake records |
| `DB_ENGINE` | `postgresql` | Relational backend: `postgresql` or `sqlite` (uses `db.sqlite3` with 20s timeout) |
| `POSTGRES_DB` | `address_book` | PostgreSQL database name |
| `POSTGRES_USER` | `postgres` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `postgres` | PostgreSQL password |
| `POSTGRES_HOST` | `127.0.0.1` | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `AUTO_START_PIPELINE` | `True` | Starts background worker thread automatically in `AddressbookConfig.ready()` |
| `PIPELINE_POLL_INTERVAL` | `1.0` | Seconds between polling sweeps when Change Streams are unavailable |
| `PIPELINE_BATCH_SIZE` | `50` | Maximum pending documents claimed per sweep batch |
| `PIPELINE_SHIFT_MODE` | `delete` | Post-commit action in MongoDB: `delete` (removes doc) or `archive` (marks `shifted`) |
| `LOG_LEVEL` | `INFO` | Logging verbosity for the `addressbook` logger |

---

## 7. Database Design

### 7.1 MongoDB Document Store (`addressbook/mongo.py`)
- **Namespace:** `address_book_intake.incoming_addresses` (configurable).
- **Index:** Compound ascending index on `('pipeline_status', 'created_at')` created via `ensure_mongo_indexes()`.
- **System Metadata Fields (added on API intake):**
  - `pipeline_status`: `'pending'` | `'processing'` | `'failed'` | `'shifted'`
  - `created_at`: UTC timestamp (`datetime.now(timezone.utc)`)
  - `processed_at`: UTC timestamp or `None`
  - `error_message`: Failure reason string or `None`
- **External Insert Support:** Claim queries match `{'$or': [{'pipeline_status': 'pending'}, {'pipeline_status': {'$exists': False}}]}` so documents inserted directly into MongoDB without `pipeline_status` are automatically picked up.

#### MongoDB Document Lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: API insert or direct Mongo insert
    pending --> processing: Atomic find_one_and_update
    processing --> deleted: Commit OK & shift_mode=delete
    processing --> shifted: Commit OK & shift_mode=archive
    processing --> failed: TransformationError or DB error
    failed --> pending: POST /api/intake/<mongo_id>/retry/
    deleted --> [*]
    shifted --> [*]
```

### 7.2 PostgreSQL Relational Schema (`addressbook/models.py`)

```mermaid
erDiagram
    CONTACT ||--o{ ADDRESS : "has many (CASCADE)"
    CONTACT }o--o{ TAG : "tagged with (M2M)"
    CONTACT ||--o{ PIPELINE_SYNC_LOG : "referenced by (SET_NULL)"

    CONTACT {
        bigint id PK
        varchar_120 first_name
        varchar_120 last_name
        varchar_255 full_name "db_index"
        varchar_254 email "unique, nullable"
        varchar_50 phone "db_index"
        varchar_150 company
        text notes
        datetime created_at
        datetime updated_at
    }

    TAG {
        bigint id PK
        varchar_64 name "unique"
        datetime created_at
    }

    ADDRESS {
        bigint id PK
        bigint contact_id FK
        varchar_32 label "home|work|billing|shipping|other"
        varchar_255 street_line1
        varchar_255 street_line2
        varchar_120 city "db_index"
        varchar_120 state_province
        varchar_30 postal_code "db_index"
        varchar_2 country_code "db_index, default US"
        varchar_100 country_name "default United States"
        boolean is_primary "default False"
        varchar_96 source_mongo_id "unique, nullable"
        datetime created_at
        datetime updated_at
    }

    PIPELINE_SYNC_LOG {
        bigint id PK
        varchar_64 mongo_id "db_index"
        varchar_16 status "shifted|failed|skipped, db_index"
        varchar_64 source "default intake"
        bigint contact_id FK "nullable"
        int addresses_created
        json raw_snapshot
        text error_message
        datetime shifted_at "db_index"
    }

    PIPELINE_STATE {
        bigint id PK
        varchar_64 key "unique"
        json value
        datetime updated_at
    }
```

#### Table & Constraint Highlights
- **`Contact`:** Ordered by `['full_name', 'id']`. Automatically populates `full_name` from `first_name` + `last_name` in `save()` if blank. `email` is unique and nullable (`null=True, blank=True`) so contacts without emails do not collide on `""`.
- **`Address`:** Ordered by `['-is_primary', 'id']`. `source_mongo_id` enforces one-time shifting per MongoDB address entry.
- **`PipelineSyncLog`:** Ordered by `['-shifted_at', '-id']`. Preserves `raw_snapshot` (JSON-serialized BSON document) even when `PIPELINE_SHIFT_MODE=delete` removes the source document from MongoDB.
- **`PipelineState`:** Stores JSON state keyed by `key`, notably `change_stream_resume_token`.

---

## 8. Automated ETL Pipeline Specification

### 8.1 Supported Input Payload Shapes (`addressbook/pipeline/transformer.py`)
`transform_document(doc)` accepts three flexible JSON/BSON layouts:

1. **Nested Single-Address:**
   ```json
   {
     "contact": { "full_name": "Ada Lovelace", "email": "ada@analytical.io", "tags": ["math", "vip"] },
     "address": { "label": "office", "street_line1": "10 St James Sq", "city": "London", "country": "UK" },
     "metadata": { "source": "web_form" }
   }
   ```
2. **Nested Multi-Address:**
   ```json
   {
     "contact": { "full_name": "Grace Hopper", "email": "grace@navy.mil" },
     "addresses": [
       { "label": "work", "street_line1": "1400 Defense Pentagon", "city": "Arlington", "state": "VA", "zip": "22202", "country": "USA", "is_primary": true },
       { "label": "home", "street": "2121 Crystal Dr", "apt": "Apt 804", "city": "Arlington", "country_code": "US", "is_primary": false }
     ]
   }
   ```
3. **Flat Legacy Format:**
   ```json
   {
     "name": "Linus Torvalds",
     "email": "torvalds@example.org",
     "organization": "Linux Foundation",
     "tags": "kernel, open-source",
     "street": "548 Market St",
     "city": "San Francisco",
     "state": "CA",
     "zip_code": "94104",
     "country": "USA"
   }
   ```

### 8.2 Field Alias Mapping & Normalization Rules

| Target Field | Accepted Input Keys (Priority Order) | Normalization & Validation Rule |
| :--- | :--- | :--- |
| `full_name`, `first_name`, `last_name` | `contact.full_name`, `contact.name`, `full_name`, `name`; `first_name`, `last_name` | Splits `full_name` on first whitespace if `first_name` is missing; truncated to 120 / 120 / 255 chars. **Required** (`full_name` non-empty). |
| `email` | `contact.email`, `contact.email_address`, `email`, `email_address` | Trimmed, lowercased, `None` if empty. If present, must contain `@` or raises `TransformationError`. |
| `phone` | `contact.phone`, `contact.phone_number`, `contact.mobile`, `phone`, `phone_number` | Trimmed, truncated to 50 chars. |
| `company` | `contact.company`, `contact.organization`, `company`, `organization` | Trimmed, truncated to 150 chars. |
| `notes` | `contact.notes`, `metadata.notes`, `notes` | Trimmed string. |
| `tags` | `contact.tags`, `tags` | Accepts list/tuple/set or comma-separated string; lowercased, deduplicated preserving order, truncated to 64 chars each. |
| `source` | `metadata.source`, `source` | Defaults to `'intake'`, truncated to 64 chars. |
| `street_line1` | `street_line1`, `street`, `address_line1`, `line1` | **Required**, truncated to 255 chars. |
| `street_line2` | `street_line2`, `apt`, `suite`, `address_line2`, `line2` | Optional, truncated to 255 chars. |
| `city` | `city`, `town` | **Required**, truncated to 120 chars. |
| `state_province` | `state_province`, `state`, `province`, `region` | Optional, truncated to 120 chars. |
| `postal_code` | `postal_code`, `zip`, `zip_code`, `postcode` | Uppercased, truncated to 30 chars. |
| `label` | `label`, `type` | `office`/`business` → `work`; `residential`/`personal` → `home`; `delivery` → `shipping`; `billing` → `billing`; empty → `home`; others → `other`. |
| `country_code`, `country_name` | `country_code`, `country`, `country_name` | Resolves `COUNTRY_ALIASES` (`US`, `CA`, `GB`, `IN`, `AU`, `DE`, `FR`, `JP`, `SG`) or 2-letter alpha ISO code; defaults to `('US', 'United States')`. |
| `is_primary` | `is_primary`, `primary` | Boolean; defaults to `True` for the first address (`idx == 0`) and `False` for subsequent addresses when omitted. |

### 8.3 Transactional Loading & Idempotency (`addressbook/pipeline/loader.py`)
1. **Contact Resolution (`_resolve_contact`):**
   - If `email` is present, searches `Contact.objects.filter(email__iexact=payload.email).first()`.
   - When found, enriches only **blank** fields (`phone`, `company`, `notes`) without overwriting existing values.
   - Creates or retrieves `Tag` rows (`Tag.objects.get_or_create`) and associates them with the contact.
2. **Address Idempotency & Primary Enforcement:**
   - Computes `idempotency_key = mongo_id` (single address) or `f"{mongo_id}:{idx}"` (multi-address).
   - Skips address insertion if `Address.objects.filter(source_mongo_id=idempotency_key).exists()`.
   - Before inserting an address with `is_primary=True`, demotes existing primary addresses for that contact (`contact.addresses.filter(is_primary=True).update(is_primary=False)`).
3. **Audit & Post-Commit Shift:**
   - Records `PipelineSyncLog` inside `transaction.atomic()` with `SHIFTED` (if `addresses_created > 0`) or `SKIPPED` (if `0`).
   - Only **after** the transaction commits does `shift_document_to_postgres()` call `mark_shifted()` to delete or archive the MongoDB document.

### 8.4 Worker Execution & Detection Modes (`addressbook/pipeline/worker.py` & `apps.py`)
- **Auto-Start Guard (`_should_autostart_pipeline`):**
  - Requires `AUTO_START_PIPELINE=True`.
  - Under `manage.py runserver`, starts only in the main reloader child (`RUN_MAIN == 'true'`) or when `--noreload` is passed, preventing duplicate worker threads.
  - Skipped for other management commands (`migrate`, `test`, `run_pipeline`, etc.) so schema migrations and tests do not spawn background threads.
  - Automatically enabled under WSGI/ASGI servers (`config/wsgi.py`, `config/asgi.py`) unless running under `pytest`.
- **Detection Loop (`watch_loop`):**
  - Ensures MongoDB indexes and drains any pending backlog via `run_pending_sweep()`.
  - Attempts to open a MongoDB Change Stream on `insert` events (`max_await_time_ms=1000`), resuming from `PipelineState(key='change_stream_resume_token')` when present.
  - Automatically detects standalone MongoDB (`OperationFailure` codes `40573` or `136`) and switches to `polling` mode (`stop_event.wait(PIPELINE_POLL_INTERVAL)`).
  - Handles transient `PyMongoError` disconnects by transitioning to `reconnecting` and retrying after `max(interval, 2.0)` seconds.

---

## 9. REST API & Web Dashboard Specification

### 9.1 HTTP Endpoints (`addressbook/urls.py`, `addressbook/views.py`)

| Method & Endpoint | View Function | Request / Query Parameters | Response & Status Codes |
| :--- | :--- | :--- | :--- |
| `GET /` | `dashboard` | None | `200 OK` HTML (`addressbook/dashboard.html`) |
| `GET /api/intake/` | `intake_records` | `?status=pending\|processing\|failed\|shifted`, `?limit=50` (max `200`) | `200 OK`: `{ counts, documents }` / `503` if MongoDB unavailable |
| `POST /api/intake/` | `intake_records` | JSON object (nested or flat contact + address) | `201 Created`: `{ message, mongo_id, document }` / `400` invalid or empty JSON / `503` MongoDB error |
| `POST /api/intake/<mongo_id>/retry/` | `retry_intake_record` | Path parameter `mongo_id` (24-char hex ObjectId) | `200 OK`: `{ message }` / `404` if failed doc not found / `503` MongoDB error |
| `GET /api/pipeline/status/` | `pipeline_status` | None | `200 OK`: `{ worker, mongo: { connected, error, counts, documents }, postgres: {...}, logs }` |
| `POST /api/pipeline/trigger/` | `trigger_pipeline` | None | `200 OK`: `{ summary: { processed, shifted, skipped, failed } }` / `503` MongoDB error |
| `GET /api/contacts/` | `contacts_list` | `?q=` (name/email/phone/company/street/city/postal), `?country=` (ISO-2), `?tag=` | `200 OK`: `{ contacts: [...], tags: [...] }` (up to 100 contacts) |
| `GET /api/contacts/<id>/` | `contact_detail` | Path parameter `contact_id` | `200 OK`: `{ contact }` / `404` not found |
| `DELETE /api/contacts/<id>/` | `contact_detail` | Path parameter `contact_id` | `200 OK`: `{ deleted: true, id }` / `404` not found |
| `POST /api/contacts/<id>/addresses/` | `add_address_for_contact` | JSON address object (`label`, `street_line1`, `city`, etc.) | `201 Created`: `{ message, mongo_id }` / `400` invalid JSON / `404` contact missing / `503` MongoDB error |
| `GET /admin/` | Django Admin | Standard Django admin auth | `Contact`, `Address`, `Tag`, `PipelineSyncLog` (read-only), `PipelineState` |

> **Note:** All JSON API endpoints (`intake_records`, `retry_intake_record`, `trigger_pipeline`, `contact_detail`, `add_address_for_contact`) use `@csrf_exempt` for frictionless API/curl integration.

### 9.2 API Request & Response Examples

**1. Stage a Contact in MongoDB (`POST /api/intake/`)**
```bash
curl -X POST http://127.0.0.1:8000/api/intake/ \
  -H "Content-Type: application/json" \
  -d '{
    "contact": {
      "full_name": "Ada Lovelace",
      "email": "ada@analytical.io",
      "tags": ["math", "vip"]
    },
    "address": {
      "label": "office",
      "street_line1": "10 St James Sq",
      "city": "London",
      "country": "United Kingdom",
      "is_primary": true
    }
  }'
```
Response (`201 Created`):
```json
{
  "message": "Record stored in MongoDB intake queue for automated pipeline processing.",
  "mongo_id": "67a1f3b2c9e123456789abcd",
  "document": {
    "_id": "67a1f3b2c9e123456789abcd",
    "pipeline_status": "pending",
    "created_at": "2026-12-09T05:50:00+00:00"
  }
}
```

**2. Query Normalized Contacts (`GET /api/contacts/?q=London&tag=vip`)**
```json
{
  "contacts": [
    {
      "id": 1,
      "first_name": "Ada",
      "last_name": "Lovelace",
      "full_name": "Ada Lovelace",
      "email": "ada@analytical.io",
      "tags": ["math", "vip"],
      "addresses": [
        {
          "id": 1,
          "label": "work",
          "label_display": "Work",
          "street_line1": "10 St James Sq",
          "city": "London",
          "country_code": "GB",
          "country_name": "United Kingdom",
          "is_primary": true,
          "source_mongo_id": "67a1f3b2c9e123456789abcd"
        }
      ]
    }
  ],
  "tags": ["math", "vip"]
}
```

**3. Trigger Manual Sweep (`POST /api/pipeline/trigger/`) & Retry Failed Doc (`POST /api/intake/<mongo_id>/retry/`)**
- Trigger response (`200 OK`): `{ "summary": { "processed": 1, "shifted": 1, "skipped": 0, "failed": 0 } }`
- Retry response (`200 OK`): `{ "message": "Document 67a1f3b2c9e123456789abcd queued for retry." }`

### 9.3 Interactive Dashboard (`addressbook/templates/addressbook/dashboard.html`)
- **Live Pipeline Banner:** Displays worker status pill (`running`, `mode`), manual **Run Pipeline Sweep Now** trigger, and **Auto-Refresh (2s)** toggle.
- **4-Stage Telemetry Cards:** MongoDB Intake Queue count, Shifted/Failed counts, PostgreSQL Contacts count, and PostgreSQL Addresses count.
- **Dual Intake Panel:**
  - *Contact Form:* Structured fields staging `{ contact, address, metadata: { source: "web_form" } }`.
  - *Raw Document JSON Console:* Includes one-click sample templates (**Nested Multi-Address**, **Flat Legacy JSON**, **Invalid Doc Error Demo**).
- **Relational Address Book Panel:** Debounced search (`?q=`), dynamic tag filter dropdown (`?tag=`), nested address cards with `Primary` badge and `source_mongo_id`, **+ Address** modal to stage extra addresses via MongoDB, and **Delete** action.
- **Queue & Audit Tables:** Real-time MongoDB staging queue (with **Retry** button on `failed` documents) alongside the PostgreSQL `PipelineSyncLog` table.

---

## 10. Engineering Design Decisions & Trade-offs

| Design Choice | Rationale | Trade-off / Alternative Considered |
| :--- | :--- | :--- |
| **MongoDB Staging Before PostgreSQL** | Decouples intake availability from strict relational validation; preserves malformed payloads in `failed` state for inspection and retry. | Adds operational dependency on MongoDB rather than validating synchronously in Django views. |
| **Change Streams + Polling Fallback** | Provides sub-second event-driven processing on replica sets (`rs0`) while automatically degrading to `PIPELINE_POLL_INTERVAL` polling on standalone MongoDB (`OperationFailure` codes `40573`/`136`). | Requires persisting `change_stream_resume_token` in `PipelineState` and handling `OperationFailure` topology errors. |
| **Atomic Claims via `find_one_and_update`** | Prevents race conditions if multiple workers or a manual `/api/pipeline/trigger/` sweep run concurrently against the same `pending` document. | Claims one document per `find_one_and_update` call in `claim_next_pending_batch()`, trading slight per-doc round-trip overhead for strict concurrency safety. |
| **`source_mongo_id` Idempotency Key** | Guarantees at-least-once ETL execution produces exactly-once `Address` rows (`<mongo_id>` or `<mongo_id>:<idx>`), even on crash before `mark_shifted()`. | Assumes one MongoDB document maps deterministically to its ordered `addresses` array. |
| **`raw_snapshot` in `PipelineSyncLog`** | Allows `PIPELINE_SHIFT_MODE=delete` to keep the MongoDB queue lean without losing audit traceability of the original payload. | Duplicates raw JSON inside PostgreSQL `JSONField`, increasing relational storage proportionally to intake volume. |
| **Guarded In-Process Daemon Thread** | Enables zero-config local `runserver` demos (`AUTO_START_PIPELINE=True`) while avoiding duplicate threads under Django's autoreloader (`RUN_MAIN == 'true'`) and skipping `migrate`/`test`. | Multi-worker production deployments should set `AUTO_START_PIPELINE=False` and run `python manage.py run_pipeline` separately. |

---

## 11. Codebase Structure & Module Ownership

### 11.1 Directory Layout

```text
address_book/
├── .env.example                          # Environment configuration template
├── docker-compose.yml                    # PostgreSQL 16 + MongoDB 8 (replica set rs0)
├── manage.py                             # Django CLI entry point
├── requirements.txt                      # Python dependencies
├── README.md                             # Quick-start guide
├── PROJECT_DOCUMENT.md                   # Comprehensive project documentation
├── Address_Book_Project_Document.pdf     # Printable PDF specification
├── config/
│   ├── __init__.py
│   ├── asgi.py                           # ASGI entry point
│   ├── settings.py                       # Django, MongoDB, PostgreSQL & pipeline settings
│   ├── urls.py                           # Root URL router (/admin/ + addressbook.urls)
│   └── wsgi.py                           # WSGI entry point
└── addressbook/
    ├── __init__.py
    ├── admin.py                          # Admin registrations & AddressInline
    ├── apps.py                           # Auto-start pipeline guard in ready()
    ├── models.py                         # Contact, Tag, Address, PipelineSyncLog, PipelineState
    ├── mongo.py                          # PyMongo client, index creation, atomic claim/shift/retry
    ├── tests.py                          # 11 unit, integration, threading, and API tests
    ├── urls.py                           # App URL routes (/ and /api/*)
    ├── views.py                          # Dashboard & REST JSON endpoints
    ├── management/
    │   └── commands/
    │       └── run_pipeline.py           # CLI worker (--once, --poll-interval, --batch-size, --shift-mode)
    ├── migrations/
    │   └── 0001_initial.py               # Initial relational schema migration
    ├── pipeline/
    │   ├── __init__.py                   # Public pipeline exports
    │   ├── loader.py                     # Transactional PostgreSQL loader & email merge
    │   ├── transformer.py                # Schema normalization & TransformationError validation
    │   └── worker.py                     # Change Stream + polling watch_loop & sweep runner
    └── templates/
        └── addressbook/
            └── dashboard.html            # Single-page dark-mode Dashboard UI
```

### 11.2 Team Division (3-Engineer Breakdown)

| Role | Owned Modules | Responsibilities |
| :--- | :--- | :--- |
| **Person 1: Storage & Infra Engineer** | `config/settings.py`, `docker-compose.yml`, `.env.example`, `models.py`, `migrations/`, `admin.py`, `mongo.py` | Container orchestration, PostgreSQL schema & indexes, Django Admin, PyMongo client, atomic claim/shift/retry helpers |
| **Person 2: ETL & Pipeline Engineer** | `pipeline/transformer.py`, `pipeline/loader.py`, `pipeline/worker.py`, `run_pipeline.py`, `apps.py` | Schema normalization, validation, atomic PostgreSQL upsert/merge, idempotency, Change Stream & polling worker, CLI |
| **Person 3: API & Frontend Engineer** | `config/urls.py`, `addressbook/urls.py`, `views.py`, `templates/addressbook/dashboard.html` | Intake & contact REST APIs, search/tag/country filtering, live dashboard UI, retry & modal workflows |

---

## 12. Setup, Deployment & Operations Runbook

### 12.1 Local Development with Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up -d
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
Access the dashboard at `http://127.0.0.1:8000/` and Django Admin at `http://127.0.0.1:8000/admin/`.

### 12.2 Running Without PostgreSQL (SQLite Fallback)
Set `DB_ENGINE=sqlite` in `.env` (MongoDB must still be running on `MONGO_URI`), then run `python manage.py migrate` and `python manage.py runserver`.

### 12.3 Standalone Worker Mode (Production / Decoupled Processes)
When running multiple web workers (e.g., Gunicorn/Uvicorn) or separating web and ETL processes:
1. Set `AUTO_START_PIPELINE=False` in `.env` for the web server process.
2. Run the pipeline worker as a dedicated process:
   ```bash
   python manage.py run_pipeline
   ```
3. Useful CLI flags for `run_pipeline`:
   - `--once`: Drain all currently pending documents and exit (ideal for cron/batch jobs).
   - `--poll-interval <seconds>`: Override `PIPELINE_POLL_INTERVAL`.
   - `--batch-size <n>`: Override `PIPELINE_BATCH_SIZE`.
   - `--shift-mode delete|archive`: Override `PIPELINE_SHIFT_MODE`.

### 12.4 Failure Triage & Recovery
- **MongoDB Disconnected:** Intake routes return `503 Service Unavailable`; worker status switches to `waiting_for_mongo` or `reconnecting` and resumes automatically once MongoDB recovers.
- **Validation Errors:** Failed documents remain visible in the **MongoDB Staging Collection** table with `pipeline_status="failed"` and their `error_message`. After correcting the document in MongoDB, trigger `POST /api/intake/<mongo_id>/retry/` (or click **Retry** in the UI).
- **Duplicate Replay:** If a document is reprocessed (e.g., in `archive` mode or after a crash before `mark_shifted()`), `source_mongo_id` prevents duplicate `Address` inserts and logs `PipelineSyncLog(status="skipped")`.

---

## 13. Testing & Verification Strategy

The automated test suite in `addressbook/tests.py` comprises **11 test cases** across 5 test classes:

| Test Class | Tests | Scope & Coverage |
| :--- | :---: | :--- |
| `TransformerUnitTests` | 3 | Nested multi-address normalization, flat legacy format mapping, `TransformationError` on missing city/name |
| `MongoPipelineIntegrationTests` | 4 | Live MongoDB sweep & delete shift, email-based contact merge across multiple submissions, `source_mongo_id` idempotency in `archive` mode, failure marking & retry recovery |
| `WatchLoopThreadingTests` | 2 | Background `watch_loop` detecting direct external MongoDB inserts (without `pipeline_status`), `run_pipeline --once` management command |
| `ChangeStreamUnitTests` | 1 | Mocked Change Stream `insert` event handling and `PipelineState` resume token persistence |
| `ApiAndUiTests` | 1 | End-to-end flow: dashboard `GET /`, `POST /api/intake/`, `POST /api/pipeline/trigger/`, `GET /api/contacts/?q=&tag=`, `POST /api/contacts/<id>/addresses/`, `GET /api/pipeline/status/`, `DELETE /api/contacts/<id>/` |

Run the full test suite (requires a reachable local MongoDB instance on `127.0.0.1:27017`; uses `address_book_test_db` and cleans up after each test):
```bash
python manage.py test
```

---

## 14. Security, Limitations & Next Steps

### 14.1 Security & Production Hardening
1. **Secrets & Debug Flags:** Replace the fallback `DJANGO_SECRET_KEY`, set `DJANGO_DEBUG=False`, and restrict `DJANGO_ALLOWED_HOSTS` before deploying outside localhost.
2. **API Authentication & CSRF:** JSON endpoints currently use `@csrf_exempt` and require no authentication to support rapid demo and external webhook testing. In production, enforce token/session authentication and/or CSRF protection.
3. **MongoDB Change Stream Topology:** `docker-compose.yml` configures `mongo:8` as single-node replica set `rs0` so Change Streams work out of the box. If connecting to an external standalone MongoDB instance, the worker automatically falls back to polling.
4. **Shift Mode Selection:** Use `PIPELINE_SHIFT_MODE=delete` to keep the MongoDB staging queue small (`PipelineSyncLog.raw_snapshot` preserves the original payload in PostgreSQL), or `PIPELINE_SHIFT_MODE=archive` for short-term MongoDB-side retention.

### 14.2 Current Limitations & Recommended Next Steps
- **Result Pagination:** `GET /api/contacts/` returns up to `100` contacts (`qs[:100]`); add cursor or page-number pagination for large datasets.
- **Contact Profile Updates:** Existing contacts matched by email only enrich blank `phone`, `company`, and `notes` fields; add explicit `PATCH /api/contacts/<id>/` or configurable overwrite semantics if needed.
- **Stuck `processing` Recovery:** If a worker crashes mid-batch while a document is in `processing`, add a stale-claim timeout reaper to reset orphaned `processing` documents back to `pending`.
