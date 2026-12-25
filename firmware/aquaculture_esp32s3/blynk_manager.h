#pragma once

#include "types.h"

struct RemoteCommand {
  bool hasModeCmd;
  bool autoMode;
  bool hasActuatorCmd[4];
  bool actuatorVal[4];
  bool hasThresholdUpdate;
  ThresholdConfig newConfig;
  bool hasUnlockCmd;
  bool hasFallbackSecCmd;
  uint32_t fallbackSec;
  bool fromLocalPortal;
};

void blynkManagerInit(const SharedState& initialState);
void blynkManagerLoop(const SharedState& snapshot,
                      RemoteCommand& outCmd,
                      bool& outWifiConnected,
                      bool& outBlynkConnected);
void blynkManagerRequestSync();
void blynkManagerNotifyFallback();
bool blynkManagerIsWifiConfigured();
