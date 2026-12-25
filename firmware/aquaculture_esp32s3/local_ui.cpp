#include "local_ui.h"
#include "config.h"
#include "espnow_rx.h"

#include <Arduino.h>
#include <Wire.h>
#include <stdio.h>
#include <string.h>

#if LCD_TYPE != LCD_NONE
#include <LiquidCrystal_I2C.h>
#if LCD_TYPE == LCD_20X4
static LiquidCrystal_I2C g_lcd(LCD_I2C_ADDR, 20, 4);
#else
static LiquidCrystal_I2C g_lcd(LCD_I2C_ADDR, 16, 2);
#endif
static bool g_lcdReady = false;
#endif

static uint8_t  g_lcdPage = 0;
static uint32_t g_lastPageRotateMs = 0;
static uint32_t g_lastLcdDrawMs = 0;
static uint32_t g_muteUntilMs = 0;

// Trang thai chong doi phim cho 2 nut nhan
struct ButtonState {
  int lastStable = HIGH;
  int lastRaw = HIGH;
  uint32_t debounceMs = 0;
  uint32_t pressStartMs = 0;
  bool longHandled = false;
};

static ButtonState g_btnMode;
static ButtonState g_btnAction;
static ButtonState g_btnPanel[4];

static char     g_toastLine0[22] = {0};
static char     g_toastLine1[22] = {0};
static uint32_t g_toastUntilMs   = 0;

static bool probeI2cAddr(uint8_t addr) {
  Wire.beginTransmission(addr);
  return (Wire.endTransmission() == 0);
}

