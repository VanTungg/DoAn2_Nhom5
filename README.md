# DoAn2_Nhom5 – Hệ thống Giám sát và Quản lý Môi trường Nuôi Cá Rô Phi (ESP32-C6, ESP32-S3 & Blynk IoT)

**Nhóm thực hiện:** Nhóm 5
- **SV1:** La Quang Tuấn – `DT070248`
- **SV2:** Lê Văn Dương – `DT070211`
- **SV3:** Trịnh Văn Tùng – `DT070249`
- **Giảng viên hướng dẫn:** ThS. Chu Thị Ngọc Quỳnh
- **Đối tượng nuôi thử nghiệm:** Cá rô phi (*Oreochromis niloticus*)
- **Kiến trúc truyền thông:** 2 nút không dây `ESP32-C6` ↔ `ESP32-S3` qua **ESP-NOW (2,4 GHz)** + **Blynk IoT Cloud** + **Web cục bộ SoftAP (`192.168.4.1`)**

---

## 1. Cấu trúc thư mục dự án

```text
DoAn2_Nhom5/
├── README.md                                  # Tổng quan dự án và hướng dẫn nạp/vận hành
├── .gitignore                                 # Loại trừ secrets.h, file tạm, cache build
├── Đồ án 2.docx                               # Báo cáo Đồ án 2 hoàn chỉnh
├── Bản kế hoạch đồ án 2 - Nhóm 5.docx         # Bản kế hoạch đề tài gốc
├── diagrams/                                  # Sơ đồ khối & Lưu đồ thuật toán (300 DPI)
│   ├── hinh_3_2_so_do_khoi_he_thong.png
│   └── hinh_3_3_luu_do_thuat_toan.png
├── report_image/                              # Sơ đồ nguyên lý & mạch in PCB (Proteus)
├── docs/                                      # Tài liệu thiết kế, đấu nối, hiệu chuẩn & kiểm thử
│   ├── 01_kien_truc_va_nguong_ca_ro_phi.md
│   ├── 02_so_do_dau_noi_va_cau_hinh_blynk.md
│   ├── 03_hieu_chuan_tich_hop_va_kiem_thu.md
│   └── 04_huong_dan_kiem_thu_espnow_c6_s3.md
├── firmware/
│   ├── node_sensor_esp32c6/                   # Firmware Nút cảm biến ESP32-C6 (5 CB + lọc số + ESP-NOW)
│   │   ├── node_sensor_esp32c6.ino
│   │   ├── config_c6.h
│   │   ├── espnow_protocol.h
│   │   ├── ds18b20_driver.h / .cpp
│   │   ├── sensors_c6.h / .cpp
│   │   └── storage_c6.h / .cpp
│   ├── aquaculture_esp32s3/                   # Firmware Trạm Gateway ESP32-S3 (FreeRTOS Dual-Core + Blynk + SoftAP)
│   │   ├── aquaculture_esp32s3.ino
│   │   ├── config.h
│   │   ├── secrets.h.example                  # File mẫu Wi-Fi & Blynk Token (copy thành secrets.h)
│   │   ├── types.h
│   │   ├── espnow_protocol.h
│   │   ├── espnow_rx.h / .cpp
│   │   ├── storage.h / .cpp
│   │   ├── ds18b20_driver.h / .cpp
│   │   ├── ads1115_driver.h / .cpp
│   │   ├── sensors.h / .cpp
│   │   ├── controller.h / .cpp
│   │   ├── local_ui.h / .cpp
│   │   ├── local_portal.h / .cpp
│   │   └── blynk_manager.h / .cpp
│   ├── 01_hardware_test/                      # Sketch kiểm tra phần cứng độc lập
│   └── 02_sensor_calibration/                 # Sketch hiệu chuẩn cảm biến độc lập
├── report/                                    # Tài liệu báo cáo Markdown tham khảo
└── tools/                                     # Script Python log Serial, tính sai số & vẽ sơ đồ
    ├── serial_logger.py
    ├── analyze_test_data.py
    ├── generate_diagrams.py
    └── sample_experiment_data.csv
```

