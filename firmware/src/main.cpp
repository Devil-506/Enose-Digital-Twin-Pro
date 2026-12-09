// STEP 2 - full measurement cycle.
//   WARMUP -> PURGE -> READY -> BASELINE -> PROMPT -> MEASURE (dose first 8 s) -> PURGE -> READY
// Starts a run from the button or from an MQTT command, and publishes the raw
// Rs/R0 curves of the 4 sensors on enose/<id>/run (format in ../README.md).
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "sensors.h"
#ifdef ENOSE_HOST_TEST
#define DATA_ORIGIN "simulated"
#else
#define DATA_ORIGIN "hardware"
#endif

enum State { ST_WARMUP, ST_PURGE, ST_READY, ST_BASELINE, ST_PROMPT, ST_MEASURE };
static const char *STATE_NAMES[] = {"WARMUP", "PURGE", "READY", "BASELINE", "PROMPT", "MEASURE"};

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static WiFiClient net;
static PubSubClient mqtt(net);
static bool oledOk = false;

static String tState, tRun, tCmd, tRaw;

// ---- run state -----------------------------------------------------------
static State state = ST_WARMUP;
static uint32_t stateStart = 0;
static bool startRequested = false, abortRequested = false;

static String subject = "unknown", label = "unlabeled", dayStr = "unknown";
static double epochStart = 0;          // unix time sent by the laptop with `start`
static uint32_t runCounter = 0;

static float rs[4] = {0}, r0[4] = {0}, refRs[4] = {1, 1, 1, 1}, mqV[4] = {0};
static float tempC = NAN, rh = NAN;
static float rsSum[4];
static float tempSum, rhSum;
static uint32_t baseCount = 0;
static float rhBase = 0, rhPeak = 0, tempBase = 0;
static float curves[4][N_SAMPLES];
static uint32_t sampleIdx = 0;
static bool dosePumpOff = false;

// ring buffer of recent Rs values for the "chamber is stable" test (10 s of history)
#define RING_N 50
static float ring[4][RING_N];
static uint32_t ringPos = 0, ringCount = 0;

// ---- pumps ---------------------------------------------------------------
static void pumpsOff() { ledcWrite(0, 0); ledcWrite(1, 0); }
static void doseOn()   { ledcWrite(1, 0); ledcWrite(0, PUMP_DOSE_DUTY); }
static void purgeOn()  { ledcWrite(0, 0); ledcWrite(1, PUMP_PURGE_DUTY); }

static void publishState() {
  if (!mqtt.connected()) return;
  char buf[160];
  snprintf(buf, sizeof(buf), "{\"state\":\"%s\",\"uptime_s\":%lu,\"rssi\":%d}",
           STATE_NAMES[state], (unsigned long)(millis() / 1000), WiFi.RSSI());
  mqtt.publish(tState.c_str(), buf);
}

// Live readings for the alert monitor on the laptop: 1 per second, small (about 250 bytes).
static void publishRaw() {
  if (!mqtt.connected()) return;
  char buf[512];
  snprintf(buf, sizeof(buf),
           "{\"t\":%lu,\"state\":\"%s\",\"rs\":[%.1f,%.1f,%.1f,%.1f],\"ref\":[%.1f,%.1f,%.1f,%.1f],"
           "\"volts\":[%.3f,%.3f,%.3f,%.3f],\"temp\":%.2f,\"rh\":%.2f,\"duty\":[%u,%u],\"elapsed_s\":%lu,\"origin\":\"" DATA_ORIGIN "\"}",
           (unsigned long)(millis() / 1000), STATE_NAMES[state],
           rs[0], rs[1], rs[2], rs[3], refRs[0], refRs[1], refRs[2], refRs[3],
           mqV[0], mqV[1], mqV[2], mqV[3], tempC, rh,
           (unsigned)(state == ST_MEASURE && !dosePumpOff ? PUMP_DOSE_DUTY : 0),
           (unsigned)(state == ST_WARMUP || state == ST_PURGE ? PUMP_PURGE_DUTY : 0),
           (unsigned long)((millis() - stateStart) / 1000));
  mqtt.publish(tRaw.c_str(), buf);
}

static void setState(State s) {
  state = s;
  stateStart = millis();
  switch (s) {
    case ST_WARMUP:
    case ST_PURGE:   purgeOn(); break;
    case ST_READY:   pumpsOff(); for (int i = 0; i < 4; i++) refRs[i] = rs[i]; break;
    case ST_BASELINE:
      pumpsOff();
      for (int i = 0; i < 4; i++) rsSum[i] = 0;
      tempSum = rhSum = 0;
      baseCount = 0;
      break;
    case ST_PROMPT:  pumpsOff(); break;
    case ST_MEASURE:
      sampleIdx = 0;
      dosePumpOff = false;
      rhPeak = rhBase;
      doseOn();
      break;
  }
  Serial.printf("state -> %s\n", STATE_NAMES[s]);
  publishState();
}

