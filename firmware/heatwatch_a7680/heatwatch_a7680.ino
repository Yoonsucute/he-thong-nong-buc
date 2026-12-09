#include <Wire.h>
#include <Adafruit_SHT31.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <math.h>
#include <TinyGPSPlus.h>

// ===== CAU HINH CHAN GPIO (GIU NGUYEN PHAN CUNG) =====
// SIM 4G A7680C (UART2): ESP32 RX16 <- A7680 TX, ESP32 TX17 -> A7680 RX
#define SIM_RX 16
#define SIM_TX 17

// GPS ATGM336H (UART1): ATGM336H TXD -> GPIO32 (D32), RXD -> GPIO33 (D33)
constexpr int GPS_RX = 32;
constexpr int GPS_TX = 33;
constexpr unsigned long GPS_BAUD = 9600;

// Cam bien mua (bo xanh LM393): DO -> D25, AO -> D34
#define RAIN_DO_PIN 25
#define RAIN_AO_PIN 34
const int RAIN_AO_ON = 2500;
const int RAIN_AO_OFF = 3000;
const int RAIN_CONFIRM = 3;
const bool RAIN_REQUIRE_DO = true;

// Cam bien UV GUVA-S12SD
#define UV_PIN 39
const int UV_NOISE_FLOOR_MV = 50;
// ADC ESP32 suy hao 6dB: dau vao ~0V van doc ra ~142 mV (dao dong 0). Khong phai tia UV that.
const int UV_ADC_FLOOR_MV = 160;
const int UV_MAX_VALID_MV = 1200;

// Cam bien bui Sharp GP2Y1010AU0F (da do kiem tren mach that 12/2026):
// LED -> GPIO14, muc LOW = LED sang; Vo -> GPIO27 (ADC2, dung duoc vi khong bat WiFi).
// Vo (5V) -> cau chia ap he so 0.6 de ADC khong vuot 3.3V.
#define DUST_LED_PIN 14
#define DUST_ADC_PIN 27
const uint8_t DUST_LED_ON = LOW;
const uint8_t DUST_LED_OFF = HIGH;
const int DUST_SAMPLES = 20;
const float DUST_DIVIDER_RATIO = 0.6f;  // Dat 1.0 neu Vo noi thang vao GPIO35
const float DUST_ZERO_VOLTAGE = 0.9f;   // Hieu chuan lai trong khong khi sach
const float DUST_SENSITIVITY = 200.0f;  // ug/m3 tren 1V, gia tri danh dinh

// OLED SSD1306 (I2C: SDA=21, SCL=22)
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define OLED_ADDRESS 0x3C

HardwareSerial sim4G(2);
HardwareSerial gpsSerial(1);
TinyGPSPlus gps;
TinyGPSCustom gpFixQuality(gps, "GPGGA", 6);
TinyGPSCustom gnFixQuality(gps, "GNGGA", 6);
Adafruit_SHT31 sht31;
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

// ===== CAU HINH MQTT & 4G =====
const char* DEVICE_ID = "ESP32_01";
const char* MQTT_HOST = "broker.emqx.io";
const int MQTT_PORT = 1883;
const char* MQTT_CLIENT_ID = "HeatIndexESP32_Tien01";
const char* MQTT_TOPIC = "iot/heatindex/tien01/data";
// Broker rieng co tai khoan: dien ca hai (giong MQTT_USERNAME/MQTT_PASSWORD trong backend/.env).
// De trong = ket noi khong mat khau nhu broker cong cong.
const char* MQTT_USER = "";
const char* MQTT_PASS = "";

const char* MOBILE_APN = "";
const int PDP_CID = 1;

const unsigned long SENSOR_INTERVAL = 2000;
const unsigned long SHT_RETRY_INTERVAL = 10000;
const unsigned long NETWORK_INTERVAL = 30000;
const unsigned long MQTT_INTERVAL = 10000;
const unsigned long MQTT_RETRY_INTERVAL = 30000;
const unsigned long GPS_MAX_AGE = 5000;

const unsigned int GPS_MIN_SATS = 4;
const double GPS_MAX_HDOP = 3.0;

// ===== TRANG THAI & DU LIEU =====
bool mqttOK = false;
bool shtOK = false;
bool shtHealthy = false;
bool oledOK = false;
bool simOK = false;
bool simReady = false;
bool networkOK = false;
bool sensorHasReading = false;
bool gpsHasFix = false;
bool uvHealthy = false;
bool rainHealthy = false;
bool publishPending = true;

