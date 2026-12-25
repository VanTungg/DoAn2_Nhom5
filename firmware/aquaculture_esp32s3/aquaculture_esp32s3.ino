/**
 * aquaculture_esp32s3.ino
 * Nhom 5 - Do an 2: He thong Giam sat & Quan ly Moi truong Nuoi Ca Ro Phi
 * Vi dieu khien: ESP32-S3 | Nen tang IoT: Blynk Cloud
 *
 * Kien truc Dual-Core FreeRTOS:
 *   - Core 1 (uu tien cao): Doc cam bien, loc nhieu 2 lop, thuat toan AUTO + Safety Interlock,
 *                           LCD I2C, nut nhan, coi/LED, luu NVS va Hardware Watchdog.
 *   - Core 0 (uu tien thap): Wi-Fi non-blocking + Blynk Cloud (khong bao gio chan dieu khien tai cho).
 */

#include <Arduino.h>
#include <WiFi.h>
#include <Wire.h>
#include <esp_idf_version.h>
#include <esp_task_wdt.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <freertos/task.h>

#include "config.h"
#include "types.h"
#include "storage.h"
#include "sensors.h"
#include "controller.h"
#include "local_ui.h"
#include "blynk_manager.h"
#include "local_portal.h"
#include "espnow_rx.h"

static SemaphoreHandle_t g_stateMutex = nullptr;
static SharedState g_sharedState = {};
static RemoteCommand g_queuedRemoteCmd = {};
static bool g_hasPortalCliReq = false;
static int8_t g_portalCliMode = -1;

static void initTaskWatchdog() {
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
  esp_task_wdt_config_t twdtCfg = {
    .timeout_ms = (uint32_t)(WDT_TIMEOUT_SEC * 1000U),
    .idle_core_mask = 0,
    .trigger_panic = true
  };
  // Arduino-ESP32 Core 3.x da khoi tao san TWDT -> goi reconfigure truoc de khong bao loi
  if (esp_task_wdt_reconfigure(&twdtCfg) == ESP_ERR_INVALID_STATE) {
    esp_task_wdt_init(&twdtCfg);
  }
#else
  esp_task_wdt_init(WDT_TIMEOUT_SEC, true);
#endif
}