// ---- MQTT ----------------------------------------------------------------
static void onMessage(char *topic, byte *payload, unsigned int len) {
  StaticJsonDocument<384> doc;
  if (deserializeJson(doc, payload, len)) return;
  const char *cmd = doc["cmd"] | "";
  if (doc.containsKey("subject")) subject = doc["subject"].as<String>();
  if (doc.containsKey("label"))   label   = doc["label"].as<String>();
  if (doc.containsKey("day"))     dayStr  = doc["day"].as<String>();
  if (doc.containsKey("ts"))      epochStart = doc["ts"].as<double>();
  if (!strcmp(cmd, "start"))      startRequested = true;
  else if (!strcmp(cmd, "abort")) abortRequested = true;
  else if (!strcmp(cmd, "purge")) { startRequested = false; setState(ST_PURGE); }
  // `set_meta` only updates subject/label/day (handled above)
}

static void netLoop() {
  static uint32_t lastTry = 0;
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - lastTry > 10000) { lastTry = millis(); WiFi.begin(WIFI_SSID, WIFI_PASS); }
    return;
  }
  if (!mqtt.connected() && millis() - lastTry > 5000) {
    lastTry = millis();
    if (mqtt.connect(DEVICE_ID)) {
      mqtt.subscribe(tCmd.c_str(), 1);
      Serial.println("MQTT connected");
      publishState();
    }
  }
  mqtt.loop();
}

// ---- publishing a finished run -------------------------------------------
static void publishRun() {
  bool breathOk = (rhPeak - rhBase) >= MIN_RH_JUMP;
  runCounter++;
  String id = String(DEVICE_ID) + "-" +
              String((uint32_t)(epochStart > 0 ? epochStart : millis() / 1000)) + "-" + String(runCounter);

  String j;
  j.reserve(12000);
  j += "{\"run_id\":\"" + id + "\",\"device\":\"" DEVICE_ID "\"";
  if (epochStart > 0) j += ",\"ts\":" + String((double)epochStart, 0);
  j += ",\"subject\":\"" + subject + "\",\"day\":\"" + dayStr + "\",\"label\":\"" + label + "\"";
  j += ",\"temp\":" + String(tempBase, 2) + ",\"rh_base\":" + String(rhBase, 2) +
       ",\"rh_peak\":" + String(rhPeak, 2);
  j += ",\"meta\":{\"breath_ok\":" + String(breathOk ? "true" : "false") + ",\"origin\":\"" DATA_ORIGIN "\"}";
  j += ",\"curves\":{";
  static const char *names[4] = {"mq135", "mq3", "mq8", "mq138"};
  for (int s = 0; s < 4; s++) {
    if (s) j += ",";
    j += "\"" + String(names[s]) + "\":[";
    for (uint32_t k = 0; k < N_SAMPLES; k++) {
      if (k) j += ",";
      j += String(curves[s][k], 4);
    }
    j += "]";
  }
  j += "}}";

  if (mqtt.connected() && mqtt.publish(tRun.c_str(), j.c_str())) {
    Serial.printf("published run %s (%u bytes, breath_ok=%d)\n", id.c_str(), j.length(), breathOk);
  } else {
    Serial.println("RUN:" + j);   // fallback: copy this line from the serial log
  }
  epochStart = 0;
}

// ---- display ---------------------------------------------------------------
static void drawOled() {
  if (!oledOk) return;
  uint32_t el = (millis() - stateStart) / 1000;
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(2);
  oled.setCursor(0, 0);
  oled.print(STATE_NAMES[state]);
  oled.setTextSize(1);
  oled.setCursor(0, 24);
  switch (state) {
    case ST_WARMUP:   oled.printf("Heating: %lus left", (unsigned long)(WARMUP_S > el ? WARMUP_S - el : 0)); break;
    case ST_PURGE:    oled.printf("Flushing chamber %lus", (unsigned long)el); break;
    case ST_READY:    oled.print("Press button to start"); break;
    case ST_BASELINE: oled.printf("Clean-air ref %lus", (unsigned long)(BASELINE_S > el ? BASELINE_S - el : 0)); break;
    case ST_PROMPT:   oled.print("Get ready to exhale"); break;
    case ST_MEASURE:
      if (el < DOSE_S) oled.print("EXHALE steadily now");
      else oled.printf("Measuring %lus left", (unsigned long)(MEASURE_S > el ? MEASURE_S - el : 0));
      break;
  }
  oled.setCursor(0, 44);
  oled.printf("T %.1fC  RH %.0f%%", tempC, rh);
  oled.setCursor(0, 54);
  oled.print(mqtt.connected() ? "MQTT ok" : "no MQTT");
  oled.display();
}

