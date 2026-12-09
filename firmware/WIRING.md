# Wiring guide (ESP32 DevKit V1, 30-pin)

Low voltage only. Power everything from one 5 V / 2 A USB adapter into the ESP32 USB port.
Connect all grounds together (ESP32, ADS1115, BME280, OLED, MQ modules, pump MOSFET modules).

## I2C bus (three devices on the same two wires)
| Signal | ESP32 pin | ADS1115 | BME280 | OLED SSD1306 |
| --- | --- | --- | --- | --- |
| SDA | GPIO 21 | SDA | SDA | SDA |
| SCL | GPIO 22 | SCL | SCL | SCL |
| Power 3.3 V | 3V3 | VDD | VIN | VCC |
| Ground | GND | GND | GND | GND |

ADS1115: connect ADDR to GND (address 0x48). BME280 is at 0x76 or 0x77 (the code tries both).
Power the ADS1115 from 3.3 V, never 5 V, so its I2C lines stay safe for the ESP32.

## MQ sensors (heater from 5 V, signal through a divider)
Each MQ module: VCC to the 5 V rail (ESP32 VIN pin), GND to ground.
Analog output AO goes through a divider before the ADS1115, because AO can reach 5 V:

    AO ---[10k]---+---[20k]--- GND
                  |
                  +--> ADS1115 input

| Sensor | ADS1115 input |
| --- | --- |
| MQ-135 | A0 |
| MQ-3 | A1 |
| MQ-8 | A2 |
| MQ-138 | A3 |

Leave the modules' DO pins unconnected. The code assumes this divider (DIV_FACTOR = 1.5 in config.h).

## Pumps (through the MOSFET modules)
| Signal | Connection |
| --- | --- |
| Breath pump P1 control | ESP32 GPIO 25 to MOSFET module 1 SIG, GND to GND |
| Purge pump P2 control | ESP32 GPIO 26 to MOSFET module 2 SIG, GND to GND |
| Pump power | 5 V rail to the module's load supply; pump between the module's load terminals |

- If the module has no flyback diode, add a 1N4007 across each pump (stripe toward the positive side).
- Add a 470-1000 uF capacitor across the 5 V rail near the pumps, or the ESP32 may reset when a pump starts.
- Pumps never run together, so the supply only sees one pump plus the heaters.

## Button and display
- Start button: GPIO 27 to one side, GND to the other (internal pull-up is enabled).
- OLED: on the I2C bus above (address 0x3C).

## Air path
    mouthpiece -> one-way valve -> P1 -> chamber inlet A
    room air -> carbon/silica filter -> P2 -> one-way valve -> chamber inlet B
    chamber -> vent (open to the room)
Seal the chamber joints with silicone. Put the sensors and the BME280 inside the chamber.

## First power-up checklist
1. Before connecting the MQ modules, check the 5 V rail with a multimeter and put the real value in `VCC_SENSOR`.
2. Flash `sensor_test` and confirm both ADS1115 and BME280 report OK.
3. Leave `sensor_test` running for 24 h (new MQ sensors need burn-in), then log it to a file.
4. Check each sensor reacts: breathe near it, or hold a hand-sanitizer-soaked tissue 20 cm away. Voltage should move.
