-- Smart Blood Bank Refrigerator: demo data
-- Safe to rerun: each table is populated only when it currently has fewer than 5 rows.
-- Contact numbers below are fictional demo values; do not use them to contact anyone.
-- Run with:
-- docker exec -i timescaledb psql -U postgres -d blood_bank < sample_data_5_each.sql

BEGIN;

-- 1. DONOR: at least 5 rows
INSERT INTO donor (donor_name, blood_group, age, gender, contact)
SELECT v.donor_name, v.blood_group, v.age, v.gender, v.contact
FROM (VALUES
  ('Arun Kumar',   'O+',  25, 'Male',   '9000000001'),
  ('Priya Raman',  'A+',  29, 'Female', '9000000002'),
  ('Karthik S',    'B+',  34, 'Male',   '9000000003'),
  ('Meena Devi',   'AB+', 27, 'Female', '9000000004'),
  ('Rahul Nair',   'O-',  41, 'Male',   '9000000005')
) AS v(donor_name, blood_group, age, gender, contact)
WHERE (SELECT COUNT(*) FROM donor) < 5;

-- 2. REFRIGERATOR: at least 5 rows.
-- If your submitted EER design requires exactly one refrigerator, keep one row here
-- instead and use the same refrigerator for all sensors/blood units.
INSERT INTO refrigerator
  (location, capacity, min_temperature, max_temperature, status, installation_date)
SELECT v.location, v.capacity, v.min_temperature, v.max_temperature, v.status, v.installation_date
FROM (VALUES
  ('Blood Bank Room 1 - Unit A', 100, 2.00, 6.00, 'ACTIVE', CURRENT_DATE - 180),
  ('Blood Bank Room 1 - Unit B', 100, 2.00, 6.00, 'ACTIVE', CURRENT_DATE - 150),
  ('Blood Bank Room 2 - Unit A',  80, 2.00, 6.00, 'ACTIVE', CURRENT_DATE - 120),
  ('Emergency Storage - Unit A',  60, 2.00, 6.00, 'ACTIVE', CURRENT_DATE - 90),
  ('Laboratory Storage - Unit A', 50, 2.00, 6.00, 'ACTIVE', CURRENT_DATE - 60)
) AS v(location, capacity, min_temperature, max_temperature, status, installation_date)
WHERE (SELECT COUNT(*) FROM refrigerator) < 5;

-- 3. SENSOR: at least 5 rows; attach them to existing refrigerators
INSERT INTO sensor (refrigerator_id, sensor_type, sensor_model, installation_date, status)
SELECT r.refrigerator_id, v.sensor_type, v.sensor_model, v.installation_date, v.status
FROM (VALUES
  (1, 'TEMPERATURE', 'ESP32 + DS18B20 Sensor', CURRENT_DATE - 30, 'ACTIVE'),
  (2, 'TEMPERATURE', 'ESP32 + DS18B20 Sensor', CURRENT_DATE - 28, 'ACTIVE'),
  (3, 'TEMPERATURE', 'Digital Temperature Probe', CURRENT_DATE - 25, 'ACTIVE'),
  (4, 'DOOR',        'Magnetic Door Contact', CURRENT_DATE - 20, 'ACTIVE'),
  (5, 'TEMPERATURE', 'Digital Temperature Probe', CURRENT_DATE - 15, 'ACTIVE')
) AS v(fridge_rank, sensor_type, sensor_model, installation_date, status)
JOIN (
  SELECT refrigerator_id, ROW_NUMBER() OVER (ORDER BY refrigerator_id) AS rn
  FROM refrigerator
) r ON r.rn = v.fridge_rank
WHERE (SELECT COUNT(*) FROM sensor) < 5;

-- 4. BLOOD_UNIT: at least 5 rows; link to existing donors and refrigerators
INSERT INTO blood_unit
  (donor_id, blood_group, component_type, collection_date, expiry_date, refrigerator_id, status)
SELECT d.donor_id, v.blood_group, v.component_type,
       CURRENT_DATE - v.days_ago,
       CURRENT_DATE - v.days_ago + v.shelf_days,
       r.refrigerator_id, v.status
FROM (VALUES
  (1, 'O+',  'Whole Blood',  5, 35, 'AVAILABLE'),
  (2, 'A+',  'Red Blood Cells', 8, 42, 'AVAILABLE'),
  (3, 'B+',  'Platelets',    2,  5, 'AVAILABLE'),
  (4, 'AB+', 'Plasma',      10, 365, 'AVAILABLE'),
  (5, 'O-',  'Red Blood Cells', 20, 42, 'UNDER_REVIEW')
) AS v(donor_rank, blood_group, component_type, days_ago, shelf_days, status)
JOIN (
  SELECT donor_id, ROW_NUMBER() OVER (ORDER BY donor_id) AS rn
  FROM donor
) d ON d.rn = v.donor_rank
JOIN (
  SELECT refrigerator_id, ROW_NUMBER() OVER (ORDER BY refrigerator_id) AS rn
  FROM refrigerator
) r ON r.rn = v.donor_rank
WHERE (SELECT COUNT(*) FROM blood_unit) < 5;

