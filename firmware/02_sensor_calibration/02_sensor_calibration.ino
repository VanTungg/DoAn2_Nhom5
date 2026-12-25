/**
 * 02_sensor_calibration.ino
 * Nhom 5 - Do an 2: Cong cu hieu chuan cam bien & luu vao Flash (NVS "aqua_cal")
 *
 * Ho tro cam bien muc nuoc mach in do 3 chan (S = GPIO 6, '+' = GPIO 10 nguon xung 3.3V, '-' = GND).
 * He so hieu chuan luu tu sketch nay se duoc firmware chinh (aquaculture_esp32s3.ino)
 * tu dong doc va su dung khi khoi dong.
 *
 * Huong dan nhanh qua Serial Monitor (115200 baud, Both NL & CR):
 *   p7        : Nhung dau do pH vao dung dich chuan 6.86 -> lay mau diem giua
 *   p4        : Nhung dau do pH vao dung dich chuan 4.01 -> tinh do doc phSlope (bu nhiet)
 *   p9        : Nhung dau do pH vao dung dich chuan 9.18 -> tinh do doc phSlope (tuy chon thay p4)
 *   tc        : Nhung cam bien do duc vao nuoc tinh khiet (0 NTU) -> luu turbClearV
 *   td [ntu]  : Nhung cam bien do duc vao mau duc biet truoc (vd: "td 100") -> tinh turbScale
 *   we        : Cam bien muc nuoc do o trang thai KHO (0%) -> luu wlVoltMin
 *   wf        : Nhung cam bien muc nuoc do NGAP DAY vung do 40mm (100%) -> luu wlVoltMax
 *   div <x>   : Ti so chia ap cho pH & Do duc (1.5 cho 10k/20k, 2.0 cho 10k/10k, 1.0 cho thang/ADS1115)
 *   live      : Bat/tat in gia tri cam bien moi giay theo he so hien tai
 *   show      : Xem he so hieu chuan hien tai
 *   save      : Luu vao Flash NVS (namespace "aqua_cal")
 *   reset     : Khoi phuc gia tri mac dinh (go "save" neu muon ghi de Flash)
 */

#include <Arduino.h>
#include <Wire.h>
#include <Preferences.h>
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

// ===================== TUY CHON PHAN CUNG =====================
#define USE_ADS1115             0     // 0 = ADC1 noi ESP32-S3 cho pH/Do duc, 1 = ADS1115 I2C 0x48

#define PIN_PH_ADC              4     // ADC1_CH3
#define PIN_TURB_ADC            5     // ADC1_CH4
#define PIN_WL_ADC              6     // ADC1_CH5 (chan S cam bien muc nuoc do - noi thang 0..3.3V)
#define PIN_DS18B20             7     // OneWire
#define PIN_I2C_SDA             8
#define PIN_I2C_SCL             9
#define PIN_WL_PWR              10    // Cap nguon xung 3.3V cho chan '+' cam bien muc nuoc do

#define DEFAULT_DIV_RATIO       2.0f // Chi ap dung cho pH & Do duc (10k/10k)
#define WL_SENSOR_MAX_CM        4.0f  // Chieu dai vung do mach in do (~40 mm)

// ===================== CAU TRUC NVS (KHOP STORAGE.CPP) =====================
struct CalibrationData {
  float phV7;        // Dien ap (V) tai pH 6.86
  float phSlope;     // Do doc V/pH tai 25C
  float turbClearV;  // Dien ap (V) tai 0 NTU (nuoc trong)
  float turbScale;   // He so quy doi NTU/V
  float wlVoltMin;   // Dien ap (V) cam bien muc nuoc do khi kho (0%)
  float wlVoltMax;   // Dien ap (V) cam bien muc nuoc do khi ngap day (100%)
  float divRatio;    // Ti so chia ap cho pH & Do duc
};

CalibrationData g_cal;
Preferences g_prefs;
bool g_liveMode = false;
unsigned long g_lastLiveMs = 0;

void loadDefaults(CalibrationData& c) {
  c.phV7       = 2.500f;
  c.phSlope    = -0.171f;
  c.turbClearV = 4.100f;
  c.turbScale  = 250.0f;
  c.wlVoltMin  = 0.100f;
  c.wlVoltMax  = 2.100f;
  c.divRatio   = (USE_ADS1115 ? 1.00f : DEFAULT_DIV_RATIO);
}