static void printStatusReport(const SharedState& s) {
  Serial.println(F("\n================ TRANG THAI HE THONG ================"));
#if SENSOR_SOURCE_ESPNOW
  Serial.printf("  Che do       : %s | Mo phong: %s\n",
                s.actuators.autoMode ? "AUTO" : "MANUAL",
                s.status.simulationMode ? "BAT (Node C6)" : "TAT");
#else
  Serial.printf("  Che do       : %s | Mo phong: %s (Fault=%s)\n",
                s.actuators.autoMode ? "AUTO" : "MANUAL",
                s.status.simulationMode ? "BAT" : "TAT",
                sensorsSimFaultName(sensorsGetSimFault()));
#endif
  Serial.printf("  Mang         : WiFi=%s | Blynk=%s | AP=%s | Uptime=%lus\n",
                s.status.wifiConnected ? "OK" : "OFF",
                s.status.blynkConnected ? "OK" : "OFF",
                s.status.localPortalActive ? "ON (192.168.4.1)" : "OFF",
                (unsigned long)s.status.uptimeSec);
  if (!s.actuators.autoMode && !s.status.blynkConnected && s.config.fallbackSec > 0) {
    Serial.printf("  AutoFallback : Tu ve AUTO sau %lus (cau hinh %lus)\n",
                  (unsigned long)s.status.offlineFallbackRemainSec,
                  (unsigned long)s.config.fallbackSec);
  } else {
    Serial.printf("  AutoFallback : %lus (0=tat)\n", (unsigned long)s.config.fallbackSec);
  }
#if SENSOR_SOURCE_ESPNOW
  {
    EspNowRxStats st = {};
    espnowRxGetStats(st);
    Serial.printf("  ESP-NOW (C6) : %s | Ch=%u | RX_OK=%lu | CRC_ERR=%lu | LOST=%lu | RSSI=%d dBm\n",
                  st.online ? "ONLINE" : "MAT KET NOI",
                  st.wifiChannel,
                  (unsigned long)st.rxOkCount,
                  (unsigned long)st.crcErrCount,
                  (unsigned long)st.lostPackets,
                  st.lastRssi);
  }
#endif
  Serial.printf("  Nhiet do     : %.2f C (Valid=%d%s%s) [Nguong %.1f..%.1f]\n",
                s.reading.tempC, s.reading.tempValid,
                s.reading.tempValid ? "" : ", ",
#if SENSOR_SOURCE_ESPNOW
                s.reading.tempValid ? "" : (espnowRxIsOnline() ? "C6_TEMP_ERR" : "C6_LINK_LOST"),
#else
                s.reading.tempValid ? "" : sensorsGetTempDiag(),
#endif
                s.config.tempLow, s.config.tempHigh);
#if SENSOR_SOURCE_ESPNOW
  Serial.printf("  Do pH        : %.2f (V_cb=%.3fV, Valid=%d) [Nguong %.1f..%.1f]\n",
                s.reading.ph, s.reading.phVolts,
                s.reading.phValid, s.config.phLow, s.config.phHigh);
  Serial.printf("  Do duc       : %.1f NTU (V_cb=%.3fV, Valid=%d) [Nguong <=%.0f]\n",
                s.reading.turbidityNtu, s.reading.turbVolts,
                s.reading.turbValid, s.config.turbHigh);
#else
  Serial.printf("  Do pH        : %.2f (V_cb=%.3fV | V_chan=%.3fV, div=%.2f, Valid=%d) [Nguong %.1f..%.1f]\n",
                s.reading.ph, s.reading.phVolts,
                s.reading.phVolts / max(0.5f, s.cal.divRatio), s.cal.divRatio,
                s.reading.phValid, s.config.phLow, s.config.phHigh);
  Serial.printf("  Do duc       : %.1f NTU (V_cb=%.3fV | V_chan=%.3fV, div=%.2f, Valid=%d) [Nguong <=%.0f]\n",
                s.reading.turbidityNtu, s.reading.turbVolts,
                s.reading.turbVolts / max(0.5f, s.cal.divRatio), s.cal.divRatio,
                s.reading.turbValid, s.config.turbHigh);
#endif
  Serial.printf("  Muc nuoc     : %d%% (%.2fcm, %.3fV, Valid=%d) [Nguong %d..%d%%]\n",
                s.reading.waterLevelPct, s.reading.waterLevelCm, s.reading.wlVolts, s.reading.wlValid,
                s.config.wlLow, s.config.wlHigh);
#if SENSOR_SOURCE_ESPNOW
  Serial.printf("  Bon du phong : %d%% (%.3fV, Valid=%d) [Khoa bom cap <%d%%]\n",
                s.reading.reserveWlPct, s.reading.reserveWlVolts, s.reading.reserveWlValid,
                RESERVE_CRITICAL_MIN_PCT);
#endif
  Serial.printf("  Chap hanh    : BomCap=%d | BomXa=%d | SucKhi=%d | Quat=%d\n",
                s.actuators.pumpIn, s.actuators.pumpOut,
                s.actuators.aerator, s.actuators.aux);
  Serial.printf("  Khoa an toan : %s (%s)\n",
                s.actuators.interlockTripped ? "DA KICH HOAT" : "KHONG",
                s.actuators.interlockReason);
  Serial.println(F("====================================================="));
}

