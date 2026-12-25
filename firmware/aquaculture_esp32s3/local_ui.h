#pragma once

#include "types.h"

struct UiButtonEvents {
  bool toggleAutoMode;
  bool muteAlarm;
  bool clearInterlock;      // Nhan giu BTN_ACTION >= 1.5s de mo khoa timeout bom
  bool toggleActuator[4];   // [0]=PumpIn, [1]=PumpOut, [2]=Aerator, [3]=Fan(AUX)
  bool anyLocalInteraction; // Reset dong ho Offline Auto-Fallback khi thao tac tai tu
};

void localUiInit();
void localUiUpdate(const SharedState& state, UiButtonEvents& outEvents);
bool localUiIsAlarmMuted();
void localUiShowToast(const char* line0, const char* line1, uint32_t durationMs = 2000UL);
