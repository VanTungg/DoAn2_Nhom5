#pragma once

#include "types.h"
#include <stdint.h>

struct EspNowRxStats {
  bool     online;
  bool     nodeSimulation;
  uint8_t  nodeId;
  uint8_t  wifiChannel;
  uint16_t lastSeq;
  int8_t   lastRssi;
  uint32_t rxOkCount;
  uint32_t crcErrCount;
  uint32_t lostPackets;
  uint32_t lastRxAgeMs;
  uint32_t nodeUptimeSec;
  uint8_t  senderMac[6];
};

bool espnowRxInit();
void espnowRxPoll();
void espnowRxPopulateReading(SensorReading& outReading);
bool espnowRxIsOnline();
void espnowRxGetStats(EspNowRxStats& outStats);
void espnowRxPrintStats();
void espnowRxPrintMyMac();