void loadFromNvs() {
  loadDefaults(g_cal);
  if (g_prefs.begin("aqua_cal", true)) {
    g_cal.phV7       = g_prefs.getFloat("ph_v7", g_cal.phV7);
    g_cal.phSlope    = g_prefs.getFloat("ph_slope", g_cal.phSlope);
    g_cal.turbClearV = g_prefs.getFloat("turb_clr", g_cal.turbClearV);
    g_cal.turbScale  = g_prefs.getFloat("turb_scl", g_cal.turbScale);
    g_cal.wlVoltMin  = g_prefs.getFloat("wl_vmin", g_cal.wlVoltMin);
    g_cal.wlVoltMax  = g_prefs.getFloat("wl_vmax", g_cal.wlVoltMax);
    g_cal.divRatio   = g_prefs.getFloat("div_ratio", g_cal.divRatio);
    g_prefs.end();
  }
}

bool saveToNvs() {
  if (!g_prefs.begin("aqua_cal", false)) {
    return false;
  }
  g_prefs.putFloat("ph_v7", g_cal.phV7);
  g_prefs.putFloat("ph_slope", g_cal.phSlope);
  g_prefs.putFloat("turb_clr", g_cal.turbClearV);
  g_prefs.putFloat("turb_scl", g_cal.turbScale);
  g_prefs.putFloat("wl_vmin", g_cal.wlVoltMin);
  g_prefs.putFloat("wl_vmax", g_cal.wlVoltMax);
  g_prefs.putFloat("div_ratio", g_cal.divRatio);
  g_prefs.end();
  return true;
}

// ===================== DRIVER DS18B20 (ESP32-S3 OPEN-DRAIN) =====================
static const char* g_dsErr = "OK";