unsigned int satellites = 0;
double gpsHdop = -1.0;
unsigned long gpsLastByteMillis = 0;

int shtFailCount = 0;
unsigned long lastShtRetry = 0;

int lteCsq = 99;
String simStatus = "UNKNOWN";
String modemModel = "";

float temperature = 0;
float humidity = 0;
float heatIndex = 0;
float uvIndex = 0;
int uvMilliVolts = 0;
int uvSpreadMv = 0;
bool uvAtFloor = false;
int rainAO = 4095;
int rainSpread = 0;
bool rainDoLow = false;
bool rainDetected = false;
int dustRaw = 0;
bool dustHealthy = false;
int dustSpread = 0;
int dustIdleMv = 0;
float dustVoltage = 0;
float dustDensity = 0;

double latitude = 0;
double longitude = 0;
unsigned long locationMillis = 0;
unsigned long lastSensorRead = 0;
unsigned long lastNetworkCheck = 0;
unsigned long lastMqttPublish = 0;
unsigned long lastMqttRetry = 0;
String modemLine;
unsigned long mqttLossCount = 0;

struct AdcStats {
  int median;
  int spread;
};

struct ModemReply {
  String text;
  String expectedLine;
  bool ok = false;
  bool error = false;
  bool prompt = false;
  bool found = false;
};

void serviceSensors();
void updateOLED(bool force = false);
void readSensors();

// ===== HEAT INDEX & CANH BAO =====
float calculateHeatIndex(float tempC, float rh) {
  float T = tempC * 1.8f + 32.0f;
  float hi_f = 0.5f * (T + 61.0f + ((T - 68.0f) * 1.2f) + (rh * 0.094f));
  if (hi_f >= 80.0f) {
    hi_f = -42.379f + 2.04901523f * T + 10.14333127f * rh
        - 0.22475541f * T * rh - 0.00683783f * T * T
        - 0.05481717f * rh * rh + 0.00122874f * T * T * rh
        + 0.00085282f * T * rh * rh - 0.00000199f * T * T * rh * rh;
  }
  return roundf(((hi_f - 32.0f) / 1.8f) * 10.0f) / 10.0f;
}

String getWarning(float hi) {
  if (hi >= 38.0f) return "CUC KY NGUY HIEM";
  if (hi >= 32.0f) return "CANH BAO NONG";
  return "AN TOAN";
}

// ===== LOC ANALOG (TRUNG VI + DO DAO DONG) =====
AdcStats readAdcStats(int pin, bool useMilliVolts) {
  const int N = 15;
  int v[N];
  serviceGPS();
  for (int i = 0; i < N; i++) {
    v[i] = useMilliVolts ? analogReadMilliVolts(pin) : analogRead(pin);
    delayMicroseconds(1300);
  }
  serviceGPS();
  for (int i = 1; i < N; i++) {
    int k = v[i], j = i - 1;
    while (j >= 0 && v[j] > k) {
      v[j + 1] = v[j];
      j--;
    }
    v[j + 1] = k;
  }
  AdcStats stats;
  stats.median = v[N / 2];
  stats.spread = v[N - 2] - v[1];
  return stats;
}

// ===== DOC GPS =====
bool gpsReceiving() {
  return gpsLastByteMillis > 0 && (millis() - gpsLastByteMillis < 5000);
}

bool gpsFixUsable() {
  return gpsHasFix && millis() - locationMillis < GPS_MAX_AGE;
}

void serviceGPS() {
  while (gpsSerial.available()) {
    gpsLastByteMillis = millis();
    if (!gps.encode((char)gpsSerial.read())) continue;
    TinyGPSCustom* quality = nullptr;
    if (gpFixQuality.isUpdated()) quality = &gpFixQuality;
    if (gnFixQuality.isUpdated()) quality = &gnFixQuality;
    if (quality == nullptr) continue;

    const char* fixQuality = quality->value();
    satellites = gps.satellites.value();
    gpsHdop = gps.hdop.isValid() ? gps.hdop.hdop() : -1.0;
    const bool measuredFix = fixQuality[0] >= '1' && fixQuality[0] <= '5' &&
        fixQuality[1] == '\0';
    const double lat = gps.location.lat();
    const double lon = gps.location.lng();
    if (!measuredFix || satellites < GPS_MIN_SATS ||
        !gps.hdop.isValid() || gpsHdop > GPS_MAX_HDOP ||
        !gps.location.isValid() ||
        !isfinite(lat) || !isfinite(lon) || fabs(lat) > 90 || fabs(lon) > 180 ||
        (lat == 0 && lon == 0)) {
      gpsHasFix = false;
      continue;
    }
    latitude = lat;
    longitude = lon;
    locationMillis = millis();
    gpsHasFix = true;
  }
  if (gpsHasFix && !gpsFixUsable()) {
    gpsHasFix = false;
    satellites = 0;
  }
}

