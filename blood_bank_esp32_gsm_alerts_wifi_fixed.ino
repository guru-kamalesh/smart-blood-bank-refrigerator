
#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_BMP280.h>
#include <math.h>

// GSM SMS alerts via SIM800L
#include <HardwareSerial.h>

// =====================================================
// WI-FI AND SERVER SETTINGS
// =====================================================

const char* WIFI_SSID = "ssid";
const char* WIFI_PASSWORD = "pwd";

// Your PC's Wi-Fi IPv4 address
#define SERVER_URL "ip"

// =====================================================
// HARDWARE SETTINGS
// =====================================================

#define SDA_PIN 8
#define SCL_PIN 9
#define REED_PIN 4

const int SENSOR_ID = 1;

// =====================================================
// SIM800L SMS SETTINGS
// =====================================================
// SIM800L TXD -> ESP32 GPIO5 (RX)
// SIM800L RXD <- ESP32 GPIO6 (TX), with suitable level adaptation
// SIM800L GND and ESP32 GND must be common.
// Replace the placeholder with your destination number locally.
const char* ALERT_PHONE_NUMBER = "+919894908091";
const int GSM_RX_PIN = 5;
const int GSM_TX_PIN = 6;
const unsigned long GSM_BAUD = 9600;

// Demo alert thresholds (°C). Intentionally narrower than the 2–6°C
// simulated generator range so SMS alert behavior can be demonstrated.
// These are demo triggers, not a validated clinical alarm configuration.
const float TEMP_ALERT_LOW_C = 2.5;
const float TEMP_ALERT_HIGH_C = 5.5;

// Send a door alert if the real reed switch remains open this long.
const unsigned long DOOR_OPEN_ALERT_MS = 30000;

// true = simulated temperature for demonstration
// false = actual BMP280 temperature
const bool SIMULATED_TEMP_MODE = true;

// =====================================================
// OBJECTS AND TIMERS
// =====================================================

Adafruit_BMP280 bmp;
HardwareSerial GSM(1);

bool gsmReady = false;
bool tempAlertActive = false;
bool doorAlertSent = false;
unsigned long doorOpenedAt = 0;

unsigned long lastTemperatureSend = 0;
unsigned long lastWiFiAttempt = 0;

const unsigned long TEMPERATURE_INTERVAL = 10000;
const unsigned long WIFI_RETRY_INTERVAL = 15000;

bool bmpReady = false;
bool lastDoorOpen = false;
bool doorStateInitialized = false;

// Simulated temperature variables
float simulatedTempC = 4.0;
float targetTempC = 4.0;
unsigned long lastTargetChange = 0;

// =====================================================
// SIM800L SMS FUNCTIONS
// =====================================================

bool waitForGSM(const char* expected, unsigned long timeoutMs) {
  String response;
  unsigned long started = millis();

  while (millis() - started < timeoutMs) {
    while (GSM.available()) {
      char c = (char)GSM.read();
      Serial.write(c);
      response += c;

      if (response.indexOf(expected) >= 0) {
        Serial.println();
        return true;
      }

      if (response.length() > 400) {
        response.remove(0, 200);
      }
    }
    delay(5);
  }

  Serial.println();
  return false;
}

bool gsmCommand(const char* command, const char* expected,
                unsigned long timeoutMs = 3000) {
  while (GSM.available()) GSM.read();

  Serial.print("[GSM] >> ");
  Serial.println(command);
  GSM.print(command);
  GSM.print("\r\n");

  if (!waitForGSM(expected, timeoutMs)) {
    Serial.print("[GSM] Timed out waiting for: ");
    Serial.println(expected);
    return false;
  }
  return true;
}

bool sendSMS(const String& message) {
  if (String(ALERT_PHONE_NUMBER).indexOf("XXXXXXXXXX") >= 0 ||
      strlen(ALERT_PHONE_NUMBER) < 8) {
    Serial.println("[SMS] Set ALERT_PHONE_NUMBER in the sketch first.");
    return false;
  }

  Serial.println("[SMS] Sending alert...");

  if (!gsmCommand("AT", "OK", 3000)) return false;
  if (!gsmCommand("AT+CMGF=1", "OK", 3000)) return false;

  while (GSM.available()) GSM.read();

  GSM.print("AT+CMGS=\"");
  GSM.print(ALERT_PHONE_NUMBER);
  GSM.print("\"\r\n");

  if (!waitForGSM(">", 5000)) {
    Serial.println("[SMS] No SMS prompt; message not sent.");
    return false;
  }

  GSM.print(message);
  GSM.write(26); // Ctrl+Z submits the SMS.

  if (!waitForGSM("+CMGS:", 20000)) {
    Serial.println("[SMS] Modem did not confirm SMS submission.");
    return false;
  }

  // Consume the final OK when available.
  waitForGSM("OK", 5000);
  Serial.println("[SMS] Modem accepted the message.");
  return true;
}