static void printSerialHelp() {
  Serial.println(F("\n--- SERIAL CLI (NHOM 5 - ESP32-S3) ---"));
  Serial.println(F("  status                  : In trang thai & thong so hien tai"));
  Serial.println(F("  mac                     : In dia chi MAC cua ESP32-S3 (de dien vao ESP32-C6)"));
  Serial.println(F("  espnow                  : Xem thong ke goi tin ESP-NOW tu Node ESP32-C6"));
  Serial.println(F("  mode auto | manual          : Chuyen che do dieu khien"));
  Serial.println(F("  relay in|out|air|fan 0|1    : Bat/tat tai khi o che do MANUAL (fan = aux)"));
  Serial.println(F("  unlock                      : Xoa khoa timeout bom"));
  Serial.println(F("  fallback <giay|0>           : Dat thoi gian tu ve AUTO khi mat Blynk (0=tat)"));
  Serial.println(F("  portal on | off | auto      : Bat/tat/tu dong Wi-Fi Web cuc bo (192.168.4.1)"));
  Serial.println(F("  div <ti_so>             : Cap nhat & luu ti so chia ap (1.5=10k/20k, 2.0=10k/10k)"));
  Serial.println(F("  save                    : Luu cau hinh nguong vao NVS"));
  Serial.println(F("  sim fault <loai>        : Tiem loi gia lap (temp_hi, temp_lo, ph_lo, ph_hi, turb, wl_lo, wl_hi, clear)"));
  Serial.println(F("  reboot                  : Khoi dong lai ESP32-S3"));
  Serial.println(F("  help                    : Xem huong dan nay"));
}