// ===== GIAO TIEP MODEM A7680C =====
void processUnsolicited(const String& line) {
  if (line.startsWith("+CMQTTCONNLOST:") ||
      line.startsWith("+CMQTTNONET")) {
    mqttOK = false;
    mqttLossCount++;
    Serial.println("MQTT: mat ket noi, se thu lai.");
  }
}

void readModemBytes(ModemReply* reply = nullptr,
                    const char* expectedPrefix = nullptr) {
  while (sim4G.available()) {
    char c = (char)sim4G.read();
    Serial.write(c);
    if (reply != nullptr) {
      if (reply->text.length() < 4096) reply->text += c;
      if (c == '>') {
        reply->prompt = true;
        modemLine = "";
        continue;
      }
    }
    if (c == '\r') continue;
    if (c == '\n') {
      String line = modemLine;
      modemLine = "";
      line.trim();
      if (line.isEmpty()) continue;
      processUnsolicited(line);
      if (reply != nullptr) {
        if (line == "OK") reply->ok = true;
        if (line == "ERROR" || line.startsWith("+CME ERROR:") ||
            line.startsWith("+CMS ERROR:")) reply->error = true;
        if (expectedPrefix != nullptr && line.startsWith(expectedPrefix)) {
          reply->found = true;
          reply->expectedLine = line;
        }
      }
    } else if (modemLine.length() < 1024) {
      modemLine += c;
    } else {
      modemLine = "";
    }
  }
}

ModemReply waitReply(unsigned long timeout, const char* expectedPrefix = nullptr,
                     bool waitForPrompt = false) {
  ModemReply reply;
  unsigned long start = millis();
  while (millis() - start < timeout) {
    readModemBytes(&reply, expectedPrefix);
    if (reply.error || (waitForPrompt && reply.prompt) ||
        (expectedPrefix != nullptr && reply.found) ||
        (!waitForPrompt && expectedPrefix == nullptr && reply.ok)) break;
    serviceSensors();
    delay(1);
  }
  return reply;
}

ModemReply sendAT(const String& command, unsigned long timeout = 2000,
                  const char* expectedPrefix = nullptr) {
  readModemBytes();
  Serial.print("\n>> ");
  Serial.println(command);
  sim4G.print(command);
  sim4G.print("\r\n");
  return waitReply(timeout, expectedPrefix);
}

bool sendATData(const String& command, const char* data,
                unsigned long timeout = 5000) {
  readModemBytes();
  Serial.print("\n>> ");
  Serial.println(command);
  sim4G.print(command);
  sim4G.print("\r\n");
  ModemReply prompt = waitReply(timeout, nullptr, true);
  if (!prompt.prompt || prompt.error) {
    Serial.println("Khong nhan duoc prompt '>'.");
    return false;
  }
  delay(15);
  readModemBytes();
  const size_t total = strlen(data);
  const size_t chunk = 64;
  for (size_t offset = 0; offset < total; offset += chunk) {
    size_t len = (total - offset < chunk) ? (total - offset) : chunk;
    sim4G.write((const uint8_t*)(data + offset), len);
    sim4G.flush();
    delay(8);
  }
  ModemReply result = waitReply(timeout);
  return result.ok && !result.error;
}

bool oneCodeSuccess(const ModemReply& reply, const char* prefix) {
  if (reply.error || !reply.found) return false;
  String number = reply.expectedLine.substring(strlen(prefix));
  number.trim();
  return number == "0";
}

bool clientCodeSuccess(const ModemReply& reply, const char* prefix) {
  if (reply.error || !reply.found) return false;
  const char* position = reply.expectedLine.c_str() + strlen(prefix);
  int client = -1, result = -1;
  char trailing = 0;
  int fields = sscanf(position, " %d , %d %c", &client, &result, &trailing);
  return fields == 2 && client == 0 && result == 0;
}

bool registeredNetwork(const String& response) {
  int start = response.indexOf("+CEREG:");
  if (start < 0) return false;
  int end = response.indexOf('\n', start);
  String line = response.substring(start + 7, end < 0 ? response.length() : end);
  int reportMode = -1, status = -1;
  if (sscanf(line.c_str(), " %d , %d", &reportMode, &status) == 2) {
    return status == 1 || status == 5;
  }
  return false;
}

