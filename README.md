# Backend Services Documentation

## Overview

The backend consists of three FastAPI microservices that form the
core of the IoT platform's data pipeline:

1. **Device Registration Service** — Manages device identity,
   generates secure MQTT credentials (SHA-256 hashed), verifies
   devices with EMQX, and stores metadata in PostgreSQL.

2. **Data Ingestion Service** — Subscribes to MQTT topics, receives
   telemetry payloads, runs real-time anomaly detection, writes
   data to InfluxDB, and sends heartbeats to update `last_seen`.

3. **Device Shadow Service** — Maintains a virtual state store
   (reported + desired) for each device, computes deltas, and
   notifies devices of pending changes via MQTT. Works even when
   devices are offline.

All services follow a strict separation-of-concerns architecture
with dedicated modules for config, models, business logic, storage,
and routing.

---

## Project Structure

```
backend/
├── pyproject.toml              # uv project, deps, ruff config
├── requirements.txt            # pinned deps (generated)
├── uv.lock                     # lockfile
├── device-registration-service/
│   ├── main.py                 # App factory + startup
│   ├── config.py               # Env vars
│   ├── database.py             # SQLAlchemy engine/session/Base
│   ├── models.py               # ORM Device table
│   ├── schemas.py              # Pydantic request/response models
│   ├── security.py             # Token generation + SHA-256 hashing
│   ├── repository.py           # DeviceRepository CRUD + auth
│   ├── routes.py               # APIRouter endpoints
│   └── Dockerfile
├── data-ingestion-service/
│   ├── main.py                 # App factory + startup
│   ├── config.py               # Env vars + constants
│   ├── models.py               # Pydantic telemetry schemas
│   ├── anomaly.py              # AnomalyDetector (Z-score)
│   ├── storage.py              # TelemetryStorage (InfluxDB)
│   ├── mqtt_listener.py        # MQTTListener (MQTT + heartbeat)
│   ├── routes.py               # APIRouter endpoints
│   └── Dockerfile
├── device-shadow-service/
│   ├── main.py                 # App factory + startup
│   ├── config.py               # Env vars + MQTT topics
│   ├── database.py             # SQLAlchemy engine/session/Base
│   ├── models.py               # ORM DeviceShadow table (JSONB)
│   ├── schemas.py              # Pydantic shadow schemas
│   ├── repository.py           # ShadowRepository + delta logic
│   ├── mqtt_listener.py        # ShadowMQTTListener (report/delta)
│   ├── routes.py               # APIRouter endpoints
│   └── Dockerfile
```

---

## Service 1: Device Registration Service

### Purpose

The identity manager. Handles device onboarding, generates unique
device IDs and MQTT credentials (hashed with SHA-256), provides
an EMQX HTTP Auth verification endpoint, supports token rotation
and device revocation, and stores metadata in PostgreSQL.

### Module Breakdown

#### `config.py`
Reads environment variables with sensible defaults:
- `DATABASE_URL` — PostgreSQL connection string
- `HOST` / `PORT` — Server bind address

#### `database.py`
SQLAlchemy infrastructure:
- `engine` — Connection pool to PostgreSQL
- `SessionLocal` — Session factory for request-scoped DB access
- `Base` — Declarative base for ORM models
- `init_db()` — Creates all tables on startup

#### `models.py`
Defines the `Device` ORM table:

| Column              | Type     | Constraints       |
|---------------------|----------|-------------------|
| `device_id`         | String   | PK, indexed       |
| `device_type`       | String   | NOT NULL          |
| `firmware_version`  | String   | NOT NULL          |
| `mqtt_username`     | String   | UNIQUE, NOT NULL  |
| `mqtt_token_hash`   | String   | NOT NULL          |
| `status`            | String   | DEFAULT "active"  |
| `created_at`        | DateTime | DEFAULT now()     |
| `last_seen`         | DateTime | Nullable          |

