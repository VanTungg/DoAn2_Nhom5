#include "controller.h"
#include "config.h"

#include <Arduino.h>
#include <stdio.h>
#include <string.h>

static bool g_autoMode = true;
static bool g_manualReq[4] = {false, false, false, false};
static bool g_actualAct[4] = {false, false, false, false};

// Trang thai chot hysteresis cho che do AUTO (tach rieng cap nuoc theo muc vs ha nhiet)
static bool g_autoPumpInLevel     = false;
static bool g_coolingLevelBlocked = false;
static bool g_autoPumpIn          = false;
static bool g_autoPumpOut     = false;
static bool g_autoAerator     = false;
static bool g_autoAux         = false;

// Bo dem xac nhan vuot nguong lien tuc (anti-chattering)
struct DebounceLatch {
  uint32_t sinceMs = 0;
  bool active = false;

  void reset() {
    sinceMs = 0;
    active = false;
  }

  bool update(bool rawCondition, bool clearCondition, uint32_t confirmMs, uint32_t nowMs) {
    if (active) {
      if (clearCondition) {
        active = false;
        sinceMs = 0;
      }
    } else {
      if (rawCondition) {
        if (sinceMs == 0) sinceMs = nowMs;
        if ((nowMs - sinceMs) >= confirmMs) {
          active = true;
        }
      } else {
        sinceMs = 0;
      }
    }
    return active;
  }
};

static DebounceLatch g_latTempLow;
static DebounceLatch g_latTempHigh;
static DebounceLatch g_latPhLow;
static DebounceLatch g_latPhHigh;
static DebounceLatch g_latTurbHigh;
static DebounceLatch g_latWlLow;
static DebounceLatch g_latWlHigh;
static DebounceLatch g_latReserveLow;

// Giam sat thoi gian chay bom lien tuc chong ket cam bien
static uint32_t g_pumpInStartMs  = 0;
static uint32_t g_pumpOutStartMs = 0;
static bool g_pumpInTimeoutLock  = false;
static bool g_pumpOutTimeoutLock = false;

static void writeRelayPin(uint8_t pin, bool on) {
  uint8_t level = RELAY_ACTIVE_LOW ? (on ? LOW : HIGH) : (on ? HIGH : LOW);
  digitalWrite(pin, level);
}

void controllerInit(bool initialAutoMode) {
  g_autoMode = initialAutoMode;

  const uint8_t pins[4] = {
    PIN_RELAY_PUMP_IN,
    PIN_RELAY_PUMP_OUT,
    PIN_RELAY_AERATOR,
    PIN_RELAY_AUX
  };
  for (uint8_t i = 0; i < 4; i++) {
    writeRelayPin(pins[i], false);
    pinMode(pins[i], OUTPUT);
    writeRelayPin(pins[i], false);
  }
}

static void appendReason(char* dst, size_t dstSize, const char* msg) {
  if (dst[0] == '\0' || strcmp(dst, "OK") == 0) {
    snprintf(dst, dstSize, "%s", msg);
  } else {
    size_t len = strlen(dst);
    if (len + 3 < dstSize) {
      snprintf(dst + len, dstSize - len, " | %s", msg);
    }
  }
}

void controllerSetAutoMode(bool autoMode) {
  if (g_autoMode != autoMode) {
    g_autoMode = autoMode;
    // Khi chuyen tu AUTO sang MANUAL, giu dung trang thai Relay thuc te (da qua khoa an toan)
    if (!autoMode) {
      for (uint8_t i = 0; i < 4; i++) {
        g_manualReq[i] = g_actualAct[i];
      }
    } else {
      // Khi chuyen ve AUTO, reset chot cu va khoa timeout de tranh ke thua trang thai loi thoi
      g_autoPumpInLevel = false;
      g_coolingLevelBlocked = false;
      g_pumpInTimeoutLock = false;
      g_pumpOutTimeoutLock = false;
      g_pumpInStartMs = 0;
      g_pumpOutStartMs = 0;
    }
  }
}

void controllerSetManualActuator(uint8_t index, bool on) {
  if (index < 4) {
    g_manualReq[index] = on;
    // Cho phep mo khoa timeout cua bom tuong ung khi nguoi dung chu dong tat cong tac ve OFF
    if (!on) {
      if (index == 0) {
        g_pumpInTimeoutLock = false;
        g_pumpInStartMs = 0;
      } else if (index == 1) {
        g_pumpOutTimeoutLock = false;
        g_pumpOutStartMs = 0;
      }
    }
  }
}