bool pdpActive(const String& response) {
  int offset = 0;
  while ((offset = response.indexOf("+CGACT:", offset)) >= 0) {
    int cid = -1, active = -1;
    if (sscanf(response.c_str() + offset + 7, " %d , %d", &cid, &active) == 2 &&
        cid == PDP_CID && active == 1) return true;
    offset += 7;
  }
  return false;
}

int parseCsq(const String& response) {
  int idx = response.indexOf("+CSQ:");
  if (idx < 0) return 99;
  int rssi = 99, ber = 99;
  if (sscanf(response.c_str() + idx + 5, " %d , %d", &rssi, &ber) >= 1 &&
      rssi >= 0 && rssi <= 99) {
    return rssi;
  }
  return 99;
}

String parseModemModel(const String& response) {
  int idx = response.indexOf("Model:");
  if (idx < 0) return "";
  int end = response.indexOf('\n', idx);
  String model = response.substring(idx + 6, end < 0 ? response.length() : end);
  model.trim();
  if (model.length() > 32) model = model.substring(0, 32);
  return model;
}

void check4G() {
  Serial.println("\n===== KIEM TRA A7680C =====");
  ModemReply reply = sendAT("AT");
  simOK = reply.ok && !reply.error;
  if (!simOK) {
    simReady = false;
    simStatus = "MODEM_ERR";
    lteCsq = 99;
    networkOK = false;
    mqttOK = false;
    return;
  }
  reply = sendAT("AT+CPIN?");
  if (reply.text.indexOf("+CPIN: READY") >= 0) {
    simReady = true;
    simStatus = "READY";
  } else if (reply.text.indexOf("SIM not inserted") >= 0) {
    simReady = false;
    simStatus = "NO_SIM";
  } else if (reply.text.indexOf("SIM PIN") >= 0) {
    simReady = false;
    simStatus = "PIN_LOCKED";
  } else {
    simReady = false;
    simStatus = "ERROR";
  }

  ModemReply csqReply = sendAT("AT+CSQ");
  lteCsq = parseCsq(csqReply.text);

  bool wasNetworkOK = networkOK;
  reply = sendAT("AT+CEREG?");
  networkOK = simReady && !reply.error && registeredNetwork(reply.text);
  if (!networkOK) {
    mqttOK = false;
  } else if (!wasNetworkOK && !mqttOK) {
    lastMqttRetry = millis() - MQTT_RETRY_INTERVAL;
  }
  Serial.printf("4G: sim=%s csq=%d lte=%s\n",
                simStatus.c_str(), lteCsq, networkOK ? "OK" : "OFFLINE");
}

bool ensurePdp() {
  if (!simOK || !networkOK) return false;
  ModemReply reply = sendAT("AT+CGACT?");
  if (pdpActive(reply.text)) return true;
  reply = sendAT(String("AT+CGACT=1,") + PDP_CID, 15000);
  if (!reply.ok || reply.error) return false;
  reply = sendAT("AT+CGACT?");
  return pdpActive(reply.text);
}

void resetMQTT() {
  mqttOK = false;
  if (!simOK) return;
  sendAT("AT+CMQTTDISC=0,10", 12000, "+CMQTTDISC:");
  sendAT("AT+CMQTTREL=0", 3000);
  sendAT("AT+CMQTTSTOP", 8000, "+CMQTTSTOP:");
}

bool connectMQTT() {
  mqttOK = false;
  if (!networkOK || !ensurePdp()) return false;
  ModemReply reply = sendAT("AT+CMQTTSTART", 10000, "+CMQTTSTART:");
  if (!oneCodeSuccess(reply, "+CMQTTSTART:")) return false;
  String command = String("AT+CMQTTACCQ=0,\"") + MQTT_CLIENT_ID + "\",0";
  reply = sendAT(command, 3000);
  if (!reply.ok || reply.error) return false;
  command = String("AT+CMQTTCONNECT=0,\"tcp://") + MQTT_HOST + ":" +
      MQTT_PORT + "\",60,1";
  if (strlen(MQTT_USER) > 0) {
    command += String(",\"") + MQTT_USER + "\",\"" + MQTT_PASS + "\"";
  }
  unsigned long lossesBeforeConnect = mqttLossCount;
  reply = sendAT(command, 15000, "+CMQTTCONNECT:");
  mqttOK = clientCodeSuccess(reply, "+CMQTTCONNECT:") &&
      mqttLossCount == lossesBeforeConnect;
  Serial.println(mqttOK ? "MQTT: DA KET NOI BROKER" : "MQTT: KET NOI THAT BAI");
  return mqttOK;
}

