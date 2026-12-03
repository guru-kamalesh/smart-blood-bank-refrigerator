
from datetime import datetime, timezone

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
import asyncio

app = FastAPI(title="Smart Blood Bank Refrigerator API")

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 6543,
    "dbname": "blood_bank",
    "user": "postgres",
    "password": "BloodBank@123",
}


class TemperatureReading(BaseModel):
    sensor_id: int = Field(gt=0)
    temperature: float = Field(ge=-50, le=100)
    reading_time: datetime | None = None

class DoorEvent(BaseModel):
    sensor_id: int = Field(gt=0)
    door_status: str
    event_time: datetime | None = None

    @field_validator("door_status")
    @classmethod
    def validate_door_status(cls, value):
        value = value.upper()
        if value not in {"OPEN", "CLOSED"}:
            raise ValueError("door_status must be OPEN or CLOSED")
        return value


@app.get("/")
def home():
    return {
        "message": "Smart Blood Bank Refrigerator API is running"
    }


@app.get("/health")
def health():
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()

        return {"api": "ok", "database": "connected"}

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable",
        )


@app.post("/door")
def record_door_event(event: DoorEvent):
    timestamp = event.event_time or datetime.now(timezone.utc)
    threshold_seconds = 30

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:

                cur.execute(
                    """
                    SELECT refrigerator_id
                    FROM sensor
                    WHERE sensor_id = %s
                    """,
                    (event.sensor_id,)
                )
                sensor = cur.fetchone()

                if sensor is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Sensor not found"
                    )

                refrigerator_id = sensor[0]

                # Save the event
                cur.execute(
                    """
                    INSERT INTO door_log
                        (sensor_id, door_status, event_time)
                    VALUES (%s, %s, %s)
                    RETURNING door_log_id, event_time
                    """,
                    (event.sensor_id, event.door_status, timestamp)
                )
                door_log_id, saved_time = cur.fetchone()

                alert_created = False
                alert_closed = False
                alert_id = None

                if event.door_status == "OPEN":
                    # Find when the current opening began.
                    cur.execute(
                        """
                        SELECT event_time
                        FROM door_log
                        WHERE sensor_id = %s
                          AND event_time <= %s
                        ORDER BY event_time DESC, door_log_id DESC
                        LIMIT 2
                        """,
                        (event.sensor_id, saved_time)
                    )
                    events = cur.fetchall()

                    # Only start timing if this OPEN follows a CLOSED
                    # event or is the first event recorded.
                    if (
                        len(events) == 1
                        or (
                            len(events) >= 2
                            and events[1][0] < events[0][0]
                        )
                    ):
                        opened_at = events[0][0]

                        # Avoid creating repeated open-door alerts.
                        cur.execute(
                            """
                            SELECT alert_id
                            FROM alert
                            WHERE sensor_id = %s
                              AND alert_type = 'DOOR_LEFT_OPEN'
                              AND status = 'OPEN'
                            ORDER BY alert_time DESC
                            LIMIT 1
                            """,
                            (event.sensor_id,)
                        )
                        existing_alert = cur.fetchone()

                        duration = (
                            saved_time - opened_at
                        ).total_seconds()

                        if (
                            duration >= threshold_seconds
                            and existing_alert is None
                        ):
                            cur.execute(
                                """
                                INSERT INTO alert (
                                    refrigerator_id,
                                    sensor_id,
                                    alert_type,
                                    severity,
                                    message,
                                    status
                                )
                                VALUES (%s, %s, %s, %s, %s, 'OPEN')
                                RETURNING alert_id
                                """,
                                (
                                    refrigerator_id,
                                    event.sensor_id,
                                    "DOOR_LEFT_OPEN",
                                    "WARNING",
                                    f"Door has been open for "
                                    f"{int(duration)} seconds."
                                )
                            )
                            alert_id = cur.fetchone()[0]
                            alert_created = True

                elif event.door_status == "CLOSED":
                    # Close any outstanding door-open alert.
                    cur.execute(
                        """
                        UPDATE alert
                        SET status = 'CLOSED'
                        WHERE sensor_id = %s
                          AND alert_type = 'DOOR_LEFT_OPEN'
                          AND status = 'OPEN'
                        RETURNING alert_id
                        """,
                        (event.sensor_id,)
                    )
                    closed_rows = cur.fetchall()
                    alert_closed = bool(closed_rows)

                    if closed_rows:
                        alert_id = closed_rows[0][0]

        return {
            "message": "Door event saved",
            "door_log_id": door_log_id,
            "sensor_id": event.sensor_id,
            "door_status": event.door_status,
            "event_time": saved_time.isoformat(),
            "alert_created": alert_created,
            "alert_closed": alert_closed,
            "alert_id": alert_id
        }

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Could not save door event or alert"
        )





