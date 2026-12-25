#include "sensors.h"
#include "config.h"
#include "ds18b20_driver.h"
#include "ads1115_driver.h"

#include <Arduino.h>
#include <Wire.h>
#include <math.h>

// ===================== BO LOC 2 LOP (MEDIAN-7 + EMA) =====================
template <uint8_t N>
class MedianEmaFilter {
public:
  explicit MedianEmaFilter(float alpha = 0.25f)
    : _alpha(alpha), _count(0), _idx(0), _hasEma(false), _ema(0.0f) {}

  float push(float sample) {
    if (isnan(sample) || isinf(sample)) {
      return _ema;
    }
    _buf[_idx] = sample;
    _idx = (_idx + 1) % N;
    if (_count < N) _count++;

    float sorted[N];
    for (uint8_t i = 0; i < _count; i++) sorted[i] = _buf[i];
    for (uint8_t i = 0; i < _count; i++) {
      for (uint8_t j = i + 1; j < _count; j++) {
        if (sorted[j] < sorted[i]) {
          float tmp = sorted[i];
          sorted[i] = sorted[j];
          sorted[j] = tmp;
        }
      }
    }
    float median = sorted[_count / 2];

    if (!_hasEma) {
      _ema = median;
      _hasEma = true;
    } else {
      _ema = _alpha * median + (1.0f - _alpha) * _ema;
    }
    return _ema;
  }

  float value() const { return _ema; }
  bool ready() const { return _hasEma; }
  void reset() {
    _count = 0;
    _idx = 0;
    _hasEma = false;
    _ema = 0.0f;
  }

private:
  float _alpha;
  float _buf[N];
  uint8_t _count;
  uint8_t _idx;
  bool _hasEma;
  float _ema;
};

static Ds18b20Driver g_ds18b20(PIN_DS18B20);
static Ads1115Driver g_ads1115(ADS1115_I2C_ADDR);

static MedianEmaFilter<7> g_tempFilter(0.30f);
static MedianEmaFilter<7> g_phFilter(0.25f);
static MedianEmaFilter<7> g_turbFilter(0.25f);
static MedianEmaFilter<7> g_wlVoltFilter(0.30f);

static SimFaultType g_simFault = SIM_FAULT_NONE;
static float g_lastValidTemp = 27.5f;
static uint8_t g_tempFailCount = 0;
static uint16_t g_phFailCount   = 0;
static uint16_t g_turbFailCount = 0;
static uint16_t g_wlFailCount   = 0;

// Trang thai mo phong ho ca ro phi
static float g_simTemp = 27.6f;
static float g_simPh   = 7.35f;
static float g_simTurb = 24.0f;
static float g_simWl   = 62.0f;

static float readAnalogVolts(uint8_t gpioPin,
                             uint8_t adsChannel,
                             float divRatio,
                             float minPinVolts,
                             bool& ok) {
#if USE_ADS1115
  (void)gpioPin;
  (void)minPinVolts;
  float v = 0.0f;
  if (!g_ads1115.readSingleEndedVolts(adsChannel, v)) {
    ok = false;
    return 0.0f;
  }
  ok = (v >= -0.05f && v <= 4.5f);
  return max(0.0f, v) * divRatio;
#else
  (void)adsChannel;
  // Xa tu S&H cua SAR ADC ESP32-S3 sau khi chuyen kenh qua cau phan ap
  for (uint8_t d = 0; d < 3; d++) {
    (void)analogReadMilliVolts(gpioPin);
    delayMicroseconds(200);
  }

  uint32_t sumMv = 0;
  for (uint8_t i = 0; i < 16; i++) {
    sumMv += analogReadMilliVolts(gpioPin);
    delayMicroseconds(250);
  }
  float vPin = (sumMv / 16.0f) / 1000.0f;

  // Khi dung cau chia ap co R2 xuong GND: <= minPinVolts = dut day/chua cam; >= 3.15V = bao hoa ADC_11db
  if (vPin <= minPinVolts || vPin >= 3.15f) {
    ok = false;
    return vPin * divRatio;
  }
  ok = true;
  return vPin * divRatio;
#endif
}

// Doc cam bien muc nuoc do (S / + / -) bang nguon xung 3.3V qua PIN_WL_PWR (GPIO 10)
// giup chong an mon dien phan va triet tieu nhieu Ground Loop sang cam bien pH.
static bool readResistiveWaterLevelVolts(float& outVolts) {
  digitalWrite(PIN_WL_PWR, HIGH);
  delay(WL_PWR_SETTLE_MS);

  // Xa tu S&H cua SAR ADC1 sau khi chuyen tu kenh Do duc (GPIO 5) sang GPIO 6
  (void)analogReadMilliVolts(PIN_WL_ADC);
  delayMicroseconds(150);
  (void)analogReadMilliVolts(PIN_WL_ADC);
  delayMicroseconds(150);

  uint32_t sumMv = 0;
  for (uint8_t i = 0; i < 8; i++) {
    sumMv += analogReadMilliVolts(PIN_WL_ADC);
    delayMicroseconds(100);
  }

  digitalWrite(PIN_WL_PWR, LOW);

  float v = (sumMv / 8.0f) / 1000.0f;
  // Neu chan S bi cham thang nguon 3.3V (> 3.25V) -> bao loi cam bien
  if (v > 3.25f) {
    outVolts = v;
    return false;
  }
  outVolts = v;
  return true;
}

