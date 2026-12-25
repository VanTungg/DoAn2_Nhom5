/**
 * 01_hardware_test.ino
 * Nhom 5 - Do an 2: Giam sat & quan ly moi truong nuoi ca ro phi (ESP32-S3)
 *
 * Muc dich: Kiem tra doc lap tung khoi phan cung truoc khi nap firmware chinh:
 *   - Bus I2C (LCD 16x2/20x4 tai 0x20 va ADS1115 tai 0x48 neu co)
 *   - ADC1 pH (GPIO 4), Do duc (GPIO 5), Muc nuoc do (chan S = GPIO 6, nguon xung '+' = GPIO 10)
 *   - Cam bien nhiet do DS18B20 (GPIO 7)
 *   - 4 kenh Relay (GPIO 12, 13, 14, 15)
 *   - Coi Buzzer (GPIO 16), LED canh bao (GPIO 17), 2 nut nhan (GPIO 18, 21)
 *
 * Cach dung: Nap code -> Mo Serial Monitor (115200 baud) -> Gui ky tu lenh:
 *   i : Quet dia chi I2C
 *   s : Doc toan bo cam bien tho (pH, Do duc, Muc nuoc nguon xung, ADS1115, DS18B20)
 *   r : Kich thu lan luot Relay 1 -> 4 (moi kenh 1 giay)
 *   u : Kiem tra Coi, LED va doc trang thai nut nhan trong 5 giay
 *   l : In thu chu len man hinh LCD I2C (tu dong tim 0x20, 0x27 hoac 0x3F)
 *   h : In lai menu huong dan
 */

#include <Arduino.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <string.h>
#ifdef ARDUINO_ARCH_ESP32
#include <driver/gpio.h>
#include <freertos/FreeRTOS.h>
#include <freertos/portmacro.h>
static portMUX_TYPE g_owMux = portMUX_INITIALIZER_UNLOCKED;
#define OW_ENTER_CRIT() portENTER_CRITICAL(&g_owMux)
#define OW_EXIT_CRIT()  portEXIT_CRITICAL(&g_owMux)
#else
#define OW_ENTER_CRIT() noInterrupts()
#define OW_EXIT_CRIT()  interrupts()
#endif

// ===================== CAU HINH CHAN ESP32-S3 =====================
#define PIN_PH_ADC         4    // ADC1_CH3
#define PIN_TURB_ADC       5    // ADC1_CH4
#define PIN_WL_ADC         6    // ADC1_CH5 (chan S cua cam bien muc nuoc do)
#define PIN_DS18B20        7    // OneWire + tro keo 4.7k len 3.3V
#define PIN_I2C_SDA        8    // I2C SDA
#define PIN_I2C_SCL        9    // I2C SCL
#define PIN_WL_PWR         10   // Cap nguon xung 3.3V vao chan '+' cam bien muc nuoc do
#define PIN_RELAY_PUMP_IN  12
#define PIN_RELAY_PUMP_OUT 13
#define PIN_RELAY_AERATOR  14
#define PIN_RELAY_AUX      15
#define PIN_BUZZER         16
#define PIN_ALERT_LED      17
#define PIN_BTN_MODE       18
#define PIN_BTN_ACTION     21

// Chinh = 0 neu module Relay kich muc CAO (Active HIGH)
#define RELAY_ACTIVE_LOW   1

static const uint8_t RELAY_PINS[4] = {
  PIN_RELAY_PUMP_IN,
  PIN_RELAY_PUMP_OUT,
  PIN_RELAY_AERATOR,
  PIN_RELAY_AUX
};

static const char* RELAY_NAMES[4] = {
  "Relay 1 (Bom cap - GPIO12)",
  "Relay 2 (Bom xa/loc - GPIO13)",
  "Relay 3 (Suc khi - GPIO14)",
  "Relay 4 (Du phong AUX - GPIO15)"
};

// ===================== HELPER RELAY AN TOAN =====================
void setRelayRaw(uint8_t pin, bool on) {
  uint8_t level = RELAY_ACTIVE_LOW ? (on ? LOW : HIGH) : (on ? HIGH : LOW);
  digitalWrite(pin, level);
}

// ===================== DRIVER ONEWIRE + DS18B20 (ESP32-S3 OPEN-DRAIN) =====================
static const char* g_dsErr = "OK";
static uint8_t g_dsScratchpad[9] = {0};

