#pragma once

#include "blynk_manager.h"
#include "types.h"

void localPortalInit();
void localPortalLoop(const SharedState& snapshot,
                     bool blynkConnected,
                     bool wifiConfigured,
                     RemoteCommand& outCmd);
bool localPortalIsActive();
void localPortalForce(int8_t mode); // 1 = bat AP ngay, 0 = tat AP, -1 = tu dong theo mat mang
