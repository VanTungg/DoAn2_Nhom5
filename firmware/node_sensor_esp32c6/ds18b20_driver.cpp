#include "ds18b20_driver.h"
#include <Arduino.h>
#include <string.h>

#ifdef ARDUINO_ARCH_ESP32
#include <driver/gpio.h>
#include <freertos/FreeRTOS.h>
#include <freertos/portmacro.h>
static portMUX_TYPE s_owMux = portMUX_INITIALIZER_UNLOCKED;
#define OW_ENTER_CRIT() portENTER_CRITICAL(&s_owMux)
#define OW_EXIT_CRIT()  portEXIT_CRITICAL(&s_owMux)
#else
#define OW_ENTER_CRIT() noInterrupts()
#define OW_EXIT_CRIT()  interrupts()
#endif

static inline void owDriveLow(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  gpio_set_level((gpio_num_t)pin, 0);
#else
  digitalWrite(pin, LOW);
  pinMode(pin, OUTPUT);
#endif
}

static inline void owReleaseBus(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  gpio_set_level((gpio_num_t)pin, 1);
#else
  pinMode(pin, INPUT_PULLUP);
#endif
}

static inline uint8_t owReadBus(uint8_t pin) {
#ifdef ARDUINO_ARCH_ESP32
  return (uint8_t)gpio_get_level((gpio_num_t)pin);
#else
  return (uint8_t)digitalRead(pin);
#endif
}

Ds18b20Driver::Ds18b20Driver(uint8_t pin)
  : _pin(pin), _convStartMs(0), _convPending(false), _lastError(DS18B20_OK) {
  memset(_lastScratchpad, 0, sizeof(_lastScratchpad));
}

void Ds18b20Driver::begin() {
#ifdef ARDUINO_ARCH_ESP32
  gpio_num_t g = (gpio_num_t)_pin;
  gpio_set_level(g, 1);
  gpio_config_t ioConf = {};
  ioConf.pin_bit_mask = (1ULL << _pin);
  ioConf.mode = GPIO_MODE_INPUT_OUTPUT_OD;
  ioConf.pull_up_en = GPIO_PULLUP_ENABLE;
  ioConf.pull_down_en = GPIO_PULLDOWN_DISABLE;
  ioConf.intr_type = GPIO_INTR_DISABLE;
  gpio_config(&ioConf);
  gpio_set_level(g, 1);
#else
  pinMode(_pin, INPUT_PULLUP);
#endif
  _convPending = false;
  _lastError = DS18B20_OK;
}

const char* Ds18b20Driver::lastErrorStr() const {
  switch (_lastError) {
    case DS18B20_OK:               return "OK";
    case DS18B20_ERR_BUS_SHORT_LOW:return "BUS_SHORT_LOW (chap GND hoac thieu tro keo 4.7k)";
    case DS18B20_ERR_NO_PRESENCE:  return "NO_PRESENCE (khong thay DS18B20 - kiem tra day DATA/tro keo 4.7k)";
    case DS18B20_ERR_ALL_ZERO:     return "ALL_ZERO (du lieu toan 0x00 - nghi chap GND)";
    case DS18B20_ERR_ALL_FF:       return "ALL_FF (du lieu toan 0xFF - dut day DATA)";
    case DS18B20_ERR_CRC:          return "CRC_ERR (nhieu duong truyen hoac sai tro keo)";
    case DS18B20_ERR_POWER_ON_85C: return "VAL_85C (chua convert xong hoac sut ap VCC 3.3V)";
    case DS18B20_ERR_OUT_OF_RANGE: return "OUT_OF_RANGE (nhiet do ngoai dai -40..85C)";
    default:                       return "UNKNOWN";
  }
}

bool Ds18b20Driver::resetBus() {
  // Dam bao bus dang o muc HIGH truoc khi phat xung reset
  owReleaseBus(_pin);
  uint8_t retries = 125;
  while (owReadBus(_pin) == 0) {
    if (--retries == 0) {
      _lastError = DS18B20_ERR_BUS_SHORT_LOW;
      return false;
    }
    delayMicroseconds(2);
  }

  // Keo LOW toi thieu 480 us
  owDriveLow(_pin);
  delayMicroseconds(480);

  // Tha bus va lay mau xung Presence tai moc 70 us (trong critical section)
  OW_ENTER_CRIT();
  owReleaseBus(_pin);
  delayMicroseconds(70);
  bool presence = (owReadBus(_pin) == 0);
  OW_EXIT_CRIT();

  // Doi het thoi gian hoi phuc bus (tong >= 480 us sau khi tha)
  delayMicroseconds(410);

  // Sau 480 us, bus BAT BUOC phai tro lai muc HIGH; neu van LOW -> chap GND
  if (owReadBus(_pin) == 0) {
    _lastError = DS18B20_ERR_BUS_SHORT_LOW;
    return false;
  }

  if (!presence) {
    _lastError = DS18B20_ERR_NO_PRESENCE;
    return false;
  }
  return true;
}