void oneWireInit(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  gpio_num_t g = (gpio_num_t)pin;
  gpio_set_level(g, 1);
  gpio_config_t ioConf = {};
  ioConf.pin_bit_mask = (1ULL << pin);
  ioConf.mode = GPIO_MODE_INPUT_OUTPUT_OD;
  ioConf.pull_up_en = GPIO_PULLUP_ENABLE;
  ioConf.pull_down_en = GPIO_PULLDOWN_DISABLE;
  ioConf.intr_type = GPIO_INTR_DISABLE;
  gpio_config(&ioConf);
  gpio_set_level(g, 1);
#else
  pinMode(pin, INPUT_PULLUP);
#endif
}

static inline void owDriveLow(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  gpio_set_level((gpio_num_t)pin, 0);
#else
  digitalWrite(pin, LOW);
  pinMode(pin, OUTPUT);
#endif
}

static inline void owReleaseBus(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  gpio_set_level((gpio_num_t)pin, 1);
#else
  pinMode(pin, INPUT_PULLUP);
#endif
}

static inline uint8_t owReadBus(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  return (uint8_t)gpio_get_level((gpio_num_t)pin);
#else
  return (uint8_t)digitalRead(pin);
#endif
}

bool oneWireReset(uint8_t pin) {
  owReleaseBus(pin);
  uint8_t retries = 125;
  while (owReadBus(pin) == 0) {
    if (--retries == 0) {
      g_dsErr = "BUS_SHORT_LOW (chap GND hoac thieu tro keo 4.7k)";
      return false;
    }
    delayMicroseconds(2);
  }

  owDriveLow(pin);
  delayMicroseconds(480);

  OW_ENTER_CRIT();
  owReleaseBus(pin);
  delayMicroseconds(70);
  bool presence = (owReadBus(pin) == 0);
  OW_EXIT_CRIT();

  delayMicroseconds(410);
  if (owReadBus(pin) == 0) {
    g_dsErr = "BUS_SHORT_LOW (chap GND hoac thieu tro keo 4.7k)";
    return false;
  }
  if (!presence) {
    g_dsErr = "NO_PRESENCE (khong thay DS18B20 - kiem tra day/GPIO7/tro 4.7k)";
    return false;
  }
  return true;
}

void oneWireWriteBit(uint8_t pin, uint8_t bitVal) {
  if (bitVal) {
    OW_ENTER_CRIT();
    owDriveLow(pin);
    delayMicroseconds(6);
    owReleaseBus(pin);
    OW_EXIT_CRIT();
    delayMicroseconds(64);
  } else {
    OW_ENTER_CRIT();
    owDriveLow(pin);
    delayMicroseconds(60);
    owReleaseBus(pin);
    OW_EXIT_CRIT();
    delayMicroseconds(10);
  }
}

uint8_t oneWireReadBit(uint8_t pin) {
  uint8_t r;
  OW_ENTER_CRIT();
  owDriveLow(pin);
  delayMicroseconds(3);
  owReleaseBus(pin);
  delayMicroseconds(9);
  r = owReadBus(pin);
  OW_EXIT_CRIT();
  delayMicroseconds(55);
  return r;
}

void oneWireWriteByte(uint8_t pin, uint8_t v) {
  for (uint8_t i = 0; i < 8; i++) {
    oneWireWriteBit(pin, (v >> i) & 0x01);
  }
}

uint8_t oneWireReadByte(uint8_t pin) {
  uint8_t v = 0;
  for (uint8_t i = 0; i < 8; i++) {
    if (oneWireReadBit(pin)) {
      v |= (1U << i);
    }
  }
  return v;
}

uint8_t crc8Maxim(const uint8_t* data, uint8_t len) {
  uint8_t crc = 0;
  for (uint8_t i = 0; i < len; i++) {
    uint8_t inbyte = data[i];
    for (uint8_t j = 0; j < 8; j++) {
      uint8_t mix = (crc ^ inbyte) & 0x01;
      crc >>= 1;
      if (mix) crc ^= 0x8C;
      inbyte >>= 1;
    }
  }
  return crc;
}