---

## 2. Tính năng chính của hệ thống

- **Giám sát 5 thông số nước (ESP32-C6):** Nhiệt độ (`DS18B20`, 1-Wire), Độ pH (`PH-4502C`, bù nhiệt Nernst), Độ đục (`TSW-20M`), Mực nước bể chính và Mực nước bồn dự phòng (cấp nguồn xung 15 ms chống ăn mòn và triệt vòng đất).
- **Xử lý tín hiệu & truyền tin tin cậy:** Lọc số hai lớp `Median-7 + EMA`, hiệu chuẩn 2 điểm lưu `NVS`, đóng gói nhị phân `52 B + CRC-16/CCITT-FALSE` truyền qua `ESP-NOW 2,4 GHz` kèm tự động dò kênh Wi-Fi `1–13`.
- **Điều khiển thời gian thực đa nhân FreeRTOS (ESP32-S3):**
  - **Core 1:** Thu `ESP-NOW`, thuật toán điều khiển tự động có xác nhận vượt ngưỡng `≥ 5 s` và độ trễ `Hysteresis`, điều khiển 4 tải 5 V DC qua 4 kênh Relay cách ly quang (Bơm cấp, Bơm xả/lọc, Máy sục khí, Quạt làm mát), 5 lớp khóa liên động an toàn (`Safety Interlock`: khóa xả `< 15%`, khóa cấp khi bồn DP `< 15%` hoặc bể `≥ 95%`, Timeout `180 s`, `Link-Loss > 8 s`), `Offline Auto-Fallback (600 s)`, màn hình `LCD 16x2 I2C (0x20)`, còi/LED, 6 nút nhấn độc lập và `TWDT (10 s)`.
  - **Core 0:** Kết nối Wi-Fi không chặn, đồng bộ **Blynk IoT (`V0–V12`)** tách bạch 3 nhóm cảnh báo (`V8/V11/V12`), và tự động bật trang **Web cục bộ SoftAP (`HoCaRoPhi_Local` – `http://192.168.4.1`)** sau `60 s` mất mạng.

---

## 3. Hướng dẫn cấu hình & nạp firmware (Arduino IDE 2.x)

1. **Cấu hình thông tin Wi-Fi & Blynk (bảo mật):**
   - Sao chép `firmware/aquaculture_esp32s3/secrets.h.example` thành `firmware/aquaculture_esp32s3/secrets.h` (file này đã được đưa vào `.gitignore` để không đẩy mật khẩu/token lên GitHub).
   - Điền `BLYNK_TEMPLATE_ID`, `BLYNK_TEMPLATE_NAME`, `BLYNK_AUTH_TOKEN`, `WIFI_SSID`, `WIFI_PASS`.
2. **Nạp trạm Gateway (`ESP32-S3`):**
   - Mở `firmware/aquaculture_esp32s3/aquaculture_esp32s3.ino`
   - Chọn **Board:** `ESP32S3 Dev Module`, **Partition Scheme:** `Huge APP (3MB No OTA/1MB SPIFFS)` → Upload.
3. **Nạp nút cảm biến (`ESP32-C6`):**
   - Mở `firmware/node_sensor_esp32c6/node_sensor_esp32c6.ino`, kiểm tra `GATEWAY_S3_MAC` trong `config_c6.h`.
   - Chọn **Board:** `ESP32C6 Dev Module`, **USB CDC On Boot:** `Enabled` → Upload.
4. **Hiệu chuẩn cảm biến qua Serial Monitor (`115200 baud` trên ESP32-C6):**
   - Dùng các lệnh: `cal`, `div 2.0`, `p7`, `p4`, `tc`, `td <NTU>`, `we`, `wf`, `re`, `rf`, `save`.
