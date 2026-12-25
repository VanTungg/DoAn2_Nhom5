#pragma once

// =====================================================================
// NHOM 5 - DO AN 2: CAU HINH HE THONG GIAM SAT CA RO PHI (ESP32-S3)
// =====================================================================

// --------------------- 1. CO TUY CHON CHE DO & PHAN CUNG ---------------------
// 0 = Doc cam bien truc tiep tren ESP32-S3 (che do 1 bo mac dinh)
// 1 = Nhan du lieu 4 cam bien tu Node ESP32-C6 qua giao thuc ESP-NOW (che do 2 bo)
#ifndef SENSOR_SOURCE_ESPNOW
#define SENSOR_SOURCE_ESPNOW 1
#endif

// 0 = Doc cam bien that; 1 = Che do gia lap (dung de test Blynk & thuat toan)
#ifndef SIMULATION_MODE
#define SIMULATION_MODE 0
#endif

// 0 = Doc pH & Do duc bang ADC1 noi ESP32-S3 (GPIO 4, 5) qua cau chia ap
// 1 = Doc pH & Do duc bang module ADS1115 (16-bit I2C tai 0x48)
#ifndef USE_ADS1115
#define USE_ADS1115 0
#endif

// Loai man hinh LCD I2C tai cho
#define LCD_NONE 0
#define LCD_16X2 1
#define LCD_20X4 2

#ifndef LCD_TYPE
#define LCD_TYPE LCD_16X2
#endif

#ifndef LCD_I2C_ADDR
#define LCD_I2C_ADDR 0x20
#endif

// 1 = Module Relay kich muc THAP (Active LOW - pho bien nhat)
// 0 = Module Relay kich muc CAO (Active HIGH)
#ifndef RELAY_ACTIVE_LOW
#define RELAY_ACTIVE_LOW 0
#endif

// 0 = Che do mac dinh (V0..V12: V8 Canh bao MT, V10 Quat, V11 Suc khoe CB, V12 Khoa an toan)
// 1 = Mo rong them V10..V17 cho tung nguong rieng le & AUX tren V17
#ifndef BLYNK_EXTENDED_THRESHOLD_PINS
#define BLYNK_EXTENDED_THRESHOLD_PINS 0
#endif

// --------------------- 2. BANG CHAN GPIO ESP32-S3 ---------------------
// Cam bien Analog (toan bo nam tren ADC1 - khong xung dot Wi-Fi)
#define PIN_PH_ADC         4    // ADC1_CH3: Cam bien pH (Po qua chia ap 10k/10k hoac ADS1115 A0)
#define PIN_TURB_ADC       5    // ADC1_CH4: Cam bien Do duc (AO qua chia ap 10k/10k hoac ADS1115 A1)
#define PIN_WL_ADC         6    // ADC1_CH5: Cam bien Muc nuoc do (chan S, noi thang 0..3.3V)

// Cam bien So & Bus I2C
#define PIN_DS18B20        7    // OneWire: DS18B20 + tro keo 4.7k len 3.3V
#define PIN_I2C_SDA        8    // I2C mac dinh ESP32-S3 (LCD 0x20 & ADS1115 0x48)
#define PIN_I2C_SCL        9    // I2C mac dinh ESP32-S3

// Cap nguon xung 3.3V cho Cam bien Muc nuoc do (chong an mon & chong nhieu cheo pH)
#define PIN_WL_PWR         10   // Noi vao chan '+' (VCC) cua module cam bien muc nuoc do
// GPIO 11: Trong / du phong (da bo cam bien sieu am)

// 4 kenh Relay cach ly quang (tach nguon JD-VCC 5V rieng)
#define PIN_RELAY_PUMP_IN  12   // Relay 1: Bom cap nuoc
#define PIN_RELAY_PUMP_OUT 13   // Relay 2: Bom xa / Loc tuan hoan
#define PIN_RELAY_AERATOR  14   // Relay 3: May suc khi
#define PIN_RELAY_AUX      15   // Relay 4: Quat gio lam mat thoi mat nuoc (AUX)
#define PIN_RELAY_FAN      PIN_RELAY_AUX

// Giao tiep tai cho (chay doc lap khi mat Internet)
#define PIN_BUZZER         16   // Coi canh bao tai cho
#define PIN_ALERT_LED      17   // LED canh bao
#define PIN_BTN_MODE       18   // Nhan ngan: doi trang LCD | Giu >= 1.5s: AUTO/MANUAL
#define PIN_BTN_ACTION     21   // Nhan ngan: tat coi 2p | Giu >= 1.5s: mo khoa timeout bom

// 4 nut nhan doc lap mat tu qua cong J_PANEL (noi xuong GND, Active LOW)
#define PIN_BTN_PUMP_IN    38   // Nut 1: Bat/tat doc lap Bom cap (MANUAL)
#define PIN_BTN_PUMP_OUT   39   // Nut 2: Bat/tat doc lap Bom xa (MANUAL)
#define PIN_BTN_AERATOR    40   // Nut 3: Bat/tat doc lap May suc khi (MANUAL)
#define PIN_BTN_FAN        41   // Nut 4: Bat/tat doc lap Quat lam mat AUX (MANUAL)

