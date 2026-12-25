#include "storage_c6.h"
#include "config_c6.h"

#include <Arduino.h>
#include <Preferences.h>
#include <math.h>

static const char* NS_CAL  = "aqua_cal";
static const char* NS_LINK = "aqua_link";

static void setDefaultCalibration(C6Calibration& cal) {
  cal.phV7       = C6_DEFAULT_PH_V7;
  cal.phSlope    = C6_DEFAULT_PH_SLOPE;
  cal.turbClearV = C6_DEFAULT_TURB_CLEAR_V;
  cal.turbScale  = C6_DEFAULT_TURB_SCALE;
  cal.wlVoltMin    = C6_DEFAULT_WL_VMIN;
  cal.wlVoltMax    = C6_DEFAULT_WL_VMAX;
  cal.resWlVoltMin = C6_DEFAULT_RES_WL_VMIN;
  cal.resWlVoltMax = C6_DEFAULT_RES_WL_VMAX;
  cal.divRatio     = C6_DEFAULT_DIV_RATIO;
}

void storageC6LoadCalibration(C6Calibration& cal) {
  setDefaultCalibration(cal);
  Preferences prefs;
  if (!prefs.begin(NS_CAL, true)) {
    return;
  }
  cal.phV7         = prefs.getFloat("ph_v7", cal.phV7);
  cal.phSlope      = prefs.getFloat("ph_slope", cal.phSlope);
  cal.turbClearV   = prefs.getFloat("turb_clr", cal.turbClearV);
  cal.turbScale    = prefs.getFloat("turb_scl", cal.turbScale);
  cal.wlVoltMin    = prefs.getFloat("wl_vmin", cal.wlVoltMin);
  cal.wlVoltMax    = prefs.getFloat("wl_vmax", cal.wlVoltMax);
  cal.resWlVoltMin = prefs.getFloat("r_vmin", cal.resWlVoltMin);
  cal.resWlVoltMax = prefs.getFloat("r_vmax", cal.resWlVoltMax);
  cal.divRatio     = prefs.getFloat("div_ratio", cal.divRatio);
  prefs.end();

  if (isnan(cal.phV7) || cal.phV7 < 0.5f || cal.phV7 > 4.5f) {
    cal.phV7 = C6_DEFAULT_PH_V7;
  }
  if (isnan(cal.phSlope) || fabsf(cal.phSlope) < 0.01f || fabsf(cal.phSlope) > 0.50f) {
    cal.phSlope = C6_DEFAULT_PH_SLOPE;
  }
  if (isnan(cal.turbClearV) || cal.turbClearV < 0.5f || cal.turbClearV > 5.0f) {
    cal.turbClearV = C6_DEFAULT_TURB_CLEAR_V;
  }
  if (isnan(cal.turbScale) || cal.turbScale <= 0.0f || cal.turbScale > 5000.0f) {
    cal.turbScale = C6_DEFAULT_TURB_SCALE;
  }
  if (isnan(cal.wlVoltMin) || isnan(cal.wlVoltMax) || (cal.wlVoltMax - cal.wlVoltMin) < 0.15f) {
    cal.wlVoltMin = C6_DEFAULT_WL_VMIN;
    cal.wlVoltMax = C6_DEFAULT_WL_VMAX;
  }
  if (isnan(cal.resWlVoltMin) || isnan(cal.resWlVoltMax) || (cal.resWlVoltMax - cal.resWlVoltMin) < 0.15f) {
    cal.resWlVoltMin = C6_DEFAULT_RES_WL_VMIN;
    cal.resWlVoltMax = C6_DEFAULT_RES_WL_VMAX;
  }
  if (isnan(cal.divRatio) || cal.divRatio < 0.5f || cal.divRatio > 5.0f) {
    cal.divRatio = C6_DEFAULT_DIV_RATIO;
  }
}

bool storageC6SaveCalibration(const C6Calibration& cal) {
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
  prefs.putFloat("r_vmin", cal.resWlVoltMin);
  prefs.putFloat("r_vmax", cal.resWlVoltMax);
  prefs.putFloat("div_ratio", cal.divRatio);
  prefs.end();
  return true;
}

uint8_t storageC6LoadChannel() {
  Preferences prefs;
  if (!prefs.begin(NS_LINK, true)) {
    return C6_CHANNEL_DEFAULT;
  }
  uint8_t ch = prefs.getUChar("lastCh", C6_CHANNEL_DEFAULT);
  prefs.end();
  if (ch < C6_CHANNEL_MIN || ch > C6_CHANNEL_MAX) {
    return C6_CHANNEL_DEFAULT;
  }
  return ch;
}

bool storageC6SaveChannel(uint8_t channel) {
  if (channel < C6_CHANNEL_MIN || channel > C6_CHANNEL_MAX) {
    return false;
  }
  Preferences prefs;
  if (!prefs.begin(NS_LINK, false)) {
    return false;
  }
  prefs.putUChar("lastCh", channel);
  prefs.end();
  return true;
}