> **Security:** Tokens are stored as SHA-256 hashes. The plaintext
> token is returned to the caller **only once** during registration
> or rotation.

#### `schemas.py`
Pydantic models for API validation:
- `DeviceRegistration` — Request body for registration
- `DeviceCredentials` — One-time credential response (username
  + token)
- `DeviceResponse` — Full device record (no token exposed)
- `DeviceSummary` — Lightweight list view
- `VerifyRequest` — EMQX HTTP Auth payload (username + password)
- `VerifyResponse` — Auth result (allow/deny + device_id)

#### `security.py`
Token utilities:
- `generate_token()` — Generates a 64-char hex token
- `hash_token(token)` — SHA-256 hashes a token for storage
- `verify_token(plain, hash)` — Compares plaintext against hash

#### `repository.py`
`DeviceRepository` class — all DB operations:
- `create(device_type, firmware_version)` — Generates UUID,
  MQTT username, and hashed token. Returns
  `(device, plaintext_token)`.
- `get_by_id(device_id)` — Fetches single device
- `get_by_username(username)` — Lookup by MQTT username
- `list_all()` — Returns all devices
- `verify_credentials(username, password)` — Validates MQTT
  credentials against stored hash. Checks device is active.
  Called by EMQX HTTP Auth.
- `rotate_token(device_id)` — Generates new token, updates hash.
  Returns `(device, new_plaintext_token)`.
- `update_last_seen(device_id)` — Sets `last_seen` to now

Takes a SQLAlchemy `Session` as constructor arg, making it
testable with mock sessions.

#### `routes.py`
FastAPI `APIRouter` with endpoints:

| Method | Path                                  | Description                    |
|--------|---------------------------------------|--------------------------------|
| GET    | `/health`                             | Service health check           |
| POST   | `/v1/register`                        | Register device, get creds     |
| POST   | `/v1/verify`                          | EMQX HTTP Auth verification    |
| GET    | `/v1/device/{device_id}`              | Get device by ID               |
| GET    | `/v1/devices`                         | List all devices               |
| POST   | `/v1/device/{device_id}/rotate-token` | Rotate MQTT token              |
| PATCH  | `/v1/device/{device_id}/status`       | Update status (active/revoked) |
| POST   | `/v1/device/{device_id}/heartbeat`    | Update last_seen timestamp     |

#### `main.py`
Thin app factory:
- Creates `FastAPI` instance
- Includes router
- Runs `init_db()` on startup
- Starts uvicorn server

### API Examples

**Register a device:**
```bash
POST /v1/register
Content-Type: application/json

{
    "device_type": "temperature_sensor",
    "firmware_version": "1.0.0"
}
```

**Response (token shown only once):**
```json
{
    "device_id": "a1b2c3d4-...",
    "mqtt_username": "device_a1b2c3d4",
    "mqtt_token": "9f8a7b6c5d3e2f1a..."
}
```

**Verify credentials (EMQX HTTP Auth):**
```bash
POST /v1/verify
Content-Type: application/json

{
    "username": "device_a1b2c3d4",
    "password": "9f8a7b6c5d3e2f1a..."
}
```

**Success (200):**
```json
{
    "result": "allow",
    "device_id": "a1b2c3d4-..."
}
```

**Failure (403):**
```json
{
    "detail": "Invalid credentials"
}
```

**Rotate token:**
```bash
POST /v1/device/a1b2c3d4-.../rotate-token
```

**Response (new token shown only once):**
```json
{
    "device_id": "a1b2c3d4-...",
    "mqtt_username": "device_a1b2c3d4",
    "mqtt_token": "new_token_here..."
}
```

**Revoke a device:**
```bash
PATCH /v1/device/a1b2c3d4-.../status?status=revoked
```

**Response:**
```json
{
    "device_id": "a1b2c3d4-...",
    "status": "revoked"
}
```

---

## Service 2: Data Ingestion Service

### Purpose