static bool processSerialCli(SharedState& localState) {
  static char s_cliBuf[96];
  static size_t s_cliLen = 0;

  bool lineReady = false;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r' || c == '\n') {
      if (s_cliLen > 0) {
        s_cliBuf[s_cliLen] = '\0';
        lineReady = true;
        s_cliLen = 0;
        break;
      }
    } else if (s_cliLen < (sizeof(s_cliBuf) - 1)) {
      s_cliBuf[s_cliLen++] = c;
    }
  }
  if (!lineReady) return false;

  String line(s_cliBuf);
  line.trim();
  if (line.length() == 0) return false;

  if (line == "help" || line == "?") {
    printSerialHelp();
  } else if (line == "status") {
    printStatusReport(localState);
  } else if (line == "mac") {
    espnowRxPrintMyMac();
  } else if (line == "espnow") {
#if SENSOR_SOURCE_ESPNOW
    espnowRxPrintStats();
#else
    Serial.println(F("[CLI] SENSOR_SOURCE_ESPNOW dang = 0 trong config.h. Dat = 1 de bat thu tu Node C6."));
#endif
  } else if (line == "mode auto") {
    localState.config.autoMode = true;
    controllerSetAutoMode(true);
    storageSaveConfig(localState.config);
    blynkManagerRequestSync();
    Serial.println(F("[CLI] Da chuyen sang AUTO."));
    return true;
  } else if (line == "mode manual") {
    localState.config.autoMode = false;
    controllerSetAutoMode(false);
    storageSaveConfig(localState.config);
    blynkManagerRequestSync();
    Serial.println(F("[CLI] Da chuyen sang MANUAL."));
    return true;
  } else if (line.startsWith("relay ")) {
    if (localState.config.autoMode) {
      Serial.println(F("[CLI] Dang o che do AUTO! Hay go 'mode manual' truoc."));
      return false;
    }
    int sp1 = line.indexOf(' ');
    int sp2 = line.indexOf(' ', sp1 + 1);
    if (sp2 > sp1) {
      String name = line.substring(sp1 + 1, sp2);
      bool val = (line.substring(sp2 + 1).toInt() != 0);
      int idx = -1;
      if (name == "in") idx = 0;
      else if (name == "out") idx = 1;
      else if (name == "air") idx = 2;
      else if (name == "aux" || name == "fan") idx = 3;
      if (idx >= 0) {
        controllerSetManualActuator((uint8_t)idx, val);
        blynkManagerRequestSync();
        Serial.printf("[CLI] Relay %s -> %s\n", name.c_str(), val ? "ON" : "OFF");
        return true;
      }
    }
  } else if (line == "unlock") {
    controllerClearInterlock();
    Serial.println(F("[CLI] Da reset khoa timeout bom."));
    return true;
  } else if (line.startsWith("fallback ")) {
    long sec = line.substring(9).toInt();
    if (sec == 0 || (sec >= 30 && sec <= 86400)) {
      localState.config.fallbackSec = (uint32_t)sec;
      storageSaveConfig(localState.config);
      Serial.printf("[CLI] Offline Auto-Fallback = %lds (%s)\n",
                    sec, sec == 0 ? "TAT" : "BAT");
      return true;
    } else {
      Serial.println(F("[CLI] fallback phai bang 0 (tat) hoac tu 30..86400 giay."));
    }
  } else if (line.startsWith("portal ")) {
    String sub = line.substring(7);
    sub.trim();
    int8_t req = -2;
    if (sub == "on") req = 1;
    else if (sub == "off") req = 0;
    else if (sub == "auto") req = -1;
    if (req >= -1) {
      xSemaphoreTake(g_stateMutex, portMAX_DELAY);
      g_hasPortalCliReq = true;
      g_portalCliMode = req;
      xSemaphoreGive(g_stateMutex);
      Serial.printf("[CLI] Da yeu cau Local Web Portal -> %s\n", sub.c_str());
    } else {
      Serial.println(F("[CLI] Dung: portal on | off | auto"));
    }
  } else if (line.startsWith("div ")) {
#if SENSOR_SOURCE_ESPNOW
    Serial.println(F("[CLI] Dang thu du lieu qua ESP-NOW -> Hay doi lenh 'div' tren Serial cua ESP32-C6!"));
#else
    float r = line.substring(4).toFloat();
    if (r >= 0.5f && r <= 5.0f) {
      localState.cal.divRatio = r;
      if (storageSaveCalibration(localState.cal)) {
        Serial.printf("[CLI] Da cap nhat & luu divRatio = %.3f vao NVS ('aqua_cal').\n", r);
      } else {
        Serial.println(F("[CLI] Loi luu NVS!"));
      }
    } else {
      Serial.println(F("[CLI] Ti so chia ap phai nam trong 0.5 .. 5.0"));
    }
#endif
  } else if (line == "save") {
    if (storageSaveConfig(localState.config)) {
      Serial.println(F("[CLI] Da luu cau hinh vao NVS."));
    }
  } else if (line.startsWith("sim ")) {
#if SENSOR_SOURCE_ESPNOW
    Serial.println(F("[CLI] Dang thu du lieu qua ESP-NOW -> Hay dung lenh 'sim' tren Serial cua ESP32-C6!"));
#elif !SIMULATION_MODE
    Serial.println(F("[CLI] Can dat SIMULATION_MODE = 1 trong config.h de dung lenh 'sim'."));
#else
    if (line == "sim clear" || line == "sim fault clear") {
      sensorsSetSimFault(SIM_FAULT_NONE);
    } else if (line == "sim fault temp_hi") {
      sensorsSetSimFault(SIM_FAULT_TEMP_HIGH);
    } else if (line == "sim fault temp_lo") {
      sensorsSetSimFault(SIM_FAULT_TEMP_LOW);
    } else if (line == "sim fault ph_lo") {
      sensorsSetSimFault(SIM_FAULT_PH_LOW);
    } else if (line == "sim fault ph_hi") {
      sensorsSetSimFault(SIM_FAULT_PH_HIGH);
    } else if (line == "sim fault turb") {
      sensorsSetSimFault(SIM_FAULT_TURB_HIGH);
    } else if (line == "sim fault wl_lo") {
      sensorsSetSimFault(SIM_FAULT_WL_LOW);
    } else if (line == "sim fault wl_hi") {
      sensorsSetSimFault(SIM_FAULT_WL_HIGH);
    } else {
      Serial.println(F("[CLI] Loai loi khong hop le."));
      return false;
    }
    Serial.printf("[SIM] Trang thai loi: %s\n", sensorsSimFaultName(sensorsGetSimFault()));
#endif
  } else if (line == "reboot") {
    Serial.println(F("[CLI] Dang khoi dong lai..."));
    delay(200);
    ESP.restart();
  } else {
    Serial.println(F("[CLI] Lenh khong hop le. Go 'help' de xem chi tiet."));
  }
  return false;
}

