#pragma once

#include "storage_c6.h"
#include <stdint.h>

struct C6SensorData {
  float tempC;
  float ph;
  float turbidityNtu;
  float waterLevelCm;
  uint8_t waterLevelPct;
  uint8_t reserveWlPct;
  float phVolts;
  float turbVolts;
  float wlVolts;
  float reserveWlVolts;
  bool tempValid;
  bool phValid;
  bool turbValid;
  bool wlValid;
  bool reserveWlValid;
};

enum C6SimFault : uint8_t {
  C6_SIM_NONE = 0,
  C6_SIM_TEMP_HIGH,
  C6_SIM_TEMP_LOW,
  C6_SIM_PH_LOW,
  C6_SIM_PH_HIGH,
  C6_SIM_TURB_HIGH,
  C6_SIM_WL_LOW,
  C6_SIM_WL_HIGH,
  C6_SIM_RES_LOW
};

void sensorsC6Init();
void sensorsC6Update(const C6Calibration& cal, C6SensorData& out);
float sensorsC6SamplePhVolts(float divRatio, uint8_t samples = 30);
float sensorsC6SampleTurbVolts(float divRatio, uint8_t samples = 30);
float sensorsC6SampleWlVolts(uint8_t samples = 20);
float sensorsC6SampleResWlVolts(uint8_t samples = 20);
bool  sensorsC6ReadTempBlocking(float& outTempC);
void sensorsC6SetSimFault(C6SimFault fault);
C6SimFault sensorsC6GetSimFault();
const char* sensorsC6SimFaultName(C6SimFault fault);
const char* sensorsC6GetTempDiag();
