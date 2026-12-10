# Django Address Book (MongoDB Intake -> Automated Pipeline -> PostgreSQL)

A Django-based Address Book application that stages incoming contact and address records as flexible documents in **MongoDB**, automatically detects new entries, transforms them into a normalized relational schema, and shifts them into **PostgreSQL**.

## Architecture

1. **Incoming Document Store (`addressbook/mongo.py`)**
   - Incoming form submissions, JSON payloads, or external inserts land in MongoDB (`address_book_intake.incoming_addresses`).
   - Supports nested (`{ contact, address }`, `{ contact, addresses: [...] }`) and flat legacy JSON documents.

2. **Document-to-Relational Transformer (`addressbook/pipeline/transformer.py`)**
   - Normalizes names (`full_name` <-> `first_name` / `last_name`), emails, phone numbers, tags, address labels (`home`, `work`, `billing`, `shipping`, `other`), and countries (`"USA"` / `"United States"` -> ISO code `US`).

3. **Automated Detection & Shift Pipeline (`addressbook/pipeline/worker.py`, `loader.py`)**
   - **Real-time Change Streams** when connected to a MongoDB Replica Set (persisting resume tokens in `PipelineState`).
   - **Automatic Polling Fallback** when running against standalone MongoDB (`127.0.0.1:27017`).
   - Atomically claims documents (`pending` -> `processing`), merges contacts by email inside `transaction.atomic()`, creates normalized `Address` and `Tag` rows idempotently (`source_mongo_id`), logs a `PipelineSyncLog` audit snapshot, and shifts the processed document out of MongoDB (`delete` or `archive` mode).
   - Runs automatically in the background during `runserver` (`AUTO_START_PIPELINE=True`) or as a standalone worker via `python manage.py run_pipeline`.

## Relational Schema (PostgreSQL)

- `Contact`: normalized person/company metadata (`first_name`, `last_name`, `full_name`, `email`, `phone`, `company`, `notes`, `tags`)
- `Tag`: many-to-many contact tags
- `Address`: normalized street, city, state/province, postal code, ISO country code/name, `label`, `is_primary`, `source_mongo_id`
- `PipelineSyncLog`: audit trail of every shifted/failed document with raw snapshot
- `PipelineState`: stores Change Stream resume tokens

## Setup

1. Configure environment variables (copy `.env.example` to `.env`):
   ```bash
   cp .env.example .env
   ```
   Ensure PostgreSQL and MongoDB are running (or start them via `docker compose up -d`).
   For local development without a PostgreSQL server, set `DB_ENGINE=sqlite` in `.env`.

2. Install dependencies and run migrations:
   ```bash
   pip install -r requirements.txt
   python manage.py migrate
   ```

3. Start the Django server (auto-starts the background pipeline):
   ```bash
   python manage.py runserver
   ```
   Or run the pipeline worker in its own process (`AUTO_START_PIPELINE=False` in `.env`):
   ```bash
   python manage.py run_pipeline
   ```

4. Run the test suite:
   ```bash
   python manage.py test
   ```

