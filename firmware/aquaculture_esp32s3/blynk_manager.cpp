#include "blynk_manager.h"
#include "config.h"
#include "secrets.h"
#include "espnow_rx.h"
#include "local_portal.h"

#include <Arduino.h>
#include <WiFi.h>
#include <BlynkSimpleEsp32.h>
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

// Bitmask cac goi tin cho gui theo nhip BLYNK_WRITE_PACE_MS (chong flood disconnect)
enum TxSlot : uint8_t {
  TX_V0 = 0,
  TX_V1,
  TX_V2,
  TX_V3,
  TX_V4,
  TX_V5,
  TX_V6,
  TX_V7,
  TX_V8,
  TX_V9,
  TX_V10,
  TX_V11,
  TX_V12,
  TX_V13,
  TX_V14,
  TX_V15,
  TX_V16,
  TX_V17,
  TX_EVT_TEMP,
  TX_EVT_PH,
  TX_EVT_TURB,
  TX_EVT_WL,
  TX_EVT_LINK_LOSS,
  TX_EVT_FALLBACK,
  TX_SLOT_COUNT
};

static bool g_wifiConfigured = false;
static bool g_blynkConfigured = false;
static bool g_warnedWifi = false;
static bool g_warnedBlynk = false;
static volatile bool g_forceSyncAll = false;
static volatile bool g_pendingFallbackNotify = false;

static SharedState g_lastSnapshot;
static RemoteCommand g_pendingCmd = {};

static uint32_t g_lastWifiAttemptMs = 0;
static uint32_t g_lastBlynkAttemptMs = 0;
static uint32_t g_lastPublishMs = 0;
static uint32_t g_lastTxMs = 0;
static uint32_t g_blynkConnectedAtMs = 0;
static uint32_t g_txPendingMask = 0;

static bool g_prevWifiConnected = false;
static bool g_prevBlynkConnected = false;

// Luu trang thai da gui gan nhat de chi gui V4..V10 khi co thay doi (bitmask tung kenh)
static uint16_t g_sentInitMask = 0;
static bool g_sentAuto = false;
static bool g_sentPumpIn = false;
static bool g_sentPumpOut = false;
static bool g_sentAerator = false;
static bool g_sentFan = false;
static char g_sentStatus[128] = {0};
static char g_sentThresh[80] = {0};
static char g_sentSensorHealth[128] = {0};
static char g_sentInterlock[128] = {0};

// Thoi gian gui Event gan nhat (0 = chua tung gui)
static uint32_t g_lastTempEventMs     = 0;
static uint32_t g_lastPhEventMs       = 0;
static uint32_t g_lastTurbEventMs     = 0;
static uint32_t g_lastWlEventMs       = 0;
static uint32_t g_lastLinkLossEventMs = 0;

static bool isPlaceholder(const char* val, const char* prefix) {
  return (val == nullptr || val[0] == '\0' || strncmp(val, prefix, strlen(prefix)) == 0);
}

static void queueSlot(TxSlot slot) {
  g_txPendingMask |= (1UL << (uint8_t)slot);
}