bool readDS18B20(float& tempC) {
  memset(g_dsScratchpad, 0, sizeof(g_dsScratchpad));
  if (!oneWireReset(PIN_DS18B20)) {
    return false;
  }
  oneWireWriteByte(PIN_DS18B20, 0xCC);
  oneWireWriteByte(PIN_DS18B20, 0x44);
  delay(800);

  if (!oneWireReset(PIN_DS18B20)) {
    return false;
  }
  oneWireWriteByte(PIN_DS18B20, 0xCC);
  oneWireWriteByte(PIN_DS18B20, 0xBE);

  bool allZero = true;
  bool allFF = true;
  for (uint8_t i = 0; i < 9; i++) {
    g_dsScratchpad[i] = oneWireReadByte(PIN_DS18B20);
    if (g_dsScratchpad[i] != 0x00) allZero = false;
    if (g_dsScratchpad[i] != 0xFF) allFF = false;
  }
  if (allZero) {
    g_dsErr = "ALL_ZERO (toan 0x00 - nghi chap GND)";
    return false;
  }
  if (allFF) {
    g_dsErr = "ALL_FF (toan 0xFF - dut day DATA)";
    return false;
  }
  if (crc8Maxim(g_dsScratchpad, 8) != g_dsScratchpad[8]) {
    g_dsErr = "CRC_ERR (loi CRC-8)";
    return false;
  }
  int16_t raw = (int16_t)(((uint16_t)g_dsScratchpad[1] << 8) | g_dsScratchpad[0]);
  uint8_t cfg = (g_dsScratchpad[4] & 0x60);
  if (cfg == 0x00) raw &= ~7;
  else if (cfg == 0x20) raw &= ~3;
  else if (cfg == 0x40) raw &= ~1;
  if (raw == 0x0550) {
    g_dsErr = "VAL_85C (chua convert xong / sut ap VCC 3.3V)";
    return false;
  }
  tempC = (float)raw / 16.0f;
  if (tempC <= -40.0f || tempC >= 85.0f) {
    g_dsErr = "OUT_OF_RANGE";
    return false;
  }
  g_dsErr = "OK";
  return true;
}

// ===================== DOC ADS1115 DON GIAN (NEU CO) =====================
bool readADS1115Channel(uint8_t addr, uint8_t ch, float& outVolts) {
  if (ch > 3) return false;
  uint16_t mux = (0x04 + ch) << 12;
  uint16_t cfg = 0x8000 | mux | 0x0200 | 0x0100 | 0x0080 | 0x0003;

  Wire.beginTransmission(addr);
  Wire.write(0x01);
  Wire.write((uint8_t)(cfg >> 8));
  Wire.write((uint8_t)(cfg & 0xFF));
  if (Wire.endTransmission() != 0) return false;

  delay(12);

  Wire.beginTransmission(addr);
  Wire.write(0x00);
  if (Wire.endTransmission() != 0) return false;

  if (Wire.requestFrom((int)addr, 2) != 2) return false;
  int16_t raw = (int16_t)((Wire.read() << 8) | Wire.read());
  outVolts = (float)raw * 0.000125f;
  return true;
}

// ===================== DOC CAM BIEN MUC NUOC DO (NGUON XUNG GPIO 10) =====================
int readWaterLevelMilliVoltsPulsed() {
  digitalWrite(PIN_WL_PWR, HIGH);
  delay(15);
  uint32_t sum = 0;
  for (uint8_t i = 0; i < 8; i++) {
    sum += analogReadMilliVolts(PIN_WL_ADC);
  }
  digitalWrite(PIN_WL_PWR, LOW);
  return (int)(sum / 8);
}

// ===================== CAC BAI KIEM TRA =====================
void printMenu() {
  Serial.println();
  Serial.println(F("=================================================="));
  Serial.println(F("  NHOM 5 - HARDWARE DIAGNOSTIC TOOL (ESP32-S3)"));
  Serial.println(F("=================================================="));
  Serial.println(F("  [i] Quet bus I2C (GPIO 8=SDA, GPIO 9=SCL)"));
  Serial.println(F("  [s] Doc cam bien (pH, Do duc, Muc nuoc do, ADS1115, DS18B20)"));
  Serial.println(F("  [r] Test lan luot 4 kenh Relay (GPIO 12..15)"));
  Serial.println(F("  [u] Test Coi, LED va nut nhan (GPIO 16,17,18,21)"));
  Serial.println(F("  [l] In thu len man hinh LCD I2C"));
  Serial.println(F("  [h] Hien thi lai menu nay"));
  Serial.println(F("=================================================="));
}

