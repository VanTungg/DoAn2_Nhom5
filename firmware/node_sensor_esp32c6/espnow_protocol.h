#pragma once

#include <stddef.h>
#include <stdint.h>

// =====================================================================
// GIAO THUC ESP-NOW NHI PHAN DUNG CHUNG: NODE ESP32-C6 <-> GATEWAY ESP32-S3
// Luu y: Giu dong bo 2 ban giong nhau tai:
//   - firmware/node_sensor_esp32c6/espnow_protocol.h
//   - firmware/aquaculture_esp32s3/espnow_protocol.h
// =====================================================================

static constexpr uint16_t AQUA_PKT_MAGIC   = 0xA55A;
static constexpr uint8_t  AQUA_PKT_VERSION = 2;

enum AquaMsgType : uint8_t {
  AQUA_MSG_DATA = 1, // ESP32-C6 -> ESP32-S3: Du lieu 5 cam bien da loc
  AQUA_MSG_PING = 2, // ESP32-C6 -> ESP32-S3: Do kenh Wi-Fi (Auto Channel Hunt)
  AQUA_MSG_PONG = 3  // ESP32-S3 -> ESP32-C6: Xac nhan kenh & trang thai S3
};

// Bitmask danh dau cam bien hop le trong validMask
static constexpr uint8_t AQUA_VALID_TEMP    = (1U << 0);
static constexpr uint8_t AQUA_VALID_PH      = (1U << 1);
static constexpr uint8_t AQUA_VALID_TURB    = (1U << 2);
static constexpr uint8_t AQUA_VALID_WL      = (1U << 3);
static constexpr uint8_t AQUA_VALID_RESERVE = (1U << 4);

// Bitmask co bo sung trong flags
static constexpr uint8_t AQUA_FLAG_SIMULATION = (1U << 0);

#pragma pack(push, 1)
struct AquaSensorPacket {
  uint16_t magic;          // AQUA_PKT_MAGIC (0xA55A)
  uint8_t  version;        // AQUA_PKT_VERSION (2)
  uint8_t  msgType;        // AquaMsgType (DATA / PING / PONG)
  uint8_t  nodeId;         // ID be ca (mac dinh 1; de mo rong 2, 3...)
  uint8_t  channel;        // Kenh Wi-Fi hien tai (1..13)
  uint16_t seq;            // So thu tu goi tin tang dan
  float    tempC;          // Nhiet do nuoc (C) - da loc Median-7 + EMA
  float    ph;             // Do pH (0..14) - da bu nhiet Nernst
  float    turbidityNtu;   // Do duc (NTU) - da loc
  float    waterLevelCm;   // Muc nuoc (cm)
  uint8_t  waterLevelPct;  // Muc nuoc be chinh (0..100%)
  uint8_t  validMask;      // AQUA_VALID_* bitmask
  uint8_t  flags;          // AQUA_FLAG_* bitmask
  uint8_t  reserveWlPct;   // Muc nuoc bon du phong (0..100%)
  float    phVolts;        // Dien ap cam bien pH (V, da nhan divRatio) de debug
  float    turbVolts;      // Dien ap cam bien do duc (V, da nhan divRatio)
  float    wlVolts;        // Dien ap cam bien muc nuoc (V)
  float    reserveWlVolts; // Dien ap cam bien bon du phong (V)
  uint32_t uptimeSec;      // Uptime cua node gui (giay)
  uint16_t crc16;          // CRC-16/CCITT-FALSE tinh tren toan bo byte truoc crc16
};
#pragma pack(pop)

// CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF)
static inline uint16_t aquaCrc16Ccitt(const uint8_t* data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= (uint16_t)data[i] << 8;
    for (uint8_t b = 0; b < 8; b++) {
      if (crc & 0x8000) {
        crc = (uint16_t)((crc << 1) ^ 0x1021);
      } else {
        crc <<= 1;
      }
    }
  }
  return crc;
}

static inline void aquaSignPacket(AquaSensorPacket& pkt) {
  pkt.magic   = AQUA_PKT_MAGIC;
  pkt.version = AQUA_PKT_VERSION;
  pkt.crc16   = aquaCrc16Ccitt(reinterpret_cast<const uint8_t*>(&pkt),
                               sizeof(AquaSensorPacket) - sizeof(pkt.crc16));
}

static inline bool aquaVerifyPacket(const AquaSensorPacket& pkt) {
  if (pkt.magic != AQUA_PKT_MAGIC || pkt.version != AQUA_PKT_VERSION) {
    return false;
  }
  uint16_t calc = aquaCrc16Ccitt(reinterpret_cast<const uint8_t*>(&pkt),
                                 sizeof(AquaSensorPacket) - sizeof(pkt.crc16));
  return (calc == pkt.crc16);
}