bool controllerGetManualReq(uint8_t index) {
  return (index < 4) ? g_manualReq[index] : false;
}

void controllerClearInterlock() {
  g_pumpInTimeoutLock = false;
  g_pumpOutTimeoutLock = false;
  g_pumpInStartMs = 0;
  g_pumpOutStartMs = 0;
}

void controllerUpdate(const SensorReading& reading,
                      const ThresholdConfig& cfg,
                      ActuatorState& outActuators,
                      AlertFlags& outAlerts) {
  uint32_t nowMs = millis();

  // Tinh dong nguong dung hysteresis theo cfg.wlLow/wlHigh de khong bao gio xung dot khi doi V9
  int wlStopMin    = cfg.wlLow + 10;
  int wlStopMax    = cfg.wlHigh - 5;
  int wlTargetStop = (wlStopMin <= wlStopMax)
                       ? constrain(DEFAULT_WL_TARGET_STOP, wlStopMin, wlStopMax)
                       : ((cfg.wlLow + cfg.wlHigh) / 2);
  int wlHighStop   = max(wlStopMin, cfg.wlHigh - 10);

  // 1. Cap nhat co canh bao co do tre (Hysteresis) + chong gai 5s
  // Reset latch khi cam bien mat tin hieu de tranh giu trang thai cu khi ket noi lai
  if (reading.tempValid) {
    outAlerts.tempLow = g_latTempLow.update(reading.tempC < cfg.tempLow,
                                            reading.tempC >= (cfg.tempLow + DEFAULT_TEMP_HYST),
                                            ALERT_CONFIRM_MS, nowMs);
    outAlerts.tempHigh = g_latTempHigh.update(reading.tempC > cfg.tempHigh,
                                              reading.tempC <= (cfg.tempHigh - DEFAULT_TEMP_HYST),
                                              ALERT_CONFIRM_MS, nowMs);
  } else {
    g_latTempLow.reset();
    g_latTempHigh.reset();
    outAlerts.tempLow = false;
    outAlerts.tempHigh = false;
  }

  if (reading.phValid) {
    outAlerts.phLow = g_latPhLow.update(reading.ph < cfg.phLow,
                                        reading.ph >= (cfg.phLow + DEFAULT_PH_HYST),
                                        ALERT_CONFIRM_MS, nowMs);
    outAlerts.phHigh = g_latPhHigh.update(reading.ph > cfg.phHigh,
                                          reading.ph <= (cfg.phHigh - DEFAULT_PH_HYST),
                                          ALERT_CONFIRM_MS, nowMs);
  } else {
    g_latPhLow.reset();
    g_latPhHigh.reset();
    outAlerts.phLow = false;
    outAlerts.phHigh = false;
  }

  if (reading.turbValid) {
    outAlerts.turbHigh = g_latTurbHigh.update(reading.turbidityNtu > cfg.turbHigh,
                                              reading.turbidityNtu <= (cfg.turbHigh - DEFAULT_TURB_HYST),
                                              ALERT_CONFIRM_MS, nowMs);
  } else {
    g_latTurbHigh.reset();
    outAlerts.turbHigh = false;
  }

  if (reading.wlValid) {
    outAlerts.wlLow = g_latWlLow.update(reading.waterLevelPct < cfg.wlLow,
                                        reading.waterLevelPct >= wlTargetStop,
                                        ALERT_CONFIRM_MS, nowMs);
    outAlerts.wlHigh = g_latWlHigh.update(reading.waterLevelPct > cfg.wlHigh,
                                          reading.waterLevelPct <= wlHighStop,
                                          ALERT_CONFIRM_MS, nowMs);
  } else {
    g_latWlLow.reset();
    g_latWlHigh.reset();
    outAlerts.wlLow = false;
    outAlerts.wlHigh = false;
  }

  if (reading.reserveWlValid) {
    outAlerts.reserveLow = g_latReserveLow.update(reading.reserveWlPct < RESERVE_LOW_WARN_PCT,
                                                  reading.reserveWlPct >= RESERVE_LOW_CLEAR_PCT,
                                                  ALERT_CONFIRM_MS, nowMs);
  } else {
    g_latReserveLow.reset();
    outAlerts.reserveLow = false;
  }

#if SENSOR_SOURCE_ESPNOW
  outAlerts.sensorFault = !(reading.tempValid && reading.phValid &&
                            reading.turbValid && reading.wlValid &&
                            reading.reserveWlValid);
#else
  outAlerts.sensorFault = !(reading.tempValid && reading.phValid &&
                            reading.turbValid && reading.wlValid);
#endif

  // Xac dinh muc do nghiem trong
  bool critical = false;
  if (reading.tempValid && (reading.tempC < DEFAULT_TEMP_LOW_CRIT || reading.tempC > DEFAULT_TEMP_HIGH_CRIT)) {
    critical = true;
  }
  if (reading.phValid && (reading.ph < DEFAULT_PH_LOW_CRIT || reading.ph > DEFAULT_PH_HIGH_CRIT)) {
    critical = true;
  }
  if (reading.turbValid && (reading.turbidityNtu > DEFAULT_TURB_HIGH_CRIT)) {
    critical = true;
  }
  if (reading.wlValid && (reading.waterLevelPct < WL_CRITICAL_MIN_PCT || reading.waterLevelPct >= WL_CRITICAL_MAX_PCT)) {
    critical = true;
  }
  if (reading.reserveWlValid && (reading.reserveWlPct < RESERVE_CRITICAL_MIN_PCT)) {
    critical = true;
  }

  if (critical) {
    outAlerts.severity = SEVERITY_CRITICAL;
  } else if (outAlerts.anyActive()) {
    outAlerts.severity = SEVERITY_WARNING;
  } else {
    outAlerts.severity = SEVERITY_NORMAL;
  }

  // 2. Tinh toan yeu cau chap hanh theo che do AUTO hoac MANUAL
  bool reqIn = false;
  bool reqOut = false;
  bool reqAir = false;
  bool reqAux = false;

  if (g_autoMode) {
    // Bom cap nuoc theo muc nuoc (chot hysteresis wlLow -> wlTargetStop)
    if (outAlerts.wlLow) {
      g_autoPumpInLevel = true;
    } else if (!reading.wlValid || reading.waterLevelPct >= wlTargetStop) {
      g_autoPumpInLevel = false;
    }

    // Bom cap ho tro ha nhiet: co hysteresis muc nuoc (dung tai wlHigh-5, chi cho chay lai khi <= wlHigh-10)
    // de tranh chattering Relay quanh moc 85% khi troi nong keo dai
    int wlStopMin   = cfg.wlLow + 10;
    int wlStopMax   = cfg.wlHigh - 5;
    int coolStopPct = (wlStopMin <= wlStopMax) ? wlStopMax : wlTargetStop;
    if (!reading.wlValid || reading.waterLevelPct <= (coolStopPct - 5)) {
      g_coolingLevelBlocked = false;
    } else if (reading.waterLevelPct >= coolStopPct) {
      g_coolingLevelBlocked = true;
    }
    bool pumpInCooling = outAlerts.tempHigh && reading.wlValid && !g_coolingLevelBlocked;
    g_autoPumpIn = g_autoPumpInLevel || pumpInCooling;

    // Bom xa / loc tuan hoan: bat khi nuoc tran hoac nuoc duc
    g_autoPumpOut = (outAlerts.wlHigh || outAlerts.turbHigh);

    // May suc khi: bat ngay khi nhiet do cao, duc cao, hoac pH lech nguong;
    // khi binh thuong chay dinh ky 5 phut moi 15 phut de duy tri oxy hoa tan
    bool periodicAeration = (nowMs % AERATOR_PERIOD_CYCLE_MS) < AERATOR_PERIOD_ON_MS;
    g_autoAerator = outAlerts.tempHigh || outAlerts.turbHigh || outAlerts.phLow || outAlerts.phHigh || periodicAeration;

    // Cong AUX: bat Quat gio thoi mat mat nuoc khi nhiet do vuot nguong (co hysteresis)
    g_autoAux = outAlerts.tempHigh;

    reqIn  = g_autoPumpIn;
    reqOut = g_autoPumpOut;
    reqAir = g_autoAerator;
    reqAux = g_autoAux;
  } else {
    reqIn  = g_manualReq[0];
    reqOut = g_manualReq[1];
    reqAir = g_manualReq[2];
    reqAux = g_manualReq[3];
  }

  // 3. KHOA AN TOAN BAT BUOC (SAFETY INTERLOCKS - LUON CO HIEU LUC)
  bool tripped = false;
  char reason[80] = "OK";
  char tmpMsg[48];

  // Khong bat dong thoi ca bom cap lan bom xa khi muc nuoc dang thieu
  // (dat TRUOC bo dem timeout de khong dem oan thoi gian chay cua bom xa khi bom xa dang tat)
  if (reqIn && reqOut && outAlerts.wlLow) {
    reqOut = false;
  }

  if (reading.wlValid) {
    if (reqOut && reading.waterLevelPct < WL_CRITICAL_MIN_PCT) {
      reqOut = false;
      tripped = true;
      snprintf(tmpMsg, sizeof(tmpMsg), "Khoa bom xa (<%d%%)", WL_CRITICAL_MIN_PCT);
      appendReason(reason, sizeof(reason), tmpMsg);
    }
    if (reqIn && reading.waterLevelPct >= WL_CRITICAL_MAX_PCT) {
      reqIn = false;
      tripped = true;
      snprintf(tmpMsg, sizeof(tmpMsg), "Khoa bom cap (>=%d%%)", WL_CRITICAL_MAX_PCT);
      appendReason(reason, sizeof(reason), tmpMsg);
    }
  } else {
    // Mat cam bien muc nuoc: khong cho chay bom cap/xa tu dong
    if (g_autoMode && (reqIn || reqOut)) {
      reqIn = false;
      reqOut = false;
      tripped = true;
      appendReason(reason, sizeof(reason), "Khoa bom: loi CB muc nuoc");
    }
  }

  // Khoa an toan bon chua nuoc du phong (chong chay kho Bom cap o ca AUTO lan MANUAL)
  if (reading.reserveWlValid) {
    if (reqIn && reading.reserveWlPct < RESERVE_CRITICAL_MIN_PCT) {
      reqIn = false;
      tripped = true;
      snprintf(tmpMsg, sizeof(tmpMsg), "Khoa bom cap: bon DP <%d%%", RESERVE_CRITICAL_MIN_PCT);
      appendReason(reason, sizeof(reason), tmpMsg);
    }
  }
#if SENSOR_SOURCE_ESPNOW
  else if (g_autoMode && reqIn) {
    reqIn = false;
    tripped = true;
    appendReason(reason, sizeof(reason), "Khoa bom cap: loi CB bon DP");
  }
#endif

  // Kiem tra gioi han thoi gian chay lien tuc (anti-overflow / stuck sensor)
  if (reqIn && !g_pumpInTimeoutLock) {
    if (g_pumpInStartMs == 0) g_pumpInStartMs = nowMs;
    if ((nowMs - g_pumpInStartMs) >= PUMP_MAX_RUNTIME_MS) {
      g_pumpInTimeoutLock = true;
    }
  } else {
    g_pumpInStartMs = 0;
  }

  if (reqOut && !g_pumpOutTimeoutLock) {
    if (g_pumpOutStartMs == 0) g_pumpOutStartMs = nowMs;
    if ((nowMs - g_pumpOutStartMs) >= PUMP_MAX_RUNTIME_MS) {
      g_pumpOutTimeoutLock = true;
    }
  } else {
    g_pumpOutStartMs = 0;
  }

  if (g_pumpInTimeoutLock && reqIn) {
    reqIn = false;
    tripped = true;
    snprintf(tmpMsg, sizeof(tmpMsg), "Timeout bom cap >%lus", PUMP_MAX_RUNTIME_MS / 1000UL);
    appendReason(reason, sizeof(reason), tmpMsg);
  }
  if (g_pumpOutTimeoutLock && reqOut) {
    reqOut = false;
    tripped = true;
    snprintf(tmpMsg, sizeof(tmpMsg), "Timeout bom xa >%lus", PUMP_MAX_RUNTIME_MS / 1000UL);
    appendReason(reason, sizeof(reason), tmpMsg);
  }

  // 4. Xuat tin hieu ra Relay phan cung va dong bo ket qua
  writeRelayPin(PIN_RELAY_PUMP_IN, reqIn);
  writeRelayPin(PIN_RELAY_PUMP_OUT, reqOut);
  writeRelayPin(PIN_RELAY_AERATOR, reqAir);
  writeRelayPin(PIN_RELAY_AUX, reqAux);

  g_actualAct[0] = reqIn;
  g_actualAct[1] = reqOut;
  g_actualAct[2] = reqAir;
  g_actualAct[3] = reqAux;

  outActuators.pumpIn  = reqIn;
  outActuators.pumpOut = reqOut;
  outActuators.aerator = reqAir;
  outActuators.aux     = reqAux;
  outActuators.autoMode = g_autoMode;
  outActuators.interlockTripped = tripped;
  snprintf(outActuators.interlockReason, sizeof(outActuators.interlockReason), "%s", reason);
}
