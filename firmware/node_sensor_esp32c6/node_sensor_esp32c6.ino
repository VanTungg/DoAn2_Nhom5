/**
 * node_sensor_esp32c6.ino
 * Nhom 5 - Do an 2: Node Cam bien khong day ESP32-C6 (ESP-NOW Transmitter)
 *
 * Nhiem vu:
 *   1. Doc 4 cam bien nuoc (DS18B20, PH-4502C, TSW-20M, Muc nuoc xung GPIO 4)
 *      hoac phat du lieu gia lap (SIMULATION_MODE_C6 = 1) de test nhanh.
 *   2. Loc nhieu 2 lop (Median-7 + EMA), bu nhiet Nernst, luu hieu chuan NVS ("aqua_cal").
 *   3. Dong goi nhi phan AquaSensorPacket + CRC-16/CCITT gui sang Gateway ESP32-S3 moi 1s.
 *   4. Tu dong do kenh Wi-Fi (Auto Channel Hunt 1..13 trong ~1.17s + luu NVS "lastCh")
 *      khi Router cua ESP32-S3 doi kenh hoac mat ACK/PONG 3 lan lien tiep.
 *
 * Yeu cau bien dich: Arduino-ESP32 Core >= 3.0.x (Board: ESP32C6 Dev Module).
 */

#include <Arduino.h>
#include <WiFi.h>
#include <esp_idf_version.h>
#include <esp_now.h>
#include <esp_task_wdt.h>
#include <esp_wifi.h>
#include <math.h>
#include <string.h>

#include "config_c6.h"
#include "espnow_protocol.h"
#include "sensors_c6.h"
#include "storage_c6.h"

static C6Calibration g_cal = {};
static C6SensorData  g_data = {};

static uint8_t  g_currentChannel   = C6_CHANNEL_DEFAULT;
static uint16_t g_seq              = 0;
static uint32_t g_txOkCount        = 0;
static uint32_t g_txFailCount      = 0;
static uint8_t  g_consecutiveFails = 0;
static uint32_t g_lastTxMs         = 0;
static uint32_t g_lastHuntMs       = 0;
static bool     g_isBroadcastPeer  = false;

static portMUX_TYPE g_linkMux = portMUX_INITIALIZER_UNLOCKED;
static volatile bool g_txDoneFlag       = false;
static volatile bool g_txAckSuccess     = false;
static volatile bool g_pongReceived     = false;
static volatile uint8_t g_pongChannel   = 0;
static volatile uint16_t g_expectedPongSeq = 0;

static bool isBroadcastMac(const uint8_t mac[6]) {
  for (uint8_t i = 0; i < 6; i++) {
    if (mac[i] != 0xFF) return false;
  }
  return true;
}

// Tuong thich Arduino-ESP32 Core 3.0..3.2 (IDF <5.5) va Core 3.3+ (IDF >=5.5)
#if defined(ESP_IDF_VERSION) && ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 5, 0)
static void onEspNowSend(const wifi_tx_info_t* txInfo, esp_now_send_status_t status) {
  (void)txInfo;
  portENTER_CRITICAL(&g_linkMux);
  g_txDoneFlag   = true;
  g_txAckSuccess = (status == ESP_NOW_SEND_SUCCESS);
  portEXIT_CRITICAL(&g_linkMux);
}
#else
static void onEspNowSend(const uint8_t* macAddr, esp_now_send_status_t status) {
  (void)macAddr;
  portENTER_CRITICAL(&g_linkMux);
  g_txDoneFlag   = true;
  g_txAckSuccess = (status == ESP_NOW_SEND_SUCCESS);
  portEXIT_CRITICAL(&g_linkMux);
}
#endif