String jsonString(const char* value) {
  String output = "\"";
  for (; *value; value++) {
    if (*value == '\\' || *value == '"') output += '\\';
    if ((unsigned char)*value >= 32) output += *value;
  }
  return output + '"';
}

String jsonFloat(double value, int decimals) {
  return isfinite(value) ? String(value, decimals) : String("null");
}

// ===== GUI MQTT =====
bool publishMQTT() {
  if (!mqttOK) return false;
  String payload;
  payload.reserve(1024);
  payload = "{\"device_id\":" + jsonString(DEVICE_ID);
  if (sensorHasReading && isfinite(temperature) && isfinite(humidity) && isfinite(heatIndex)) {
    payload += ",\"temperature\":" + String(temperature, 1);
    payload += ",\"humidity\":" + String(humidity, 1);
    payload += ",\"heat_index\":" + String(heatIndex, 1);
    payload += ",\"warning\":" + jsonString(getWarning(heatIndex).c_str());
  }
  payload += ",\"uv_index\":" + jsonFloat(uvIndex, 1);
  payload += ",\"uv_mv\":" + String(uvMilliVolts);
  payload += String(",\"rain_detected\":") + (rainDetected ? "true" : "false");
  payload += ",\"rain_ao\":" + String(rainAO);
  payload += ",\"dust_raw\":" + String(dustRaw);
  payload += ",\"dust_voltage\":" + jsonFloat(dustVoltage, 3);
  payload += ",\"dust_ug_m3_estimate\":" + jsonFloat(dustDensity, 1);

  const bool gpsValid = gpsFixUsable();
  const bool gpsRx = gpsReceiving();
  payload += ",\"lte\":\"" + String(networkOK ? "ONLINE" : "OFFLINE") + "\"";
  payload += String(",\"gps_valid\":") + (gpsValid ? "true" : "false");
  payload += ",\"satellites\":" + String(satellites);
  payload += ",\"location_source\":\"gps\"";
  if (gpsValid && isfinite(latitude) && isfinite(longitude)) {
    payload += ",\"latitude\":" + String(latitude, 6);
    payload += ",\"longitude\":" + String(longitude, 6);
    payload += ",\"location_age_s\":" + String((millis() - locationMillis) / 1000);
  } else {
    payload += ",\"latitude\":null,\"longitude\":null";
  }
  payload += ",\"uptime_s\":" + String(millis() / 1000);
  payload += ",\"free_heap\":" + String(ESP.getFreeHeap());

  payload += ",\"hw\":{";
  payload += String("\"sht31\":{\"ok\":") + (shtHealthy ? "true" : "false")
      + ",\"temp\":" + (sensorHasReading ? jsonFloat(temperature, 1) : String("null"))
      + ",\"hum\":" + (sensorHasReading ? jsonFloat(humidity, 1) : String("null")) + "}";
  payload += String(",\"oled\":{\"ok\":") + (oledOK ? "true" : "false") + "}";
  payload += String(",\"sim4g\":{\"ok\":") + (simOK ? "true" : "false")
      + ",\"sim_ready\":" + (simReady ? "true" : "false")
      + ",\"sim_status\":" + jsonString(simStatus.c_str())
      + ",\"lte\":" + (networkOK ? "true" : "false")
      + ",\"mqtt\":" + (mqttOK ? "true" : "false")
      + ",\"csq\":" + String(lteCsq)
      + ",\"model\":" + jsonString(modemModel.c_str()) + "}";
  payload += String(",\"gps\":{\"ok\":") + (gpsRx ? "true" : "false")
      + ",\"receiving\":" + (gpsRx ? "true" : "false")
      + ",\"fix\":" + (gpsValid ? "true" : "false")
      + ",\"sats\":" + String(satellites)
      + ",\"hdop\":" + (gpsHdop >= 0 && isfinite(gpsHdop) ? String(gpsHdop, 1) : String("null"))
      + ",\"rx_bytes\":" + String(gps.charsProcessed()) + "}";
  payload += String(",\"uv\":{\"ok\":") + (uvHealthy ? "true" : "false")
      + ",\"index\":" + jsonFloat(uvIndex, 1)
      + ",\"mv\":" + String(uvMilliVolts)
      + ",\"spread_mv\":" + String(uvSpreadMv)
      + ",\"floor\":" + String(uvAtFloor ? "true" : "false") + "}";
  payload += String(",\"rain\":{\"ok\":") + (rainHealthy ? "true" : "false")
      + ",\"raining\":" + (rainDetected ? "true" : "false")
      + ",\"ao\":" + String(rainAO)
      + ",\"do_low\":" + (rainDoLow ? "true" : "false")
      + ",\"spread\":" + String(rainSpread) + "}";
  payload += String(",\"dust\":{\"ok\":") + (dustHealthy ? "true" : "false")
      + ",\"raw\":" + String(dustRaw)
      + ",\"spread\":" + String(dustSpread)
      + ",\"voltage\":" + jsonFloat(dustVoltage, 3)
      + ",\"ug_m3\":" + jsonFloat(dustDensity, 1) + "}";
  payload += "}";
  payload += "}";

  Serial.println("\n===== MQTT PUBLISH =====");
  Serial.println(payload);
  String command = String("AT+CMQTTTOPIC=0,") + strlen(MQTT_TOPIC);
  if (!sendATData(command, MQTT_TOPIC)) return false;
  command = String("AT+CMQTTPAYLOAD=0,") + payload.length();
  if (!sendATData(command, payload.c_str())) return false;
  ModemReply reply = sendAT("AT+CMQTTPUB=0,1,60", 15000, "+CMQTTPUB:");
  bool success = clientCodeSuccess(reply, "+CMQTTPUB:");
  Serial.println(success ? "MQTT PUBLISH: THANH CONG" : "MQTT PUBLISH: THAT BAI");
  return success;
}