void Ds18b20Driver::writeBit(uint8_t bitVal) {
  if (bitVal) {
    // Write-1: keo LOW 6 us (chuan 1..15 us), tha bus, doi 64 us
    OW_ENTER_CRIT();
    owDriveLow(_pin);
    delayMicroseconds(6);
    owReleaseBus(_pin);
    OW_EXIT_CRIT();
    delayMicroseconds(64);
  } else {
    // Write-0: keo LOW 60 us (chuan 60..120 us), tha bus, doi hoi phuc 10 us
    OW_ENTER_CRIT();
    owDriveLow(_pin);
    delayMicroseconds(60);
    owReleaseBus(_pin);
    OW_EXIT_CRIT();
    delayMicroseconds(10);
  }
}

uint8_t Ds18b20Driver::readBit() {
  uint8_t r;
  // Read slot: keo LOW 3 us, tha bus, doi 9 us (tong 12 us < 15 us max), doc bus
  OW_ENTER_CRIT();
  owDriveLow(_pin);
  delayMicroseconds(3);
  owReleaseBus(_pin);
  delayMicroseconds(9);
  r = owReadBus(_pin);
  OW_EXIT_CRIT();
  delayMicroseconds(55);
  return r;
}

void Ds18b20Driver::writeByte(uint8_t val) {
  for (uint8_t i = 0; i < 8; i++) {
    writeBit((val >> i) & 0x01);
  }
}

uint8_t Ds18b20Driver::readByte() {
  uint8_t v = 0;
  for (uint8_t i = 0; i < 8; i++) {
    if (readBit()) {
      v |= (1U << i);
    }
  }
  return v;
}

uint8_t Ds18b20Driver::crc8Maxim(const uint8_t* data, uint8_t len) {
  uint8_t crc = 0;
  for (uint8_t i = 0; i < len; i++) {
    uint8_t inbyte = data[i];
    for (uint8_t j = 0; j < 8; j++) {
      uint8_t mix = (crc ^ inbyte) & 0x01;
      crc >>= 1;
      if (mix) crc ^= 0x8C;
      inbyte >>= 1;
    }
  }
  return crc;
}

bool Ds18b20Driver::startConversion() {
  if (!resetBus()) {
    _convPending = false;
    return false;
  }
  writeByte(0xCC); // Skip ROM
  writeByte(0x44); // Convert T
  _convStartMs = millis();
  _convPending = true;
  return true;
}

bool Ds18b20Driver::isConversionPending() const {
  return _convPending;
}

bool Ds18b20Driver::isConversionReady() const {
  // 800 ms an toan cho ca DS18B20 chinh hang (750 ms) lan chip clone
  return _convPending && ((millis() - _convStartMs) >= 800UL);
}

bool Ds18b20Driver::readTemperatureC(float& outTempC) {
  _convPending = false;
  if (!resetBus()) {
    return false;
  }
  writeByte(0xCC); // Skip ROM
  writeByte(0xBE); // Read Scratchpad

  bool allZero = true;
  bool allFF = true;
  for (uint8_t i = 0; i < 9; i++) {
    _lastScratchpad[i] = readByte();
    if (_lastScratchpad[i] != 0x00) allZero = false;
    if (_lastScratchpad[i] != 0xFF) allFF = false;
  }

  if (allZero) {
    _lastError = DS18B20_ERR_ALL_ZERO;
    return false;
  }
  if (allFF) {
    _lastError = DS18B20_ERR_ALL_FF;
    return false;
  }
  if (crc8Maxim(_lastScratchpad, 8) != _lastScratchpad[8]) {
    _lastError = DS18B20_ERR_CRC;
    return false;
  }

  int16_t raw = (int16_t)(((uint16_t)_lastScratchpad[1] << 8) | _lastScratchpad[0]);
  // Mask cac bit thap khong xac dinh neu cam bien dang o do phan giai < 12-bit
  uint8_t cfg = (_lastScratchpad[4] & 0x60);
  if (cfg == 0x00) raw &= ~7;       // 9-bit
  else if (cfg == 0x20) raw &= ~3;  // 10-bit
  else if (cfg == 0x40) raw &= ~1;  // 11-bit

  // Bo qua gia tri khoi tao 85.0 C (0x0550) khi vua cap nguon / sut ap convert
  if (raw == 0x0550) {
    _lastError = DS18B20_ERR_POWER_ON_85C;
    return false;
  }

  float t = (float)raw / 16.0f;
  if (t <= -40.0f || t >= 85.0f) {
    _lastError = DS18B20_ERR_OUT_OF_RANGE;
    return false;
  }

  _lastError = DS18B20_OK;
  outTempC = t;
  return true;
}
