// STEP 1 - sensor check and burn-in logger.
// Prints one CSV line per second. For the 24 h burn-in of new MQ sensors, leave this
// running and log it:   pio device monitor | tee burnin.csv
#include "sensors.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\nE-nose sensor test");
  bool ok = initSensors();
  i2cScan();
  Serial.printf("ADS1115: %s   BME280: %s\n", adsOk ? "OK" : "NOT FOUND", bmeOk ? "OK" : "NOT FOUND");
  if (!ok) Serial.println("Check wiring (SDA=21, SCL=22, power 3.3 V) before continuing.");
  Serial.println("ms,v_mq135,v_mq3,v_mq8,v_mq138,rs_mq135,rs_mq3,rs_mq8,rs_mq138,temp_c,rh_pct");
}

void loop() {
  static uint32_t last = 0;
  if (millis() - last < 1000) return;
  last = millis();
  if (!adsOk) return;

  float rs[4], v[4];
  readRs(rs, v);
  float t = bmeOk ? bme.readTemperature() : NAN;
  float h = bmeOk ? bme.readHumidity() : NAN;
  Serial.printf("%lu,%.3f,%.3f,%.3f,%.3f,%.0f,%.0f,%.0f,%.0f,%.1f,%.1f\n",
                (unsigned long)millis(), v[0], v[1], v[2], v[3],
                rs[0], rs[1], rs[2], rs[3], t, h);
}
