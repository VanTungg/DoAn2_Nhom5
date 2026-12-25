#pragma once

#include <stdint.h>

enum AlertSeverity : uint8_t {
  SEVERITY_NORMAL   = 0,
  SEVERITY_WARNING  = 1,
  SEVERITY_CRITICAL = 2
};

struct SensorReading {
  float tempC;
  float ph;
  float turbidityNtu;
  float waterLevelCm;
  int   waterLevelPct;

  // Gia tri dien ap tho de phuc vu debug/do kiem
  float phVolts;
  float turbVolts;
  float wlVolts;

  // Bon chua nuoc du phong (tu Node ESP32-C6)
  int   reserveWlPct;
  float reserveWlVolts;

  // Co hop le cua tung cam bien
  bool tempValid;
  bool phValid;
  bool turbValid;
  bool wlValid;
  bool reserveWlValid;
};

struct CalibrationData {
  float phV7;        // Dien ap (V) tai pH 6.86
  float phSlope;     // Do doc V/pH tai 25C
  float turbClearV;  // Dien ap (V) trong nuoc sach 0 NTU
  float turbScale;   // He so quy doi NTU/V
  float wlVoltMin;   // Dien ap (V) cam bien muc nuoc do khi kho (0%)
  float wlVoltMax;   // Dien ap (V) cam bien muc nuoc do khi ngap day 40mm (100%)
  float divRatio;    // Ti le cau chia ap ADC cho pH & Do duc (1.0 neu ADS1115/noi thang)
};

struct ThresholdConfig {
  float tempLow;
  float tempHigh;
  float phLow;
  float phHigh;
  float turbHigh;
  int      wlLow;
  int      wlHigh;
  bool     autoMode;
  uint32_t fallbackSec;
};

struct ActuatorState {
  bool pumpIn;
  bool pumpOut;
  bool aerator;
  bool aux;
  bool autoMode;
  bool interlockTripped;
  char interlockReason[80];
};

struct AlertFlags {
  bool tempLow;
  bool tempHigh;
  bool phLow;
  bool phHigh;
  bool turbHigh;
  bool wlLow;
  bool wlHigh;
  bool reserveLow;
  bool sensorFault;
  AlertSeverity severity;

  bool anyActive() const {
    return tempLow || tempHigh || phLow || phHigh || turbHigh || wlLow || wlHigh || reserveLow || sensorFault;
  }
};

struct SystemStatus {
  bool     wifiConnected;
  bool     blynkConnected;
  bool     alarmMuted;
  bool     simulationMode;
  bool     localPortalActive;
  uint32_t uptimeSec;
  uint32_t offlineFallbackRemainSec;
};

struct SharedState {
  SensorReading   reading;
  CalibrationData cal;
  ThresholdConfig config;
  ActuatorState   actuators;
  AlertFlags      alerts;
  SystemStatus    status;
};