@app.post("/temperature")
def add_temperature(reading: TemperatureReading):
    timestamp = reading.reading_time or datetime.now(timezone.utc)

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:

                # 1. Retrieve the refrigerator's temperature limits
                cur.execute(
                    """
                    SELECT s.refrigerator_id,
                           r.min_temperature,
                           r.max_temperature
                    FROM sensor s
                    JOIN refrigerator r
                      ON r.refrigerator_id = s.refrigerator_id
                    WHERE s.sensor_id = %s
                    """,
                    (reading.sensor_id,)
                )

                sensor = cur.fetchone()

                if sensor is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Sensor or associated refrigerator not found"
                    )

                refrigerator_id = sensor[0]
                min_temp = float(sensor[1])
                max_temp = float(sensor[2])

                # 2. Save the temperature reading
                cur.execute(
                    """
                    INSERT INTO temperature_log
                        (sensor_id, temperature, reading_time)
                    VALUES (%s, %s, %s)
                    RETURNING log_id, reading_time
                    """,
                    (reading.sensor_id, reading.temperature, timestamp)
                )

                log_id, saved_time = cur.fetchone()

                alert_id = None
                alert_created = False
                alert_type = None
                alert_message = None

                # 3. Determine the temperature condition
                if reading.temperature < min_temp:
                    alert_type = "TEMPERATURE_LOW"
                    alert_message = (
                        f"Temperature {reading.temperature} C is below "
                        f"the minimum limit of {min_temp} C."
                    )

                elif reading.temperature > max_temp:
                    alert_type = "TEMPERATURE_HIGH"
                    alert_message = (
                        f"Temperature {reading.temperature} C is above "
                        f"the maximum limit of {max_temp} C."
                    )

                # 4. Close temperature alerts when the reading is safe
                alert_closed = False

                if alert_type is None:
                    cur.execute(
                        """
                        UPDATE alert
                        SET status = 'CLOSED'
                        WHERE sensor_id = %s
                          AND status = 'OPEN'
                          AND alert_type IN (
                              'LOW_TEMPERATURE',
                              'HIGH_TEMPERATURE',
                              'TEMPERATURE_LOW',
                              'TEMPERATURE_HIGH'
                          )
                        RETURNING alert_id
                        """,
                        (reading.sensor_id,)
                    )
                    closed_alerts = cur.fetchall()
                    alert_closed = bool(closed_alerts)
                    if closed_alerts:
                        alert_id = closed_alerts[0][0]

                else:
                    # 5. Reuse an existing open alert of the same type
                    cur.execute(
                        """
                        SELECT alert_id
                        FROM alert
                        WHERE sensor_id = %s
                          AND alert_type = %s
                          AND status = 'OPEN'
                        ORDER BY alert_time DESC
                        LIMIT 1
                        """,
                        (reading.sensor_id, alert_type)
                    )

                    existing_alert = cur.fetchone()

                    if existing_alert:
                        alert_id = existing_alert[0]

                        # Update the existing alert with the latest details
                        cur.execute(
                            """
                            UPDATE alert
                            SET message = %s,
                                severity = 'CRITICAL',
                                alert_time = NOW()
                            WHERE alert_id = %s
                            """,
                            (alert_message, alert_id)
                        )

                    else:
                        # 6. Create an alert only when none is open
                        cur.execute(
                            """
                            INSERT INTO alert (
                                refrigerator_id,
                                sensor_id,
                                alert_type,
                                severity,
                                message,
                                status
                            )
                            VALUES (%s, %s, %s, %s, %s, 'OPEN')
                            RETURNING alert_id
                            """,
                            (
                                refrigerator_id,
                                reading.sensor_id,
                                alert_type,
                                "CRITICAL",
                                alert_message
                            )
                        )

                        alert_id = cur.fetchone()[0]
                        alert_created = True

        return {
            "message": "Temperature saved successfully",
            "log_id": log_id,
            "sensor_id": reading.sensor_id,
            "temperature": reading.temperature,
            "reading_time": saved_time.isoformat(),
            "configured_minimum": min_temp,
            "configured_maximum": max_temp,
            "alert_created": alert_created,
            "alert_closed": alert_closed,
            "alert_id": alert_id,
            "alert_type": alert_type,
            "alert_message": alert_message
        }

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Could not save temperature reading or alert"
        )


