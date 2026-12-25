#pragma once

#include "types.h"

enum SimFaultType : uint8_t {
  SIM_FAULT_NONE = 0,
  SIM_FAULT_TEMP_HIGH,
  SIM_FAULT_TEMP_LOW,
  SIM_FAULT_PH_LOW,
  SIM_FAULT_PH_HIGH,
  SIM_FAULT_TURB_HIGH,
  SIM_FAULT_WL_LOW,
  SIM_FAULT_WL_HIGH
};

void sensorsInit();
void sensorsUpdate(const CalibrationData& cal,
                   const ActuatorState& actuators,
                   SensorReading& outReading);

void sensorsSetSimFault(SimFaultType fault);
SimFaultType sensorsGetSimFault();
const char* sensorsSimFaultName(SimFaultType fault);
const char* sensorsGetTempDiag();
