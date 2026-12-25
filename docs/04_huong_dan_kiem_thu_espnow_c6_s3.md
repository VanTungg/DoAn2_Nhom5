# Hướng dẫn Triển khai & Kiểm thử Mô hình 2 Node ESP-NOW (ESP32-C6 ↔ ESP32-S3)

Tài liệu hướng dẫn nạp code, đấu nối và chạy 4 bài kiểm thử thực tế cho kiến trúc tách rời **Node Cảm biến (`ESP32-C6`)** và **Gateway Điều khiển (`ESP32-S3`)** sử dụng giao thức **ESP-NOW**.

---

## 1. Cấu trúc mã nguồn vừa tạo

| Thành phần | Đường dẫn | Vai trò |
| :--- | :--- | :--- |
| **Giao thức nhị phân chung** | `firmware/node_sensor_esp32c6/espnow_protocol.h` & `firmware/aquaculture_esp32s3/espnow_protocol.h` | Struct `AquaSensorPacket` (`50 byte`, `v2`) + `CRC-16/CCITT` + `DATA / PING / PONG`. |
| **Node Cảm biến ESP32-C6** | `firmware/node_sensor_esp32c6/` (`node_sensor_esp32c6.ino`, `config_c6.h`, `sensors_c6.*`, `storage_c6.*`, `ds18b20_driver.*`) | Đọc 5 cảm biến (4 cảm biến bể chính + mực nước bồn dự phòng), lọc Median-7 + EMA, bù nhiệt Nernst, tích hợp CLI hiệu chuẩn (`p7/p4/p9/tc/td/we/wf/re/rf/div/save`), gửi ESP-NOW mỗi `1s`, tự dò kênh Wi-Fi `1..13` (*Auto Channel Hunt*) & lưu NVS `lastCh`. |
| **Gateway ESP32-S3** | `firmware/aquaculture_esp32s3/` (thêm `espnow_rx.h/.cpp` & cờ `SENSOR_SOURCE_ESPNOW` trong `config.h`) | Thu gói ESP-NOW, trả `PONG` xác nhận kênh, giữ nguyên `controller.cpp` + `local_ui.cpp` + `blynk_manager.cpp`, bổ sung **Khóa Bơm cấp khi bồn dự phòng `< 15%`** & **Link-Loss Fail-safe 8 giây**. |

> **Chế độ mặc định hiện tại:** Trong `firmware/aquaculture_esp32s3/config.h`, cờ `#define SENSOR_SOURCE_ESPNOW` đang đặt **`1`** (chạy mô hình 2 bo ESP-NOW), còn trong `config_c6.h`, `SIMULATION_MODE_C6` đặt **`0`** (đọc 5 cảm biến thật) và `GATEWAY_S3_MAC` đã điền sẵn `{0xD8, 0x85, 0xAC, 0xCA, 0x76, 0x34}`. Chỉ đổi `SENSOR_SOURCE_ESPNOW` về `0` nếu muốn quay lại chạy độc lập 1 bo ESP32-S3.

---

## 2. Yêu cầu môi trường Arduino IDE

1. **Board Manager (`esp32` by Espressif):** Phiên bản **`>= 3.0.x`** (bắt buộc để hỗ trợ ESP32-C6; code đã xử lý tương thích tự động cho cả Core `3.0–3.2` lẫn `3.3+`).
2. **Cấu hình nạp cho ESP32-C6 (`node_sensor_esp32c6.ino`):**
   - Board: **`ESP32C6 Dev Module`**
   - **USB CDC On Boot:** **`Enabled`** *(rất quan trọng nếu cắm qua cổng USB native của C6 để hiện Serial Monitor!)*
   - Partition Scheme: Khuyến nghị **`Huge APP`** hoặc **`Minimal SPIFFS`** *(vì `Default 4MB with spiffs` đã sử dụng >83% Flash khi bật đủ ESP-NOW + NVS + CLI hiệu chuẩn)*.
3. **Cấu hình nạp cho ESP32-S3 (`aquaculture_esp32s3.ino`):** Giữ nguyên cấu hình cũ (`ESP32S3 Dev Module`, `USB CDC On Boot: Enabled`).

---

## 3. Bảng đấu nối phần cứng cho Node ESP32-C6