void sensorsInit() {
#if !SIMULATION_MODE
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  analogSetPinAttenuation(PIN_PH_ADC, ADC_11db);
  analogSetPinAttenuation(PIN_TURB_ADC, ADC_11db);
  analogSetPinAttenuation(PIN_WL_ADC, ADC_11db);

  // Luon giu nguon cam bien muc nuoc o muc TAT khi nghi
  pinMode(PIN_WL_PWR, OUTPUT);
  digitalWrite(PIN_WL_PWR, LOW);

  g_ds18b20.begin();
  if (!g_ds18b20.startConversion()) {
    Serial.printf("[SENSORS] Canh bao: DS18B20 chua phan hoi luc khoi dong (%s). Se tu dong thu lai...\n",
                  g_ds18b20.lastErrorStr());
  }

#if USE_ADS1115
  Wire.setPins(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  if (!g_ads1115.begin()) {
    Serial.println(F("[SENSORS] Canh bao: Khong tim thay ADS1115 tai 0x48!"));
  } else {
    Serial.println(F("[SENSORS] Da ket noi ADS1115 tai 0x48."));
  }
#endif
#else
  Serial.println(F("[SENSORS] Khoi dong o che do GIA LAP (SIMULATION_MODE = 1)."));
#endif
}

void sensorsSetSimFault(SimFaultType fault) {
  g_simFault = fault;
}

SimFaultType sensorsGetSimFault() {
  return g_simFault;
}

const char* sensorsSimFaultName(SimFaultType fault) {
  switch (fault) {
    case SIM_FAULT_NONE:      return "NONE";
    case SIM_FAULT_TEMP_HIGH: return "TEMP_HIGH";
    case SIM_FAULT_TEMP_LOW:  return "TEMP_LOW";
    case SIM_FAULT_PH_LOW:    return "PH_LOW";
    case SIM_FAULT_PH_HIGH:   return "PH_HIGH";
    case SIM_FAULT_TURB_HIGH: return "TURB_HIGH";
    case SIM_FAULT_WL_LOW:    return "WL_LOW";
    case SIM_FAULT_WL_HIGH:   return "WL_HIGH";
    default:                  return "UNKNOWN";
  }
}

const char* sensorsGetTempDiag() {
#if SIMULATION_MODE
  return "SIM";
#else
  return g_ds18b20.lastErrorStr();
#endif
}

#if SIMULATION_MODE
static void updateSimulatedSensors(const CalibrationData& cal,
                                   const ActuatorState& actuators,
                                   SensorReading& out) {
  float tSec = millis() / 1000.0f;

  if (g_simFault == SIM_FAULT_TEMP_HIGH) {
    g_simTemp += (34.2f - g_simTemp) * 0.35f;
  } else if (g_simFault == SIM_FAULT_TEMP_LOW) {
    g_simTemp += (19.5f - g_simTemp) * 0.35f;
  } else {
    float targetT = 27.6f + 0.35f * sinf(tSec * 0.08f);
    if (actuators.pumpIn) targetT -= 0.8f;
    g_simTemp += (targetT - g_simTemp) * 0.12f;
  }

  if (g_simFault == SIM_FAULT_PH_LOW) {
    g_simPh += (5.8f - g_simPh) * 0.35f;
  } else if (g_simFault == SIM_FAULT_PH_HIGH) {
    g_simPh += (9.1f - g_simPh) * 0.35f;
  } else {
    float targetPh = 7.35f + 0.12f * sinf(tSec * 0.05f);
    g_simPh += (targetPh - g_simPh) * 0.15f;
  }

  if (g_simFault == SIM_FAULT_TURB_HIGH) {
    g_simTurb += (125.0f - g_simTurb) * 0.35f;
  } else {
    float targetTurb = actuators.pumpOut ? 18.0f : (24.0f + 3.0f * sinf(tSec * 0.07f));
    g_simTurb += (targetTurb - g_simTurb) * 0.15f;
  }

  if (g_simFault == SIM_FAULT_WL_LOW) {
    g_simWl += (12.0f - g_simWl) * 0.35f;
  } else if (g_simFault == SIM_FAULT_WL_HIGH) {
    g_simWl += (96.0f - g_simWl) * 0.35f;
  } else {
    if (actuators.pumpIn && !actuators.pumpOut) g_simWl += 1.6f;
    else if (actuators.pumpOut && !actuators.pumpIn) g_simWl -= 1.4f;
    else g_simWl += 0.05f * sinf(tSec * 0.1f);
  }
  g_simWl = constrain(g_simWl, 0.0f, 100.0f);

  out.tempC         = g_tempFilter.push(g_simTemp);
  out.ph            = constrain(g_phFilter.push(g_simPh), 0.0f, 14.0f);
  out.turbidityNtu  = constrain(g_turbFilter.push(g_simTurb), 0.0f, 1000.0f);
  out.waterLevelPct = (int)roundf(g_simWl);
  out.waterLevelCm  = (g_simWl / 100.0f) * WL_SENSOR_MAX_CM;

  out.phVolts   = cal.phV7 + (out.ph - 6.86f) * cal.phSlope;
  out.turbVolts = max(0.0f, cal.turbClearV - (out.turbidityNtu / max(1.0f, cal.turbScale)));
  out.wlVolts   = cal.wlVoltMin + (g_simWl / 100.0f) * (cal.wlVoltMax - cal.wlVoltMin);

  out.tempValid      = true;
  out.phValid        = true;
  out.turbValid      = true;
  out.wlValid        = true;
  out.reserveWlPct   = 80;
  out.reserveWlVolts = 1.70f;
  out.reserveWlValid = true;
}
#endif

void sensorsUpdate(const CalibrationData& cal,
                   const ActuatorState& actuators,
                   SensorReading& outReading) {
#if SIMULATION_MODE
  updateSimulatedSensors(cal, actuators, outReading);
#else
  (void)actuators;

  // Dam bao cam bien muc nuoc TAT HOAN TOAN khi doc DS18B20, pH va Do duc
  digitalWrite(PIN_WL_PWR, LOW);

  // 1. Nhiet do DS18B20 (non-blocking + tu dong thu lai khi cam lai + phat hien dut day sau 4 lan loi)
  if (!g_ds18b20.isConversionPending()) {
    // Chua co phien convert nao dang chay (do loi luc boot hoac mat ket noi chu ky truoc) -> thu khoi dong lai
    if (g_ds18b20.startConversion()) {
      if (g_tempFilter.ready() && g_tempFailCount < 4) {
        outReading.tempC = g_tempFilter.value();
        outReading.tempValid = true;
      } else {
        outReading.tempC = g_lastValidTemp;
        outReading.tempValid = false;
      }
    } else {
      if (g_tempFailCount < 255) g_tempFailCount++;
      if (g_tempFailCount == 1 || g_tempFailCount == 4 || (g_tempFailCount % 15 == 0)) {
        Serial.printf("[DS18B20] Loi khoi dong do (lan %u): %s\n",
                      g_tempFailCount, g_ds18b20.lastErrorStr());
      }
      outReading.tempC = g_tempFilter.ready() ? g_tempFilter.value() : g_lastValidTemp;
      outReading.tempValid = (g_tempFilter.ready() && g_tempFailCount < 4);
    }
  } else if (g_ds18b20.isConversionReady()) {
    float rawT = 0.0f;
    if (g_ds18b20.readTemperatureC(rawT)) {
      if (g_tempFailCount >= 4) {
        g_tempFilter.reset();
        Serial.printf("[DS18B20] Da ket noi lai thanh cong: %.2f C\n", rawT);
      }
      g_tempFailCount = 0;
      g_lastValidTemp = rawT;
      outReading.tempC = g_tempFilter.push(rawT);
      outReading.tempValid = true;
    } else {
      if (g_tempFailCount < 255) g_tempFailCount++;
      if (g_tempFailCount == 1 || g_tempFailCount == 4 || (g_tempFailCount % 15 == 0)) {
        const uint8_t* sp = g_ds18b20.lastScratchpad();
        Serial.printf("[DS18B20] Loi doc nhiet do (lan %u): %s | SP=%02X %02X %02X %02X %02X %02X %02X %02X %02X\n",
                      g_tempFailCount, g_ds18b20.lastErrorStr(),
                      sp[0], sp[1], sp[2], sp[3], sp[4], sp[5], sp[6], sp[7], sp[8]);
      }
      outReading.tempC = g_tempFilter.ready() ? g_tempFilter.value() : g_lastValidTemp;
      outReading.tempValid = (g_tempFilter.ready() && g_tempFailCount < 4);
    }
    // Khoi dong phien convert cho chu ky 1s tiep theo
    g_ds18b20.startConversion();
  } else {
    // Dang cho du 800ms chuyen doi (thuong chi xay ra o lan cap nhat dau tien ngay sau boot)
    if (!g_tempFilter.ready() || g_tempFailCount >= 4) {
      outReading.tempC = g_lastValidTemp;
      outReading.tempValid = false;
    } else {
      outReading.tempC = g_tempFilter.value();
      outReading.tempValid = true;
    }
  }

  // 2. Do pH (bu nhiet theo phuong trinh Nernst)
  bool phOk = false;
  float phV = readAnalogVolts(PIN_PH_ADC, 0, cal.divRatio, 0.02f, phOk);
  outReading.phVolts = phV;
  if (phOk) {
    if (g_phFailCount >= 4) {
      g_phFilter.reset();
      Serial.println(F("[PH] Cam bien pH da phuc hoi tin hieu."));
    }
    g_phFailCount = 0;
    float tempForNernst = outReading.tempValid ? outReading.tempC : 25.0f;
    float nernstFactor = (tempForNernst + 273.15f) / 298.15f;
    float slopeT = cal.phSlope * nernstFactor;
    if (fabsf(slopeT) < 0.01f) slopeT = -0.171f;
    float rawPh = 6.86f + (phV - cal.phV7) / slopeT;
    rawPh = constrain(rawPh, 0.0f, 14.0f);
    outReading.ph = g_phFilter.push(rawPh);
    outReading.phValid = true;
  } else {
    if (g_phFailCount < 65000) g_phFailCount++;
    if (g_phFailCount == 1 || g_phFailCount == 4 || (g_phFailCount % 30 == 0)) {
      Serial.printf("[PH] Loi tin hieu ADC (lan %u): V_chan=%.3fV (V_cb=%.3fV) ngoai dai hop le!\n",
                    g_phFailCount, phV / max(0.5f, cal.divRatio), phV);
    }
    outReading.phValid = false;
  }

  // 3. Do duc (NTU) - nguong thap 0.005V de khong bao loi gia khi nuoc cuc duc
  bool turbOk = false;
  float turbV = readAnalogVolts(PIN_TURB_ADC, 1, cal.divRatio, 0.005f, turbOk);
  outReading.turbVolts = turbV;
  if (turbOk) {
    if (g_turbFailCount >= 4) {
      g_turbFilter.reset();
      Serial.println(F("[TURB] Cam bien do duc da phuc hoi tin hieu."));
    }
    g_turbFailCount = 0;
    float deltaV = cal.turbClearV - turbV;
    float rawNtu = (deltaV > 0.0f) ? (deltaV * cal.turbScale) : 0.0f;
    rawNtu = constrain(rawNtu, 0.0f, 1000.0f);
    outReading.turbidityNtu = g_turbFilter.push(rawNtu);
    outReading.turbValid = true;
  } else {
    if (g_turbFailCount < 65000) g_turbFailCount++;
    if (g_turbFailCount == 1 || g_turbFailCount == 4 || (g_turbFailCount % 30 == 0)) {
      Serial.printf("[TURB] Loi tin hieu ADC (lan %u): V_chan=%.3fV (V_cb=%.3fV) ngoai dai hop le!\n",
                    g_turbFailCount, turbV / max(0.5f, cal.divRatio), turbV);
    }
    outReading.turbValid = false;
  }

  // 4. Muc nuoc: Cam bien mach in do (cap nguon xung 3.3V tai GPIO 10, doc ADC1 tai GPIO 6)
  float rawWlV = 0.0f;
  bool wlOk = readResistiveWaterLevelVolts(rawWlV);
  float spanV = cal.wlVoltMax - cal.wlVoltMin;
  if (wlOk && spanV > 0.10f) {
    if (g_wlFailCount >= 4) {
      g_wlVoltFilter.reset();
      Serial.println(F("[WL] Cam bien muc nuoc da phuc hoi tin hieu."));
    }
    g_wlFailCount = 0;
    float filteredV = g_wlVoltFilter.push(rawWlV);
    outReading.wlVolts = filteredV;
    float pct = ((filteredV - cal.wlVoltMin) / spanV) * 100.0f;
    pct = constrain(pct, 0.0f, 100.0f);
    outReading.waterLevelPct = (int)roundf(pct);
    outReading.waterLevelCm = (pct / 100.0f) * WL_SENSOR_MAX_CM;
    outReading.wlValid = true;
  } else {
    if (g_wlFailCount < 65000) g_wlFailCount++;
    if (g_wlFailCount == 1 || g_wlFailCount == 4 || (g_wlFailCount % 30 == 0)) {
      Serial.printf("[WL] Loi cam bien muc nuoc (lan %u): V=%.3fV, span=%.3fV\n",
                    g_wlFailCount, rawWlV, spanV);
    }
    outReading.wlVolts = rawWlV;
    outReading.wlValid = false;
  }
  outReading.reserveWlPct   = 0;
  outReading.reserveWlVolts = 0.0f;
  outReading.reserveWlValid = false;
#endif
}
