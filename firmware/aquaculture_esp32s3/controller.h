#pragma once

#include "types.h"

void controllerInit(bool initialAutoMode);
void controllerSetAutoMode(bool autoMode);
void controllerSetManualActuator(uint8_t index, bool on);
bool controllerGetManualReq(uint8_t index);
void controllerClearInterlock();

// Cap nhat thuat toan dieu khien, canh bao va dong/ngat relay phan cung
void controllerUpdate(const SensorReading& reading,
                      const ThresholdConfig& cfg,
                      ActuatorState& outActuators,
                      AlertFlags& outAlerts);