#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
static void onEspNowRecv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  (void)info;
#else
static void onEspNowRecv(const uint8_t* macAddr, const uint8_t* data, int len) {
  (void)macAddr;
#endif
  if (data == nullptr || len != (int)sizeof(AquaSensorPacket)) return;

  AquaSensorPacket rx = {};
  memcpy(&rx, data, sizeof(rx));
  if (!aquaVerifyPacket(rx)) return;

  if (rx.msgType == AQUA_MSG_PONG && rx.nodeId == SENSOR_NODE_ID) {
    portENTER_CRITICAL(&g_linkMux);
    if (g_expectedPongSeq == 0 || rx.seq == g_expectedPongSeq) {
      g_pongReceived = true;
      g_pongChannel  = rx.channel;
    }
    portEXIT_CRITICAL(&g_linkMux);
  }
}

static bool setRadioChannel(uint8_t ch) {
  if (ch < C6_CHANNEL_MIN || ch > C6_CHANNEL_MAX) return false;
  if (esp_wifi_set_channel(ch, WIFI_SECOND_CHAN_NONE) != ESP_OK) {
    return false;
  }
  g_currentChannel = ch;
  return true;
}

static bool sendPacketRaw(const AquaSensorPacket& pkt) {
  portENTER_CRITICAL(&g_linkMux);
  g_txDoneFlag   = false;
  g_txAckSuccess = false;
  portEXIT_CRITICAL(&g_linkMux);

  esp_err_t err = esp_now_send(GATEWAY_S3_MAC,
                               reinterpret_cast<const uint8_t*>(&pkt),
                               sizeof(pkt));
  return (err == ESP_OK);
}

static bool waitPongOrAck(uint32_t timeoutMs, bool& outGotPong) {
  outGotPong = false;
  uint32_t t0 = millis();
  bool hwAckOk = false;
  while ((millis() - t0) < timeoutMs) {
    bool done = false, ok = false, pong = false;
    portENTER_CRITICAL(&g_linkMux);
    done = g_txDoneFlag;
    ok   = g_txAckSuccess;
    pong = g_pongReceived;
    portEXIT_CRITICAL(&g_linkMux);
    if (pong) {
      outGotPong = true;
      return true;
    }
    if (!g_isBroadcastPeer && done && ok) {
      hwAckOk = true;
    }
    delay(2);
  }
  return hwAckOk;
}

// Quet kenh 1..13 de tim dung kenh Wi-Fi ma Gateway ESP32-S3 dang hoat dong
static bool runAutoChannelHunt() {
  Serial.println(F("[ESP-NOW] Dang quet kenh Wi-Fi (1..13) tim Gateway ESP32-S3..."));
  g_lastHuntMs = millis();

  AquaSensorPacket ping = {};
  ping.msgType   = AQUA_MSG_PING;
  ping.nodeId    = SENSOR_NODE_ID;
  ping.uptimeSec = millis() / 1000UL;

  for (uint8_t ch = C6_CHANNEL_MIN; ch <= C6_CHANNEL_MAX; ch++) {
    esp_task_wdt_reset();
    if (!setRadioChannel(ch)) continue;

    ping.channel = ch;
    ping.seq     = ++g_seq;
    aquaSignPacket(ping);

    portENTER_CRITICAL(&g_linkMux);
    g_pongReceived    = false;
    g_pongChannel     = 0;
    g_expectedPongSeq = ping.seq;
    portEXIT_CRITICAL(&g_linkMux);

    if (!sendPacketRaw(ping)) continue;

    uint32_t t0 = millis();
    bool ackHit = false;
    bool pongHit = false;
    while ((millis() - t0) < C6_HUNT_DWELL_MS) {
      bool done = false, ok = false, pong = false;
      portENTER_CRITICAL(&g_linkMux);
      done = g_txDoneFlag;
      ok   = g_txAckSuccess;
      pong = g_pongReceived;
      portEXIT_CRITICAL(&g_linkMux);

      if (pong) {
        pongHit = true;
        break;
      }
      if (!g_isBroadcastPeer && done && ok) {
        ackHit = true;
        // Cho them toi da 15ms xem co PONG ve khong
        if ((millis() - t0) > 15) break;
      }
      delay(3);
    }

    if (pongHit || ackHit) {
      uint8_t confirmedCh = 0;
      portENTER_CRITICAL(&g_linkMux);
      confirmedCh = g_pongChannel;
      portEXIT_CRITICAL(&g_linkMux);

      uint8_t lockedCh = (pongHit && confirmedCh >= C6_CHANNEL_MIN && confirmedCh <= C6_CHANNEL_MAX)
                           ? confirmedCh
                           : ch;
      if (lockedCh != g_currentChannel) {
        setRadioChannel(lockedCh);
      }
      storageC6SaveChannel(lockedCh);
      g_consecutiveFails = 0;
      Serial.printf("[ESP-NOW] DA TIM THAY Gateway ESP32-S3 tai kenh %u (%s)! Da luu NVS.\n",
                    lockedCh, pongHit ? "PONG" : "HW-ACK");
      return true;
    }
  }

  Serial.println(F("[ESP-NOW] Chua thay ESP32-S3 tren kenh 1..13 (S3 dang tat hoac sai MAC?)."));
  setRadioChannel(storageC6LoadChannel());
  return false;
}

