#include "espnow_rx.h"
#include "config.h"
#include "espnow_protocol.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_idf_version.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <string.h>

static portMUX_TYPE g_rxMux = portMUX_INITIALIZER_UNLOCKED;

static bool             g_initialized   = false;
static bool             g_hasDataPacket = false;
static AquaSensorPacket g_latestData    = {};
static uint32_t         g_lastDataMs    = 0;
static int8_t           g_lastRssi      = 0;
static uint32_t         g_rxOkCount     = 0;
static uint32_t         g_crcErrCount   = 0;
static uint32_t         g_lostPackets   = 0;
static uint16_t         g_prevSeq       = 0;
static uint8_t          g_lastSenderMac[6] = {0};

static volatile bool    g_pendingPong   = false;
static volatile bool    g_pongFromPing  = false;
static uint8_t          g_pongMac[6]    = {0};
static uint16_t         g_pongSeq       = 0;
static uint8_t          g_pongNodeId    = 1;

static bool             g_prevOnlineLog = false;

static void ensurePeerRegistered(const uint8_t mac[6]) {
  if (esp_now_is_peer_exist(mac)) return;
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, mac, 6);
  peer.channel = 0; // Luon gui theo kenh Wi-Fi hien tai cua S3
  peer.encrypt = false;
  esp_now_add_peer(&peer);
}

#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
static void onEspNowRecv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  const uint8_t* srcMac = (info != nullptr) ? info->src_addr : nullptr;
  int8_t rssi = (info != nullptr && info->rx_ctrl != nullptr) ? (int8_t)info->rx_ctrl->rssi : 0;
#else
static void onEspNowRecv(const uint8_t* srcMac, const uint8_t* data, int len) {
  int8_t rssi = 0;
#endif
  if (data == nullptr || len != (int)sizeof(AquaSensorPacket)) {
    return;
  }

  AquaSensorPacket pkt = {};
  memcpy(&pkt, data, sizeof(pkt));
  if (!aquaVerifyPacket(pkt)) {
    portENTER_CRITICAL(&g_rxMux);
    g_crcErrCount++;
    portEXIT_CRITICAL(&g_rxMux);
    return;
  }

  uint32_t nowMs = millis();
  portENTER_CRITICAL(&g_rxMux);
  if (srcMac != nullptr) {
    memcpy(g_lastSenderMac, srcMac, 6);
  }
  g_lastRssi = rssi;

  if (pkt.msgType == AQUA_MSG_DATA) {
    if (g_hasDataPacket) {
      bool nodeRebooted = (pkt.uptimeSec + 2UL < g_latestData.uptimeSec);
      if (!nodeRebooted) {
        uint16_t diff = (uint16_t)(pkt.seq - g_prevSeq);
        if (diff > 1 && diff < 1000) {
          g_lostPackets += (uint32_t)(diff - 1);
        }
      }
    }
    g_latestData    = pkt;
    g_prevSeq       = pkt.seq;
    g_lastDataMs    = nowMs;
    g_hasDataPacket = true;
    g_rxOkCount++;
    // Luon tra PONG keepalive de C6 biet kenh Wi-Fi hien tai cua S3 (chay ca o che do Broadcast)
    if (srcMac != nullptr) {
      memcpy(g_pongMac, srcMac, 6);
      g_pongSeq      = pkt.seq;
      g_pongNodeId   = pkt.nodeId;
      g_pongFromPing = false;
      g_pendingPong  = true;
    }
  } else if (pkt.msgType == AQUA_MSG_PING && srcMac != nullptr) {
    memcpy(g_pongMac, srcMac, 6);
    g_pongSeq      = pkt.seq;
    g_pongNodeId   = pkt.nodeId;
    g_pongFromPing = true;
    g_pendingPong  = true;
  }
  portEXIT_CRITICAL(&g_rxMux);
}

