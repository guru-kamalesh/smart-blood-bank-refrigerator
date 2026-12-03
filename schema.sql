
-- Smart Blood Bank Refrigerator
-- Database: blood_bank

CREATE TABLE IF NOT EXISTS donor (
    donor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    donor_name VARCHAR(100) NOT NULL,
    blood_group VARCHAR(3) NOT NULL,
    age SMALLINT,
    gender VARCHAR(20),
    contact VARCHAR(20),
    CONSTRAINT valid_donor_blood_group
        CHECK (blood_group IN
        ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    CONSTRAINT valid_donor_age
        CHECK (age IS NULL OR age BETWEEN 18 AND 100)
);

CREATE TABLE IF NOT EXISTS refrigerator (
    refrigerator_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location VARCHAR(200) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    min_temperature NUMERIC(5,2) NOT NULL DEFAULT 2.00,
    max_temperature NUMERIC(5,2) NOT NULL DEFAULT 6.00,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    installation_date DATE DEFAULT CURRENT_DATE,
    CHECK (min_temperature < max_temperature)
);

CREATE TABLE IF NOT EXISTS sensor (
    sensor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    refrigerator_id BIGINT NOT NULL
        REFERENCES refrigerator(refrigerator_id),
    sensor_type VARCHAR(30) NOT NULL,
    sensor_model VARCHAR(100),
    installation_date DATE DEFAULT CURRENT_DATE,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
);

CREATE TABLE IF NOT EXISTS blood_unit (
    blood_unit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    donor_id BIGINT REFERENCES donor(donor_id),
    blood_group VARCHAR(3) NOT NULL,
    component_type VARCHAR(40) NOT NULL,
    collection_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    refrigerator_id BIGINT REFERENCES refrigerator(refrigerator_id),
    status VARCHAR(30) NOT NULL DEFAULT 'AVAILABLE',
    CHECK (blood_group IN
        ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    CHECK (expiry_date >= collection_date)
);

CREATE TABLE IF NOT EXISTS temperature_log (
    log_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sensor_id BIGINT NOT NULL REFERENCES sensor(sensor_id),
    temperature NUMERIC(5,2) NOT NULL,
    reading_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (log_id, reading_time)
);

CREATE TABLE IF NOT EXISTS door_log (
    door_log_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sensor_id BIGINT NOT NULL REFERENCES sensor(sensor_id),
    door_status VARCHAR(10) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (door_log_id, event_time),
    CHECK (door_status IN ('OPEN', 'CLOSED'))
);

CREATE TABLE IF NOT EXISTS alert (
    alert_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    refrigerator_id BIGINT NOT NULL
        REFERENCES refrigerator(refrigerator_id),
    sensor_id BIGINT REFERENCES sensor(sensor_id),
    alert_type VARCHAR(50) NOT NULL,
    alert_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    severity VARCHAR(20) NOT NULL DEFAULT 'WARNING',
    message TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN'
);

CREATE TABLE IF NOT EXISTS spoilage_prediction (
    prediction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    blood_unit_id BIGINT NOT NULL REFERENCES blood_unit(blood_unit_id),
    prediction_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    risk_score NUMERIC(5,2),
    prediction_status VARCHAR(30) NOT NULL,
    CHECK (risk_score IS NULL OR risk_score BETWEEN 0 AND 100)
);

-- Useful indexes for common queries
CREATE INDEX IF NOT EXISTS idx_blood_unit_group_status
    ON blood_unit (blood_group, status);

CREATE INDEX IF NOT EXISTS idx_blood_unit_expiry
    ON blood_unit (expiry_date);

CREATE INDEX IF NOT EXISTS idx_temperature_sensor_time
    ON temperature_log (sensor_id, reading_time DESC);

CREATE INDEX IF NOT EXISTS idx_door_sensor_time
    ON door_log (sensor_id, event_time DESC);

CREATE INDEX IF NOT EXISTS idx_alert_status_time
    ON alert (status, alert_time DESC);
