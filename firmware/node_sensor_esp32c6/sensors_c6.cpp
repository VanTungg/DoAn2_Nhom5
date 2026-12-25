#include "sensors_c6.h"
#include "config_c6.h"
#include "ds18b20_driver.h"

#include <Arduino.h>
#include <math.h>

template <uint8_t N>
class C6MedianEmaFilter {
public:
  explicit C6MedianEmaFilter(float alpha = 0.25f)
    : _alpha(alpha), _count(0), _idx(0), _hasEma(false), _ema(0.0f) {}

  float push(float sample) {
    if (isnan(sample) || isinf(sample)) return _ema;
    _buf[_idx] = sample;
    _idx = (_idx + 1) % N;
    if (_count < N) _count++;

    float sorted[N];
    for (uint8_t i = 0; i < _count; i++) sorted[i] = _buf[i];
    for (uint8_t i = 0; i < _count; i++) {
      for (uint8_t j = i + 1; j < _count; j++) {
        if (sorted[j] < sorted[i]) {
          float t = sorted[i];
          sorted[i] = sorted[j];
          sorted[j] = t;
        }
      }
    }
    float med = sorted[_count / 2];
    if (!_hasEma) {
      _ema = med;
      _hasEma = true;
    } else {
      _ema = _alpha * med + (1.0f - _alpha) * _ema;
    }
    return _ema;
  }

  float value() const { return _ema; }
  bool ready() const { return _hasEma; }
  void reset() { _count = 0; _idx = 0; _hasEma = false; _ema = 0.0f; }

private:
  float _alpha;
  float _buf[N];
  uint8_t _count;
  uint8_t _idx;
  bool _hasEma;
  float _ema;
};

static Ds18b20Driver g_ds18b20(PIN_C6_DS18B20);
static C6MedianEmaFilter<7> g_tempFilt(0.30f);
static C6MedianEmaFilter<7> g_phFilt(0.25f);
static C6MedianEmaFilter<7> g_turbFilt(0.25f);
static C6MedianEmaFilter<7> g_wlFilt(0.30f);
static C6MedianEmaFilter<7> g_resWlFilt(0.30f);

static C6SimFault g_simFault = C6_SIM_NONE;
static uint8_t g_tempFail  = 0;
static uint8_t g_phFail    = 0;
static uint8_t g_turbFail  = 0;
static uint8_t g_wlFail    = 0;
static uint8_t g_resWlFail = 0;

static float readAdcPinVolts(uint8_t pin, float divRatio, float minPinV, bool& ok) {
  for (uint8_t d = 0; d < 3; d++) {
    (void)analogReadMilliVolts(pin);
    delayMicroseconds(200);
  }
  uint32_t sumMv = 0;
  for (uint8_t i = 0; i < 16; i++) {
    sumMv += analogReadMilliVolts(pin);
    delayMicroseconds(250);
  }
  float vPin = (sumMv / 16.0f) / 1000.0f;
  // ESP32-C6 ADC_11db calibration top ~3.10V
  if (vPin <= minPinV || vPin >= 3.08f) {
    ok = false;
    return vPin * divRatio;
  }
  ok = true;
  return vPin * divRatio;
}

static void updateResistiveWlChannel(uint8_t pwrPin,
                                     uint8_t otherPwrPin,
                                     uint8_t adcPin,
                                     float vMin,
                                     float vMax,
                                     C6MedianEmaFilter<7>& filt,
                                     uint8_t& failCount,
                                     uint8_t& outPct,
                                     float& outVolts,
                                     bool& outValid,
                                     float* outCm = nullptr) {
  digitalWrite(otherPwrPin, LOW);
  digitalWrite(pwrPin, HIGH);
  delay(C6_WL_PWR_SETTLE_MS);
  bool rawOk = false;
  float v = readAdcPinVolts(adcPin, 1.0f, -0.01f, rawOk);
  digitalWrite(pwrPin, LOW);
  outVolts = v;
  if (rawOk) {
    failCount = 0;
    float filtV = filt.push(v);
    float ratio = (filtV - vMin) / max(0.1f, (vMax - vMin));
    ratio = constrain(ratio, 0.0f, 1.0f);
    outPct = (uint8_t)roundf(ratio * 100.0f);
    if (outCm != nullptr) {
      *outCm = ratio * C6_WL_SENSOR_MAX_CM;
    }
    outValid = true;
  } else {
    if (failCount < 20) failCount++;
    if (failCount >= 3) {
      outValid = false;
      filt.reset();
    }
  }
}