static bool applyRemoteCommands(SharedState& localState,
                                const RemoteCommand& cmd,
                                bool& outNeedActuatorSyncCheck) {
  bool configChanged = false;
  bool anyControlChange = false;
  outNeedActuatorSyncCheck = false;

  if (cmd.hasThresholdUpdate) {
    bool prevAuto = localState.config.autoMode;
    localState.config = cmd.newConfig;
    localState.config.autoMode = prevAuto;
    configChanged = true;
    anyControlChange = true;
    blynkManagerRequestSync();
  }
  if (cmd.hasModeCmd) {
    localState.config.autoMode = cmd.autoMode;
    controllerSetAutoMode(cmd.autoMode);
    configChanged = true;
    anyControlChange = true;
    blynkManagerRequestSync();
  }
  for (uint8_t i = 0; i < 4; i++) {
    if (cmd.hasActuatorCmd[i]) {
      outNeedActuatorSyncCheck = true;
      if (!localState.config.autoMode) {
        controllerSetManualActuator(i, cmd.actuatorVal[i]);
        anyControlChange = true;
      } else {
        // Dang o che do AUTO: tu choi lenh bat/tat tay va day nguoc trang thai thuc len Blynk
        blynkManagerRequestSync();
      }
    }
  }
  if (cmd.hasUnlockCmd) {
    controllerClearInterlock();
    anyControlChange = true;
    blynkManagerRequestSync();
  }
  if (cmd.hasFallbackSecCmd) {
    if (cmd.fallbackSec == 0 || (cmd.fallbackSec >= 30 && cmd.fallbackSec <= 86400)) {
      localState.config.fallbackSec = cmd.fallbackSec;
      configChanged = true;
    }
  }
  if (configChanged) {
    storageSaveConfig(localState.config);
  }
  return anyControlChange;
}

static void mergeRemoteCommand(RemoteCommand& dst, const RemoteCommand& src) {
  if (src.hasModeCmd) {
    dst.hasModeCmd = true;
    dst.autoMode = src.autoMode;
  }
  if (src.hasThresholdUpdate) {
    dst.hasThresholdUpdate = true;
    dst.newConfig = src.newConfig;
  }
  if (src.hasUnlockCmd) {
    dst.hasUnlockCmd = true;
  }
  if (src.hasFallbackSecCmd) {
    dst.hasFallbackSecCmd = true;
    dst.fallbackSec = src.fallbackSec;
  }
  if (src.fromLocalPortal) {
    dst.fromLocalPortal = true;
  }
  for (uint8_t i = 0; i < 4; i++) {
    if (src.hasActuatorCmd[i]) {
      dst.hasActuatorCmd[i] = true;
      dst.actuatorVal[i] = src.actuatorVal[i];
    }
  }
}