*(Chỉ cần đấu ở Bước 3 khi chuyển từ giả lập sang cảm biến thật; tuyệt đối tránh `GPIO 8, 9, 15` trên ESP32-C6 vì là strapping pins.)*

| Thiết bị | Chân tín hiệu trên ESP32-C6 | Lưu ý điện áp & bảo vệ |
| :--- | :---: | :--- |
| **Cảm biến pH (`PH-4502C` – chân `Po`)** | **`GPIO 0`** (`ADC1_CH0`) | Bắt buộc qua cầu chia áp **`10kΩ / 10kΩ`** (`div = 2.0`, áp vào ≤ 2.5V). |
| **Cảm biến Độ đục (`TSW-20M` – chân `AO`)** | **`GPIO 1`** (`ADC1_CH1`) | Bắt buộc qua cầu chia áp **`10kΩ / 10kΩ`** (`div = 2.0`, áp vào ≤ 2.5V). |
| **Cảm biến Mực nước bể chính (chân `S`)** | **`GPIO 2`** (`ADC1_CH2`) | Nối thẳng (đầu ra `0..3.3V`). |
| **Nguồn xung Mực nước bể chính (chân `+`)** | **`GPIO 4`** | Chỉ bật `3.3V` trong `15 ms` cuối chu kỳ để chống ăn mòn & triệt Ground Loop. |
| **Cảm biến Mực nước bồn dự phòng (chân `S`)** | **`GPIO 5`** (`ADC1_CH5`) | Nối thẳng (đầu ra `0..3.3V`); bồn `< 15%` khóa cứng `Bơm cấp` (`AUTO & MANUAL`). |
| **Nguồn xung Mực nước bồn dự phòng (chân `+`)** | **`GPIO 6`** | Cấp nguồn xung `3.3V` trong `15 ms` độc lập (luôn tắt nguồn kia trước khi đo). |
| **Cảm biến Nhiệt độ `DS18B20` (Data)** | **`GPIO 3`** | 1-Wire Open-Drain + điện trở kéo **`4.7kΩ`** lên `3.3V`. |
| **Nguồn nuôi Node C6** | `5V` & `GND` | Dùng adapter `5V/1A` sạch **tách riêng** khỏi nguồn `12V / JD-VCC` của ESP32-S3. |

---

## 4. Quy trình kiểm thử 4 bước (Từ giả lập → Thực tế)

### Bước 1 — Bật chế độ thu trên ESP32-S3 & Lấy địa chỉ MAC
1. **Kiểm tra cấu hình trên ESP32-S3 & Xác nhận địa chỉ MAC:**
   Trong `firmware/aquaculture_esp32s3/config.h`, cờ `#define SENSOR_SOURCE_ESPNOW 1` đã được bật sẵn.
2. Nạp `aquaculture_esp32s3.ino` vào ESP32-S3, mở **Serial Monitor (`115200 baud`)** (hoặc gõ lệnh `mac`) để đối chiếu MAC (mạch hiện tại là `D8:85:AC:CA:76:34`).
3. Nếu thay bo ESP32-S3 khác, copy dòng mảng 6 byte in ra trên Serial vào `GATEWAY_S3_MAC[6]` trong `config_c6.h`, ví dụ:
   ```cpp
   static const uint8_t GATEWAY_S3_MAC[6] = {0xD8, 0x85, 0xAC, 0xCA, 0x76, 0x34};
   ```

### Bước 2 — Test truyền ESP-NOW + Blynk bằng dữ liệu giả lập (tùy chọn trước khi đấu cảm biến)
1. Mở `firmware/node_sensor_esp32c6/config_c6.h`:
   - Kiểm tra `GATEWAY_S3_MAC[6]` khớp với MAC của ESP32-S3 (mặc định đã điền `{0xD8, 0x85, 0xAC, 0xCA, 0x76, 0x34}`).
   - Nếu muốn test giả lập trước khi gắn cảm biến thật, tạm đổi `#define SIMULATION_MODE_C6 1` (hiện đang để mặc định `0` cho cảm biến thật).