bool i2cDevicePresent(uint8_t addr) {
  Wire.beginTransmission(addr);
  return (Wire.endTransmission() == 0);
}

void runI2CScan() {
  Serial.println(F("\n[I2C] Dang quet dia chi 0x03..0x77..."));
  uint8_t count = 0;
  for (uint8_t addr = 0x03; addr <= 0x77; addr++) {
    if (i2cDevicePresent(addr)) {
      Serial.printf("  -> Tim thay thiet bi I2C tai 0x%02X", addr);
      if (addr == 0x20 || addr == 0x27 || addr == 0x3F) Serial.print(F(" (kha nang cao la LCD I2C)"));
      if (addr == 0x48 || addr == 0x49) Serial.print(F(" (kha nang cao la ADS1115)"));
      Serial.println();
      count++;
    }
  }
  if (count == 0) {
    Serial.println(F("  [!] Khong thay thiet bi I2C nao. Kiem tra day SDA=GPIO8, SCL=GPIO9 va nguon!"));
  } else {
    Serial.printf("[I2C] Tong cong %u thiet bi.\n", count);
  }
}

int readAdcMvClean(uint8_t pin) {
  (void)analogReadMilliVolts(pin);
  delayMicroseconds(150);
  (void)analogReadMilliVolts(pin);
  uint32_t sum = 0;
  for (uint8_t i = 0; i < 16; i++) {
    sum += analogReadMilliVolts(pin);
    delayMicroseconds(120);
  }
  return (int)(sum / 16);
}

void runSensorCheck() {
  Serial.println(F("\n[SENSORS] Dang doc du lieu tho..."));
  // Tat nguon cam bien muc nuoc khi doc pH & Do duc de chong nhieu cheo
  digitalWrite(PIN_WL_PWR, LOW);

  int mvPh = readAdcMvClean(PIN_PH_ADC);
  int mvTurb = readAdcMvClean(PIN_TURB_ADC);
  float vPhPin = mvPh / 1000.0f;
  float vTurbPin = mvTurb / 1000.0f;
  Serial.printf("  ADC1 GPIO4 (pH)            : %d mV (V_chan=%.3fV | x1.5=%.3fV | x2.0=%.3fV)%s\n",
                mvPh, vPhPin, vPhPin * 1.5f, vPhPin * 2.0f,
                (mvPh >= 3100) ? " [CANH BAO: BAO HOA ADC!]" : "");
  Serial.printf("  ADC1 GPIO5 (Turbidity)     : %d mV (V_chan=%.3fV | x1.5=%.3fV | x2.0=%.3fV)%s\n",
                mvTurb, vTurbPin, vTurbPin * 1.5f, vTurbPin * 2.0f,
                (mvTurb >= 3100) ? " [CANH BAO: BAO HOA ADC!]" : "");

  if (i2cDevicePresent(0x48)) {
    Serial.println(F("  Phat hien ADS1115 tai 0x48:"));
    for (uint8_t ch = 0; ch < 4; ch++) {
      float v = 0;
      if (readADS1115Channel(0x48, ch, v)) {
        Serial.printf("    ADS1115 A%u: %.4f V\n", ch, v);
      }
    }
  } else {
    Serial.println(F("  ADS1115 (0x48)             : Khong ket noi (bo qua neu dung ADC1 noi)."));
  }

  float t = 0;
  if (readDS18B20(t)) {
    Serial.printf("  DS18B20 (GPIO7)            : %.2f C (OK)\n", t);
  } else {
    Serial.printf("  DS18B20 (GPIO7)            : LOI - %s\n", g_dsErr);
    Serial.printf("    Scratchpad               : %02X %02X %02X %02X %02X %02X %02X %02X %02X\n",
                  g_dsScratchpad[0], g_dsScratchpad[1], g_dsScratchpad[2],
                  g_dsScratchpad[3], g_dsScratchpad[4], g_dsScratchpad[5],
                  g_dsScratchpad[6], g_dsScratchpad[7], g_dsScratchpad[8]);
  }

  // Bat xung GPIO 10 -> doc GPIO 6 -> tat GPIO 10
  int mvWl = readWaterLevelMilliVoltsPulsed();
  Serial.printf("  Muc nuoc do (S=G6, +=G10)  : %d mV (%.3f V) [kho ~0.0-0.2V | ngap ~1.5-2.5V]\n",
                mvWl, mvWl / 1000.0f);
}