static bool initEspNowC6() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.disconnect(false, false); // wifioff=false: GIU radio Wi-Fi bat!
  delay(80);
  esp_wifi_set_ps(WIFI_PS_NONE);

  g_isBroadcastPeer = isBroadcastMac(GATEWAY_S3_MAC);
  g_currentChannel  = storageC6LoadChannel();
  setRadioChannel(g_currentChannel);

  if (esp_now_init() != ESP_OK) {
    Serial.println(F("[ESP-NOW] LOI esp_now_init()!"));
    return false;
  }

  esp_now_register_send_cb(onEspNowSend);
  esp_now_register_recv_cb(onEspNowRecv);

  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, GATEWAY_S3_MAC, 6);
  peer.channel = 0; // 0 = luon truyen theo kenh radio hien tai (ho tro Auto Channel Hunt)
  peer.encrypt = false;

  if (esp_now_add_peer(&peer) != ESP_OK) {
    Serial.println(F("[ESP-NOW] LOI esp_now_add_peer()!"));
    return false;
  }

  Serial.printf("[ESP-NOW] Khoi tao OK | Node C6 MAC: %s | Kenh khoi dau: %u | Mode: %s\n",
                WiFi.macAddress().c_str(),
                g_currentChannel,
                g_isBroadcastPeer ? "BROADCAST (test nhanh)" : "UNICAST (co ACK)");
  return true;
}

static void initWatchdogC6() {
  esp_task_wdt_config_t cfg = {
    .timeout_ms     = (uint32_t)(C6_WDT_TIMEOUT_SEC * 1000U),
    .idle_core_mask = 0,
    .trigger_panic  = true
  };
  // Arduino-ESP32 Core 3.x da khoi tao san TWDT -> goi reconfigure truoc de khong in loi E (...)
  if (esp_task_wdt_reconfigure(&cfg) == ESP_ERR_INVALID_STATE) {
    esp_task_wdt_init(&cfg);
  }
  if (esp_task_wdt_status(NULL) != ESP_OK) {
    esp_task_wdt_add(NULL);
  }
}