// ===================== TASK CORE 1: CAM BIEN, DIEU KHIEN & GIAO DIEN TAI CHO =====================
static void taskControlAndSensors(void* param) {
  (void)param;
  esp_task_wdt_add(NULL);

  SharedState localState;
  xSemaphoreTake(g_stateMutex, portMAX_DELAY);
  localState = g_sharedState;
  xSemaphoreGive(g_stateMutex);

  uint32_t lastSampleMs = 0;
  uint32_t offlineManualSinceMs = 0;

  for (;;) {
    esp_task_wdt_reset();
    uint32_t nowMs = millis();

    // 1. Nhan lenh tu Core 0 (Blynk / Local Portal) neu co
    RemoteCommand pending = {};
    bool netWifi = false, netBlynk = false, netLocalPortal = false;
    xSemaphoreTake(g_stateMutex, portMAX_DELAY);
    pending = g_queuedRemoteCmd;
    memset(&g_queuedRemoteCmd, 0, sizeof(g_queuedRemoteCmd));
    netWifi = g_sharedState.status.wifiConnected;
    netBlynk = g_sharedState.status.blynkConnected;
    netLocalPortal = g_sharedState.status.localPortalActive;
    xSemaphoreGive(g_stateMutex);

    localState.status.wifiConnected = netWifi;
    localState.status.blynkConnected = netBlynk;
    localState.status.localPortalActive = netLocalPortal;
    localState.status.uptimeSec = nowMs / 1000UL;
    localState.status.alarmMuted = localUiIsAlarmMuted();
#if SENSOR_SOURCE_ESPNOW
    {
      EspNowRxStats rxSt = {};
      espnowRxGetStats(rxSt);
      localState.status.simulationMode = (rxSt.online && rxSt.nodeSimulation);
    }
#else
    localState.status.simulationMode = (SIMULATION_MODE != 0);
#endif

    bool needActuatorSyncCheck = false;
    bool needImmediateControl = applyRemoteCommands(localState, pending, needActuatorSyncCheck);

    // 2. Doc cam bien (noi bo hoac ESP-NOW tu ESP32-C6) & chay thuat toan dieu khien theo chu ky 1s
#if SENSOR_SOURCE_ESPNOW
    espnowRxPoll();
#endif
    bool ranController = false;
    if (lastSampleMs == 0 || (nowMs - lastSampleMs) >= SENSOR_SAMPLE_INTERVAL_MS) {
      lastSampleMs = nowMs;
#if SENSOR_SOURCE_ESPNOW
      espnowRxPopulateReading(localState.reading);
#else
      sensorsUpdate(localState.cal, localState.actuators, localState.reading);
#endif
      controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
      needImmediateControl = false;
      ranController = true;
    } else if (needImmediateControl) {
      // Thuc thi ngay lap tuc lenh tu Blynk (<50ms), tranh tre 1s & giat nguoc switch
      controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
      needImmediateControl = false;
      ranController = true;
    }

    // Neu lenh bat/tat tay tu Blynk bi Khoa an toan tu choi -> day nguoc trang thai thuc ve App
    if (needActuatorSyncCheck && ranController) {
      const bool actualVals[4] = {
        localState.actuators.pumpIn,
        localState.actuators.pumpOut,
        localState.actuators.aerator,
        localState.actuators.aux
      };
      for (uint8_t i = 0; i < 4; i++) {
        if (pending.hasActuatorCmd[i] && (actualVals[i] != pending.actuatorVal[i])) {
          blynkManagerRequestSync();
          break;
        }
      }
    }

    // 3. Giao dien tai cho (nut nhan, coi, LED, LCD I2C)
    UiButtonEvents uiEv = {};
    localUiUpdate(localState, uiEv);

    if (uiEv.toggleAutoMode) {
      localState.config.autoMode = !localState.config.autoMode;
      controllerSetAutoMode(localState.config.autoMode);
      controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
      storageSaveConfig(localState.config);
      blynkManagerRequestSync();
      localUiShowToast(localState.config.autoMode ? "CHE DO: AUTO" : "CHE DO: MANUAL",
                       localState.config.autoMode ? "Tu dong bao ve" : "4 nut mat tu OK", 1800UL);
      Serial.printf("[BTN] Chuyen che do tai cho -> %s\n",
                    localState.config.autoMode ? "AUTO" : "MANUAL");
    }
    if (uiEv.muteAlarm) {
      localUiShowToast("DA TAT COI 2P", "Canh bao van giu", 1600UL);
      Serial.println(F("[BTN] Da tat coi canh bao tam thoi trong 2 phut."));
    }
    if (uiEv.clearInterlock) {
      controllerClearInterlock();
      controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
      blynkManagerRequestSync();
      localUiShowToast("DA MO KHOA BOM!", "Reset timeout OK", 2000UL);
      Serial.println(F("[BTN] Da mo khoa timeout bom tai cho!"));
    }

    // 4 nut doc lap mat tu qua cong J_PANEL (GPIO 38..41)
    {
      const char* const actNames[4] = { "BOM CAP", "BOM XA", "SUC KHI", "QUAT MAT" };
      for (uint8_t i = 0; i < 4; i++) {
        if (!uiEv.toggleActuator[i]) continue;
        if (!localState.config.autoMode) {
          bool nextVal = !controllerGetManualReq(i);
          controllerSetManualActuator(i, nextVal);
          controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
          blynkManagerRequestSync();

          const bool actualVals[4] = {
            localState.actuators.pumpIn,
            localState.actuators.pumpOut,
            localState.actuators.aerator,
            localState.actuators.aux
          };
          char l0[22];
          snprintf(l0, sizeof(l0), "%s: %s", actNames[i], nextVal ? "BAT" : "TAT");
          if (nextVal && !actualVals[i]) {
            localUiShowToast(l0, "BI KHOA AN TOAN!", 2500UL);
            Serial.printf("[BTN] %s -> yeu cau BAT nhung BI KHOA AN TOAN (%s)\n",
                          actNames[i], localState.actuators.interlockReason);
          } else {
            localUiShowToast(l0, "Che do MANUAL", 1600UL);
            Serial.printf("[BTN] %s -> %s (MANUAL)\n", actNames[i], nextVal ? "BAT" : "TAT");
          }
        } else {
          localUiShowToast("DANG CHE DO AUTO", "Giu MODE >=1.5s", 2000UL);
          Serial.println(F("[BTN] Dang o AUTO -> Giu nut MODE >= 1.5s de chuyen sang MANUAL."));
        }
      }
    }

    // 4. Lenh test/giam sat qua Serial Monitor
    bool cliChanged = processSerialCli(localState);
    if (cliChanged) {
      controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
    }

    // 4b. Offline Auto-Fallback: dang o MANUAL ma mat Blynk keo dai khong co nguoi thao tac -> tu ve AUTO
    bool hadInteraction = uiEv.anyLocalInteraction || uiEv.toggleAutoMode || uiEv.clearInterlock ||
                          cliChanged || pending.hasModeCmd || pending.hasUnlockCmd || pending.fromLocalPortal ||
                          pending.hasActuatorCmd[0] || pending.hasActuatorCmd[1] ||
                          pending.hasActuatorCmd[2] || pending.hasActuatorCmd[3];
    if (localState.config.autoMode || localState.status.blynkConnected || localState.config.fallbackSec == 0) {
      offlineManualSinceMs = 0;
      localState.status.offlineFallbackRemainSec = localState.config.fallbackSec;
    } else {
      if (offlineManualSinceMs == 0 || hadInteraction) {
        offlineManualSinceMs = nowMs;
      }
      uint32_t elapsedSec = (nowMs - offlineManualSinceMs) / 1000UL;
      if (elapsedSec >= localState.config.fallbackSec) {
        localState.status.offlineFallbackRemainSec = 0;
        localState.config.autoMode = true;
        controllerSetAutoMode(true);
        controllerUpdate(localState.reading, localState.config, localState.actuators, localState.alerts);
        storageSaveConfig(localState.config);
        blynkManagerRequestSync();
        blynkManagerNotifyFallback();
        localUiShowToast("MAT MANG -> AUTO", "Tu bao ve ho ca!", 4000UL);
        Serial.printf("[FAILSAFE] Mat Blynk >= %lus o MANUAL -> Tu dong chuyen ve AUTO bao ve ho!\n",
                      (unsigned long)localState.config.fallbackSec);
        offlineManualSinceMs = 0;
      } else {
        localState.status.offlineFallbackRemainSec = localState.config.fallbackSec - elapsedSec;
      }
    }

    // 5. Xuat snapshot moi nhat cho Core 0 (giu nguyen co WiFi/Blynk/AP do Core 0 so huu)
    xSemaphoreTake(g_stateMutex, portMAX_DELAY);
    bool latestWifi = g_sharedState.status.wifiConnected;
    bool latestBlynk = g_sharedState.status.blynkConnected;
    bool latestPortal = g_sharedState.status.localPortalActive;
    g_sharedState = localState;
    g_sharedState.status.wifiConnected = latestWifi;
    g_sharedState.status.blynkConnected = latestBlynk;
    g_sharedState.status.localPortalActive = latestPortal;
    xSemaphoreGive(g_stateMutex);

    vTaskDelay(pdMS_TO_TICKS(25));
  }
}