// ===== HIEN THI OLED (CHI NHIET DO, DO AM, CHI SO NONG BUC) =====
void updateOLED(bool force) {
  if (!oledOK) return;
  static bool prevValid = false;
  static long prevTemp = -9999;
  static long prevHum = -9999;
  static long prevHi = -9999;

  long tempTenths = sensorHasReading ? lroundf(temperature * 10.0f) : -9999;
  long humTenths = sensorHasReading ? lroundf(humidity * 10.0f) : -9999;
  long hiTenths = sensorHasReading ? lroundf(heatIndex * 10.0f) : -9999;

  if (!force && prevValid == sensorHasReading &&
      prevTemp == tempTenths && prevHum == humTenths && prevHi == hiTenths) {
    return;
  }
  prevValid = sensorHasReading;
  prevTemp = tempTenths;
  prevHum = humTenths;
  prevHi = hiTenths;

  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextWrap(false);

  display.setTextSize(1);
  display.setCursor(2, 0);
  display.print("NHIET DO");
  display.setCursor(72, 0);
  display.print("DO AM");

  display.setTextSize(2);
  display.setCursor(2, 10);
  if (sensorHasReading) display.print(temperature, 1); else display.print("--.-");
  display.setTextSize(1);
  display.setCursor(52, 10);
  display.print("C");

  display.setTextSize(2);
  display.setCursor(70, 10);
  if (sensorHasReading) display.print(humidity, 1); else display.print("--.-");
  display.setTextSize(1);
  display.setCursor(120, 10);
  display.print("%");

  display.drawFastHLine(0, 29, 128, SSD1306_WHITE);

  display.setTextSize(1);
  display.setCursor(19, 34);
  display.print("CHI SO NONG BUC");

  display.setTextSize(2);
  display.setCursor(34, 45);
  if (sensorHasReading) display.print(heatIndex, 1); else display.print("--.-");
  display.setTextSize(1);
  display.setCursor(86, 45);
  display.print("C");

  display.display();
}

