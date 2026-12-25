#pragma once

#include <stdint.h>

enum Ds18b20Error : uint8_t {
  DS18B20_OK = 0,
  DS18B20_ERR_BUS_SHORT_LOW,
  DS18B20_ERR_NO_PRESENCE,
  DS18B20_ERR_ALL_ZERO,
  DS18B20_ERR_ALL_FF,
  DS18B20_ERR_CRC,
  DS18B20_ERR_POWER_ON_85C,
  DS18B20_ERR_OUT_OF_RANGE
};

class Ds18b20Driver {
public:
  explicit Ds18b20Driver(uint8_t pin);

  void begin();
  bool startConversion();
  bool isConversionPending() const;
  bool isConversionReady() const;
  bool readTemperatureC(float& outTempC);

  Ds18b20Error lastError() const { return _lastError; }
  const char* lastErrorStr() const;
  const uint8_t* lastScratchpad() const { return _lastScratchpad; }

private:
  uint8_t _pin;
  uint32_t _convStartMs;
  bool _convPending;
  Ds18b20Error _lastError;
  uint8_t _lastScratchpad[9];

  bool resetBus();
  void writeBit(uint8_t bitVal);
  uint8_t readBit();
  void writeByte(uint8_t val);
  uint8_t readByte();
  static uint8_t crc8Maxim(const uint8_t* data, uint8_t len);
};