// Thong so ADC & Cam bien muc nuoc do (mach in 40 mm)
#define ADS1115_I2C_ADDR   0x48
#define DEFAULT_DIV_RATIO  2.00f // Chi ap dung cho pH & Do duc (cau chia ap 10k/10k)
#define WL_SENSOR_MAX_CM   4.0f  // Chieu dai vung cam bien mach in do (~40 mm)
#define WL_PWR_SETTLE_MS   15UL  // Thoi gian on dinh nguon xung 3.3V truoc khi lay mau ADC

// --------------------- 3. NGUONG CHUAN CA RO PHI (OREOCHROMIS NILOTICUS) ---------------------
#define DEFAULT_TEMP_LOW_WARN   22.0f
#define DEFAULT_TEMP_HIGH_WARN  32.0f
#define DEFAULT_TEMP_LOW_CRIT   18.0f
#define DEFAULT_TEMP_HIGH_CRIT  35.0f
#define DEFAULT_TEMP_HYST        0.8f

#define DEFAULT_PH_LOW_WARN      6.5f
#define DEFAULT_PH_HIGH_WARN     8.5f
#define DEFAULT_PH_LOW_CRIT      5.5f
#define DEFAULT_PH_HIGH_CRIT     9.5f
#define DEFAULT_PH_HYST          0.2f

#define DEFAULT_TURB_HIGH_WARN   80.0f
#define DEFAULT_TURB_HIGH_CRIT   150.0f
#define DEFAULT_TURB_HYST        10.0f

#define DEFAULT_WL_LOW_START     30    // (%) Duoi muc nay bat bom cap
#define DEFAULT_WL_TARGET_STOP   75    // (%) Muc dung bom cap mac dinh (tu tinh dong theo cfg)
#define DEFAULT_WL_HIGH_START    90    // (%) Tren muc nay bat bom xa
#define DEFAULT_WL_HIGH_STOP     80    // (%) Muc dung bom xa mac dinh (tu tinh dong theo cfg)

// Khoa an toan bat buoc (ap dung ca trong che do AUTO lan MANUAL)
#define WL_CRITICAL_MIN_PCT      15    // (%) Cam bom xa de chong chay kho
#define WL_CRITICAL_MAX_PCT      95    // (%) Cam bom cap de chong tran be

// Cam bien muc nuoc bon chua du phong (chong chay kho Bom cap)
#define RESERVE_LOW_WARN_PCT       20  // (%) Canh bao bon du phong sap can
#define RESERVE_CRITICAL_MIN_PCT   15  // (%) Khoa cung Bom cap (AUTO & MANUAL)
#define RESERVE_LOW_CLEAR_PCT      30  // (%) Muc hoi phuc tat canh bao (Hysteresis)

// --------------------- 4. THOI GIAN & CHONG NHIEU ---------------------
#define SENSOR_SAMPLE_INTERVAL_MS  1000UL    // Chu ky cap nhat cam bien (1s)
#define ALERT_CONFIRM_MS           5000UL    // Vuot nguong lien tuc >= 5s moi kich hoat
#define PUMP_MAX_RUNTIME_MS        180000UL  // Gioi han chay bom lien tuc (3 phut)
#define AERATOR_PERIOD_ON_MS       300000UL  // Suc khi dinh ky bat 5 phut (khi binh thuong)
#define AERATOR_PERIOD_CYCLE_MS    900000UL  // Trong chu ky 15 phut
#define ALARM_MUTE_DURATION_MS     120000UL  // Tat tieng coi tam thoi 2 phut khi bam nut

#define BLYNK_PUBLISH_INTERVAL_MS  5000UL    // Gui telemetry len Blynk moi 5s (tranh flood & tiet kiem quota)
#define BLYNK_WRITE_PACE_MS        120UL     // Gian cach toi thieu giua 2 goi tin Blynk (ms)
#define BLYNK_HEARTBEAT            30        // Chu ky heartbeat giu ket noi Blynk (giay)
#define EVENT_COOLDOWN_MS          300000UL  // Gian cach giua 2 thong bao cung loai (5 phut)
#define WIFI_RECONNECT_INTERVAL_MS 15000UL   // Thu ket noi lai Wi-Fi moi 15s (non-blocking)
#define ESPNOW_LINK_TIMEOUT_MS     8000UL    // Qua 8s khong nhan goi tu Node C6 -> kich hoat Link-Loss Fail-safe
#define WDT_TIMEOUT_SEC            10        // Hardware Watchdog 10 giay

// --------------------- 5. AN TOAN MAT MANG & WEB CUC BO ---------------------
#define MANUAL_OFFLINE_FALLBACK_SEC_DEFAULT 600UL   // Tu ve AUTO sau 10 phut mat Blynk (0 = tat)
#define LOCAL_PORTAL_ENABLE                 1       // 1 = Tu mo Wi-Fi AP + Web 192.168.4.1 khi mat mang lau
#define LOCAL_PORTAL_ACTIVATION_DELAY_MS    60000UL // Cho 60s mat Blynk moi bat AP cuc bo
#define LOCAL_PORTAL_AP_SSID                "HoCaRoPhi_Local"
#define LOCAL_PORTAL_AP_PASS                "12345678"
#define LOCAL_PORTAL_STA_RETRY_MS           30000UL // Chu ky thu STA khi AP dang bat & chua co client