// ===== DOC TAT CA CAM BIEN =====
void readSensors() {
  // 1. SHT31 + tu khoi phuc I2C neu loi
  if ((!shtOK || shtFailCount >= 3) && millis() - lastShtRetry >= SHT_RETRY_INTERVAL) {
    lastShtRetry = millis();
    shtOK = sht31.begin(0x44);
    if (shtOK) shtFailCount = 0;
  }
  if (shtOK) {
    float t = sht31.readTemperature();
    float h = sht31.readHumidity();
    if (!isfinite(t) || !isfinite(h) || h < 0 || h > 100) {
      shtFailCount++;
      sensorHasReading = false;
      shtHealthy = false;
      Serial.println("LOI DOC SHT31");
    } else {
      shtFailCount = 0;
      temperature = t;
      humidity = h;
      heatIndex = calculateHeatIndex(t, h);
      sensorHasReading = isfinite(heatIndex);
      shtHealthy = sensorHasReading;
    }
  } else {
    sensorHasReading = false;
    shtHealthy = false;
  }

  // 2. UV GUVA-S12SD: trung vi 15 mau trong 1 chu ky 50Hz + kiem tra nhieu
  static float uvFiltered = -1;
  AdcStats uvStats = readAdcStats(UV_PIN, true);
  uvSpreadMv = uvStats.spread;
  bool uvSampleValid = (uvStats.median <= UV_MAX_VALID_MV) && (uvStats.spread <= 350);
  uvHealthy = uvSampleValid;
  if (uvSampleValid) {
    if (uvFiltered < 0) uvFiltered = uvStats.median;
    else uvFiltered += 0.25f * (uvStats.median - uvFiltered);
  }
  uvMilliVolts = (uvFiltered < 0) ? 0 : (int)uvFiltered;
  // Cham san ADC (dao dong 0): chan UV ~0V -> dem/bi che/mat nguon, khong doi thanh UV ~1.4
  uvAtFloor = uvSampleValid && uvStats.spread == 0 && uvMilliVolts <= UV_ADC_FLOOR_MV;
  if (uvAtFloor || uvMilliVolts < UV_NOISE_FLOOR_MV) {
    uvIndex = 0.0f;
  } else {
    uvIndex = roundf((uvMilliVolts / 100.0f) * 10.0f) / 10.0f;
    if (uvIndex > 15.0f) uvIndex = 15.0f;
  }

  // 3. Cam bien mua: AO (trung vi) + DO, co tre va phat hien day long
  static bool rainState = false;
  static int rainCounter = 0;
  AdcStats rainStats = readAdcStats(RAIN_AO_PIN, false);
  rainAO = rainStats.median;
  rainSpread = rainStats.spread;
  rainDoLow = (digitalRead(RAIN_DO_PIN) == LOW);
  rainHealthy = (rainSpread <= 500) && !(!rainDoLow && rainAO < 1500);

  bool wetCandidate = (rainAO < RAIN_AO_ON) && (!RAIN_REQUIRE_DO || rainDoLow);
  bool dryCandidate = (rainAO > RAIN_AO_OFF) || (RAIN_REQUIRE_DO && !rainDoLow);

  if (!rainState) {
    rainCounter = wetCandidate ? rainCounter + 1 : 0;
    if (rainCounter >= RAIN_CONFIRM) { rainState = true; rainCounter = 0; }
  } else {
    rainCounter = dryCandidate ? rainCounter + 1 : 0;
    if (rainCounter >= RAIN_CONFIRM) { rainState = false; rainCounter = 0; }
  }
  rainDetected = rainState;

  // 4. Bui GP2Y1010AU0F: bat LED, doi 280us, doc ADC, tat LED; chu ky 10ms
  digitalWrite(DUST_LED_PIN, DUST_LED_OFF);
  dustIdleMv = analogReadMilliVolts(DUST_ADC_PIN);  // nen khi LED tat (chan doan)
  uint32_t dustSum = 0;
  int dustMin = 99999, dustMax = 0;
  for (int i = 0; i < DUST_SAMPLES; i++) {
    digitalWrite(DUST_LED_PIN, DUST_LED_ON);
    delayMicroseconds(280);
    // GPIO27 thuoc ADC2: doc mV da hieu chuan (giong ban chan doan da kiem tren mach)
    int dustSample = analogReadMilliVolts(DUST_ADC_PIN);
    dustSum += dustSample;
    if (dustSample < dustMin) dustMin = dustSample;
    if (dustSample > dustMax) dustMax = dustSample;
    delayMicroseconds(40);
    digitalWrite(DUST_LED_PIN, DUST_LED_OFF);
    unsigned long waitStart = millis();
    while (millis() - waitStart < 10) serviceGPS();
  }
  dustRaw = dustSum / DUST_SAMPLES;  // mV tai chan ADC
  // Xung LED phai lam Vo cao hon nen (LED tat); ~0 mV khi xung = ho day Vo / LED khong nhay.
  // >= ~3100 mV la cham dinh thang do ADC (bui/khoi rat day hoac thieu cau chia ap).
  dustSpread = dustMax - dustMin;
  // Khong khi sach Vo ~0.1-0.9V -> OK; bao loi neu ADC cham dinh bao hoa (>=3150mV) hoac nhieu manh (>1200mV).
  dustHealthy = (dustRaw < 3150) && (dustSpread <= 1200);
  // Dien ap Vo cua cam bien (quy doi qua cau chia ap)
  dustVoltage = (dustRaw / 1000.0f) / DUST_DIVIDER_RATIO;
  dustDensity = max(0.0f, (dustVoltage - DUST_ZERO_VOLTAGE) * DUST_SENSITIVITY);

  const char* gpsState = gpsFixUsable() ? "FIX" : (gpsReceiving() ? "TIM" : "KHONG_TIN_HIEU");
  Serial.printf(
      "SHT31(%s): T=%.1fC H=%.1f%% HI=%.1fC | UV(%s): %.1f (%dmV sp=%d) | MUA(%s): %s (DO=%s AO=%d sp=%d) | BUI(%s): %.1fug/m3 (%.2fV pulse=%dmV idle=%dmV sp=%d) | GPS(%s sats=%u rx=%lu) | 4G(sim=%s csq=%d lte=%s mq=%s)\n",
      shtHealthy ? "OK" : "ERR", temperature, humidity, heatIndex,
      uvHealthy ? "OK" : "NHIEU", uvIndex, uvMilliVolts, uvSpreadMv,
      rainHealthy ? "OK" : "NHIEU", rainDetected ? "CO" : "KHO",
      rainDoLow ? "LOW" : "HIGH", rainAO, rainSpread,
      dustHealthy ? "OK" : "NHIEU", dustDensity, dustVoltage, dustRaw, dustIdleMv, dustSpread,
      gpsState, satellites, gps.charsProcessed(),
      simStatus.c_str(), lteCsq, networkOK ? "OK" : "NO", mqttOK ? "OK" : "NO");
  updateOLED();
}