void owInit(uint8_t pin) {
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

bool owReset(uint8_t pin) {
  owReleaseBus(pin);
  uint8_t retries = 125;
  while (owReadBus(pin) == 0) {
    if (--retries == 0) {
      g_dsErr = "BUS_SHORT_LOW";
      return false;
    }
    delayMicroseconds(2);
  }
  owDriveLow(pin);
  delayMicroseconds(480);
  OW_ENTER_CRIT();
  owReleaseBus(pin);
  delayMicroseconds(70);
  bool p = (owReadBus(pin) == 0);
  OW_EXIT_CRIT();
  delayMicroseconds(410);
  if (owReadBus(pin) == 0) {
    g_dsErr = "BUS_SHORT_LOW";
    return false;
  }
  if (!p) {
    g_dsErr = "NO_PRESENCE";
    return false;
  }
  return true;
}

void owWriteByte(uint8_t pin, uint8_t v) {
  for (uint8_t i = 0; i < 8; i++) {
    uint8_t b = (v >> i) & 1;
    if (b) {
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
}

uint8_t owReadByte(uint8_t pin) {
  uint8_t v = 0;
  for (uint8_t i = 0; i < 8; i++) {
    OW_ENTER_CRIT();
    owDriveLow(pin);
    delayMicroseconds(3);
    owReleaseBus(pin);
    delayMicroseconds(9);
    uint8_t b = owReadBus(pin);
    OW_EXIT_CRIT();
    delayMicroseconds(55);
    if (b) v |= (1U << i);
  }
  return v;
}

uint8_t crc8(const uint8_t* d, uint8_t len) {
  uint8_t c = 0;
  for (uint8_t i = 0; i < len; i++) {
    uint8_t x = d[i];
    for (uint8_t j = 0; j < 8; j++) {
      uint8_t m = (c ^ x) & 1;
      c >>= 1;
      if (m) c ^= 0x8C;
      x >>= 1;
    }
  }
  return c;
}

bool readTempC(float& outTempC) {
  if (!owReset(PIN_DS18B20)) return false;
  owWriteByte(PIN_DS18B20, 0xCC);
  owWriteByte(PIN_DS18B20, 0x44);
  delay(800);
  if (!owReset(PIN_DS18B20)) return false;
  owWriteByte(PIN_DS18B20, 0xCC);
  owWriteByte(PIN_DS18B20, 0xBE);
  uint8_t sp[9];
  bool allZero = true;
  bool allFF = true;
  for (uint8_t i = 0; i < 9; i++) {
    sp[i] = owReadByte(PIN_DS18B20);
    if (sp[i] != 0x00) allZero = false;
    if (sp[i] != 0xFF) allFF = false;
  }
  if (allZero) { g_dsErr = "ALL_ZERO"; return false; }
  if (allFF)   { g_dsErr = "ALL_FF";   return false; }
  if (crc8(sp, 8) != sp[8]) { g_dsErr = "CRC_ERR"; return false; }
  int16_t raw = (int16_t)(((uint16_t)sp[1] << 8) | sp[0]);
  uint8_t cfg = (sp[4] & 0x60);
  if (cfg == 0x00) raw &= ~7;
  else if (cfg == 0x20) raw &= ~3;
  else if (cfg == 0x40) raw &= ~1;
  if (raw == 0x0550) { g_dsErr = "VAL_85C"; return false; }
  float t = (float)raw / 16.0f;
  if (t <= -40.0f || t >= 85.0f) { g_dsErr = "OUT_OF_RANGE"; return false; }
  g_dsErr = "OK";
  outTempC = t;
  return true;
}

float readTempOrFallback25(bool* outValid = nullptr) {
  float t = 25.0f;
  bool ok = readTempC(t);
  if (outValid) *outValid = ok;
  return ok ? t : 25.0f;
}

// ===================== DOC DIEN AP CAM BIEN =====================
float readADS1115Single(uint8_t ch) {
  uint16_t cfg = 0x8000 | ((0x04 + ch) << 12) | 0x0200 | 0x0100 | 0x0080 | 0x0003;
  Wire.beginTransmission(0x48);
  Wire.write(0x01);
  Wire.write((uint8_t)(cfg >> 8));
  Wire.write((uint8_t)(cfg & 0xFF));
  if (Wire.endTransmission() != 0) return -1.0f;
  delay(10);
  Wire.beginTransmission(0x48);
  Wire.write(0x00);
  if (Wire.endTransmission() != 0) return -1.0f;
  if (Wire.requestFrom(0x48, 2) != 2) return -1.0f;
  int16_t raw = (int16_t)((Wire.read() << 8) | Wire.read());
  return (float)raw * 0.000125f;
}

float sampleSensorVolts(uint8_t gpioPin, uint8_t adsCh, uint8_t samples = 30) {
  digitalWrite(PIN_WL_PWR, LOW); // Dam bao cam bien muc nuoc tat khi lay mau pH/Do duc
#if !USE_ADS1115
  (void)analogReadMilliVolts(gpioPin);
  delayMicroseconds(150);
  (void)analogReadMilliVolts(gpioPin);
#endif
  double sum = 0.0;
  uint8_t valid = 0;
  for (uint8_t i = 0; i < samples; i++) {
    float v = 0.0f;
#if USE_ADS1115
    v = readADS1115Single(adsCh);
    if (v >= 0.0f) {
      sum += v * g_cal.divRatio;
      valid++;
    }
#else
    (void)adsCh;
    v = (analogReadMilliVolts(gpioPin) / 1000.0f) * g_cal.divRatio;
    sum += v;
    valid++;
#endif
    delay(15);
  }
  return (valid > 0) ? (float)(sum / valid) : 0.0f;
}

float sampleWaterLevelVoltsPulsed(uint8_t samples = 20) {
  digitalWrite(PIN_WL_PWR, HIGH);
  delay(15);
  double sum = 0.0;
  for (uint8_t i = 0; i < samples; i++) {
    sum += (analogReadMilliVolts(PIN_WL_ADC) / 1000.0f);
    delay(10);
  }
  digitalWrite(PIN_WL_PWR, LOW);
  return (float)(sum / samples);
}

// ===================== TINH TOAN GIA TRI HIEU CHUAN =====================
float computePh(float v, float tempC) {
  float nernstFactor = (tempC + 273.15f) / 298.15f;
  float slopeT = g_cal.phSlope * nernstFactor;
  if (fabsf(slopeT) < 0.01f) slopeT = -0.171f;
  float ph = 6.86f + (v - g_cal.phV7) / slopeT;
  return constrain(ph, 0.0f, 14.0f);
}

float computeTurbidity(float v) {
  float delta = g_cal.turbClearV - v;
  if (delta <= 0.0f) return 0.0f;
  return constrain(delta * g_cal.turbScale, 0.0f, 1000.0f);
}

void printCal() {
  Serial.println(F("\n--- HE SO HIEU CHUAN HIEN TAI (NVS: aqua_cal) ---"));
  Serial.printf("  phV7       : %.4f V (tai pH 6.86)\n", g_cal.phV7);
  Serial.printf("  phSlope    : %.4f V/pH (tai 25C)\n", g_cal.phSlope);
  Serial.printf("  turbClearV : %.4f V (nuoc trong 0 NTU)\n", g_cal.turbClearV);
  Serial.printf("  turbScale  : %.2f NTU/V\n", g_cal.turbScale);
  Serial.printf("  wlVoltMin  : %.3f V (cam bien muc nuoc do KHO 0%%)\n", g_cal.wlVoltMin);
  Serial.printf("  wlVoltMax  : %.3f V (cam bien muc nuoc do NGAP DAY 100%%)\n", g_cal.wlVoltMax);
  Serial.printf("  divRatio   : %.3f (chi ap dung cho pH & Do duc)\n", g_cal.divRatio);
  Serial.println(F("--------------------------------------------------"));
}

void printHelp() {
  Serial.println(F("\n================ HIEU CHUAN CAM BIEN ================"));
  Serial.println(F("  p7        : Lay mau dung dich chuan pH 6.86"));
  Serial.println(F("  p4        : Lay mau dung dich chuan pH 4.01 (tinh slope)"));
  Serial.println(F("  p9        : Lay mau dung dich chuan pH 9.18 (tinh slope)"));
  Serial.println(F("  tc        : Lay mau nuoc trong 0 NTU"));
  Serial.println(F("  td [ntu]  : Lay mau nuoc duc tham chieu (vd: td 100)"));
  Serial.println(F("  we        : Lay mau cam bien muc nuoc do khi KHO (0%)"));
  Serial.println(F("  wf        : Lay mau cam bien muc nuoc do khi NGAP DAY 40mm (100%)"));
  Serial.println(F("  div <x>   : Dat ti so chia ap cho pH/Do duc (1.5=10k/20k, 2.0=10k/10k, 1.0=thang)"));
  Serial.println(F("  live      : Bat/tat doc truc tiep moi giay"));
  Serial.println(F("  show      : Xem he so hien tai"));
  Serial.println(F("  save      : Luu vao NVS Flash (bat buoc sau khi chinh)"));
  Serial.println(F("  reset     : Nap lai he so mac dinh"));
  Serial.println(F("====================================================="));
}

void handleCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "help" || cmd == "?") {
    printHelp();
  } else if (cmd == "show") {
    printCal();
  } else if (cmd == "p7") {
    Serial.println(F("[pH] Dang lay mau dung dich 6.86..."));
    float v = sampleSensorVolts(PIN_PH_ADC, 0);
    g_cal.phV7 = v;
    Serial.printf("[pH] Da ghi nhan phV7 = %.4f V. Go 'save' khi hoan tat.\n", v);
  } else if (cmd == "p4" || cmd == "p9") {
    float refPh = (cmd == "p4") ? 4.01f : 9.18f;
    Serial.printf("[pH] Dang lay mau dung dich %.2f va do nhiet do bu Nernst...\n", refPh);
    bool tempOk = false;
    float tempC = readTempOrFallback25(&tempOk);
    if (!tempOk) {
      Serial.printf("[CANH BAO] DS18B20 loi (%s), dang tam dung 25.00 C de bu Nernst!\n", g_dsErr);
    }
    float v = sampleSensorVolts(PIN_PH_ADC, 0);
    float nernstFactor = (tempC + 273.15f) / 298.15f;
    float slopeAtT = (v - g_cal.phV7) / (refPh - 6.86f);
    if (fabsf(slopeAtT) < 0.02f) {
      Serial.println(F("[LOI] Chenh lech dien ap qua nho! Kiem tra dau do pH va dung dich."));
      return;
    }
    g_cal.phSlope = slopeAtT / nernstFactor;
    Serial.printf("[pH] V=%.4f V @ %.2f C => phSlope(25C) = %.4f V/pH\n", v, tempC, g_cal.phSlope);
  } else if (cmd == "tc") {
    Serial.println(F("[TURB] Dang lay mau nuoc trong 0 NTU..."));
    float v = sampleSensorVolts(PIN_TURB_ADC, 1);
    g_cal.turbClearV = v;
    Serial.printf("[TURB] Da ghi nhan turbClearV = %.4f V\n", v);
  } else if (cmd.startsWith("td")) {
    float refNtu = 100.0f;
    int sp = cmd.indexOf(' ');
    if (sp > 0) {
      float parsed = cmd.substring(sp + 1).toFloat();
      if (parsed > 1.0f) refNtu = parsed;
    }
    Serial.printf("[TURB] Dang lay mau nuoc duc tham chieu %.1f NTU...\n", refNtu);
    float v = sampleSensorVolts(PIN_TURB_ADC, 1);
    float drop = g_cal.turbClearV - v;
    if (drop < 0.05f) {
      Serial.printf("[LOI] Dien ap V=%.4f V khong giam du so voi nuoc trong (%.4f V)!\n", v, g_cal.turbClearV);
      return;
    }
    g_cal.turbScale = refNtu / drop;
    Serial.printf("[TURB] V=%.4f V => turbScale = %.2f NTU/V\n", v, g_cal.turbScale);
  } else if (cmd == "we") {
    Serial.println(F("[WL] Dang lay mau cam bien muc nuoc do o trang thai KHO (0%)..."));
    float v = sampleWaterLevelVoltsPulsed(20);
    g_cal.wlVoltMin = v;
    Serial.printf("[WL] Da ghi nhan wlVoltMin = %.3f V (0%%)\n", v);
  } else if (cmd == "wf") {
    Serial.println(F("[WL] Dang lay mau cam bien muc nuoc do o trang thai NGAP DAY 40mm (100%)..."));
    float v = sampleWaterLevelVoltsPulsed(20);
    if ((v - g_cal.wlVoltMin) < 0.15f) {
      Serial.printf("[LOI] Dien ap ngap (%.3f V) khong cao hon du so voi luc kho (%.3f V)! Kiem tra day S=GPIO6, +=GPIO10.\n",
                    v, g_cal.wlVoltMin);
      return;
    }
    g_cal.wlVoltMax = v;
    Serial.printf("[WL] Da ghi nhan wlVoltMax = %.3f V (100%%)\n", v);
  } else if (cmd.startsWith("div ")) {
    float r = cmd.substring(4).toFloat();
    if (r >= 0.5f && r <= 5.0f) {
      g_cal.divRatio = r;
      Serial.printf("[DIV] Da cap nhat divRatio = %.3f\n", g_cal.divRatio);
    } else {
      Serial.println(F("[LOI] Ti so chia ap phai nam trong 0.5 .. 5.0"));
    }
  } else if (cmd == "live") {
    g_liveMode = !g_liveMode;
    Serial.printf("[LIVE] %s\n", g_liveMode ? "BAT" : "TAT");
  } else if (cmd == "save") {
    if (saveToNvs()) {
      Serial.println(F("[NVS] Da luu thanh cong he so vao Flash ('aqua_cal')!"));
    } else {
      Serial.println(F("[NVS] Luu that bai!"));
    }
  } else if (cmd == "reset") {
    loadDefaults(g_cal);
    Serial.println(F("[RESET] Da khoi phuc gia tri mac dinh trong RAM. Go 'save' de luu vao Flash."));
  } else {
    Serial.println(F("[?] Lenh khong hop le. Go 'help' de xem danh sach lenh."));
  }
}

void setup() {
  Serial.begin(115200);
  delay(800);

  pinMode(PIN_WL_PWR, OUTPUT);
  digitalWrite(PIN_WL_PWR, LOW);
  owInit(PIN_DS18B20);

  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);

  Wire.setPins(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);

  loadFromNvs();
  printHelp();
  printCal();
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    handleCommand(line);
  }

  if (g_liveMode && (millis() - g_lastLiveMs >= 1000UL)) {
    g_lastLiveMs = millis();
    bool tempOk = false;
    float t = readTempOrFallback25(&tempOk);
    float vPh = sampleSensorVolts(PIN_PH_ADC, 0, 5);
    float vTurb = sampleSensorVolts(PIN_TURB_ADC, 1, 5);
    float vWl = sampleWaterLevelVoltsPulsed(5);
    float ph = computePh(vPh, t);
    float ntu = computeTurbidity(vTurb);
    float pct = 0.0f;
    float span = g_cal.wlVoltMax - g_cal.wlVoltMin;
    if (span > 0.10f) {
      pct = constrain(((vWl - g_cal.wlVoltMin) / span) * 100.0f, 0.0f, 100.0f);
    }
    float cm = (pct / 100.0f) * WL_SENSOR_MAX_CM;
    Serial.printf("LIVE | T=%.2f C%s | pH=%.2f (%.3fV) | Turb=%.1f NTU (%.3fV) | WL=%.2f cm (%d%%) [%.3fV]\n",
                  t, tempOk ? "" : " [DS18B20_ERR]", ph, vPh, ntu, vTurb, cm, (int)roundf(pct), vWl);
  }
  delay(10);
}