void localUiInit() {
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  pinMode(PIN_ALERT_LED, OUTPUT);
  digitalWrite(PIN_ALERT_LED, LOW);

  pinMode(PIN_BTN_MODE, INPUT_PULLUP);
  pinMode(PIN_BTN_ACTION, INPUT_PULLUP);
  pinMode(PIN_BTN_PUMP_IN, INPUT_PULLUP);
  pinMode(PIN_BTN_PUMP_OUT, INPUT_PULLUP);
  pinMode(PIN_BTN_AERATOR, INPUT_PULLUP);
  pinMode(PIN_BTN_FAN, INPUT_PULLUP);

#if LCD_TYPE != LCD_NONE
  Wire.setPins(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  if (probeI2cAddr(LCD_I2C_ADDR)) {
    Wire.setPins(PIN_I2C_SDA, PIN_I2C_SCL);
    g_lcd.init();
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    g_lcd.backlight();
    g_lcd.clear();
    g_lcd.setCursor(0, 0);
    g_lcd.print("NHOM 5 CA RO PHI");
    g_lcd.setCursor(0, 1);
    g_lcd.print("Dang khoi dong..");
    g_lcdReady = true;
    Serial.printf("[UI] Da khoi tao LCD I2C tai 0x%02X.\n", LCD_I2C_ADDR);
  } else {
    g_lcdReady = false;
    Serial.printf("[UI] Canh bao: Khong thay LCD tai 0x%02X (tiep tuc chay khong LCD).\n", LCD_I2C_ADDR);
  }
#endif
}

bool localUiIsAlarmMuted() {
  return (g_muteUntilMs != 0 && (int32_t)(g_muteUntilMs - millis()) > 0);
}

void localUiShowToast(const char* line0, const char* line1, uint32_t durationMs) {
  snprintf(g_toastLine0, sizeof(g_toastLine0), "%s", (line0 != nullptr) ? line0 : "");
  snprintf(g_toastLine1, sizeof(g_toastLine1), "%s", (line1 != nullptr) ? line1 : "");
  g_toastUntilMs = millis() + durationMs;
  g_lastLcdDrawMs = 0; // Ve lai ngay lap tuc
}

static void pollButtons(const SharedState& state, UiButtonEvents& events) {
  events.toggleAutoMode = false;
  events.muteAlarm = false;
  events.clearInterlock = false;
  events.anyLocalInteraction = false;
  for (uint8_t i = 0; i < 4; i++) {
    events.toggleActuator[i] = false;
  }

  uint32_t now = millis();

  // --- Nut BTN_MODE (GPIO 18): nhan ngan doi trang LCD, nhan giu >= 1.5s doi AUTO/MANUAL ---
  int rawM = digitalRead(PIN_BTN_MODE);
  if (rawM != g_btnMode.lastRaw) {
    g_btnMode.lastRaw = rawM;
    g_btnMode.debounceMs = now;
  }
  if ((now - g_btnMode.debounceMs) >= 35UL) {
    if (rawM != g_btnMode.lastStable) {
      g_btnMode.lastStable = rawM;
      if (rawM == LOW) {
        g_btnMode.pressStartMs = now;
        g_btnMode.longHandled = false;
        events.anyLocalInteraction = true;
      } else {
        if (!g_btnMode.longHandled) {
          g_lcdPage++;
          g_lastPageRotateMs = now;
          g_lastLcdDrawMs = 0; // Ve lai ngay lap tuc
        }
      }
    }
    if (g_btnMode.lastStable == LOW && !g_btnMode.longHandled && (now - g_btnMode.pressStartMs) >= 1500UL) {
      g_btnMode.longHandled = true;
      events.toggleAutoMode = true;
      events.anyLocalInteraction = true;
    }
  }

  // --- Nut BTN_ACTION (GPIO 21): nhan ngan tat coi 2p, nhan giu >= 1.5s mo khoa timeout bom ---
  int rawA = digitalRead(PIN_BTN_ACTION);
  if (rawA != g_btnAction.lastRaw) {
    g_btnAction.lastRaw = rawA;
    g_btnAction.debounceMs = now;
  }
  if ((now - g_btnAction.debounceMs) >= 35UL) {
    if (rawA != g_btnAction.lastStable) {
      g_btnAction.lastStable = rawA;
      if (rawA == LOW) {
        g_btnAction.pressStartMs = now;
        g_btnAction.longHandled = false;
        events.anyLocalInteraction = true;
      } else {
        if (!g_btnAction.longHandled) {
          if ((state.alerts.anyActive() || state.actuators.interlockTripped) && !localUiIsAlarmMuted()) {
            g_muteUntilMs = now + ALARM_MUTE_DURATION_MS;
            events.muteAlarm = true;
          }
        }
      }
    }
    if (g_btnAction.lastStable == LOW && !g_btnAction.longHandled && (now - g_btnAction.pressStartMs) >= 1500UL) {
      g_btnAction.longHandled = true;
      events.clearInterlock = true;
      events.anyLocalInteraction = true;
    }
  }

  // --- 4 nut nhan doc lap mat tu qua cong J_PANEL (GPIO 38..41, Active LOW) ---
  const uint8_t panelPins[4] = {
    PIN_BTN_PUMP_IN,
    PIN_BTN_PUMP_OUT,
    PIN_BTN_AERATOR,
    PIN_BTN_FAN
  };
  for (uint8_t i = 0; i < 4; i++) {
    int rawP = digitalRead(panelPins[i]);
    if (rawP != g_btnPanel[i].lastRaw) {
      g_btnPanel[i].lastRaw = rawP;
      g_btnPanel[i].debounceMs = now;
    }
    if ((now - g_btnPanel[i].debounceMs) >= 35UL && rawP != g_btnPanel[i].lastStable) {
      g_btnPanel[i].lastStable = rawP;
      if (rawP == LOW) {
        events.toggleActuator[i] = true;
        events.anyLocalInteraction = true;
      }
    }
  }
}

static void updateBuzzerAndLed(const SharedState& state) {
  uint32_t now = millis();
  if (g_muteUntilMs != 0 && (int32_t)(now - g_muteUntilMs) >= 0) {
    g_muteUntilMs = 0;
  }

  bool muted = localUiIsAlarmMuted();
  if (state.alerts.severity == SEVERITY_CRITICAL || state.actuators.interlockTripped) {
    // Nhay nhanh chu ky 500ms
    bool phase = ((now / 250UL) % 2) == 0;
    digitalWrite(PIN_ALERT_LED, phase ? HIGH : LOW);
    digitalWrite(PIN_BUZZER, (!muted && phase) ? HIGH : LOW);
  } else if (state.alerts.severity == SEVERITY_WARNING) {
    // Nhay cham 1.5s
    bool ledPhase = ((now / 750UL) % 2) == 0;
    bool beepPhase = (now % 3000UL) < 180UL;
    digitalWrite(PIN_ALERT_LED, ledPhase ? HIGH : LOW);
    digitalWrite(PIN_BUZZER, (!muted && beepPhase) ? HIGH : LOW);
  } else {
    digitalWrite(PIN_ALERT_LED, LOW);
    digitalWrite(PIN_BUZZER, LOW);
    g_muteUntilMs = 0;
  }
}

#if LCD_TYPE != LCD_NONE
static void lcdPrintFixedRow(uint8_t row, const char* text, uint8_t width) {
  char buf[22];
  snprintf(buf, sizeof(buf), "%-*.*s", width, width, text);
  g_lcd.setCursor(0, row);
  g_lcd.print(buf);
}

static void appendLcdTok(char* dst, size_t dstSize, const char* tok) {
  size_t len = strlen(dst);
  if (len == 0) {
    snprintf(dst, dstSize, "%s", tok);
  } else if (len + 1 + strlen(tok) < dstSize) {
    snprintf(dst + len, dstSize - len, " %s", tok);
  }
}

static bool hasThreshAlertFlags(const AlertFlags& a) {
  return a.tempLow || a.tempHigh || a.phLow || a.phHigh ||
         a.turbHigh || a.wlLow || a.wlHigh || a.reserveLow;
}

static void buildThreshAlertLine(const AlertFlags& a, char* out, size_t outSize) {
  out[0] = '\0';
  if (a.tempHigh)   appendLcdTok(out, outSize, "T^");
  else if (a.tempLow) appendLcdTok(out, outSize, "Tv");
  if (a.phHigh)     appendLcdTok(out, outSize, "pH^");
  else if (a.phLow) appendLcdTok(out, outSize, "pHv");
  if (a.turbHigh)   appendLcdTok(out, outSize, "Duc^");
  if (a.wlHigh)     appendLcdTok(out, outSize, "WL^");
  else if (a.wlLow) appendLcdTok(out, outSize, "WLv");
  if (a.reserveLow) appendLcdTok(out, outSize, "DPv");
}

static void buildSensorFaultLine(const SensorReading& r, char* out, size_t outSize) {
  out[0] = '\0';
  if (!r.tempValid) appendLcdTok(out, outSize, "T");
  if (!r.phValid)   appendLcdTok(out, outSize, "pH");
  if (!r.turbValid) appendLcdTok(out, outSize, "Duc");
  if (!r.wlValid)   appendLcdTok(out, outSize, "WL");
#if SENSOR_SOURCE_ESPNOW
  if (!r.reserveWlValid) appendLcdTok(out, outSize, "DP");
#endif
}

static void drawLcd(const SharedState& state) {
  if (!g_lcdReady) return;
  uint32_t now = millis();

  if ((now - g_lastPageRotateMs) >= 3500UL) {
    g_lastPageRotateMs = now;
    g_lcdPage++;
  }
  if (g_lastLcdDrawMs != 0 && (now - g_lastLcdDrawMs) < 500UL) {
    return;
  }
  g_lastLcdDrawMs = now;

  if (g_toastUntilMs != 0 && (int32_t)(now - g_toastUntilMs) >= 0) {
    g_toastUntilMs = 0;
  }
  bool toastActive = (g_toastUntilMs != 0);

  bool hasThresh = hasThreshAlertFlags(state.alerts);
  bool c6Offline = false;
#if SENSOR_SOURCE_ESPNOW
  c6Offline = !espnowRxIsOnline();
#endif
  bool hasFault = c6Offline || state.alerts.sensorFault;

  char r0[22], r1[22];
  char tStr[10], phStr[10], tbStr[10], wlStr[10];
#if LCD_TYPE == LCD_20X4
  char r2[22], r3[22];
  if (state.reading.tempValid) {
    char tf = state.alerts.tempHigh ? '^' : (state.alerts.tempLow ? 'v' : 'C');
    snprintf(tStr, sizeof(tStr), "%.1f%c", state.reading.tempC, tf);
  } else snprintf(tStr, sizeof(tStr), "ERR");
  if (state.reading.phValid) {
    char pf = state.alerts.phHigh ? '^' : (state.alerts.phLow ? 'v' : ' ');
    snprintf(phStr, sizeof(phStr), "%.2f%c", state.reading.ph, pf);
  } else snprintf(phStr, sizeof(phStr), "ERR");
  if (state.reading.turbValid) {
    char uf = state.alerts.turbHigh ? '^' : ' ';
    snprintf(tbStr, sizeof(tbStr), "%.0f%c", state.reading.turbidityNtu, uf);
  } else snprintf(tbStr, sizeof(tbStr), "ERR");
  if (state.reading.wlValid) {
    char wf = state.alerts.wlHigh ? '^' : (state.alerts.wlLow ? 'v' : ' ');
    snprintf(wlStr, sizeof(wlStr), "%d%%%c", state.reading.waterLevelPct, wf);
  } else snprintf(wlStr, sizeof(wlStr), "ERR");

  snprintf(r0, sizeof(r0), "T:%-6s pH:%s", tStr, phStr);
  snprintf(r1, sizeof(r1), "Duc:%-6s WL:%s", tbStr, wlStr);
  if (toastActive) {
    snprintf(r2, sizeof(r2), "%s", g_toastLine0);
    snprintf(r3, sizeof(r3), "%s", g_toastLine1);
  } else {
    if (state.reading.reserveWlValid) {
      snprintf(r2, sizeof(r2), "%-4s C%dX%dK%dQ%d D:%d%%",
               state.actuators.autoMode ? "AUTO" : "MAN",
               state.actuators.pumpIn ? 1 : 0,
               state.actuators.pumpOut ? 1 : 0,
               state.actuators.aerator ? 1 : 0,
               state.actuators.aux ? 1 : 0,
               state.reading.reserveWlPct);
    } else {
      snprintf(r2, sizeof(r2), "%-4s C:%d X:%d K:%d Q:%d",
               state.actuators.autoMode ? "AUTO" : "MAN",
               state.actuators.pumpIn ? 1 : 0,
               state.actuators.pumpOut ? 1 : 0,
               state.actuators.aerator ? 1 : 0,
               state.actuators.aux ? 1 : 0);
    }
    // Xoay vong dong 3 giua cac nhom canh bao dang hoat dong de khong che mat nhau
    enum Row3Kind : uint8_t { R3_C6, R3_LOCK, R3_THRESH, R3_FAULT, R3_OK };
    uint8_t r3List[4];
    uint8_t r3Count = 0;
    if (c6Offline)                        r3List[r3Count++] = R3_C6;
    if (state.actuators.interlockTripped) r3List[r3Count++] = R3_LOCK;
    if (hasThresh)                        r3List[r3Count++] = R3_THRESH;
    if (!c6Offline && state.alerts.sensorFault) r3List[r3Count++] = R3_FAULT;
    if (r3Count == 0)                     r3List[r3Count++] = R3_OK;

    uint8_t sel = r3List[g_lcdPage % r3Count];
    if (sel == R3_C6) {
      snprintf(r3, sizeof(r3), "!MAT KET NOI NODE C6");
    } else if (sel == R3_LOCK) {
      snprintf(r3, sizeof(r3), "!%s", state.actuators.interlockReason);
    } else if (sel == R3_THRESH) {
      char tbuf[18];
      buildThreshAlertLine(state.alerts, tbuf, sizeof(tbuf));
      snprintf(r3, sizeof(r3), "NG:%s", tbuf);
    } else if (sel == R3_FAULT) {
      char fbuf[16];
      buildSensorFaultLine(state.reading, fbuf, sizeof(fbuf));
      snprintf(r3, sizeof(r3), "LOI CB:%s", fbuf);
    } else if (state.status.localPortalActive && !state.status.blynkConnected) {
      snprintf(r3, sizeof(r3), "AP:192.168.4.1");
    } else {
      snprintf(r3, sizeof(r3), "WiFi:%s Blynk:%s",
               state.status.wifiConnected ? "OK" : "--",
               state.status.blynkConnected ? "OK" : "OFF");
    }
  }
  lcdPrintFixedRow(0, r0, 20);
  lcdPrintFixedRow(1, r1, 20);
  lcdPrintFixedRow(2, r2, 20);
  lcdPrintFixedRow(3, r3, 20);
#else
  if (toastActive) {
    lcdPrintFixedRow(0, g_toastLine0, 16);
    lcdPrintFixedRow(1, g_toastLine1, 16);
    return;
  }

  // Danh sach trang dong: tach rieng Vuot nguong, Loi CB, va Khoa an toan
  enum PageKind : uint8_t { PG_SENS, PG_ACT, PG_THRESH, PG_FAULT, PG_LOCK, PG_OK };
  uint8_t pages[6];
  uint8_t pageCount = 0;
  pages[pageCount++] = PG_SENS;
  pages[pageCount++] = PG_ACT;
  if (hasThresh)                        pages[pageCount++] = PG_THRESH;
  if (hasFault)                         pages[pageCount++] = PG_FAULT;
  if (state.actuators.interlockTripped) pages[pageCount++] = PG_LOCK;
  if (!hasThresh && !hasFault && !state.actuators.interlockTripped) {
    pages[pageCount++] = PG_OK;
  }

  uint8_t curPage = pages[g_lcdPage % pageCount];
  if (curPage == PG_SENS) {
    if (state.reading.tempValid) {
      char tf = state.alerts.tempHigh ? '^' : (state.alerts.tempLow ? 'v' : 'C');
      snprintf(tStr, sizeof(tStr), "%4.1f%c", state.reading.tempC, tf);
    } else snprintf(tStr, sizeof(tStr), " ERR ");

    if (state.reading.phValid) {
      char pf = state.alerts.phHigh ? '^' : (state.alerts.phLow ? 'v' : ' ');
      snprintf(phStr, sizeof(phStr), "%4.2f%c", state.reading.ph, pf);
    } else snprintf(phStr, sizeof(phStr), " ERR ");

    if (state.reading.turbValid) {
      int ntu = (int)state.reading.turbidityNtu;
      if (ntu > 999) ntu = 999;
      char uf = state.alerts.turbHigh ? '^' : ' ';
      snprintf(tbStr, sizeof(tbStr), "%3d%c", ntu, uf);
    } else snprintf(tbStr, sizeof(tbStr), "ERR ");

    if (state.reading.wlValid) {
      char wf = state.alerts.wlHigh ? '^' : (state.alerts.wlLow ? 'v' : ' ');
      if (state.reading.waterLevelPct >= 100 && wf == ' ') {
        snprintf(wlStr, sizeof(wlStr), "100%%");
      } else {
        snprintf(wlStr, sizeof(wlStr), "%2d%%%c", min(99, state.reading.waterLevelPct), wf);
      }
    } else snprintf(wlStr, sizeof(wlStr), "ERR ");

    snprintf(r0, sizeof(r0), "T:%s pH:%s", tStr, phStr);
    snprintf(r1, sizeof(r1), "Duc:%s WL:%s", tbStr, wlStr);
  } else if (curPage == PG_ACT) {
    const char* netStr = state.status.blynkConnected
                           ? "ON"
                           : (state.status.localPortalActive ? "AP" : "OFF");
    snprintf(r0, sizeof(r0), "Mod:%-4s Net:%-3s",
             state.actuators.autoMode ? "AUTO" : "MAN",
             netStr);
    snprintf(r1, sizeof(r1), "C:%d X:%d K:%d Q:%d",
             state.actuators.pumpIn ? 1 : 0,
             state.actuators.pumpOut ? 1 : 0,
             state.actuators.aerator ? 1 : 0,
             state.actuators.aux ? 1 : 0);
  } else if (curPage == PG_THRESH) {
    snprintf(r0, sizeof(r0), "VUOT NGUONG!");
    buildThreshAlertLine(state.alerts, r1, sizeof(r1));
  } else if (curPage == PG_FAULT) {
    if (c6Offline) {
      snprintf(r0, sizeof(r0), "MAT KET NOI C6!");
      snprintf(r1, sizeof(r1), "%s",
               state.actuators.autoMode ? "Khoa bom AUTO" : "Mat tin hieu C6");
    } else {
      snprintf(r0, sizeof(r0), "LOI CAM BIEN!");
      buildSensorFaultLine(state.reading, r1, sizeof(r1));
    }
  } else if (curPage == PG_LOCK) {
    snprintf(r0, sizeof(r0), "KHOA AN TOAN!");
    snprintf(r1, sizeof(r1), "%s", state.actuators.interlockReason);
  } else {
    if (state.reading.reserveWlValid) {
      snprintf(r0, sizeof(r0), "HO CA:OK DP:%3d%%", state.reading.reserveWlPct);
    } else {
      snprintf(r0, sizeof(r0), "HO CA RO PHI: OK");
    }
    snprintf(r1, sizeof(r1), "Up:%lus %s",
             (unsigned long)state.status.uptimeSec,
             state.status.simulationMode ? "SIM" : "HW");
  }
  lcdPrintFixedRow(0, r0, 16);
  lcdPrintFixedRow(1, r1, 16);
#endif
}
#endif

void localUiUpdate(const SharedState& state, UiButtonEvents& outEvents) {
  pollButtons(state, outEvents);
  updateBuzzerAndLed(state);
#if LCD_TYPE != LCD_NONE
  drawLcd(state);
#endif
}