from fastapi.responses import FileResponse
from pathlib import Path


@app.get("/dashboard/data")
def dashboard_data():
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:

            # Total blood units
            cur.execute("""
                SELECT COUNT(*) FROM blood_unit
            """)
            blood_units = cur.fetchone()[0]

            # All currently open alerts
            cur.execute("""
                SELECT COUNT(*)
                FROM alert
                WHERE UPPER(status) = 'OPEN'
            """)
            active_alerts = cur.fetchone()[0]

            # Your prototype currently has two physical sensors
            active_sensors = 2

            # Latest temperature readings
            cur.execute("""
                SELECT sensor_id, temperature, reading_time
                FROM temperature_log
                ORDER BY reading_time DESC
                LIMIT 10
            """)
            temperatures = [
                {
                    "sensor_id": row[0],
                    "temperature": float(row[1]),
                    "reading_time": row[2].isoformat()
                }
                for row in cur.fetchall()
            ]

            # Hardware connectivity is based on the latest temperature
            # message received and stored by the backend.
            cur.execute("""
                SELECT reading_time,
                       GREATEST(0, EXTRACT(EPOCH FROM (NOW() - reading_time)))::int
                FROM temperature_log
                ORDER BY reading_time DESC
                LIMIT 1
            """)
            latest_hardware_message = cur.fetchone()

            if latest_hardware_message is None:
                hardware_status = {
                    "status": "DISCONNECTED",
                    "last_seen": None,
                    "seconds_since_last_message": None,
                    "message": "No hardware temperature messages received yet"
                }
            else:
                last_seen, age_seconds = latest_hardware_message
                age_seconds = int(age_seconds)
                if age_seconds <= 30:
                    status = "CONNECTED"
                    message = "Hardware is sending data"
                elif age_seconds <= 60:
                    status = "STALE"
                    message = "No recent hardware message; check the connection"
                else:
                    status = "DISCONNECTED"
                    message = "No hardware message received recently"

                hardware_status = {
                    "status": status,
                    "last_seen": last_seen.isoformat(),
                    "seconds_since_last_message": age_seconds,
                    "message": message
                }

            # Blood inventory
            cur.execute("""
                SELECT blood_unit_id, blood_group, component_type,
                       expiry_date, status
                FROM blood_unit
                ORDER BY expiry_date
                LIMIT 20
            """)
            blood_inventory = [
                {
                    "blood_unit_id": row[0],
                    "blood_group": row[1],
                    "component_type": row[2],
                    "expiry_date": row[3].isoformat(),
                    "status": row[4]
                }
                for row in cur.fetchall()
            ]
            
            # Count expired blood units
            cur.execute("""
                SELECT COUNT(*)
                FROM blood_unit
                WHERE expiry_date < CURRENT_DATE
                  AND UPPER(status) = 'AVAILABLE'
            """)
            expired_units = cur.fetchone()[0]

            # Count available units expiring within the next 7 days
            cur.execute("""
                SELECT COUNT(*)
                FROM blood_unit
                WHERE expiry_date >= CURRENT_DATE
                  AND expiry_date <= CURRENT_DATE + 7
                  AND UPPER(status) = 'AVAILABLE'
            """)
            expiring_soon = cur.fetchone()[0]


            # Recent alerts, including temperature and door alerts
            cur.execute("""
                SELECT alert_type, severity, message, status
                FROM alert
                ORDER BY alert_time DESC
                LIMIT 10
            """)
            recent_alerts = [
                {
                    "alert_type": row[0],
                    "severity": row[1],
                    "message": row[2],
                    "status": row[3]
                }
                for row in cur.fetchall()
            ]

            # Most recent door event determines displayed door status
            cur.execute("""
                SELECT sensor_id, door_status, event_time
                FROM door_log
                ORDER BY event_time DESC, door_log_id DESC
                LIMIT 1
            """)
            latest_door = cur.fetchone()

            if latest_door:
                current_door_status = latest_door[1]
                current_door_time = latest_door[2].isoformat()
                current_door_sensor_id = latest_door[0]
            else:
                current_door_status = "UNKNOWN"
                current_door_time = None
                current_door_sensor_id = None

            # Recent door events
            cur.execute("""
                SELECT door_log_id, sensor_id, door_status, event_time
                FROM door_log
                ORDER BY event_time DESC, door_log_id DESC
                LIMIT 10
            """)
            door_events = [
                {
                    "door_log_id": row[0],
                    "sensor_id": row[1],
                    "door_status": row[2],
                    "event_time": row[3].isoformat()
                }
                for row in cur.fetchall()
            ]

    return {
        "summary": {
            "blood_units": blood_units,
            "active_alerts": active_alerts,
            "active_sensors": active_sensors,
            "expired_units": expired_units,
"expiring_soon": expiring_soon,
        },
        "temperatures": temperatures,
        "hardware_status": hardware_status,
        "blood_inventory": blood_inventory,
        "recent_alerts": recent_alerts,
        "current_door": {
            "status": current_door_status,
            "event_time": current_door_time,
            "sensor_id": current_door_sensor_id
        },
        "door_events": door_events
    }

