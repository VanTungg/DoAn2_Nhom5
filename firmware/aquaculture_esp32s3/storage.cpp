#include "storage.h"
#include "config.h"

#include <Arduino.h>
#include <Preferences.h>
#include <math.h>

static const char* NS_CFG = "aqua_cfg";
static const char* NS_CAL = "aqua_cal";

void storageSetDefaultConfig(ThresholdConfig& cfg) {
  cfg.tempLow  = DEFAULT_TEMP_LOW_WARN;
  cfg.tempHigh = DEFAULT_TEMP_HIGH_WARN;
  cfg.phLow    = DEFAULT_PH_LOW_WARN;
  cfg.phHigh   = DEFAULT_PH_HIGH_WARN;
  cfg.turbHigh = DEFAULT_TURB_HIGH_WARN;
  cfg.wlLow       = DEFAULT_WL_LOW_START;
  cfg.wlHigh      = DEFAULT_WL_HIGH_START;
  cfg.autoMode    = true;
  cfg.fallbackSec = MANUAL_OFFLINE_FALLBACK_SEC_DEFAULT;
}

void storageSetDefaultCalibration(CalibrationData& cal) {
  cal.phV7       = 2.500f;
  cal.phSlope    = -0.171f;
  cal.turbClearV = 4.100f;
  cal.turbScale  = 250.0f;
  // Dai dien ap dien hinh cua cam bien muc nuoc do khi cap nguon xung 3.3V (GPIO 10)
  cal.wlVoltMin  = 0.100f; // Kho (0%)
  cal.wlVoltMax  = 2.100f; // Ngap toi da 40mm (100%)
  cal.divRatio   = (USE_ADS1115 ? 1.00f : DEFAULT_DIV_RATIO);
}

static bool isValidConfig(const ThresholdConfig& cfg) {
  if (isnan(cfg.tempLow) || isnan(cfg.tempHigh) || cfg.tempLow < 10.0f || cfg.tempHigh > 45.0f) return false;
  if (cfg.tempLow >= cfg.tempHigh - 1.0f) return false;
  if (isnan(cfg.phLow) || isnan(cfg.phHigh) || cfg.phLow < 3.0f || cfg.phHigh > 11.0f) return false;
  if (cfg.phLow >= cfg.phHigh - 0.3f) return false;
  if (isnan(cfg.turbHigh) || cfg.turbHigh < 10.0f || cfg.turbHigh > 800.0f) return false;
  if (cfg.wlLow < 15 || cfg.wlHigh > 95 || cfg.wlLow >= cfg.wlHigh - 10) return false;
  if (cfg.fallbackSec != 0 && (cfg.fallbackSec < 30 || cfg.fallbackSec > 86400)) return false;
  return true;
}

bool storageLoadConfig(ThresholdConfig& cfg) {
  storageSetDefaultConfig(cfg);
  Preferences prefs;
  if (!prefs.begin(NS_CFG, true)) {
    return false;
  }

  ThresholdConfig loaded = cfg;
  loaded.tempLow  = prefs.getFloat("t_low", cfg.tempLow);
  loaded.tempHigh = prefs.getFloat("t_high", cfg.tempHigh);
  loaded.phLow    = prefs.getFloat("ph_low", cfg.phLow);
  loaded.phHigh   = prefs.getFloat("ph_high", cfg.phHigh);
  loaded.turbHigh = prefs.getFloat("tb_high", cfg.turbHigh);
  loaded.wlLow    = prefs.getInt("wl_low", cfg.wlLow);
  loaded.wlHigh      = prefs.getInt("wl_high", cfg.wlHigh);
  loaded.autoMode    = prefs.getBool("auto", cfg.autoMode);
  loaded.fallbackSec = prefs.getULong("fb_sec", cfg.fallbackSec);
  prefs.end();

  if (isValidConfig(loaded)) {
    cfg = loaded;
    return true;
  }
  return false;
}

bool storageSaveConfig(const ThresholdConfig& cfg) {
  if (!isValidConfig(cfg)) {
    return false;
  }
  Preferences prefs;
  if (!prefs.begin(NS_CFG, false)) {
    return false;
  }
  prefs.putFloat("t_low", cfg.tempLow);
  prefs.putFloat("t_high", cfg.tempHigh);
  prefs.putFloat("ph_low", cfg.phLow);
  prefs.putFloat("ph_high", cfg.phHigh);
  prefs.putFloat("tb_high", cfg.turbHigh);
  prefs.putInt("wl_low", cfg.wlLow);
  prefs.putInt("wl_high", cfg.wlHigh);
  prefs.putBool("auto", cfg.autoMode);
  prefs.putULong("fb_sec", cfg.fallbackSec);
  prefs.end();
  return true;
}

bool storageLoadCalibration(CalibrationData& cal) {
  storageSetDefaultCalibration(cal);
  Preferences prefs;
  if (!prefs.begin(NS_CAL, true)) {
    return false;
  }

  CalibrationData loaded = cal;
  loaded.phV7       = prefs.getFloat("ph_v7", cal.phV7);
  loaded.phSlope    = prefs.getFloat("ph_slope", cal.phSlope);
  loaded.turbClearV = prefs.getFloat("turb_clr", cal.turbClearV);
  loaded.turbScale  = prefs.getFloat("turb_scl", cal.turbScale);
  loaded.wlVoltMin  = prefs.getFloat("wl_vmin", cal.wlVoltMin);
  loaded.wlVoltMax  = prefs.getFloat("wl_vmax", cal.wlVoltMax);
  loaded.divRatio   = prefs.getFloat("div_ratio", cal.divRatio);
  prefs.end();

  if (isnan(loaded.phV7) || isnan(loaded.phSlope) || fabsf(loaded.phSlope) < 0.01f) return false;
  if (isnan(loaded.turbClearV) || isnan(loaded.turbScale) || loaded.turbScale <= 0.0f) return false;
  if (isnan(loaded.wlVoltMin) || isnan(loaded.wlVoltMax) || (loaded.wlVoltMax - loaded.wlVoltMin) < 0.15f) return false;
  if (isnan(loaded.divRatio) || loaded.divRatio < 0.5f || loaded.divRatio > 5.0f) return false;

  cal = loaded;
  return true;
}

bool storageSaveCalibration(const CalibrationData& cal) {
  Preferences prefs;
  if (!prefs.begin(NS_CAL, false)) {
    return false;
  }
  prefs.putFloat("ph_v7", cal.phV7);
  prefs.putFloat("ph_slope", cal.phSlope);
  prefs.putFloat("turb_clr", cal.turbClearV);
  prefs.putFloat("turb_scl", cal.turbScale);
  prefs.putFloat("wl_vmin", cal.wlVoltMin);
  prefs.putFloat("wl_vmax", cal.wlVoltMax);
  prefs.putFloat("div_ratio", cal.divRatio);
  prefs.end();
  return true;
}