static void printStatusC6() {
  Serial.println(F("\n================ NODE CAM BIEN ESP32-C6 ================"));
  Serial.printf("  Node ID / MAC : #%u | %s\n", SENSOR_NODE_ID, WiFi.macAddress().c_str());
  Serial.printf("  Che do        : %s (Fault=%s)\n",
                SIMULATION_MODE_C6 ? "MO PHONG (SIM)" : "CAM BIEN THAT",
                sensorsC6SimFaultName(sensorsC6GetSimFault()));
  Serial.printf("  ESP-NOW       : Ch=%u | TX_OK=%lu | TX_FAIL=%lu | Seq=%u\n",
                g_currentChannel,
                (unsigned long)g_txOkCount,
                (unsigned long)g_txFailCount,
                g_seq);
  Serial.printf("  Nhiet do      : %.2f C (Valid=%d%s%s)\n",
                g_data.tempC, g_data.tempValid,
                g_data.tempValid ? "" : ", ",
                g_data.tempValid ? "" : sensorsC6GetTempDiag());
  Serial.printf("  Do pH         : %.2f (V_cb=%.3fV, div=%.2f, Valid=%d)\n",
                g_data.ph, g_data.phVolts, g_cal.divRatio, g_data.phValid);
  Serial.printf("  Do duc        : %.1f NTU (V_cb=%.3fV, div=%.2f, Valid=%d)\n",
                g_data.turbidityNtu, g_data.turbVolts, g_cal.divRatio, g_data.turbValid);
  Serial.printf("  Muc nuoc      : %u%% (%.2fcm, %.3fV, Valid=%d)\n",
                g_data.waterLevelPct, g_data.waterLevelCm, g_data.wlVolts, g_data.wlValid);
  Serial.printf("  Bon du phong  : %u%% (%.3fV, Valid=%d)\n",
                g_data.reserveWlPct, g_data.reserveWlVolts, g_data.reserveWlValid);
  Serial.println(F("========================================================"));
}

static void printCalC6() {
  Serial.println(F("\n--- HE SO HIEU CHUAN ESP32-C6 (NVS: aqua_cal) ---"));
  Serial.printf("  phV7         : %.4f V (tai pH 6.86)\n", g_cal.phV7);
  Serial.printf("  phSlope      : %.4f V/pH (tai 25C)\n", g_cal.phSlope);
  Serial.printf("  turbClearV   : %.4f V (nuoc trong 0 NTU)\n", g_cal.turbClearV);
  Serial.printf("  turbScale    : %.2f NTU/V\n", g_cal.turbScale);
  Serial.printf("  wlVoltMin    : %.3f V (be chinh kho 0%%)\n", g_cal.wlVoltMin);
  Serial.printf("  wlVoltMax    : %.3f V (be chinh ngap 40mm 100%%)\n", g_cal.wlVoltMax);
  Serial.printf("  resWlVoltMin : %.3f V (bon DP kho 0%%)\n", g_cal.resWlVoltMin);
  Serial.printf("  resWlVoltMax : %.3f V (bon DP ngap 40mm 100%%)\n", g_cal.resWlVoltMax);
  Serial.printf("  divRatio     : %.3f (pH & Do duc)\n", g_cal.divRatio);
  Serial.println(F("--------------------------------------------------"));
}

static void resetCalDefaultsC6() {
  g_cal.phV7         = C6_DEFAULT_PH_V7;
  g_cal.phSlope      = C6_DEFAULT_PH_SLOPE;
  g_cal.turbClearV   = C6_DEFAULT_TURB_CLEAR_V;
  g_cal.turbScale    = C6_DEFAULT_TURB_SCALE;
  g_cal.wlVoltMin    = C6_DEFAULT_WL_VMIN;
  g_cal.wlVoltMax    = C6_DEFAULT_WL_VMAX;
  g_cal.resWlVoltMin = C6_DEFAULT_RES_WL_VMIN;
  g_cal.resWlVoltMax = C6_DEFAULT_RES_WL_VMAX;
  g_cal.divRatio     = C6_DEFAULT_DIV_RATIO;
}

static void printHelpC6() {
  Serial.println(F("\n--- SERIAL CLI (NODE CAM BIEN ESP32-C6) ---"));
  Serial.println(F("  status          : Xem trang thai cam bien & thong ke ESP-NOW"));
  Serial.println(F("  scan            : Quet kenh 1..13 tim Gateway ESP32-S3 ngay"));
  Serial.println(F("  ch <1..13>      : Dat thu cong kenh Wi-Fi & luu NVS"));
  Serial.println(F("  mac             : In dia chi MAC cua ESP32-C6"));
  Serial.println(F("  cal             : Xem he so hieu chuan hien tai"));
  Serial.println(F("  p7 | p4 | p9    : Hieu chuan pH (6.86, 4.01, 9.18 - bu nhiet)"));
  Serial.println(F("  tc | td [ntu]   : Hieu chuan Do duc (0 NTU va mau chuan vd: td 100)"));
  Serial.println(F("  we | wf         : Hieu chuan Muc nuoc be chinh (0% kho / 100% ngap 40mm)"));
  Serial.println(F("  re | rf         : Hieu chuan Muc nuoc bon du phong (0% kho / 100% ngap 40mm)"));
  Serial.println(F("  div <ti_so>     : Cap nhat ti so chia ap (mac dinh 2.0)"));
  Serial.println(F("  save | reset    : Luu he so vao NVS / Khoi phuc mac dinh (RAM)"));
  Serial.println(F("  sim <loai>      : Tiem loi (temp_hi, temp_lo, ph_lo, ph_hi, turb, wl_lo, wl_hi, res_lo, clear)"));
  Serial.println(F("  reboot          : Khoi dong lai ESP32-C6"));
}

