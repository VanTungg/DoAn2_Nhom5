#pragma once

#include <stdint.h>

// =====================================================================
// NHOM 5 - DO AN 2: CAU HINH NODE CAM BIEN ESP32-C6 (ESP-NOW TRANSMITTER)
// =====================================================================

// --------------------- 1. CHE DO KIEM THU & DINH DANH NODE ---------------------
// 1 = Phat du lieu gia lap de test truyen ESP-NOW ngay (chua can dau 4 cam bien)
// 0 = Doc 4 cam bien that (DS18B20, PH-4502C, TSW-20M, Muc nuoc do)
#ifndef SIMULATION_MODE_C6
#define SIMULATION_MODE_C6  0
#endif

#ifndef SENSOR_NODE_ID
#define SENSOR_NODE_ID      1
#endif

// --------------------- 2. DIA CHI MAC CUA GATEWAY ESP32-S3 ---------------------
// BUOC QUAN TRONG: Nap firmware len ESP32-S3, mo Serial Monitor 115200 baud,
// copy dung 6 byte STA MAC cua ESP32-S3 dien vao day!
// Luu y: De {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF} de gui Broadcast test nhanh,
//        nhung khi chay that BAT BUOC dien dung MAC cua ESP32-S3 de co ACK & Auto Channel Hunt!
static const uint8_t GATEWAY_S3_MAC[6] = {0xD8, 0x85, 0xAC, 0xCA, 0x76, 0x34};

// --------------------- 3. BANG CHAN GPIO ESP32-C6 ---------------------
// ESP32-C6 co ADC1 tren GPIO 0..6 (khong xung dot Wi-Fi).
// Tranh GPIO 8, 9, 15 vi la strapping pins cua ESP32-C6!
#define PIN_C6_PH_ADC       0   // ADC1_CH0: Cam bien pH qua cau chia ap 10k/10k (<= 2.5V)
#define PIN_C6_TURB_ADC     1   // ADC1_CH1: Cam bien Do duc qua cau chia ap 10k/10k (<= 2.5V)
#define PIN_C6_WL_ADC       2   // ADC1_CH2: Cam bien Muc nuoc do (chan S, 0..3.3V)
#define PIN_C6_DS18B20      3   // 1-Wire Open-Drain: DS18B20 + tro keo 4.7k len 3.3V
#define PIN_C6_WL_PWR       4   // Nguon xung 3.3V (15 ms) cap vao chan '+' cam bien muc nuoc do
#define PIN_C6_RES_WL_ADC   5   // ADC1_CH5: Cam bien Muc nuoc bon du phong (chan S, 0..3.3V)
#define PIN_C6_RES_WL_PWR   6   // Nguon xung 3.3V (15 ms) cap vao chan '+' CB bon du phong

// LED bao trang thai tren bo ESP32-C6 (tuy chon, dat -1 neu khong dung)
#define PIN_C6_STATUS_LED   -1

// --------------------- 4. THONG SO CAM BIEN & HIEU CHUAN MAC DINH ---------------------
#define C6_DEFAULT_DIV_RATIO      2.00f  // Cau chia ap 10k/10k cho pH & Do duc
#define C6_WL_SENSOR_MAX_CM       4.0f   // Chieu dai mach in do (~40 mm)
#define C6_WL_PWR_SETTLE_MS       15UL   // Thoi gian on dinh nguon xung truoc khi doc ADC

#define C6_DEFAULT_PH_V7          2.500f
#define C6_DEFAULT_PH_SLOPE       -0.171f // V/pH tai 25C (khop 02_sensor_calibration & S3)
#define C6_DEFAULT_TURB_CLEAR_V   4.100f  // Dien ap nuoc sach 0 NTU
#define C6_DEFAULT_TURB_SCALE     250.0f  // NTU/V (khop 02_sensor_calibration & S3)
#define C6_DEFAULT_WL_VMIN        0.100f
#define C6_DEFAULT_WL_VMAX        2.100f
#define C6_DEFAULT_RES_WL_VMIN    0.100f
#define C6_DEFAULT_RES_WL_VMAX    2.100f

// --------------------- 5. THONG SO ESP-NOW & TU DONG DO KENH ---------------------
#define C6_TX_INTERVAL_MS         1000UL // Gui 1 goi/giay sang ESP32-S3
#define C6_CHANNEL_DEFAULT        1      // Kenh khoi dau neu NVS chua luu
#define C6_CHANNEL_MIN            1
#define C6_CHANNEL_MAX            13
#define C6_FAILS_BEFORE_HUNT      3      // Mat PONG/ACK 3 lan lien tiep -> quet lai kenh 1..13
#define C6_HUNT_DWELL_MS          90UL   // Thoi gian cho PONG moi kenh (~1.17s cho 13 kenh, du margin cho S3 25ms)
#define C6_HUNT_COOLDOWN_MS       2500UL // Gian cach giua 2 dot quet kenh neu S3 dang tat nguon
#define C6_WDT_TIMEOUT_SEC        10     // Hardware Watchdog 10 giay