-- 5. TEMPERATURE_LOG: at least 5 rows with realistic time-series timestamps
INSERT INTO temperature_log (sensor_id, temperature, reading_time)
SELECT s.sensor_id, v.temperature, NOW() - make_interval(mins => v.minutes_ago)
FROM (VALUES
  (1, 4.20::numeric, 50),
  (2, 4.40::numeric, 40),
  (3, 5.10::numeric, 30),
  (1, 6.80::numeric, 20), -- above the usual 2–6 C target: investigation example
  (3, 3.90::numeric, 10)
) AS v(sensor_rank, temperature, minutes_ago)
JOIN (
  SELECT sensor_id, ROW_NUMBER() OVER (ORDER BY sensor_id) AS rn
  FROM sensor
) s ON s.rn = v.sensor_rank
WHERE (SELECT COUNT(*) FROM temperature_log) < 5;

-- 6. DOOR_LOG: at least 5 rows
INSERT INTO door_log (sensor_id, door_status, event_time)
SELECT s.sensor_id, v.door_status, NOW() - make_interval(mins => v.minutes_ago)
FROM (VALUES
  (4, 'CLOSED', 45),
  (4, 'OPEN',   35),
  (4, 'CLOSED', 34),
  (4, 'OPEN',   15),
  (4, 'CLOSED', 14)
) AS v(sensor_rank, door_status, minutes_ago)
JOIN (
  SELECT sensor_id, ROW_NUMBER() OVER (ORDER BY sensor_id) AS rn
  FROM sensor
) s ON s.rn = v.sensor_rank
WHERE (SELECT COUNT(*) FROM door_log) < 5;

-- 7. ALERT: at least 5 rows
INSERT INTO alert
  (refrigerator_id, sensor_id, alert_type, alert_time, severity, message, status)
SELECT r.refrigerator_id, s.sensor_id, v.alert_type,
       NOW() - make_interval(mins => v.minutes_ago),
       v.severity, v.message, v.status
FROM (VALUES
  (1, 1, 'TEMPERATURE_HIGH', 20, 'WARNING',
   'Temperature reached 6.8 C; inspect refrigerator and sensor.', 'OPEN'),
  (2, 2, 'TEMPERATURE_NORMAL', 40, 'INFO',
   'Temperature reading is within the configured range.', 'RESOLVED'),
  (3, 3, 'TEMPERATURE_CHECK', 30, 'WARNING',
   'Review elevated temperature reading and confirm sensor calibration.', 'OPEN'),
  (4, 4, 'DOOR_EVENT', 15, 'INFO',
   'Refrigerator door opened during routine access.', 'RESOLVED'),
  (5, 5, 'STOCK_EXPIRY_REVIEW', 10, 'WARNING',
   'Review blood unit expiry dates and inventory status.', 'OPEN')
) AS v(fridge_rank, sensor_rank, alert_type, minutes_ago, severity, message, status)
JOIN (
  SELECT refrigerator_id, ROW_NUMBER() OVER (ORDER BY refrigerator_id) AS rn
  FROM refrigerator
) r ON r.rn = v.fridge_rank
JOIN (
  SELECT sensor_id, ROW_NUMBER() OVER (ORDER BY sensor_id) AS rn
  FROM sensor
) s ON s.rn = v.sensor_rank
WHERE (SELECT COUNT(*) FROM alert) < 5;

-- 8. SPOILAGE_PREDICTION: at least 5 rows
INSERT INTO spoilage_prediction
  (blood_unit_id, prediction_time, risk_score, prediction_status)
SELECT b.blood_unit_id, NOW() - make_interval(mins => v.minutes_ago),
       v.risk_score, v.prediction_status
FROM (VALUES
  (1, 5.00::numeric, 50, 'LOW_RISK'),
  (2, 8.00::numeric, 40, 'LOW_RISK'),
  (3, 62.00::numeric, 30, 'HIGH_RISK'),
  (4, 12.00::numeric, 20, 'LOW_RISK'),
  (5, 78.00::numeric, 10, 'HIGH_RISK')
) AS v(unit_rank, risk_score, minutes_ago, prediction_status)
JOIN (
  SELECT blood_unit_id, ROW_NUMBER() OVER (ORDER BY blood_unit_id) AS rn
  FROM blood_unit
) b ON b.rn = v.unit_rank
WHERE (SELECT COUNT(*) FROM spoilage_prediction) < 5;

COMMIT;

-- Verify counts: every table should show at least 5 rows.
SELECT 'donor' AS table_name, COUNT(*) AS row_count FROM donor
UNION ALL SELECT 'refrigerator', COUNT(*) FROM refrigerator
UNION ALL SELECT 'sensor', COUNT(*) FROM sensor
UNION ALL SELECT 'blood_unit', COUNT(*) FROM blood_unit
UNION ALL SELECT 'temperature_log', COUNT(*) FROM temperature_log
UNION ALL SELECT 'door_log', COUNT(*) FROM door_log
UNION ALL SELECT 'alert', COUNT(*) FROM alert
UNION ALL SELECT 'spoilage_prediction', COUNT(*) FROM spoilage_prediction
ORDER BY table_name;