The data collector. Subscribes to MQTT telemetry topics, parses
incoming JSON payloads, runs real-time anomaly detection using
Z-score analysis, writes time-stamped data points to InfluxDB,
and sends heartbeats to the registration service to update
`last_seen` timestamps.

### Module Breakdown

#### `config.py`
Environment variables and constants:

| Variable                   | Default                  | Description              |
|----------------------------|--------------------------|--------------------------|
| `EMQX_HOST`                | `emqx`                   | MQTT broker hostname     |
| `EMQX_PORT`                | `1883`                   | MQTT broker port         |
| `TELEMETRY_DB_URL`         | `http://influxdb:8086`   | InfluxDB URL             |
| `INFLUXDB_USER`            | `root`                   | InfluxDB username        |
| `INFLUXDB_PASSWORD`        | `password`               | InfluxDB password        |
| `INFLUXDB_DB`              | `iot_telemetry`          | InfluxDB database name   |
| `REGISTRATION_SERVICE_URL` | `http://device-...:8000` | Registration service URL |
| `HISTORY_WINDOW`           | `10`                     | Z-score sample count     |
| `Z_SCORE_THRESHOLD`        | `3.0`                    | Anomaly threshold        |
| `MQTT_TOPIC`               | `device/+/telemetry`     | Subscription pattern     |
| `MQTT_QOS`                 | `1`                      | Quality of service level |

#### `models.py`
Pydantic schemas for data validation:
- `TelemetryPayload` — Incoming MQTT message structure
- `TelemetryPoint` — Internal representation with anomaly flag

#### `anomaly.py`
`AnomalyDetector` class:
- Maintains per-device, per-metric rolling history using `deque`
- `_calculate_z_score()` — Computes Z-score of latest value
  against the rolling window
- `check(device_id, readings)` — Returns `True` if any metric's
  Z-score exceeds the threshold (3-sigma default)
- Guards against division by zero when std_dev is 0

#### `storage.py`
`TelemetryStorage` class — InfluxDB wrapper:
- `_connect()` — Parses URL, creates client, ensures DB exists
- `is_available` — Property checking if client is connected
- `write_telemetry(...)` — Writes a data point with device_id and
  anomaly tags
- `get_latest(device_id)` — Queries the most recent reading for
  a device

Uses the `influxdb` 1.x Python client (matching the `influxdb:1.8`
Docker image).

#### `mqtt_listener.py`
`MQTTListener` class:
- Takes `TelemetryStorage` and `AnomalyDetector` as constructor
  args (dependency injection)
- `_on_connect()` — Subscribes to `device/+/telemetry` on connect
- `_on_message()` — Parses JSON payload, runs anomaly detection,
  writes to InfluxDB, sends heartbeat to registration service
- `_send_heartbeat(device_id)` — POSTs to registration service
  `/v1/device/{id}/heartbeat` with 2s timeout (failures logged
  at debug level, non-blocking)
- `start()` — Launches MQTT loop in a daemon thread
- `is_connected` — Property for health check endpoint

#### `routes.py`
FastAPI `APIRouter` with endpoints:

| Method | Path                                  | Description                |
|--------|---------------------------------------|----------------------------|
| GET    | `/health`                             | Service + MQTT + DB health |
| GET    | `/v1/telemetry/{device_id}/latest`    | Latest reading for device  |

#### `main.py`
Thin app factory:
- Creates `TelemetryStorage`, `AnomalyDetector`, `MQTTListener`
- Wires dependencies via `init_routes(storage, listener)`
- Starts MQTT listener thread on startup
- Starts uvicorn server

### MQTT Payload Format

Devices publish JSON to `device/{deviceId}/telemetry`:

```json
{
    "deviceId": "a1b2c3d4-...",
    "readings": {
        "temperature": 25.5,
        "humidity": 50.2
    },
    "timestamp": 1721400000
}
```

If `timestamp` is omitted, server time is used.

### InfluxDB Data Point Structure

Each telemetry reading is stored as:

| Field           | Value                       |
|-----------------|-----------------------------|
| measurement     | `telemetry`                 |
| time            | Parsed from timestamp       |
| tags.device_id  | Device UUID                 |
| tags.is_anomaly | `"true"` or `"false"`       |
| fields.*        | All metrics + `anomaly_flag`|

---

## Service 3: Device Shadow Service

### Purpose

The state manager. Maintains a virtual twin for each device
with a `reported` state (from the device) and a `desired` state
(from the cloud). Computes the delta between them and publishes
it to the device via MQTT so the device can converge its state.
Works even when devices are offline — desired state persists
until the device reconnects and picks it up.

### Module Breakdown

#### `config.py`
Environment variables and MQTT topic patterns:

| Variable               | Default                    | Description              |
|------------------------|----------------------------|--------------------------|
| `DATABASE_URL`         | `postgresql://...`         | PostgreSQL connection    |
| `EMQX_HOST`            | `emqx`                     | MQTT broker hostname     |
| `EMQX_PORT`            | `1883`                     | MQTT broker port         |
| `MQTT_QOS`             | `1`                        | Quality of service level |
| `SHADOW_REPORT_TOPIC`  | `device/+/shadow/report`   | Subscribe: device reports|
| `SHADOW_DELTA_TOPIC`   | `device/{id}/shadow/delta` | Publish: delta to device |

#### `database.py`
SQLAlchemy infrastructure (shared PostgreSQL with registration
service):
- `engine`, `SessionLocal`, `Base`, `init_db()`

#### `models.py`
Defines the `DeviceShadow` ORM table:

| Column        | Type     | Constraints      |
|---------------|----------|------------------|
| `device_id`   | String   | PK, indexed      |
| `reported`    | JSONB    | DEFAULT {}       |
| `desired`     | JSONB    | DEFAULT {}       |
| `version`     | Integer  | DEFAULT 0        |
| `reported_at` | DateTime | Nullable         |
| `desired_at`  | DateTime | Nullable         |
| `updated_at`  | DateTime | DEFAULT now()    |

> **Versioning:** Every update increments `version` for
> optimistic locking and conflict detection.

#### `schemas.py`
Pydantic models for API validation:
- `ShadowState` — Reported + desired state container
- `ShadowResponse` — Full shadow with computed delta
- `UpdateDesiredRequest` — Set desired state from cloud
- `UpdateReportedRequest` — Set reported state from device
- `DeltaMessage` — MQTT delta payload structure

#### `repository.py`
`ShadowRepository` class — all shadow DB operations:
- `get_or_create(device_id)` — Fetches or creates shadow
- `get(device_id)` — Fetches existing shadow
- `update_reported(device_id, reported)` — Saves device state,
  increments version
- `update_desired(device_id, desired)` — Saves cloud target,
  increments version
- `clear_desired(device_id)` — Removes desired state
- `get_delta(device_id)` — Computes keys in `desired` that
  differ from `reported`

`_compute_delta(reported, desired)` — Utility function that
returns the diff between desired and reported state.

#### `mqtt_listener.py`
`ShadowMQTTListener` class:
- `_on_connect()` — Subscribes to `device/+/shadow/report`
- `_on_message()` — Parses reported state, saves to DB,
  computes delta, publishes delta if non-empty
- `_publish_delta(...)` — Publishes to
  `device/{id}/shadow/delta` with version number
- `start()` — Launches MQTT loop in a daemon thread
- `is_connected` — Property for health check

#### `routes.py`
FastAPI `APIRouter` with endpoints:

| Method | Path                                    | Description              |
|--------|-----------------------------------------|--------------------------|
| GET    | `/health`                               | Service health check     |
| GET    | `/v1/device/{device_id}/shadow`         | Get full shadow + delta  |
| PATCH  | `/v1/device/{device_id}/shadow/desired` | Set desired state        |
| DELETE | `/v1/device/{device_id}/shadow/desired` | Clear desired state      |
| POST   | `/v1/device/{device_id}/shadow/reported`| Update reported state    |