static bool parseThresholdString(const char* input, ThresholdConfig& cfg) {
  if (input == nullptr || input[0] == '\0') return false;

  char buf[96];
  snprintf(buf, sizeof(buf), "%s", input);

  bool anyParsed = false;
  char* savePtr = nullptr;
  char* tok = strtok_r(buf, ",;", &savePtr);
  while (tok != nullptr) {
    while (*tok && isspace((unsigned char)*tok)) tok++;
    char upperKey[8] = {0};
    int colonIdx = -1;
    for (int i = 0; tok[i] != '\0'; i++) {
      if (tok[i] == ':' || tok[i] == '=') {
        colonIdx = i;
        break;
      }
      if (i < 7) upperKey[i] = (char)toupper((unsigned char)tok[i]);
    }
    if (colonIdx > 0) {
      const char* valStr = tok + colonIdx + 1;
      float a = 0.0f, b = 0.0f;
      int ia = 0, ib = 0;
      if (strcmp(upperKey, "T") == 0 && sscanf(valStr, "%f-%f", &a, &b) == 2) {
        cfg.tempLow = a;
        cfg.tempHigh = b;
        anyParsed = true;
      } else if (strcmp(upperKey, "PH") == 0 && sscanf(valStr, "%f-%f", &a, &b) == 2) {
        cfg.phLow = a;
        cfg.phHigh = b;
        anyParsed = true;
      } else if (strcmp(upperKey, "NTU") == 0 && sscanf(valStr, "%f", &a) == 1) {
        cfg.turbHigh = a;
        anyParsed = true;
      } else if (strcmp(upperKey, "WL") == 0 && sscanf(valStr, "%d-%d", &ia, &ib) == 2) {
        cfg.wlLow = ia;
        cfg.wlHigh = ib;
        anyParsed = true;
      }
    }
    tok = strtok_r(nullptr, ",;", &savePtr);
  }

  if (!anyParsed) return false;
  if (cfg.tempLow < 10.0f || cfg.tempHigh > 45.0f || cfg.tempLow >= cfg.tempHigh - 1.0f) return false;
  if (cfg.phLow < 3.0f || cfg.phHigh > 11.0f || cfg.phLow >= cfg.phHigh - 0.3f) return false;
  if (cfg.turbHigh < 10.0f || cfg.turbHigh > 800.0f) return false;
  if (cfg.wlLow < 15 || cfg.wlHigh > 95 || cfg.wlLow >= cfg.wlHigh - 10) return false;
  return true;
}

static void prepareThresholdWorkingCopy() {
  if (!g_pendingCmd.hasThresholdUpdate) {
    g_pendingCmd.newConfig = g_lastSnapshot.config;
  }
}

// ===================== BLYNK CALLBACKS (CHAY TREN CORE 0) =====================
BLYNK_CONNECTED() {
  g_blynkConnectedAtMs = millis();
  g_txPendingMask = 0;
  g_sentInitMask = 0;
  g_forceSyncAll = true;
  Serial.printf("[BLYNK] Da ket noi Blynk Cloud! (RSSI=%d dBm, Uptime=%lus)\n",
                WiFi.RSSI(), (unsigned long)(g_blynkConnectedAtMs / 1000UL));
}

BLYNK_DISCONNECTED() {
  g_txPendingMask = 0;
  Serial.printf("[BLYNK] Mat ket noi Blynk Cloud luc uptime=%lus!\n",
                (unsigned long)(millis() / 1000UL));
}

BLYNK_WRITE(V4) {
  g_pendingCmd.hasModeCmd = true;
  g_pendingCmd.autoMode = (param.asInt() != 0);
}

BLYNK_WRITE(V5) {
  g_pendingCmd.hasActuatorCmd[0] = true;
  g_pendingCmd.actuatorVal[0] = (param.asInt() != 0);
}

BLYNK_WRITE(V6) {
  g_pendingCmd.hasActuatorCmd[1] = true;
  g_pendingCmd.actuatorVal[1] = (param.asInt() != 0);
}

BLYNK_WRITE(V7) {
  g_pendingCmd.hasActuatorCmd[2] = true;
  g_pendingCmd.actuatorVal[2] = (param.asInt() != 0);
}

BLYNK_WRITE(V9) {
  ThresholdConfig candidate = g_lastSnapshot.config;
  if (parseThresholdString(param.asStr(), candidate)) {
    g_pendingCmd.hasThresholdUpdate = true;
    g_pendingCmd.newConfig = candidate;
    Serial.printf("[BLYNK] Nhan cau hinh nguong moi: %s\n", param.asStr());
  } else {
    Serial.printf("[BLYNK] Chuoi nguong V9 khong hop le: %s\n", param.asStr());
  }
}

