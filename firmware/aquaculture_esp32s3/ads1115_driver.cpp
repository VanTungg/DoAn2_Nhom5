#include "ads1115_driver.h"
#include <Arduino.h>
#include <Wire.h>

Ads1115Driver::Ads1115Driver(uint8_t i2cAddr)
  : _addr(i2cAddr), _connected(false) {}

bool Ads1115Driver::begin() {
  Wire.beginTransmission(_addr);
  _connected = (Wire.endTransmission() == 0);
  return _connected;
}

bool Ads1115Driver::readSingleEndedVolts(uint8_t channel, float& outVolts) {
  if (channel > 3) return false;

  // OS=1 | MUX=100+ch | PGA=001 (+/-4.096V) | MODE=1 (single-shot) | DR=100 (128SPS) | COMP_QUE=11
  uint16_t mux = (uint16_t)(0x04 + channel) << 12;
  uint16_t cfg = 0x8000 | mux | 0x0200 | 0x0100 | 0x0080 | 0x0003;

  Wire.beginTransmission(_addr);
  Wire.write(0x01); // Config Register
  Wire.write((uint8_t)(cfg >> 8));
  Wire.write((uint8_t)(cfg & 0xFF));
  if (Wire.endTransmission() != 0) {
    _connected = false;
    return false;
  }

  // Cho bit OS (bit 15) tro lai 1 khi chuyen doi hoan tat (toi da 20 ms)
  uint32_t startMs = millis();
  bool ready = false;
  while ((millis() - startMs) < 25UL) {
    delay(2);
    Wire.beginTransmission(_addr);
    Wire.write(0x01);
    if (Wire.endTransmission() != 0) break;
    if (Wire.requestFrom((int)_addr, 2) == 2) {
      uint16_t status = (uint16_t)((Wire.read() << 8) | Wire.read());
      if (status & 0x8000) {
        ready = true;
        break;
      }
    }
  }
  if (!ready) {
    return false;
  }

  Wire.beginTransmission(_addr);
  Wire.write(0x00); // Conversion Register
  if (Wire.endTransmission() != 0) {
    return false;
  }
  if (Wire.requestFrom((int)_addr, 2) != 2) {
    return false;
  }

  int16_t raw = (int16_t)((Wire.read() << 8) | Wire.read());
  outVolts = (float)raw * 0.000125f; // 4.096V / 32768
  _connected = true;
  return true;
}