2. Nạp `node_sensor_esp32c6.ino` vào ESP32-C6, mở Serial Monitor của cả 2 bo:
   - Trên **C6**, quan sát log: `[ESP-NOW] DA TIM THAY Gateway ESP32-S3 tai kenh X (PONG)!` và `[TX #5 | ChX] OK`.
   - Trên **S3**, gõ `espnow` và `status` → kiểm tra `ONLINE`, `CRC_ERR=0`, `LOST=0`, và số đo (`~27.5°C`, `pH ~7.3`, `~28 NTU`, `~64%`) đẩy lên **Blynk.Console (`V0–V3`)** bình thường.
3. Thử tiêm lỗi từ xa trên Serial của **ESP32-C6**:
   - Gõ `sim wl_lo` (mực nước tụt về `18% < 30%`) → chờ 5 giây, kiểm chứng ESP32-S3 tự kích **Relay Bơm cấp (`BomCap=1`)**!
   - Gõ tiếp `sim res_lo` (bồn dự phòng tụt về `10% < 15%`) → kiểm chứng **Safety Interlock** trên S3 lập tức **khóa cứng `BomCap=0`**, LCD/Serial/`V8` báo **`Khoa bom cap: bon DP <15%`** (hiệu lực cả ở `AUTO` lẫn `MANUAL`).
   - Gõ `sim clear` → mực nước và bồn dự phòng hồi về bình thường (`~64%`, `~78%`) và hệ thống ổn định lại.

### Bước 3 — Kiểm chứng tự động dò kênh Wi-Fi, Cảm biến thật & Hiệu chuẩn ngay trên C6
1. **Test Auto Channel Hunt:** Đổi Wi-Fi của ESP32-S3 sang một mạng khác (vd hotspot 4G khác kênh Wi-Fi) → chờ tối đa ~4–5 giây, quan sát C6 tự báo mất ACK/PONG 3 lần → tự quét kênh `1..13` trong **`~1.17s`** (`13 kênh × 90 ms`) → bắt lại đúng kênh mới của S3 và truyền `OK` trở lại.
2. **Chạy & Hiệu chuẩn 5 cảm biến thật trên Node C6:** Đấu 5 cảm biến vào ESP32-C6 theo bảng Mục 3, kiểm tra `#define SIMULATION_MODE_C6 0` trong `config_c6.h` và nạp lên C6.
3. Mở Serial Monitor của **ESP32-C6 (`115200 baud`)** và hiệu chuẩn lưu trực tiếp vào NVS `"aqua_cal"` của C6 bằng các lệnh tích hợp:
   - `cal` : Xem hệ số hiện tại; `div 2.0` : Đặt tỉ số chia áp (10kΩ/10kΩ).
   - `p7` → `p4` (hoặc `p9`) : Hiệu chuẩn pH 2 điểm có bù nhiệt DS18B20.
   - `tc` → `td 100` : Hiệu chuẩn độ đục tại 0 NTU và mẫu tham chiếu.
   - `we` → `wf` : Hiệu chuẩn mực nước bể chính khô (`0%`) và ngập `40 mm` (`100%`).
   - `re` → `rf` : Hiệu chuẩn mực nước bồn dự phòng khô (`0%`) và ngập `40 mm` (`100%`).
   - `save` : Lưu cố định vào Flash NVS của C6 (`reset` để khôi phục mặc định trong RAM).

### Bước 4 — Kiểm chứng an toàn mất sóng (`Link-Loss Fail-safe 8 giây`)
1. Khi cả 2 bo đang chạy chế độ **AUTO**, rút cáp nguồn của **ESP32-C6**.
2. Đếm đúng **8 giây** → kiểm chứng trên **ESP32-S3**:
   - Serial in: `[ESP-NOW] MAT KET NOI Node C6 (>8s) -> Kich hoat Link-Loss Fail-safe!`
   - Bốn cờ `Valid` về `0` → `controller.cpp` lập tức **khóa Bơm cấp & Bơm xả (`OFF`)** ở AUTO.
   - LCD hiển thị **`MAT KET NOI C6!`** / **`Khoa bom AUTO`**; ô `V8` trên Blynk báo **`Mat ket noi Node C6 | AUTO`**, ngừng đẩy số giả lên `V0–V3` và gửi thông báo sự kiện `water_level_alert` lên Blynk App/Web.
3. Cắm lại nguồn ESP32-C6 → trong vòng **~2–3 giây**, kết nối tự khôi phục bình thường!