#if BLYNK_EXTENDED_THRESHOLD_PINS
BLYNK_WRITE(V10) {
  prepareThresholdWorkingCopy();
  float v = param.asFloat();
  if (v >= 10.0f && v < g_pendingCmd.newConfig.tempHigh - 1.0f) {
    g_pendingCmd.newConfig.tempLow = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V11) {
  prepareThresholdWorkingCopy();
  float v = param.asFloat();
  if (v <= 45.0f && v > g_pendingCmd.newConfig.tempLow + 1.0f) {
    g_pendingCmd.newConfig.tempHigh = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V12) {
  prepareThresholdWorkingCopy();
  float v = param.asFloat();
  if (v >= 3.0f && v < g_pendingCmd.newConfig.phHigh - 0.3f) {
    g_pendingCmd.newConfig.phLow = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V13) {
  prepareThresholdWorkingCopy();
  float v = param.asFloat();
  if (v <= 11.0f && v > g_pendingCmd.newConfig.phLow + 0.3f) {
    g_pendingCmd.newConfig.phHigh = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V14) {
  prepareThresholdWorkingCopy();
  float v = param.asFloat();
  if (v >= 10.0f && v <= 800.0f) {
    g_pendingCmd.newConfig.turbHigh = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V15) {
  prepareThresholdWorkingCopy();
  int v = param.asInt();
  if (v >= 15 && v <= g_pendingCmd.newConfig.wlHigh - 10) {
    g_pendingCmd.newConfig.wlLow = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V16) {
  prepareThresholdWorkingCopy();
  int v = param.asInt();
  if (v <= 95 && v >= g_pendingCmd.newConfig.wlLow + 10) {
    g_pendingCmd.newConfig.wlHigh = v;
    g_pendingCmd.hasThresholdUpdate = true;
  }
}
BLYNK_WRITE(V17) {
  g_pendingCmd.hasActuatorCmd[3] = true;
  g_pendingCmd.actuatorVal[3] = (param.asInt() != 0);
}
#else
BLYNK_WRITE(V10) {
  g_pendingCmd.hasActuatorCmd[3] = true;
  g_pendingCmd.actuatorVal[3] = (param.asInt() != 0);
}
#endif

// ===================== HAM HO TRO GUI DU LIEU THEO NHIP =====================
static void appendText(char* dst, size_t dstSize, const char* text) {
  size_t len = strlen(dst);
  if (len + 1 < dstSize) {
    snprintf(dst + len, dstSize - len, "%s", text);
  }
}

// V8: Chi bao canh bao vuot nguong moi truong (ro chieu CAO/THAP)
static void buildStatusSummary(const SharedState& s, char* out, size_t outSize) {
  bool hasEnvAlert = s.alerts.tempLow || s.alerts.tempHigh ||
                     s.alerts.phLow || s.alerts.phHigh ||
                     s.alerts.turbHigh || s.alerts.wlLow ||
                     s.alerts.wlHigh || s.alerts.reserveLow;
  if (!hasEnvAlert) {
    if (s.reading.reserveWlValid) {
      snprintf(out, outSize, "Moi truong: AN TOAN | DP:%d%% | %s%s",
               s.reading.reserveWlPct,
               s.actuators.autoMode ? "AUTO" : "MANUAL",
               s.status.simulationMode ? " (SIM)" : "");
    } else {
      snprintf(out, outSize, "Moi truong: AN TOAN | %s%s",
               s.actuators.autoMode ? "AUTO" : "MANUAL",
               s.status.simulationMode ? " (SIM)" : "");
    }
  } else {
    snprintf(out, outSize, "VUOT NGUONG:");
    char seg[32];
    if (s.alerts.tempHigh) {
      snprintf(seg, sizeof(seg), " Nhiet CAO(%.1fC)", s.reading.tempC);
      appendText(out, outSize, seg);
    } else if (s.alerts.tempLow) {
      snprintf(seg, sizeof(seg), " Nhiet THAP(%.1fC)", s.reading.tempC);
      appendText(out, outSize, seg);
    }
    if (s.alerts.phHigh) {
      snprintf(seg, sizeof(seg), " pH CAO(%.2f)", s.reading.ph);
      appendText(out, outSize, seg);
    } else if (s.alerts.phLow) {
      snprintf(seg, sizeof(seg), " pH THAP(%.2f)", s.reading.ph);
      appendText(out, outSize, seg);
    }
    if (s.alerts.turbHigh) {
      snprintf(seg, sizeof(seg), " Duc CAO(%.0f)", s.reading.turbidityNtu);
      appendText(out, outSize, seg);
    }
    if (s.alerts.wlHigh) {
      snprintf(seg, sizeof(seg), " Nuoc CAO(%d%%)", s.reading.waterLevelPct);
      appendText(out, outSize, seg);
    } else if (s.alerts.wlLow) {
      snprintf(seg, sizeof(seg), " Nuoc THAP(%d%%)", s.reading.waterLevelPct);
      appendText(out, outSize, seg);
    }
    if (s.alerts.reserveLow) {
      snprintf(seg, sizeof(seg), " BonDP THAP(%d%%)", s.reading.reserveWlPct);
      appendText(out, outSize, seg);
    }
    appendText(out, outSize, s.actuators.autoMode ? " | AUTO" : " | MAN");
  }

  if (s.actuators.aux) {
    appendText(out, outSize, " | Quat:ON");
  }
}

// V11: Suc khoe cam bien & ket noi ESP-NOW Node C6
static void buildSensorHealthSummary(const SharedState& s, char* out, size_t outSize) {
#if SENSOR_SOURCE_ESPNOW
  if (!espnowRxIsOnline()) {
    snprintf(out, outSize, "MAT KET NOI Node C6 (>8s)");
    return;
  }
  uint8_t okCount = (s.reading.tempValid ? 1 : 0) +
                    (s.reading.phValid ? 1 : 0) +
                    (s.reading.turbValid ? 1 : 0) +
                    (s.reading.wlValid ? 1 : 0) +
                    (s.reading.reserveWlValid ? 1 : 0);
  if (okCount == 5) {
    snprintf(out, outSize, "Cam bien: 5/5 OK | C6 Online");
    return;
  }
  snprintf(out, outSize, "LOI CB (%u/5):", (unsigned)okCount);
  if (!s.reading.tempValid)      appendText(out, outSize, " DS18B20");
  if (!s.reading.phValid)        appendText(out, outSize, " pH");
  if (!s.reading.turbValid)      appendText(out, outSize, " Duc");
  if (!s.reading.wlValid)        appendText(out, outSize, " MucNuoc");
  if (!s.reading.reserveWlValid) appendText(out, outSize, " BonDP");
#else
  uint8_t okCount = (s.reading.tempValid ? 1 : 0) +
                    (s.reading.phValid ? 1 : 0) +
                    (s.reading.turbValid ? 1 : 0) +
                    (s.reading.wlValid ? 1 : 0);
  if (okCount == 4) {
    snprintf(out, outSize, "Cam bien: 4/4 OK");
    return;
  }
  snprintf(out, outSize, "LOI CB (%u/4):", (unsigned)okCount);
  if (!s.reading.tempValid) appendText(out, outSize, " DS18B20");
  if (!s.reading.phValid)   appendText(out, outSize, " pH");
  if (!s.reading.turbValid) appendText(out, outSize, " Duc");
  if (!s.reading.wlValid)   appendText(out, outSize, " MucNuoc");
#endif
}

// V12: Trang thai Khoa an toan bao ve bom (Safety Interlock)
static void buildInterlockSummary(const SharedState& s, char* out, size_t outSize) {
  if (s.actuators.interlockTripped) {
    snprintf(out, outSize, "KHOA: %s", s.actuators.interlockReason);
  } else {
    snprintf(out, outSize, "Khoa an toan: KHONG");
  }
}

static void buildThresholdSummary(const ThresholdConfig& cfg, char* out, size_t outSize) {
  snprintf(out, outSize,
           "T:%.1f-%.1f,PH:%.1f-%.1f,NTU:%.0f,WL:%d-%d",
           cfg.tempLow, cfg.tempHigh,
           cfg.phLow, cfg.phHigh,
           cfg.turbHigh,
           cfg.wlLow, cfg.wlHigh);
}

static bool cooldownElapsed(uint32_t& lastMs, uint32_t nowMs) {
  if (lastMs == 0 || (nowMs - lastMs) >= EVENT_COOLDOWN_MS) {
    lastMs = nowMs;
    return true;
  }
  return false;
}

static void schedulePendingTransmissions(const SharedState& s, uint32_t nowMs) {
  char statusBuf[128];
  char threshBuf[80];
  char healthBuf[128];
  char lockBuf[128];
  buildStatusSummary(s, statusBuf, sizeof(statusBuf));
  buildThresholdSummary(s.config, threshBuf, sizeof(threshBuf));
  buildSensorHealthSummary(s, healthBuf, sizeof(healthBuf));
  buildInterlockSummary(s, lockBuf, sizeof(lockBuf));

  if (g_forceSyncAll) {
    g_forceSyncAll = false;
    g_lastPublishMs = nowMs;
    for (uint8_t slot = TX_V0; slot <= TX_V9; slot++) {
      queueSlot((TxSlot)slot);
    }
#if BLYNK_EXTENDED_THRESHOLD_PINS
    for (uint8_t slot = TX_V10; slot <= TX_V17; slot++) {
      queueSlot((TxSlot)slot);
    }
#else
    queueSlot(TX_V10);
    queueSlot(TX_V11);
    queueSlot(TX_V12);
#endif
  } else {
    // 1. Telemetry V0..V3 theo chu ky BLYNK_PUBLISH_INTERVAL_MS (mac dinh 5s)
    if ((nowMs - g_lastPublishMs) >= BLYNK_PUBLISH_INTERVAL_MS) {
      g_lastPublishMs = nowMs;
      queueSlot(TX_V0);
      queueSlot(TX_V1);
      queueSlot(TX_V2);
      queueSlot(TX_V3);
    }

    // 2. Chi gui V4..V12 khi kenh chua tung dong bo hoac gia tri thay doi
    if (!(g_sentInitMask & (1U << TX_V4)) || g_sentAuto != s.actuators.autoMode) queueSlot(TX_V4);
    if (!(g_sentInitMask & (1U << TX_V5)) || g_sentPumpIn != s.actuators.pumpIn) queueSlot(TX_V5);
    if (!(g_sentInitMask & (1U << TX_V6)) || g_sentPumpOut != s.actuators.pumpOut) queueSlot(TX_V6);
    if (!(g_sentInitMask & (1U << TX_V7)) || g_sentAerator != s.actuators.aerator) queueSlot(TX_V7);
    if (!(g_sentInitMask & (1U << TX_V8)) || strcmp(g_sentStatus, statusBuf) != 0) queueSlot(TX_V8);
    if (!(g_sentInitMask & (1U << TX_V9)) || strcmp(g_sentThresh, threshBuf) != 0) queueSlot(TX_V9);
#if !BLYNK_EXTENDED_THRESHOLD_PINS
    if (!(g_sentInitMask & (1U << TX_V10)) || g_sentFan != s.actuators.aux) queueSlot(TX_V10);
    if (!(g_sentInitMask & (1U << TX_V11)) || strcmp(g_sentSensorHealth, healthBuf) != 0) queueSlot(TX_V11);
    if (!(g_sentInitMask & (1U << TX_V12)) || strcmp(g_sentInterlock, lockBuf) != 0) queueSlot(TX_V12);
#endif
  }

  // 3. Cho 3s sau khi bat tay ket noi xong moi gui Event canh bao
  if ((nowMs - g_blynkConnectedAtMs) >= 3000UL) {
    if ((s.alerts.tempLow || s.alerts.tempHigh) && cooldownElapsed(g_lastTempEventMs, nowMs)) {
      queueSlot(TX_EVT_TEMP);
    }
    if ((s.alerts.phLow || s.alerts.phHigh) && cooldownElapsed(g_lastPhEventMs, nowMs)) {
      queueSlot(TX_EVT_PH);
    }
    if (s.alerts.turbHigh && cooldownElapsed(g_lastTurbEventMs, nowMs)) {
      queueSlot(TX_EVT_TURB);
    }
    if ((s.alerts.wlLow || s.alerts.wlHigh || s.alerts.reserveLow || s.actuators.interlockTripped) &&
        cooldownElapsed(g_lastWlEventMs, nowMs)) {
      queueSlot(TX_EVT_WL);
    }
#if SENSOR_SOURCE_ESPNOW
    if (nowMs >= ESPNOW_LINK_TIMEOUT_MS && !espnowRxIsOnline() &&
        cooldownElapsed(g_lastLinkLossEventMs, nowMs)) {
      queueSlot(TX_EVT_LINK_LOSS);
    }
#endif
    if (g_pendingFallbackNotify) {
      g_pendingFallbackNotify = false;
      queueSlot(TX_EVT_FALLBACK);
    }
  }
}

static void dispatchOneSlot(const SharedState& s) {
  for (uint8_t i = 0; i < TX_SLOT_COUNT; i++) {
    uint32_t bit = (1UL << i);
    if ((g_txPendingMask & bit) == 0) continue;

    g_txPendingMask &= ~bit;
    switch ((TxSlot)i) {
      case TX_V0:
        if (s.reading.tempValid) {
          Blynk.virtualWrite(V0, roundf(s.reading.tempC * 10.0f) / 10.0f);
        }
        break;
      case TX_V1:
        if (s.reading.phValid) {
          Blynk.virtualWrite(V1, roundf(s.reading.ph * 100.0f) / 100.0f);
        }
        break;
      case TX_V2:
        if (s.reading.turbValid) {
          Blynk.virtualWrite(V2, roundf(s.reading.turbidityNtu * 10.0f) / 10.0f);
        }
        break;
      case TX_V3:
        if (s.reading.wlValid) {
          Blynk.virtualWrite(V3, s.reading.waterLevelPct);
        }
        break;
      case TX_V4:
        g_sentAuto = s.actuators.autoMode;
        g_sentInitMask |= (1U << TX_V4);
        Blynk.virtualWrite(V4, g_sentAuto ? 1 : 0);
        break;
      case TX_V5:
        g_sentPumpIn = s.actuators.pumpIn;
        g_sentInitMask |= (1U << TX_V5);
        Blynk.virtualWrite(V5, g_sentPumpIn ? 1 : 0);
        break;
      case TX_V6:
        g_sentPumpOut = s.actuators.pumpOut;
        g_sentInitMask |= (1U << TX_V6);
        Blynk.virtualWrite(V6, g_sentPumpOut ? 1 : 0);
        break;
      case TX_V7:
        g_sentAerator = s.actuators.aerator;
        g_sentInitMask |= (1U << TX_V7);
        Blynk.virtualWrite(V7, g_sentAerator ? 1 : 0);
        break;
      case TX_V8:
        buildStatusSummary(s, g_sentStatus, sizeof(g_sentStatus));
        g_sentInitMask |= (1U << TX_V8);
        Blynk.virtualWrite(V8, g_sentStatus);
        break;
      case TX_V9:
        buildThresholdSummary(s.config, g_sentThresh, sizeof(g_sentThresh));
        g_sentInitMask |= (1U << TX_V9);
        Blynk.virtualWrite(V9, g_sentThresh);
        break;
#if BLYNK_EXTENDED_THRESHOLD_PINS
      case TX_V10: Blynk.virtualWrite(V10, s.config.tempLow); break;
      case TX_V11: Blynk.virtualWrite(V11, s.config.tempHigh); break;
      case TX_V12: Blynk.virtualWrite(V12, s.config.phLow); break;
      case TX_V13: Blynk.virtualWrite(V13, s.config.phHigh); break;
      case TX_V14: Blynk.virtualWrite(V14, s.config.turbHigh); break;
      case TX_V15: Blynk.virtualWrite(V15, s.config.wlLow); break;
      case TX_V16: Blynk.virtualWrite(V16, s.config.wlHigh); break;
      case TX_V17: Blynk.virtualWrite(V17, s.actuators.aux ? 1 : 0); break;
#else
      case TX_V10:
        g_sentFan = s.actuators.aux;
        g_sentInitMask |= (1U << TX_V10);
        Blynk.virtualWrite(V10, g_sentFan ? 1 : 0);
        break;
      case TX_V11:
        buildSensorHealthSummary(s, g_sentSensorHealth, sizeof(g_sentSensorHealth));
        g_sentInitMask |= (1U << TX_V11);
        Blynk.virtualWrite(V11, g_sentSensorHealth);
        break;
      case TX_V12:
        buildInterlockSummary(s, g_sentInterlock, sizeof(g_sentInterlock));
        g_sentInitMask |= (1U << TX_V12);
        Blynk.virtualWrite(V12, g_sentInterlock);
        break;
#endif
      case TX_EVT_TEMP: {
        char msg[80];
        snprintf(msg, sizeof(msg), "Nhiet do nuoc = %.1f C (nguong %.1f - %.1f C)",
                 s.reading.tempC, s.config.tempLow, s.config.tempHigh);
        Blynk.logEvent("temp_alert", msg);
        break;
      }
      case TX_EVT_PH: {
        char msg[80];
        snprintf(msg, sizeof(msg), "Do pH = %.2f (nguong %.1f - %.1f)",
                 s.reading.ph, s.config.phLow, s.config.phHigh);
        Blynk.logEvent("ph_alert", msg);
        break;
      }
      case TX_EVT_TURB: {
        char msg[80];
        snprintf(msg, sizeof(msg), "Do duc = %.0f NTU (nguong <= %.0f NTU)",
                 s.reading.turbidityNtu, s.config.turbHigh);
        Blynk.logEvent("turbidity_alert", msg);
        break;
      }
      case TX_EVT_WL: {
        char msg[128];
        if (s.reading.reserveWlValid) {
          snprintf(msg, sizeof(msg), "Be=%d%% | Bon DP=%d%% (%s)",
                   s.reading.waterLevelPct, s.reading.reserveWlPct, s.actuators.interlockReason);
        } else {
          snprintf(msg, sizeof(msg), "Muc nuoc = %d%% (%s)",
                   s.reading.waterLevelPct, s.actuators.interlockReason);
        }
        Blynk.logEvent("water_level_alert", msg);
        break;
      }
      case TX_EVT_LINK_LOSS: {
        Blynk.logEvent("water_level_alert",
                       "MAT KET NOI Node cam bien ESP32-C6 (>8s) - Da khoa bom AUTO!");
        break;
      }
      case TX_EVT_FALLBACK: {
        Blynk.logEvent("water_level_alert",
                       "Mat mang keo dai o MANUAL -> Da tu dong chuyen ve AUTO bao ve ho!");
        break;
      }
      default:
        break;
    }
    break; // Moi lan chi gui 1 goi tin de tranh flood
  }
}

void blynkManagerInit(const SharedState& initialState) {
  g_lastSnapshot = initialState;
  memset(&g_pendingCmd, 0, sizeof(g_pendingCmd));

  g_wifiConfigured  = !isPlaceholder(WIFI_SSID, "REPLACE_WITH");
  g_blynkConfigured = !isPlaceholder(BLYNK_AUTH_TOKEN, "REPLACE_WITH");

  if (WiFi.getMode() == WIFI_OFF) {
    WiFi.mode(WIFI_STA);
  }
  WiFi.setSleep(false); // Tat modem sleep de giu TCP heartbeat on dinh voi Blynk
  WiFi.setAutoReconnect(true);

  if (!g_wifiConfigured) {
    if (!g_warnedWifi) {
      g_warnedWifi = true;
      Serial.println(F("[WIFI] Chua dien WIFI_SSID trong secrets.h -> Chay che do OFFLINE."));
    }
    return;
  }

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  g_lastWifiAttemptMs = millis();

  if (!g_blynkConfigured) {
    if (!g_warnedBlynk) {
      g_warnedBlynk = true;
      Serial.println(F("[BLYNK] Chua dien BLYNK_AUTH_TOKEN trong secrets.h -> Chi ket noi Wi-Fi."));
    }
    return;
  }

  Blynk.config(BLYNK_AUTH_TOKEN);
}

void blynkManagerRequestSync() {
  g_forceSyncAll = true;
}

void blynkManagerNotifyFallback() {
  g_pendingFallbackNotify = true;
}

bool blynkManagerIsWifiConfigured() {
  return g_wifiConfigured;
}

void blynkManagerLoop(const SharedState& snapshot,
                      RemoteCommand& outCmd,
                      bool& outWifiConnected,
                      bool& outBlynkConnected) {
  g_lastSnapshot = snapshot;

  if (!g_wifiConfigured) {
    outWifiConnected = false;
    outBlynkConnected = false;
    memset(&outCmd, 0, sizeof(outCmd));
    return;
  }

  uint32_t nowMs = millis();
  wl_status_t wifiSt = WiFi.status();
  outWifiConnected = (wifiSt == WL_CONNECTED);

  if (outWifiConnected && !g_prevWifiConnected) {
    Serial.printf("[WIFI] Da ket noi %s | IP=%s | Ch=%d | RSSI=%d dBm\n",
                  WIFI_SSID, WiFi.localIP().toString().c_str(), WiFi.channel(), WiFi.RSSI());
  } else if (!outWifiConnected && g_prevWifiConnected) {
    Serial.printf("[WIFI] Mat ket noi Wi-Fi luc uptime=%lus!\n",
                  (unsigned long)(nowMs / 1000UL));
  }
  g_prevWifiConnected = outWifiConnected;

  if (!outWifiConnected) {
    outBlynkConnected = false;
    g_prevBlynkConnected = false;
    g_txPendingMask = 0;
    bool apActive = localPortalIsActive();
    uint8_t apClients = apActive ? WiFi.softAPgetStationNum() : 0;
    uint32_t retryInterval = apActive ? LOCAL_PORTAL_STA_RETRY_MS : WIFI_RECONNECT_INTERVAL_MS;
    if (apClients == 0 && (nowMs - g_lastWifiAttemptMs) >= retryInterval) {
      g_lastWifiAttemptMs = nowMs;
      Serial.println(F("[WIFI] Dang thu ket noi lai Wi-Fi (non-blocking)..."));
      WiFi.begin(WIFI_SSID, WIFI_PASS);
    }
    memset(&outCmd, 0, sizeof(outCmd));
    return;
  }

  if (!g_blynkConfigured) {
    outBlynkConnected = false;
    memset(&outCmd, 0, sizeof(outCmd));
    return;
  }

  if (!Blynk.connected()) {
    outBlynkConnected = false;
    g_prevBlynkConnected = false;
    bool apWithClient = localPortalIsActive() && (WiFi.softAPgetStationNum() > 0);
    if (!apWithClient && (nowMs - g_lastBlynkAttemptMs) >= 10000UL) {
      g_lastBlynkAttemptMs = nowMs;
      Serial.println(F("[BLYNK] Dang ket noi Blynk Cloud..."));
      Blynk.connect(4500);
    }
  } else {
    outBlynkConnected = true;
    g_prevBlynkConnected = true;
    Blynk.run();

    schedulePendingTransmissions(snapshot, nowMs);
    if (g_txPendingMask != 0 && (nowMs - g_lastTxMs) >= BLYNK_WRITE_PACE_MS) {
      g_lastTxMs = nowMs;
      dispatchOneSlot(snapshot);
    }
  }

  outCmd = g_pendingCmd;
  memset(&g_pendingCmd, 0, sizeof(g_pendingCmd));
}