void initializeGSM() {
  GSM.begin(GSM_BAUD, SERIAL_8N1, GSM_RX_PIN, GSM_TX_PIN);
  delay(1500);

  Serial.println("[GSM] Initializing SIM800L at 9600 baud...");
  if (gsmCommand("AT", "OK", 3000)) {
    if (gsmCommand("ATE0", "OK", 3000)) {
      gsmReady = true;
      Serial.println("[GSM] Modem responding.");
    } else {
      // Echo-off is optional; AT response already proved communication.
      gsmReady = true;
      Serial.println("[GSM] Modem responding; echo-off command not confirmed.");
    }
  } else {
    gsmReady = false;
    Serial.println("[GSM] No response. SMS alerts unavailable until UART is fixed.");
  }
}

void sendAlertSMS(const String& message) {
  if (!gsmReady) {
    Serial.println("[SMS] Skipped: SIM800L is not responding.");
    return;
  }

  if (!sendSMS(message)) {
    Serial.println("[SMS] Alert failed. It will not be repeatedly retried in this event.");
  }
}

// =====================================================
// WI-FI CONNECTION
// =====================================================

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  Serial.println("Connecting to Wi-Fi...");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

// =====================================================
// SIMULATED TEMPERATURE GENERATOR
// Produces slowly changing values within 2–6°C
// =====================================================

float getSimulatedTemperature() {
  unsigned long now = millis();

  // Select a new target approximately every 20 seconds
  if (now - lastTargetChange >= 20000) {
    targetTempC = random(200, 601) / 100.0;
    lastTargetChange = now;
  }

  // Move gradually toward the target
  float difference = targetTempC - simulatedTempC;
  simulatedTempC += difference * 0.25;

  // Keep within the demonstration range
  if (simulatedTempC < 2.0) simulatedTempC = 2.0;
  if (simulatedTempC > 6.0) simulatedTempC = 6.0;

  return simulatedTempC;
}

// =====================================================
// TEMPERATURE ALERTS (simulated while demo mode is enabled)
// =====================================================

void checkTemperatureAlert(float tempC) {
  bool outOfRange = (tempC < TEMP_ALERT_LOW_C || tempC > TEMP_ALERT_HIGH_C);

  if (outOfRange && !tempAlertActive) {
    tempAlertActive = true;
    String message = "SMART BLOOD BANK ALERT: ";
    message += SIMULATED_TEMP_MODE ? "SIMULATED temperature " : "Temperature ";
    message += String(tempC, 2);
    message += " C is outside the configured ";
    message += String(TEMP_ALERT_LOW_C, 1) + "-";
    message += String(TEMP_ALERT_HIGH_C, 1);
    message += " C range. Check refrigerator conditions.";
    sendAlertSMS(message);
  } else if (!outOfRange && tempAlertActive) {
    tempAlertActive = false;
    Serial.println("[SMS] Temperature returned to range; alert latch reset.");
  }
}

// =====================================================
// SEND TEMPERATURE TO FASTAPI
// =====================================================

void sendTemperature() {
  float tempC;

  if (SIMULATED_TEMP_MODE) {
    tempC = getSimulatedTemperature();

    Serial.print("[SIMULATED - NOT REAL] Temperature: ");
    Serial.print(tempC, 2);
    Serial.println(" C");
  } else {
    if (!bmpReady) {
      Serial.println("BMP280 unavailable; temperature not sent.");
      return;
    }

    tempC = bmp.readTemperature();

    if (isnan(tempC) || tempC < -40 || tempC > 85) {
      Serial.println("Invalid BMP280 reading; temperature not sent.");
      return;
    }

    Serial.print("[REAL BMP280] Temperature: ");
    Serial.print(tempC, 2);
    Serial.println(" C");
  }

  // SMS alert works independently of Wi-Fi upload.
  checkTemperatureAlert(tempC);

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Wi-Fi disconnected; temperature not uploaded.");
    return;
  }

  HTTPClient http;
  String url = String(SERVER_URL) + "/temperature";

  Serial.print("Sending temperature to: ");
  Serial.println(url);

  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(5000);

  String payload =
      "{\"sensor_id\":" + String(SENSOR_ID) +
      ",\"temperature\":" + String(tempC, 2) + "}";

  int httpCode = http.POST(payload);

  Serial.print("Temperature upload HTTP status: ");
  Serial.println(httpCode);

  if (httpCode > 0) {
    Serial.println("Server response:");
    Serial.println(http.getString());
  } else {
    Serial.print("Temperature upload failed: ");
    Serial.println(http.errorToString(httpCode));
  }

  http.end();
}

// =====================================================
// SEND REED-SWITCH DOOR EVENT
// Reed switch connected between GPIO4 and GND
// HIGH = OPEN and LOW = CLOSED (verify your placement)
// =====================================================