void sensorsC6Init() {
  pinMode(PIN_C6_WL_PWR, OUTPUT);
  digitalWrite(PIN_C6_WL_PWR, LOW);
  pinMode(PIN_C6_RES_WL_PWR, OUTPUT);
  digitalWrite(PIN_C6_RES_WL_PWR, LOW);

#if !SIMULATION_MODE_C6
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_C6_PH_ADC, ADC_11db);
  analogSetPinAttenuation(PIN_C6_TURB_ADC, ADC_11db);
  analogSetPinAttenuation(PIN_C6_WL_ADC, ADC_11db);
  analogSetPinAttenuation(PIN_C6_RES_WL_ADC, ADC_11db);
  g_ds18b20.begin();
  g_ds18b20.startConversion();
#endif
}

void sensorsC6SetSimFault(C6SimFault fault) {
  g_simFault = fault;
}

C6SimFault sensorsC6GetSimFault() {
  return g_simFault;
}

const char* sensorsC6SimFaultName(C6SimFault fault) {
  switch (fault) {
    case C6_SIM_TEMP_HIGH: return "TEMP_HIGH";
    case C6_SIM_TEMP_LOW:  return "TEMP_LOW";
    case C6_SIM_PH_LOW:    return "PH_LOW";
    case C6_SIM_PH_HIGH:   return "PH_HIGH";
    case C6_SIM_TURB_HIGH: return "TURB_HIGH";
    case C6_SIM_WL_LOW:    return "WL_LOW";
    case C6_SIM_WL_HIGH:   return "WL_HIGH";
    case C6_SIM_RES_LOW:   return "RES_LOW";
    default:               return "NONE";
  }
}

const char* sensorsC6GetTempDiag() {
  return g_ds18b20.lastErrorStr();
}