@app.get("/dashboard", include_in_schema=False)
def dashboard():
    html_file = Path(__file__).parent / "static" / "index.html"
    return FileResponse(html_file)

def check_prolonged_open_doors():
    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            # Find the latest door event for each sensor.
            cur.execute("""
                SELECT DISTINCT ON (d.sensor_id)
                       d.sensor_id,
                       d.door_status,
                       d.event_time,
                       s.refrigerator_id
                FROM door_log d
                JOIN sensor s
                  ON s.sensor_id = d.sensor_id
                ORDER BY d.sensor_id,
                         d.event_time DESC,
                         d.door_log_id DESC
            """)

            latest_events = cur.fetchall()

            for sensor_id, status, event_time, refrigerator_id in latest_events:
                if status != "OPEN":
                    continue

                # Ignore openings that have not lasted 30 seconds.
                cur.execute("""
                    SELECT (%s <= NOW() - INTERVAL '30 seconds')
                """, (event_time,))

                overdue = cur.fetchone()[0]

                if not overdue:
                    continue

                # Create only one OPEN alert per sensor.
                cur.execute("""
                    INSERT INTO alert (
                        refrigerator_id,
                        sensor_id,
                        alert_type,
                        severity,
                        message,
                        status
                    )
                    SELECT %s, %s, 'DOOR_LEFT_OPEN', 'WARNING',
                           'Refrigerator door has remained open '
                           'for at least 30 seconds.',
                           'OPEN'
                    WHERE NOT EXISTS (
                        SELECT 1
                        FROM alert
                        WHERE sensor_id = %s
                          AND alert_type = 'DOOR_LEFT_OPEN'
                          AND status = 'OPEN'
                    )
                    RETURNING alert_id
                """, (refrigerator_id, sensor_id, sensor_id))


async def door_monitor_loop():
    while True:
        try:
            await asyncio.to_thread(check_prolonged_open_doors)
        except Exception as exc:
            print(f"Door monitor error: {exc}")

        await asyncio.sleep(5)


@app.on_event("startup")
async def start_door_monitor():
    app.state.door_monitor_task = asyncio.create_task(
        door_monitor_loop()
    )


@app.on_event("shutdown")
async def stop_door_monitor():
    task = getattr(app.state, "door_monitor_task", None)

    if task is not None:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


