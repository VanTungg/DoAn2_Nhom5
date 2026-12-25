#pragma once

#include <stdint.h>

struct C6Calibration {
  float phV7;
  float phSlope;
  float turbClearV;
  float turbScale;
  float wlVoltMin;
  float wlVoltMax;
  float resWlVoltMin;
  float resWlVoltMax;
  float divRatio;
};

void storageC6LoadCalibration(C6Calibration& cal);
bool storageC6SaveCalibration(const C6Calibration& cal);

uint8_t storageC6LoadChannel();
bool storageC6SaveChannel(uint8_t channel);