void sensorsC6Update(const C6Calibration& cal, C6SensorData& out) {
#if SIMULATION_MODE_C6
  static float s_t     = 27.4f;
  static float s_ph    = 7.25f;
  static float s_ntu   = 28.0f;
  static float s_wl    = 65.0f;
  static float s_resWl = 78.0f;
  static uint32_t s_tick = 0;
  s_tick++;

  float targetT   = 27.5f + 0.4f * sinf(s_tick * 0.15f);
  float targetPh  = 7.30f + 0.08f * sinf(s_tick * 0.10f);
  float targetNtu = 28.0f + 4.0f * sinf(s_tick * 0.12f);
  float targetWl  = 64.0f + 2.0f * sinf(s_tick * 0.08f);
  float targetRes = 78.0f + 1.5f * sinf(s_tick * 0.06f);

  switch (g_simFault) {
    case C6_SIM_TEMP_HIGH: targetT   = 34.2f; break;
    case C6_SIM_TEMP_LOW:  targetT   = 19.5f; break;
    case C6_SIM_PH_LOW:    targetPh  = 5.80f; break;
    case C6_SIM_PH_HIGH:   targetPh  = 9.10f; break;
    case C6_SIM_TURB_HIGH: targetNtu = 125.0f; break;
    case C6_SIM_WL_LOW:    targetWl  = 18.0f; break;
    case C6_SIM_WL_HIGH:   targetWl  = 94.0f; break;
    case C6_SIM_RES_LOW:   targetRes = 10.0f; break;
    default: break;
  }

  s_t     += (targetT   - s_t)     * 0.35f;
  s_ph    += (targetPh  - s_ph)    * 0.35f;
  s_ntu   += (targetNtu - s_ntu)   * 0.35f;
  s_wl    += (targetWl  - s_wl)    * 0.35f;
  s_resWl += (targetRes - s_resWl) * 0.35f;

  out.tempC          = s_t;
  out.ph             = s_ph;
  out.turbidityNtu   = max(0.0f, s_ntu);
  out.waterLevelPct  = (uint8_t)constrain((int)roundf(s_wl), 0, 100);
  out.waterLevelCm   = (out.waterLevelPct / 100.0f) * C6_WL_SENSOR_MAX_CM;
  out.reserveWlPct   = (uint8_t)constrain((int)roundf(s_resWl), 0, 100);
  out.phVolts        = cal.phV7 + (out.ph - 6.86f) * cal.phSlope;
  out.turbVolts      = max(0.2f, cal.turbClearV - (out.turbidityNtu / max(1.0f, cal.turbScale)));
  out.wlVolts        = cal.wlVoltMin + (out.waterLevelPct / 100.0f) * (cal.wlVoltMax - cal.wlVoltMin);
  out.reserveWlVolts = cal.resWlVoltMin + (out.reserveWlPct / 100.0f) * (cal.resWlVoltMax - cal.resWlVoltMin);
  out.tempValid      = true;
  out.phValid        = true;
  out.turbValid      = true;
  out.wlValid        = true;
  out.reserveWlValid = true;
#else
  // Buoc 0: Luon TAT nguon ca 2 cam bien muc nuoc truoc khi doc T/pH/Duc (triet Ground Loop)
  digitalWrite(PIN_C6_WL_PWR, LOW);
  digitalWrite(PIN_C6_RES_WL_PWR, LOW);
  delayMicroseconds(500);

  // 1. Nhiet do nuoc DS18B20 (Open-Drain non-blocking)
  float rawTemp = 0.0f;
  if (!g_ds18b20.isConversionPending()) {
    // Chua co phien convert dang chay -> khoi dong phien moi; chi tinh loi neu startConversion() that bai
    if (g_ds18b20.startConversion()) {
      if (g_tempFilt.ready() && g_tempFail < 3) {
        out.tempC = g_tempFilt.value();
        out.tempValid = true;
      } else {
        out.tempValid = false;
      }
    } else {
      if (g_tempFail < 20) g_tempFail++;
      if (g_tempFail >= 3) {
        out.tempValid = false;
        g_tempFilt.reset();
      } else if (g_tempFilt.ready()) {
        out.tempC = g_tempFilt.value();
        out.tempValid = true;
      } else {
        out.tempValid = false;
      }
    }
  } else if (g_ds18b20.isConversionReady()) {
    if (g_ds18b20.readTemperatureC(rawTemp)) {
      g_tempFail = 0;
      out.tempC = g_tempFilt.push(rawTemp);
      out.tempValid = true;
    } else {
      if (g_tempFail < 20) g_tempFail++;
      if (g_tempFail >= 3) {
        out.tempValid = false;
        g_tempFilt.reset();
      } else if (g_tempFilt.ready()) {
        out.tempC = g_tempFilt.value();
        out.tempValid = true;
      } else {
        out.tempValid = false;
      }
    }
    g_ds18b20.startConversion();
  } else {
    // Dang cho du 800ms chuyen doi -> giu nguyen EMA cu, KHONG push lai vao cua so Median
    if (g_tempFilt.ready() && g_tempFail < 3) {
      out.tempC = g_tempFilt.value();
      out.tempValid = true;
    } else {
      out.tempValid = false;
    }
  }

  // 2. Do pH (co bu nhiet Nernst, fallback 25.0C neu DS18B20 loi)
  bool phRawOk = false;
  float vPh = readAdcPinVolts(PIN_C6_PH_ADC, cal.divRatio, 0.02f, phRawOk);
  out.phVolts = vPh;
  if (phRawOk) {
    float tComp = out.tempValid ? out.tempC : 25.0f;
    float slopeT = cal.phSlope * ((tComp + 273.15f) / 298.15f);
    if (fabsf(slopeT) < 0.01f) slopeT = C6_DEFAULT_PH_SLOPE;
    float rawPh = 6.86f + (vPh - cal.phV7) / slopeT;
    if (rawPh >= 0.0f && rawPh <= 14.0f) {
      g_phFail = 0;
      out.ph = g_phFilt.push(rawPh);
      out.phValid = true;
    } else {
      if (g_phFail < 20) g_phFail++;
      if (g_phFail >= 3) { out.phValid = false; g_phFilt.reset(); }
    }
  } else {
    if (g_phFail < 20) g_phFail++;
    if (g_phFail >= 3) { out.phValid = false; g_phFilt.reset(); }
  }

  // 3. Do duc (TSW-20M) - ha nguong duoi 0.005V giong S3 de khong bao loi gia khi nuoc cuc duc
  bool turbRawOk = false;
  float vTurb = readAdcPinVolts(PIN_C6_TURB_ADC, cal.divRatio, 0.005f, turbRawOk);
  out.turbVolts = vTurb;
  if (turbRawOk) {
    float rawNtu = (cal.turbClearV - vTurb) * cal.turbScale;
    rawNtu = constrain(rawNtu, 0.0f, 1000.0f);
    g_turbFail = 0;
    out.turbidityNtu = g_turbFilt.push(rawNtu);
    out.turbValid = true;
  } else {
    if (g_turbFail < 20) g_turbFail++;
    if (g_turbFail >= 3) { out.turbValid = false; g_turbFilt.reset(); }
  }

  // 4. Muc nuoc be chinh (cap nguon xung 3.3V tai GPIO 4 trong 15 ms roi tat ngay)
  updateResistiveWlChannel(PIN_C6_WL_PWR, PIN_C6_RES_WL_PWR, PIN_C6_WL_ADC,
                           cal.wlVoltMin, cal.wlVoltMax,
                           g_wlFilt, g_wlFail,
                           out.waterLevelPct, out.wlVolts, out.wlValid, &out.waterLevelCm);

  // 5. Muc nuoc bon chua du phong (cap nguon xung 3.3V tai GPIO 6 trong 15 ms roi tat ngay)
  updateResistiveWlChannel(PIN_C6_RES_WL_PWR, PIN_C6_WL_PWR, PIN_C6_RES_WL_ADC,
                           cal.resWlVoltMin, cal.resWlVoltMax,
                           g_resWlFilt, g_resWlFail,
                           out.reserveWlPct, out.reserveWlVolts, out.reserveWlValid);
#endif
}

