# Smart Blood Bank Refrigerator

An IoT-enabled cold-chain monitoring and inventory management system for blood banks. Built with **FastAPI**, **PostgreSQL / TimescaleDB**, and **ESP32** hardware sensors, it tracks refrigerator temperatures, door activity, blood unit expiry dates, automated safety alerts, and spoilage risk predictions.

---

## Features

- **Real-Time Sensor Telemetry:** Ingests temperature readings (`POST /temperature`) and door open/closed events (`POST /door`) from ESP32 sensors with Pydantic validation.
- **Automated Threshold & Door Alerts:**
  - Triggers `CRITICAL` alerts (`TEMPERATURE_LOW` / `TEMPERATURE_HIGH`) when readings fall outside the refrigerator's configured limits (default `2.0°C – 6.0°C`) and closes them automatically once temperatures return to normal.
  - Triggers `WARNING` alerts (`DOOR_LEFT_OPEN`) when a door stays open for 30 seconds or longer and closes them when the door shuts.
- **Background Door Watchdog:** Runs an asynchronous background worker every 5 seconds to detect doors left open without a follow-up sensor event.
- **Live Monitoring Dashboard:** Serves a `/dashboard` web interface and `/dashboard/data` JSON API displaying hardware connectivity (`CONNECTED`, `STALE`, `DISCONNECTED`), recent readings, blood inventory, expired/expiring units, and active alerts.
- **Relational & Time-Series Database Schema:** Models donors, refrigerators, sensors, blood units, time-series temperature/door logs, alerts, and spoilage predictions.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Database:** PostgreSQL / TimescaleDB (`psycopg` v3)
- **Hardware / IoT:** ESP32 + DS18B20 temperature sensors & magnetic door contact sensors
- **Frontend:** Static HTML dashboard served via FastAPI (`static/index.html`)

---

## Project Structure

```text
smart-blood-bank-refrigerator/
├── main.py                     # FastAPI application, API routes, and background door monitor
├── db_test.py                  # Database connection and extension verification script
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable template
├── .gitignore                  # Git ignore rules
├── sql/
│   ├── schema.sql              # Database tables, constraints, and indexes
│   ├── sample_data.sql         # Minimal single-row seed script
│   ├── sample_data_5_each.sql  # Idempotent demo dataset (5 rows per table)
│   └── display_all_tables.sql  # Verification queries for all 8 tables
└── static/
    └── index.html              # Web dashboard UI
