
-- 1. Donor details
SELECT * FROM donor ORDER BY donor_id;

-- 2. Refrigerator details
SELECT * FROM refrigerator ORDER BY refrigerator_id;

-- 3. Sensor details
SELECT * FROM sensor ORDER BY sensor_id;

-- 4. Blood unit details
SELECT * FROM blood_unit ORDER BY blood_unit_id;

-- 5. Temperature readings
SELECT * FROM temperature_log ORDER BY reading_time DESC;

-- 6. Door activity logs
SELECT * FROM door_log ORDER BY event_time DESC;

-- 7. Alerts
SELECT * FROM alert ORDER BY alert_time DESC;

-- 8. Spoilage predictions
SELECT * FROM spoilage_prediction ORDER BY prediction_time DESC;