#### `main.py`
Thin app factory:
- Creates `FastAPI` instance
- Includes router
- Runs `init_db()` on startup
- Starts `ShadowMQTTListener` thread on startup
- Starts uvicorn server

### Shadow Flow

```
1. Device publishes reported state
   device/{id}/shadow/report
   {"deviceId": "...", "reported": {"led": "off"}}

2. Shadow service saves reported state
   -> version incremented
   -> delta computed (desired vs reported)

3. If delta exists, publish to device
   device/{id}/shadow/delta
   {"deviceId": "...", "delta": {"led": "on"}, "version": 3}

4. Device receives delta
   -> applies changes
   -> publishes new reported state
   -> cycle repeats until delta is empty

5. Cloud can set desired anytime
   PATCH /v1/device/{id}/shadow/desired
   {"desired": {"led": "on"}}
   -> device picks up on next report cycle
   -> works even if device was offline
```

### API Examples

**Get shadow state:**
```bash
GET /v1/device/a1b2c3d4-.../shadow
```

**Response:**
```json
{
    "device_id": "a1b2c3d4-...",
    "reported": {"led": "off", "threshold": 25},
    "desired": {"led": "on", "threshold": 30},
    "delta": {"led": "on", "threshold": 30},
    "version": 3,
    "reported_at": "2025-07-19T17:00:00",
    "desired_at": "2025-07-19T17:05:00"
}
```

**Set desired state (cloud → device):**
```bash
PATCH /v1/device/a1b2c3d4-.../shadow/desired
Content-Type: application/json

{
    "desired": {"led": "on", "threshold": 30}
}
```

**Clear desired state:**
```bash
DELETE /v1/device/a1b2c3d4-.../shadow/desired
```

---

## End-to-End Device Lifecycle

```
1. REGISTER
   POST /v1/register
   -> Returns device_id, mqtt_username, mqtt_token (once)

2. EMQX AUTH
   Device connects to EMQX with credentials
   -> EMQX calls POST /v1/verify
   -> Registration service validates hash + status
   -> 200 = allow, 403 = deny

3. TELEMETRY
   Device publishes to device/{id}/telemetry
   -> Ingestion service receives message
   -> Anomaly detection runs (Z-score)
   -> Data written to InfluxDB
   -> Heartbeat sent to registration service
   -> last_seen updated in PostgreSQL

4. QUERY
   GET /v1/telemetry/{device_id}/latest
   -> Returns most recent reading from InfluxDB

5. SHADOW
   Device publishes to device/{id}/shadow/report
   -> Shadow service saves reported state
   -> Delta computed and published to device
   -> Device converges to desired state

   Cloud sets desired via API:
   PATCH /v1/device/{id}/shadow/desired
   -> Persists even if device is offline
   -> Device picks up on next report cycle

6. MANAGE
   POST /v1/device/{id}/rotate-token   -> New credentials
   PATCH /v1/device/{id}/status        -> Revoke/suspend
   GET /v1/devices                     -> List all devices
```

---

## Infrastructure (Docker Compose)

| Service                       | Image               | Port  | Purpose            |
|-------------------------------|---------------------|-------|--------------------|
| `postgres`                    | `postgres:14-alpine`| 5432  | Device metadata DB |
| `emqx`                        | `emqx/emqx:latest`  | 1883  | MQTT broker        |
| `influxdb`                    | `influxdb:1.8`      | 8086  | Time-series storage|
| `frps` / `frp`                | `shibao/frps`       | 7000  | Secure tunnel      |
| `device-registration-service` | Built from Dockerfile| 8000 | Registration API   |
| `data-ingestion-service`      | Built from Dockerfile| 8000 | Ingestion + MQTT   |
| `device-shadow-service`       | Built from Dockerfile| 8002 | Device shadow      |

### Environment Variables (Docker Compose)

