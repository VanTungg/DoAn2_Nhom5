#pragma once

#include "types.h"

void storageSetDefaultConfig(ThresholdConfig& cfg);
void storageSetDefaultCalibration(CalibrationData& cal);

bool storageLoadConfig(ThresholdConfig& cfg);
bool storageSaveConfig(const ThresholdConfig& cfg);

bool storageLoadCalibration(CalibrationData& cal);
bool storageSaveCalibration(const CalibrationData& cal);