// ===================== TASK CORE 0: MANG WI-FI & BLYNK CLOUD =====================
static void taskNetworkBlynk(void* param) {
  (void)param;

  SharedState snapshot;
  xSemaphoreTake(g_stateMutex, portMAX_DELAY);
  snapshot = g_sharedState;
  xSemaphoreGive(g_stateMutex);

  blynkManagerInit(snapshot);
  localPortalInit();

  for (;;) {
    bool hasCliPortal = false;
    int8_t cliPortalMode = -1;
    xSemaphoreTake(g_stateMutex, portMAX_DELAY);
    snapshot = g_sharedState;
    if (g_hasPortalCliReq) {
      hasCliPortal = true;
      cliPortalMode = g_portalCliMode;
      g_hasPortalCliReq = false;
    }
    xSemaphoreGive(g_stateMutex);

    if (hasCliPortal) {
      localPortalForce(cliPortalMode);
    }

    RemoteCommand blynkCmd = {};
    RemoteCommand portalCmd = {};
    bool wifiOk = false;
    bool blynkOk = false;
    blynkManagerLoop(snapshot, blynkCmd, wifiOk, blynkOk);
    localPortalLoop(snapshot, blynkOk, blynkManagerIsWifiConfigured(), portalCmd);

    xSemaphoreTake(g_stateMutex, portMAX_DELAY);
    g_sharedState.status.wifiConnected = wifiOk;
    g_sharedState.status.blynkConnected = blynkOk;
    g_sharedState.status.localPortalActive = localPortalIsActive();

    mergeRemoteCommand(g_queuedRemoteCmd, blynkCmd);
    mergeRemoteCommand(g_queuedRemoteCmd, portalCmd);
    xSemaphoreGive(g_stateMutex);

    vTaskDelay(pdMS_TO_TICKS(30));
  }
}