void serviceSensors() {
  serviceGPS();
  if (millis() - lastSensorRead >= SENSOR_INTERVAL) {
    lastSensorRead = millis();
    readSensors();
  }
}

void setup() {
  Serial.begin(115200);
  gpsSerial.setRxBufferSize(1024);
  sim4G.setRxBufferSize(2048);
  gpsSerial.begin(GPS_BAUD, SERIAL_8N1, GPS_RX, GPS_TX);

  pinMode(RAIN_DO_PIN, INPUT_PULLUP);
  digitalWrite(DUST_LED_PIN, DUST_LED_OFF);
  pinMode(DUST_LED_PIN, OUTPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(UV_PIN, ADC_6db);
  analogSetPinAttenuation(RAIN_AO_PIN, ADC_11db);
  analogSetPinAttenuation(DUST_ADC_PIN, ADC_11db);

  Serial.println("\nHEATWATCH ESP32: OLED TOI GIAN + CHAN DOAN PHAN CUNG");
  Wire.begin(21, 22);
  Wire.setClock(400000);
  shtOK = sht31.begin(0x44);
  lastShtRetry = millis();
  oledOK = display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS);
  Serial.println(shtOK ? "SHT31: OK" : "SHT31: KHONG TIM THAY");
  Serial.println(oledOK ? "OLED: OK" : "OLED: KHONG TIM THAY");

  readSensors();
  updateOLED(true);

  sim4G.begin(115200, SERIAL_8N1, SIM_RX, SIM_TX);
  Serial.println("Cho A7680C khoi dong...");
  unsigned long bootStart = millis();
  while (millis() - bootStart < 10000) {
    serviceSensors();
    delay(1);
  }
  check4G();
  if (simOK) {
    sendAT("ATE0");
    ModemReply ati = sendAT("ATI");
    modemModel = parseModemModel(ati.text);
    sendAT("AT+CGMR");
    if (strlen(MOBILE_APN) > 0) {
      sendAT(String("AT+CGDCONT=") + PDP_CID + ",\"IP\",\"" + MOBILE_APN + "\"");
    }
  }
  if (networkOK) {
    resetMQTT();
    connectMQTT();
  }
  lastSensorRead = millis();
  lastNetworkCheck = millis();
  lastMqttRetry = millis();
  updateOLED(true);
}

void loop() {
  readModemBytes();
  serviceSensors();
  if (millis() - lastNetworkCheck >= NETWORK_INTERVAL) {
    lastNetworkCheck = millis();
    check4G();
  }
  if (mqttOK && (publishPending || millis() - lastMqttPublish >= MQTT_INTERVAL)) {
    lastMqttPublish = millis();
    if (publishMQTT()) {
      publishPending = false;
    } else {
      resetMQTT();
      lastMqttRetry = millis();
    }
  }
  if (!mqttOK && networkOK && millis() - lastMqttRetry >= MQTT_RETRY_INTERVAL) {
    lastMqttRetry = millis();
    resetMQTT();
    if (connectMQTT()) publishPending = true;
  }
  delay(1);
}