static bool handleCalibrationCliC6(const String& line) {
  if (line == "cal") {
    printCalC6();
    return true;
  }
  if (line == "save") {
    if (storageC6SaveCalibration(g_cal)) {
      Serial.println(F("[NVS] Da luu thanh cong he so hieu chuan vao Flash ('aqua_cal')!"));
    } else {
      Serial.println(F("[NVS] Luu he so that bai!"));
    }
    return true;
  }
  if (line == "reset") {
    resetCalDefaultsC6();
    Serial.println(F("[RESET] Da khoi phuc he so mac dinh trong RAM. Go 'save' de luu vao Flash."));
    return true;
  }

  bool isSensorCalCmd = (line == "p7" || line == "p4" || line == "p9" ||
                         line == "tc" || line == "td" || line.startsWith("td ") ||
                         line == "we" || line == "wf" || line == "re" || line == "rf");
  if (!isSensorCalCmd) return false;

#if SIMULATION_MODE_C6
  Serial.println(F("[CAL] Dang o SIMULATION_MODE_C6 = 1 -> Hay dat = 0 trong config_c6.h de hieu chuan cam bien that!"));
  return true;
#else
  esp_task_wdt_reset();
  if (line == "p7") {
    Serial.println(F("[pH] Dang lay mau dung dich 6.86..."));
    g_cal.phV7 = sensorsC6SamplePhVolts(g_cal.divRatio);
    Serial.printf("[pH] Da ghi nhan phV7 = %.4f V. Go 'save' khi hoan tat.\n", g_cal.phV7);
  } else if (line == "p4" || line == "p9") {
    float refPh = (line == "p4") ? 4.01f : 9.18f;
    Serial.printf("[pH] Dang lay mau dung dich %.2f va do nhiet do bu Nernst...\n", refPh);
    float tempC = 25.0f;
    if (!sensorsC6ReadTempBlocking(tempC)) {
      tempC = 25.0f;
      Serial.printf("[CANH BAO] DS18B20 loi (%s), tam dung 25.00 C de bu Nernst!\n",
                    sensorsC6GetTempDiag());
    }
    esp_task_wdt_reset();
    float v = sensorsC6SamplePhVolts(g_cal.divRatio);
    float nernstFactor = (tempC + 273.15f) / 298.15f;
    float slopeAtT = (v - g_cal.phV7) / (refPh - 6.86f);
    if (fabsf(slopeAtT) < 0.02f) {
      Serial.println(F("[LOI] Chenh lech dien ap qua nho! Kiem tra dau do pH va dung dich."));
    } else {
      g_cal.phSlope = slopeAtT / nernstFactor;
      Serial.printf("[pH] V=%.4f V @ %.2f C => phSlope(25C) = %.4f V/pH\n", v, tempC, g_cal.phSlope);
    }
  } else if (line == "tc") {
    Serial.println(F("[TURB] Dang lay mau nuoc trong 0 NTU..."));
    g_cal.turbClearV = sensorsC6SampleTurbVolts(g_cal.divRatio);
    Serial.printf("[TURB] Da ghi nhan turbClearV = %.4f V\n", g_cal.turbClearV);
  } else if (line == "td" || line.startsWith("td ")) {
    float refNtu = 100.0f;
    int sp = line.indexOf(' ');
    if (sp > 0) {
      float parsed = line.substring(sp + 1).toFloat();
      if (parsed > 1.0f) refNtu = parsed;
    }
    Serial.printf("[TURB] Dang lay mau nuoc duc tham chieu %.1f NTU...\n", refNtu);
    float v = sensorsC6SampleTurbVolts(g_cal.divRatio);
    float drop = g_cal.turbClearV - v;
    if (drop < 0.05f) {
      Serial.printf("[LOI] Dien ap V=%.4f V khong giam du so voi nuoc trong (%.4f V)!\n",
                    v, g_cal.turbClearV);
    } else {
      g_cal.turbScale = refNtu / drop;
      Serial.printf("[TURB] V=%.4f V => turbScale = %.2f NTU/V\n", v, g_cal.turbScale);
    }
  } else if (line == "we") {
    Serial.println(F("[WL] Dang lay mau cam bien muc nuoc do o trang thai KHO (0%)..."));
    g_cal.wlVoltMin = sensorsC6SampleWlVolts();
    Serial.printf("[WL] Da ghi nhan wlVoltMin = %.3f V (0%%)\n", g_cal.wlVoltMin);
  } else if (line == "wf") {
    Serial.println(F("[WL] Dang lay mau cam bien muc nuoc do o trang thai NGAP DAY 40mm (100%)..."));
    float v = sensorsC6SampleWlVolts();
    if ((v - g_cal.wlVoltMin) < 0.15f) {
      Serial.printf("[LOI] Dien ap ngap (%.3f V) khong cao hon du so voi luc kho (%.3f V)!\n",
                    v, g_cal.wlVoltMin);
    } else {
      g_cal.wlVoltMax = v;
      Serial.printf("[WL] Da ghi nhan wlVoltMax = %.3f V (100%%)\n", g_cal.wlVoltMax);
    }
  } else if (line == "re") {
    Serial.println(F("[RES] Dang lay mau cam bien bon du phong o trang thai KHO (0%)..."));
    g_cal.resWlVoltMin = sensorsC6SampleResWlVolts();
    Serial.printf("[RES] Da ghi nhan resWlVoltMin = %.3f V (0%%)\n", g_cal.resWlVoltMin);
  } else if (line == "rf") {
    Serial.println(F("[RES] Dang lay mau cam bien bon du phong o trang thai NGAP DAY 40mm (100%)..."));
    float v = sensorsC6SampleResWlVolts();
    if ((v - g_cal.resWlVoltMin) < 0.15f) {
      Serial.printf("[LOI] Dien ap ngap (%.3f V) khong cao hon du so voi luc kho (%.3f V)!\n",
                    v, g_cal.resWlVoltMin);
    } else {
      g_cal.resWlVoltMax = v;
      Serial.printf("[RES] Da ghi nhan resWlVoltMax = %.3f V (100%%)\n", g_cal.resWlVoltMax);
    }
  }
  esp_task_wdt_reset();
  return true;
#endif
}

