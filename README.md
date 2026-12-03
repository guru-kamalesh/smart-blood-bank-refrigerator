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
## Hardware Components

- **Controller:** ESP32 microcontroller node
- **Connectivity:** GSM module for cellular telemetry and alert delivery to the backend API
- **Temperature Sensing:** Digital temperature sensor inside the refrigerator unit (`POST /temperature`)
- **Door Sensing:** Magnetic reed switch mounted on the refrigerator door to detect `OPEN` and `CLOSED` states (`POST /door`)
  
## Proof & Screenshots

### Hardware Assembly
![ESP32, GSM module, temperature sensor, and reed switch wiring](docs/screenshots/hardware-setup.png)

### Live Dashboard & API
![Monitoring dashboard showing telemetry and alerts](docs/screenshots/dashboard-view.png)
## Project Structure

```text
smart-blood-bank-refrigerator/
├── hardware/
│   ├── README.md
│   └── esp32_blood_bank_node.ino   # ESP32 firmware (GSM, temp sensor, reed switch)
├── main.py
├── db_test.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── sql/
│   ├── schema.sql
│   ├── sample_data.sql
│   ├── sample_data_5_each.sql
│   └── display_all_tables.sql
└── static/
    └── index.html