void espnowRxPrintMyMac() {
  uint8_t mac[6] = {0};
  WiFi.macAddress(mac);
  Serial.printf("[ESP-NOW] STA MAC cua ESP32-S3: %02X:%02X:%02X:%02X:%02X:%02X\n",
                mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  Serial.printf("[ESP-NOW] Copy vao config_c6.h -> GATEWAY_S3_MAC[6] = {0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X};\n",
                mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
}

bool espnowRxInit() {
  if (WiFi.getMode() != WIFI_STA) {
    WiFi.mode(WIFI_STA);
  }
  WiFi.setSleep(false);
  esp_wifi_set_ps(WIFI_PS_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println(F("[ESP-NOW] LOI esp_now_init() tren ESP32-S3!"));
    g_initialized = false;
    return false;
  }

  esp_now_register_recv_cb(onEspNowRecv);
  g_initialized = true;

  Serial.println(F("[ESP-NOW] Che do THU du lieu tu Node ESP32-C6 DA BAT."));
  espnowRxPrintMyMac();
  return true;
}

void espnowRxPoll() {
  if (!g_initialized) return;

  // 1. Tra loi PONG ngoai callback Wi-Fi/ISR de ho tro Auto Channel Hunt & Keepalive cua ESP32-C6
  bool needPong = false;
  bool fromPing = false;
  uint8_t targetMac[6] = {0};
  uint16_t pingSeq = 0;
  uint8_t nodeId = 1;

  portENTER_CRITICAL(&g_rxMux);
  if (g_pendingPong) {
    needPong = true;
    fromPing = g_pongFromPing;
    memcpy(targetMac, g_pongMac, 6);
    pingSeq = g_pongSeq;
    nodeId  = g_pongNodeId;
    g_pendingPong = false;
  }
  portEXIT_CRITICAL(&g_rxMux);

  if (needPong) {
    ensurePeerRegistered(targetMac);
    uint8_t ch = (uint8_t)WiFi.channel();
    if (ch < 1 || ch > 13) ch = 1;
    AquaSensorPacket pong = {};
    pong.msgType   = AQUA_MSG_PONG;
    pong.nodeId    = nodeId;
    pong.channel   = ch;
    pong.seq       = pingSeq;
    pong.uptimeSec = millis() / 1000UL;
    aquaSignPacket(pong);
    esp_now_send(targetMac, reinterpret_cast<const uint8_t*>(&pong), sizeof(pong));
    if (fromPing) {
      Serial.printf("[ESP-NOW] Nhan PING tu Node #%u -> Tra PONG (Ch=%u)\n",
                    nodeId, pong.channel);
    }
  }

  // 2. Ghi log chuyen trang thai ket noi Online <-> Offline (Link-Loss)
  bool online = espnowRxIsOnline();
  if (online && !g_prevOnlineLog) {
    EspNowRxStats st = {};
    espnowRxGetStats(st);
    Serial.printf("[ESP-NOW] DA KET NOI Node C6 #%u (Ch=%u, RSSI=%d dBm, %s)\n",
                  st.nodeId, st.wifiChannel, st.lastRssi,
                  st.nodeSimulation ? "SIM" : "REAL");
  } else if (!online && g_prevOnlineLog) {
    Serial.printf("[ESP-NOW] MAT KET NOI Node C6 (>%lus) -> Kich hoat Link-Loss Fail-safe!\n",
                  (unsigned long)(ESPNOW_LINK_TIMEOUT_MS / 1000UL));
  }
  g_prevOnlineLog = online;
}

bool espnowRxIsOnline() {
  if (!g_initialized) return false;
  bool hasData = false;
  uint32_t lastMs = 0;
  portENTER_CRITICAL(&g_rxMux);
  hasData = g_hasDataPacket;
  lastMs  = g_lastDataMs;
  portEXIT_CRITICAL(&g_rxMux);

  if (!hasData) return false;
  return ((millis() - lastMs) <= ESPNOW_LINK_TIMEOUT_MS);
}

void espnowRxPopulateReading(SensorReading& outReading) {
  bool online = espnowRxIsOnline();
  if (!online) {
    // Link-Loss Fail-safe: danh dau mat toan bo cam bien de controller.cpp khoa Bom cap & Bom xa o AUTO
    outReading.tempValid      = false;
    outReading.phValid        = false;
    outReading.turbValid      = false;
    outReading.wlValid        = false;
    outReading.reserveWlValid = false;
    return;
  }

  AquaSensorPacket pkt = {};
  portENTER_CRITICAL(&g_rxMux);
  pkt = g_latestData;
  portEXIT_CRITICAL(&g_rxMux);

  outReading.tempC          = pkt.tempC;
  outReading.ph             = pkt.ph;
  outReading.turbidityNtu   = pkt.turbidityNtu;
  outReading.waterLevelCm   = pkt.waterLevelCm;
  outReading.waterLevelPct  = (int)pkt.waterLevelPct;
  outReading.reserveWlPct   = (int)pkt.reserveWlPct;
  outReading.phVolts        = pkt.phVolts;
  outReading.turbVolts      = pkt.turbVolts;
  outReading.wlVolts        = pkt.wlVolts;
  outReading.reserveWlVolts = pkt.reserveWlVolts;

  outReading.tempValid      = (pkt.validMask & AQUA_VALID_TEMP)    != 0;
  outReading.phValid        = (pkt.validMask & AQUA_VALID_PH)      != 0;
  outReading.turbValid      = (pkt.validMask & AQUA_VALID_TURB)    != 0;
  outReading.wlValid        = (pkt.validMask & AQUA_VALID_WL)      != 0;
  outReading.reserveWlValid = (pkt.validMask & AQUA_VALID_RESERVE) != 0;
}

void espnowRxGetStats(EspNowRxStats& outStats) {
  memset(&outStats, 0, sizeof(outStats));
  uint32_t nowMs = millis();

  portENTER_CRITICAL(&g_rxMux);
  bool hasData          = g_hasDataPacket;
  uint32_t lastMs       = g_lastDataMs;
  outStats.nodeId       = g_latestData.nodeId;
  outStats.nodeSimulation = (g_latestData.flags & AQUA_FLAG_SIMULATION) != 0;
  outStats.lastSeq      = g_latestData.seq;
  outStats.lastRssi     = g_lastRssi;
  outStats.rxOkCount    = g_rxOkCount;
  outStats.crcErrCount  = g_crcErrCount;
  outStats.lostPackets  = g_lostPackets;
  outStats.nodeUptimeSec = g_latestData.uptimeSec;
  memcpy(outStats.senderMac, g_lastSenderMac, 6);
  portEXIT_CRITICAL(&g_rxMux);

  outStats.wifiChannel = (uint8_t)WiFi.channel();
  outStats.lastRxAgeMs = hasData ? (nowMs - lastMs) : 0xFFFFFFFFUL;
  outStats.online      = hasData && (outStats.lastRxAgeMs <= ESPNOW_LINK_TIMEOUT_MS);
}

void espnowRxPrintStats() {
  EspNowRxStats st = {};
  espnowRxGetStats(st);
  Serial.println(F("\n--------------- THONG KE ESP-NOW (ESP32-S3) ---------------"));
  Serial.printf("  Trang thai    : %s | Kenh Wi-Fi S3: %u\n",
                st.online ? "ONLINE" : "MAT KET NOI", st.wifiChannel);
  Serial.printf("  Node C6       : #%u (%02X:%02X:%02X:%02X:%02X:%02X) | %s | Uptime=%lus\n",
                st.nodeId,
                st.senderMac[0], st.senderMac[1], st.senderMac[2],
                st.senderMac[3], st.senderMac[4], st.senderMac[5],
                st.nodeSimulation ? "MO PHONG" : "CAM BIEN THAT",
                (unsigned long)st.nodeUptimeSec);
  Serial.printf("  Goi tin       : RX_OK=%lu | CRC_ERR=%lu | LOST=%lu | LastSeq=%u\n",
                (unsigned long)st.rxOkCount,
                (unsigned long)st.crcErrCount,
                (unsigned long)st.lostPackets,
                st.lastSeq);
  if (st.lastRxAgeMs != 0xFFFFFFFFUL) {
    Serial.printf("  Tin hieu      : RSSI=%d dBm | Lan nhan cuoi: %lums truoc\n",
                  st.lastRssi, (unsigned long)st.lastRxAgeMs);
  }
  Serial.println(F("-----------------------------------------------------------"));
}