static void processCliC6() {
  static char buf[80];
  static size_t len = 0;

  bool ready = false;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r' || c == '\n') {
      if (len > 0) { buf[len] = '\0'; len = 0; ready = true; break; }
    } else if (len < sizeof(buf) - 1) {
      buf[len++] = c;
    }
  }
  if (!ready) return;

  String line(buf);
  line.trim();
  if (handleCalibrationCliC6(line)) {
    return;
  }
  if (line == "help" || line == "?") {
    printHelpC6();
  } else if (line == "status") {
    printStatusC6();
  } else if (line == "scan") {
    runAutoChannelHunt();
  } else if (line == "mac") {
    Serial.printf("[C6] STA MAC: %s\n", WiFi.macAddress().c_str());
  } else if (line.startsWith("ch ")) {
    int ch = line.substring(3).toInt();
    if (ch >= C6_CHANNEL_MIN && ch <= C6_CHANNEL_MAX) {
      setRadioChannel((uint8_t)ch);
      storageC6SaveChannel((uint8_t)ch);
      Serial.printf("[C6] Da chuyen sang kenh %d & luu NVS.\n", ch);
    } else {
      Serial.println(F("[C6] Kenh phai nam trong 1..13."));
    }
  } else if (line.startsWith("div ")) {
    float r = line.substring(4).toFloat();
    if (r >= 0.5f && r <= 5.0f) {
      g_cal.divRatio = r;
      storageC6SaveCalibration(g_cal);
      Serial.printf("[C6] Da luu divRatio = %.2f vao NVS.\n", r);
    } else {
      Serial.println(F("[C6] Ti so chia ap phai nam trong 0.5 .. 5.0"));
    }
  } else if (line.startsWith("sim ")) {
#if !SIMULATION_MODE_C6
    Serial.println(F("[C6] Can dat SIMULATION_MODE_C6 = 1 trong config_c6.h de dung lenh 'sim'."));
#else
    String sub = line.substring(4);
    sub.trim();
    if (sub == "clear" || sub == "none") sensorsC6SetSimFault(C6_SIM_NONE);
    else if (sub == "temp_hi")           sensorsC6SetSimFault(C6_SIM_TEMP_HIGH);
    else if (sub == "temp_lo")           sensorsC6SetSimFault(C6_SIM_TEMP_LOW);
    else if (sub == "ph_lo")             sensorsC6SetSimFault(C6_SIM_PH_LOW);
    else if (sub == "ph_hi")             sensorsC6SetSimFault(C6_SIM_PH_HIGH);
    else if (sub == "turb")              sensorsC6SetSimFault(C6_SIM_TURB_HIGH);
    else if (sub == "wl_lo")             sensorsC6SetSimFault(C6_SIM_WL_LOW);
    else if (sub == "wl_hi")             sensorsC6SetSimFault(C6_SIM_WL_HIGH);
    else if (sub == "res_lo")            sensorsC6SetSimFault(C6_SIM_RES_LOW);
    else { Serial.println(F("[C6] Loai loi khong hop le.")); return; }
    Serial.printf("[C6-SIM] Fault -> %s\n", sensorsC6SimFaultName(sensorsC6GetSimFault()));
#endif
  } else if (line == "reboot") {
    ESP.restart();
  } else {
    Serial.println(F("[C6] Lenh khong hop le. Go 'help' de xem danh sach."));
  }
}