**device-registration-service:**
- `DATABASE_URL` — PostgreSQL connection string

**data-ingestion-service:**
- `EMQX_HOST` / `EMQX_PORT` — MQTT broker connection
- `TELEMETRY_DB_URL` / `INFLUXDB_USER` / `INFLUXDB_PASSWORD` /
  `INFLUXDB_DB` — InfluxDB connection
- `REGISTRATION_SERVICE_URL` — URL for heartbeat calls

**device-shadow-service:**
- `DATABASE_URL` — PostgreSQL connection string (shared)
- `EMQX_HOST` / `EMQX_PORT` — MQTT broker connection

### EMQX HTTP Auth Configuration

EMQX is configured via `emqx.conf` (mounted into the container at
`/opt/emqx/etc/emqx.conf`). It delegates MQTT authentication to
the device-registration-service:

1. Device sends MQTT CONNECT with `username` + `password`
2. EMQX sends `POST /v1/verify` with `{"username", "password",
   "clientid"}` to the registration service
3. Registration service validates the token hash + device status
4. **200** = connection allowed, **403** = connection denied

The dashboard is available at `http://localhost:18083`.

EMQX depends on `device-registration-service` being up before
accepting connections (configured in `docker-compose.yml`).

### Running

```bash
# From project root
docker-compose up --build -d

# Check health
curl http://localhost:8000/health

# Register a device
curl -X POST http://localhost:8000/v1/register \
  -H "Content-Type: application/json" \
  -d '{"device_type": "sensor", "firmware_version": "1.0.0"}'
```

---

## Tooling

### Package Manager: uv

Dependencies managed via `pyproject.toml` with `uv`:

```bash
cd backend
uv sync                 # Install all deps
uv run ruff check .     # Lint
uv run ruff format .    # Format
```

### Linting: Ruff

Configured in `pyproject.toml`:
- **Line length:** 79 (PEP 8)
- **Rules:** E, F, I, UP, B, SIM
- **Target:** Python 3.13
- **isort:** First-party modules grouped correctly

### VS Code

`.vscode/settings.json` configures the Ruff extension for:
- Format on save
- Auto-fix on save
- Import organization on save

---

## Architecture Diagram

```
                    ┌──────────────┐
                    │   Device     │
                    │  (MQTT pub)  │
                    └──────┬───────┘
                           │ credentials
                    ┌──────▼───────┐
                    │    EMQX      │
                    │  (MQTT:1883) │
                    └──┬──┬──┬─────┘
                       │  │  │ HTTP Auth
                       │  │  ▼
                       │  │ ┌──────────────┐
                       │  │ │  Device Reg  │
                       │  │ │  /v1/verify  │
                       │  │ └──────┬───────┘
                       │  │        │
          ┌────────────┼──┼────────┼────────┐
          │            │  │        │        │
   ┌──────▼──────┐     │  │ ┌──────▼─────┐  │
   │  Data       │     │  │ │ PostgreSQL │  │
   │  Ingestion  │     │  │ │ (metadata  │  │
   │  Service    │     │  │ │  + shadow) │  │
   └──────┬──────┘     │  │ └────────────┘  │
          │            │  │                 │
   ┌──────▼──────┐     │  │                 │
   │  InfluxDB   │     │  │  ┌───────────┐  │
   │  (telemetry)│     │  │  │  Device   │  │
   └─────────────┘     │  │  │  Shadow   │  │
          │            │  │  │  Service  │  │
          └────────────┘  │  └─────┬─────┘  │
             heartbeat    │        │        │
                          │  shadow/delta  │
                          └────────┘        │
```

---

## What's Next (Not Yet Built)

- **API Gateway** — Unified facade for the frontend dashboard
- **Command & Control Service** — Bi-directional MQTT commands
- **Frontend Dashboard** — Real-time device status + telemetry UI
- **Device Simulator** — Python script to mock MQTT telemetry
- **Tests** — Unit tests for repository, anomaly detector,
  storage, shadow