// ---- 5 Hz sampling tick -----------------------------------------------------
static bool chamberStable() {
  if (ringCount < RING_N) return false;
  for (int i = 0; i < 4; i++) {
    float newest = ring[i][(ringPos + RING_N - 1) % RING_N];
    float oldest = ring[i][ringPos];
    if (fabsf(newest - oldest) / newest > 0.01f) return false;
  }
  return true;
}

static void sampleTick() {
  readRs(rs, mqV);
  tempC = bme.readTemperature();
  rh = bme.readHumidity();
  for (int i = 0; i < 4; i++) ring[i][ringPos] = rs[i];
  ringPos = (ringPos + 1) % RING_N;
  if (ringCount < RING_N) ringCount++;

  uint32_t el = (millis() - stateStart) / 1000;

  if (abortRequested) {
    abortRequested = startRequested = false;
    setState(ST_PURGE);
    return;
  }

  switch (state) {
    case ST_WARMUP:
      if (el >= WARMUP_S) setState(ST_PURGE);
      break;
    case ST_PURGE:
      if ((el >= PURGE_MIN_S && chamberStable()) || el >= PURGE_MAX_S) setState(ST_READY);
      break;
    case ST_READY:
      if (startRequested) { startRequested = false; setState(ST_BASELINE); }
      break;
    case ST_BASELINE:
      for (int i = 0; i < 4; i++) rsSum[i] += rs[i];
      tempSum += tempC;
      rhSum += rh;
      baseCount++;
      if (el >= BASELINE_S && baseCount > 0) {
        for (int i = 0; i < 4; i++) r0[i] = rsSum[i] / baseCount;
        tempBase = tempSum / baseCount;
        rhBase = rhSum / baseCount;
        setState(ST_PROMPT);
      }
      break;
    case ST_PROMPT:
      if (el >= PROMPT_S) setState(ST_MEASURE);
      break;
    case ST_MEASURE:
      if (sampleIdx < N_SAMPLES) {
        for (int i = 0; i < 4; i++) curves[i][sampleIdx] = rs[i] / r0[i];
        sampleIdx++;
      }
      if (rh > rhPeak) rhPeak = rh;
      if (!dosePumpOff && el >= DOSE_S) { dosePumpOff = true; pumpsOff(); }
      if (sampleIdx >= N_SAMPLES) {
        publishRun();
        setState(ST_PURGE);
      }
      break;
  }
}

// ---- Arduino entry points ---------------------------------------------------
void setup() {
  Serial.begin(115200);
  delay(300);
  tState = String("enose/") + DEVICE_ID + "/state";
  tRun   = String("enose/") + DEVICE_ID + "/run";
  tCmd   = String("enose/") + DEVICE_ID + "/cmd";
  tRaw   = String("enose/") + DEVICE_ID + "/raw";

  ledcSetup(0, 20000, 8); ledcAttachPin(PIN_PUMP_DOSE, 0);
  ledcSetup(1, 20000, 8); ledcAttachPin(PIN_PUMP_PURGE, 1);
  pumpsOff();
  pinMode(PIN_BUTTON, INPUT_PULLUP);

  if (!initSensors()) Serial.println("WARNING: ADS1115 or BME280 not found, run sensor_test first");
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(16384);           // a run message is about 9 KB
  mqtt.setCallback(onMessage);

  setState(ST_WARMUP);
}

void loop() {
  static uint32_t lastSample = 0, lastDraw = 0, lastBtn = 0, lastPub = 0, lastRaw = 0;
  uint32_t now = millis();

  netLoop();

  if (digitalRead(PIN_BUTTON) == LOW && now - lastBtn > 400) {
    lastBtn = now;
    if (state == ST_READY) startRequested = true;
  }

  if (adsOk && now - lastSample >= SAMPLE_MS) {
    lastSample = now;
    sampleTick();
  }
  if (now - lastDraw >= 250) { lastDraw = now; drawOled(); }
  if (now - lastPub >= 5000) { lastPub = now; publishState(); }
  if (now - lastRaw >= 1000) { lastRaw = now; publishRaw(); }
}