void setup() {
  Serial.begin(115200);
  delay(600);
  Serial.println(F("\n========================================================"));
  Serial.println(F("  NHOM 5 - HE THONG NUOI CA RO PHI THONG MINH (ESP32-S3)"));
  Serial.println(F("========================================================"));

  g_stateMutex = xSemaphoreCreateMutex();

  // Nap cau hinh & he so hieu chuan tu Flash NVS
  storageLoadConfig(g_sharedState.config);
  storageLoadCalibration(g_sharedState.cal);
  g_sharedState.status.simulationMode = (SIMULATION_MODE != 0);

  // Khoi tao phan cung
  controllerInit(g_sharedState.config.autoMode);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
#if SENSOR_SOURCE_ESPNOW
  espnowRxInit();
#else
  sensorsInit();
#endif
  localUiInit();
  initTaskWatchdog();

  printSerialHelp();

  // Core 1: Điều khiển thoi gian thuc (doc lap Internet)
  xTaskCreatePinnedToCore(
    taskControlAndSensors,
    "CtrlSensors",
    6144,
    nullptr,
    2,
    nullptr,
    1
  );

  // Core 0: Giao tiep Blynk & Wi-Fi (non-blocking)
  xTaskCreatePinnedToCore(
    taskNetworkBlynk,
    "NetBlynk",
    8192,
    nullptr,
    1,
    nullptr,
    0
  );
}

void loop() {
  // Mọi xử lý đã chuyển vào 2 FreeRTOS tasks trên Core 1 và Core 0
  vTaskDelay(pdMS_TO_TICKS(1000));
}