void runRelayTest() {
  Serial.printf("\n[RELAY] Bat dau test 4 kenh (RELAY_ACTIVE_LOW = %d)\n", RELAY_ACTIVE_LOW);
  for (uint8_t i = 0; i < 4; i++) {
    Serial.printf("  BAT %s...\n", RELAY_NAMES[i]);
    setRelayRaw(RELAY_PINS[i], true);
    delay(1000);
    setRelayRaw(RELAY_PINS[i], false);
    Serial.printf("  TAT %s.\n", RELAY_NAMES[i]);
    delay(400);
  }
  Serial.println(F("[RELAY] Hoan tat kiem tra 4 kenh."));
}

void runUiTest() {
  Serial.println(F("\n[UI] Kiem tra Coi + LED (2 bip) va theo doi nut nhan trong 5 giay..."));
  for (int i = 0; i < 2; i++) {
    digitalWrite(PIN_BUZZER, HIGH);
    digitalWrite(PIN_ALERT_LED, HIGH);
    delay(150);
    digitalWrite(PIN_BUZZER, LOW);
    digitalWrite(PIN_ALERT_LED, LOW);
    delay(150);
  }

  Serial.println(F("  Hay thu bam BTN_MODE (GPIO18) hoac BTN_ACTION (GPIO21) trong 5s..."));
  unsigned long start = millis();
  int lastMode = -1, lastAct = -1;
  while (millis() - start < 5000UL) {
    int m = digitalRead(PIN_BTN_MODE);
    int a = digitalRead(PIN_BTN_ACTION);
    if (m != lastMode || a != lastAct) {
      Serial.printf("  BTN_MODE(GPIO18)=%s | BTN_ACTION(GPIO21)=%s\n",
                    m == LOW ? "NHAN" : "THA",
                    a == LOW ? "NHAN" : "THA");
      lastMode = m;
      lastAct = a;
    }
    delay(30);
  }
  Serial.println(F("[UI] Ket thuc kiem tra nut nhan."));
}

void runLcdTest() {
  uint8_t addr = 0;
  if (i2cDevicePresent(0x20)) addr = 0x20;
  else if (i2cDevicePresent(0x27)) addr = 0x27;
  else if (i2cDevicePresent(0x3F)) addr = 0x3F;

  if (addr == 0) {
    Serial.println(F("\n[LCD] Khong tim thay LCD I2C tai 0x20, 0x27 hay 0x3F!"));
    return;
  }

  Serial.printf("\n[LCD] Tim thay LCD tai 0x%02X, dang in chu thu...\n", addr);
  Wire.setPins(PIN_I2C_SDA, PIN_I2C_SCL);
  LiquidCrystal_I2C lcd(addr, 16, 2);
  lcd.init();
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("NHOM 5 - ESP32S3");
  lcd.setCursor(0, 1);
  lcd.print("LCD I2C OK!");
  Serial.println(F("[LCD] Da gui noi dung. Hay xem tren man hinh LCD (chinh bien tro xanh phia sau neu mo)."));
}

void setup() {
  Serial.begin(115200);
  delay(800);

  for (uint8_t i = 0; i < 4; i++) {
    setRelayRaw(RELAY_PINS[i], false);
    pinMode(RELAY_PINS[i], OUTPUT);
    setRelayRaw(RELAY_PINS[i], false);
  }

  pinMode(PIN_WL_PWR, OUTPUT);
  digitalWrite(PIN_WL_PWR, LOW);
  oneWireInit(PIN_DS18B20);

  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  pinMode(PIN_ALERT_LED, OUTPUT);
  digitalWrite(PIN_ALERT_LED, LOW);

  pinMode(PIN_BTN_MODE, INPUT_PULLUP);
  pinMode(PIN_BTN_ACTION, INPUT_PULLUP);

  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);

  Wire.setPins(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);

  printMenu();
}

void loop() {
  if (Serial.available()) {
    char c = (char)Serial.read();
    switch (c) {
      case 'i': case 'I': runI2CScan(); break;
      case 's': case 'S': runSensorCheck(); break;
      case 'r': case 'R': runRelayTest(); break;
      case 'u': case 'U': runUiTest(); break;
      case 'l': case 'L': runLcdTest(); break;
      case 'h': case 'H': case '?': printMenu(); break;
      default: break;
    }
  }
  delay(10);
}