void setup() {
  Serial.begin(115200);
  delay(1200);
  Serial.println(F("\n========================================================"));
  Serial.println(F("  NHOM 5 - NODE CAM BIEN ESP32-C6 (ESP-NOW TRANSMITTER)"));
  Serial.println(F("========================================================"));

  if (PIN_C6_STATUS_LED >= 0) {
    pinMode(PIN_C6_STATUS_LED, OUTPUT);
    digitalWrite(PIN_C6_STATUS_LED, LOW);
  }

  storageC6LoadCalibration(g_cal);
  sensorsC6Init();
  initWatchdogC6();

  if (initEspNowC6()) {
    // Quet nhanh luc khoi dong de bat ngay dung kenh cua ESP32-S3
    runAutoChannelHunt();
  }
  printHelpC6();
}

void loop() {
  esp_task_wdt_reset();
  processCliC6();

  uint32_t nowMs = millis();
  if (g_lastTxMs != 0 && (nowMs - g_lastTxMs) < C6_TX_INTERVAL_MS) {
    delay(15);
    return;
  }
  g_lastTxMs = nowMs;

  // 1. Doc & loc 5 cam bien
  sensorsC6Update(g_cal, g_data);

  // 2. Dong goi AquaSensorPacket + ky CRC-16
  AquaSensorPacket pkt = {};
  pkt.msgType       = AQUA_MSG_DATA;
  pkt.nodeId        = SENSOR_NODE_ID;
  pkt.channel       = g_currentChannel;
  pkt.seq           = ++g_seq;
  pkt.tempC         = g_data.tempC;
  pkt.ph            = g_data.ph;
  pkt.turbidityNtu  = g_data.turbidityNtu;
  pkt.waterLevelCm  = g_data.waterLevelCm;
  pkt.waterLevelPct = g_data.waterLevelPct;
  pkt.validMask     = (g_data.tempValid      ? AQUA_VALID_TEMP    : 0) |
                      (g_data.phValid        ? AQUA_VALID_PH      : 0) |
                      (g_data.turbValid      ? AQUA_VALID_TURB    : 0) |
                      (g_data.wlValid        ? AQUA_VALID_WL      : 0) |
                      (g_data.reserveWlValid ? AQUA_VALID_RESERVE : 0);
  pkt.flags          = SIMULATION_MODE_C6 ? AQUA_FLAG_SIMULATION : 0;
  pkt.reserveWlPct   = g_data.reserveWlPct;
  pkt.phVolts        = g_data.phVolts;
  pkt.turbVolts      = g_data.turbVolts;
  pkt.wlVolts        = g_data.wlVolts;
  pkt.reserveWlVolts = g_data.reserveWlVolts;
  pkt.uptimeSec      = nowMs / 1000UL;
  aquaSignPacket(pkt);

  // 3. Gui ESP-NOW va cho PONG keepalive tu ESP32-S3 (hoat dong ca voi Broadcast lan Unicast!)
  portENTER_CRITICAL(&g_linkMux);
  g_pongReceived    = false;
  g_pongChannel     = 0;
  g_expectedPongSeq = pkt.seq;
  portEXIT_CRITICAL(&g_linkMux);

  bool queued  = sendPacketRaw(pkt);
  bool gotPong = false;
  bool linkOk  = queued && waitPongOrAck(80, gotPong);

  if (linkOk) {
    g_txOkCount++;
    g_consecutiveFails = 0;
    if (gotPong) {
      uint8_t confirmedCh = 0;
      portENTER_CRITICAL(&g_linkMux);
      confirmedCh = g_pongChannel;
      portEXIT_CRITICAL(&g_linkMux);
      if (confirmedCh >= C6_CHANNEL_MIN && confirmedCh <= C6_CHANNEL_MAX &&
          confirmedCh != g_currentChannel) {
        if (setRadioChannel(confirmedCh)) {
          storageC6SaveChannel(confirmedCh);
          Serial.printf("[ESP-NOW] Dong bo kenh theo PONG -> Ch=%u.\n", confirmedCh);
        }
      }
    }
    if (PIN_C6_STATUS_LED >= 0) digitalWrite(PIN_C6_STATUS_LED, HIGH);
  } else {
    g_txFailCount++;
    if (g_consecutiveFails < 255) g_consecutiveFails++;
    if (PIN_C6_STATUS_LED >= 0) digitalWrite(PIN_C6_STATUS_LED, LOW);
  }

  // In log ngan gon moi 2 goi hoac khi mat PONG/ACK de quan sat bien thien cam bien nhanh
  if (!linkOk || (g_seq % 2 == 0)) {
    Serial.printf("[TX #%u | Ch%u] %s | T=%.2f(%d) pH=%.2f(%d) NTU=%.1f(%d) WL=%u%%(%d) DP=%u%%(%d)\n",
                  pkt.seq, g_currentChannel,
                  gotPong ? "OK(PONG)" : (linkOk ? "OK(ACK)" : "NO_PONG"),
                  pkt.tempC, g_data.tempValid,
                  pkt.ph, g_data.phValid,
                  pkt.turbidityNtu, g_data.turbValid,
                  pkt.waterLevelPct, g_data.wlValid,
                  pkt.reserveWlPct, g_data.reserveWlValid);
  }

  // 4. Mat PONG/ACK >= 3 lan lien tiep -> tu dong quet lai kenh 1..13 bat dung kenh Router cua ESP32-S3
  if (g_consecutiveFails >= C6_FAILS_BEFORE_HUNT &&
      (nowMs - g_lastHuntMs) >= C6_HUNT_COOLDOWN_MS) {
    runAutoChannelHunt();
  }
}
