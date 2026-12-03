
-- 1. Add a donor
INSERT INTO donor
    (donor_name, blood_group, age, gender, contact)
VALUES
    ('Arun Kumar', 'O+', 25, 'Male', '9000000001');

-- 2. Add a refrigerator
INSERT INTO refrigerator
    (location, capacity, min_temperature, max_temperature)
VALUES
    ('Blood Bank Room 1', 100, 2.0, 6.0);

-- 3. Add a temperature sensor
INSERT INTO sensor
    (refrigerator_id, sensor_type, sensor_model)
VALUES
    (1, 'TEMPERATURE', 'ESP32 Temperature Sensor');

-- 4. Add a blood unit
INSERT INTO blood_unit
    (donor_id, blood_group, component_type,
     collection_date, expiry_date, refrigerator_id)
VALUES
    (1, 'O+', 'Whole Blood', CURRENT_DATE,
     CURRENT_DATE + 35, 1);

-- 5. Add a temperature reading
INSERT INTO temperature_log
    (sensor_id, temperature)
VALUES
    (1, 4.2);

-- 6. Add a door event
INSERT INTO door_log
    (sensor_id, door_status)
VALUES
    (1, 'CLOSED');

-- 7. Add a sample alert
INSERT INTO alert
    (refrigerator_id, sensor_id, alert_type, severity, message)
VALUES
    (1, 1, 'TEMPERATURE', 'WARNING',
     'Sample temperature alert');

-- 8. Add a sample spoilage prediction
INSERT INTO spoilage_prediction
    (blood_unit_id, risk_score, prediction_status)
VALUES
    (1, 5.0, 'LOW_RISK');