void sendDoorEvent(bool isOpen) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Wi-Fi disconnected; door event not uploaded.");
    return;
  }

  HTTPClient http;
  String url = String(SERVER_URL) + "/door";

  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(5000);

  String doorStatus = isOpen ? "OPEN" : "CLOSED";

  String payload =
      "{\"sensor_id\":" + String(SENSOR_ID) +
      ",\"door_status\":\"" + doorStatus + "\"}";

  Serial.print("[REAL REED SWITCH] Door state: ");
  Serial.println(doorStatus);

  Serial.print("Sending request to: ");
  Serial.println(url);

  int httpCode = http.POST(payload);

  Serial.print("HTTP status: ");
  Serial.println(httpCode);

  if (httpCode > 0) {
    Serial.println("Server response:");
    Serial.println(http.getString());
  } else {
    Serial.print("Door upload failed: ");
    Serial.println(http.errorToString(httpCode));
  }

  http.end();
}

// =====================================================
// DOOR-LEFT-OPEN SMS ALERT
// =====================================================

void checkDoorOpenAlert(bool doorOpen, unsigned long now) {
  if (!doorOpen) {
    doorOpenedAt = 0;
    if (doorAlertSent) {
      doorAlertSent = false;
      Serial.println("[SMS] Door closed; door alert latch reset.");
    }
    return;
  }

  if (doorOpenedAt == 0) {
    doorOpenedAt = now;
  }

  if (!doorAlertSent && now - doorOpenedAt >= DOOR_OPEN_ALERT_MS) {
    doorAlertSent = true;
    sendAlertSMS("SMART BLOOD BANK ALERT: The refrigerator door has remained OPEN for at least 30 seconds. Please close and check it.");
  }
}

// =====================================================
// SETUP
// =====================================================

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("======================================");
  Serial.println("SMART BLOOD BANK REFRIGERATOR");
  Serial.println("ESP32-S3 INITIALIZING");
  Serial.println("======================================");

  randomSeed(micros());

  // Initialize SIM800L for outgoing SMS alerts only.
  initializeGSM();

  // Initialize I2C for GY-91 / BMP280
  Wire.begin(SDA_PIN, SCL_PIN);

  // Reed switch uses internal pull-up
  pinMode(REED_PIN, INPUT_PULLUP);

  // Initialize BMP280 even when demo mode is enabled
  if (bmp.begin(0x76)) {
    bmpReady = true;
    Serial.println("BMP280 detected at 0x76");
  } else if (bmp.begin(0x77)) {
    bmpReady = true;
    Serial.println("BMP280 detected at 0x77");
  } else {
    bmpReady = false;
    Serial.println("BMP280 not detected.");
    Serial.println("Simulation mode can still run.");
  }

  if (SIMULATED_TEMP_MODE) {
    Serial.println("MODE: SIMULATED TEMPERATURE DEMO");
  } else {
    Serial.println("MODE: REAL BMP280 TEMPERATURE");
  }

  connectWiFi();

  lastTemperatureSend = millis() - TEMPERATURE_INTERVAL;
  lastTargetChange = millis();

  Serial.println("Setup complete.");
}

// =====================================================
// MAIN LOOP
// =====================================================

void loop() {
  unsigned long now = millis();

  // Wi-Fi reconnection attempts
  if (WiFi.status() != WL_CONNECTED &&
      now - lastWiFiAttempt >= WIFI_RETRY_INTERVAL) {
    lastWiFiAttempt = now;
    connectWiFi();
  }

  // Print connection information when connected
  static bool wasConnected = false;

  if (WiFi.status() == WL_CONNECTED && !wasConnected) {
    wasConnected = true;

    Serial.println("Wi-Fi connected!");
    Serial.print("ESP32 IP address: ");
    Serial.println(WiFi.localIP());

    // Read initial door state
    bool doorOpen = digitalRead(REED_PIN) == HIGH;
    lastDoorOpen = doorOpen;
    doorStateInitialized = true;
    doorOpenedAt = doorOpen ? millis() : 0;

    sendDoorEvent(doorOpen);
  }

  if (WiFi.status() != WL_CONNECTED) {
    wasConnected = false;
  }

  // Check the reed switch
  bool doorOpen = digitalRead(REED_PIN) == HIGH;

  if (!doorStateInitialized) {
    lastDoorOpen = doorOpen;
    doorStateInitialized = true;
    doorOpenedAt = doorOpen ? now : 0;
  } else if (doorOpen != lastDoorOpen) {
    lastDoorOpen = doorOpen;
    sendDoorEvent(doorOpen);

    if (doorOpen) {
      doorOpenedAt = now;
      doorAlertSent = false;
    } else {
      doorOpenedAt = 0;
      doorAlertSent = false;
    }
  }

  checkDoorOpenAlert(doorOpen, now);

  // Upload temperature every 10 seconds
  if (now - lastTemperatureSend >= TEMPERATURE_INTERVAL) {
    lastTemperatureSend = now;
    sendTemperature();
  }

  delay(20);
}
