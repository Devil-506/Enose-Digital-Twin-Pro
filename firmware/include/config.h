#pragma once
// ---- EDIT THESE ----------------------------------------------------------
#define WIFI_SSID   "CHANGE_ME"
#define WIFI_PASS   "CHANGE_ME"
#define MQTT_HOST   "192.168.1.10"   // laptop running Mosquitto (check with ipconfig / ip a)
#define MQTT_PORT   1883
#define DEVICE_ID   "enose01"

// ---- Pins ----------------------------------------------------------------
// I2C uses the ESP32 defaults: SDA = GPIO21, SCL = GPIO22
#define PIN_PUMP_DOSE   25   // breath pump  (P1) via MOSFET module
#define PIN_PUMP_PURGE  26   // purge pump   (P2) via MOSFET module
#define PIN_BUTTON      27   // to GND when pressed (internal pull-up)

#define ADS_ADDR   0x48
#define BME_ADDR_1 0x76
#define BME_ADDR_2 0x77
#define OLED_ADDR  0x3C

// ---- Sensor electronics --------------------------------------------------
// Order everywhere: [0] MQ-135 on ADS A0, [1] MQ-3 on A1, [2] MQ-8 on A2, [3] MQ-138 on A3
static const float VCC_SENSOR = 5.0f;   // measure the real 5 V rail with a multimeter and update
static const float DIV_FACTOR = 1.5f;   // 10k (top) + 20k (bottom) divider: (10+20)/20
// Load resistor RL of each MQ module. Read the SMD marking next to the sensor:
// "102" = 1 kOhm, "103" = 10 kOhm, "472" = 4.7 kOhm. Modules differ, so check yours.
static const float RL_OHMS[4] = {10000.0f, 10000.0f, 10000.0f, 10000.0f};

// ---- Timing (seconds) and pump settings ----------------------------------
#define SAMPLE_MS        200     // 5 Hz per sensor
#define WARMUP_S         300     // heaters on after power-up
#define PURGE_MIN_S      60
#define PURGE_MAX_S      180
#define BASELINE_S       20
#define PROMPT_S         3
#define DOSE_S           8
#define MEASURE_S        60
#define N_SAMPLES        (MEASURE_S * 1000 / SAMPLE_MS)   // 300 per sensor
#define PUMP_DOSE_DUTY   180     // 0-255 PWM; tune so the dose is repeatable
#define PUMP_PURGE_DUTY  255
#define MIN_RH_JUMP      10.0f   // % RH rise needed to accept a run as real breath