static float sampleAdcAverageVolts(uint8_t pin, float divRatio, uint8_t samples, uint16_t delayMs) {
  if (samples == 0) samples = 1;
  for (uint8_t d = 0; d < 3; d++) {
    (void)analogReadMilliVolts(pin);
    delayMicroseconds(200);
  }
  double sum = 0.0;
  for (uint8_t i = 0; i < samples; i++) {
    sum += (analogReadMilliVolts(pin) / 1000.0f) * divRatio;
    delay(delayMs);
  }
  return (float)(sum / samples);
}

static float samplePulsedWlAverageVolts(uint8_t pwrPin, uint8_t otherPwrPin, uint8_t adcPin, uint8_t samples) {
  digitalWrite(otherPwrPin, LOW);
  digitalWrite(pwrPin, HIGH);
  delay(C6_WL_PWR_SETTLE_MS);
  float v = sampleAdcAverageVolts(adcPin, 1.0f, samples, 10);
  digitalWrite(pwrPin, LOW);
  return v;
}

float sensorsC6SamplePhVolts(float divRatio, uint8_t samples) {
  digitalWrite(PIN_C6_WL_PWR, LOW);
  digitalWrite(PIN_C6_RES_WL_PWR, LOW);
  delayMicroseconds(500);
  return sampleAdcAverageVolts(PIN_C6_PH_ADC, divRatio, samples, 15);
}

float sensorsC6SampleTurbVolts(float divRatio, uint8_t samples) {
  digitalWrite(PIN_C6_WL_PWR, LOW);
  digitalWrite(PIN_C6_RES_WL_PWR, LOW);
  delayMicroseconds(500);
  return sampleAdcAverageVolts(PIN_C6_TURB_ADC, divRatio, samples, 15);
}

float sensorsC6SampleWlVolts(uint8_t samples) {
  return samplePulsedWlAverageVolts(PIN_C6_WL_PWR, PIN_C6_RES_WL_PWR, PIN_C6_WL_ADC, samples);
}

float sensorsC6SampleResWlVolts(uint8_t samples) {
  return samplePulsedWlAverageVolts(PIN_C6_RES_WL_PWR, PIN_C6_WL_PWR, PIN_C6_RES_WL_ADC, samples);
}

bool sensorsC6ReadTempBlocking(float& outTempC) {
#if SIMULATION_MODE_C6
  (void)outTempC;
  return false;
#else
  if (!g_ds18b20.startConversion()) {
    return false;
  }
  delay(800);
  bool ok = g_ds18b20.readTemperatureC(outTempC);
  g_ds18b20.startConversion();
  return ok;
#endif
}
