#pragma once

#include <stdint.h>

class Ads1115Driver {
public:
  explicit Ads1115Driver(uint8_t i2cAddr = 0x48);

  bool begin();
  bool isConnected() const { return _connected; }
  bool readSingleEndedVolts(uint8_t channel, float& outVolts);

private:
  uint8_t _addr;
  bool _connected;
};
