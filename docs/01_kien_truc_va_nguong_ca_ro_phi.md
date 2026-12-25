# Giai đoạn 1: Kiến trúc Hệ thống, Ngưỡng Sinh học Cá Rô Phi & Sơ đồ Chân ESP32-S3

Tài liệu này cụ thể hóa **Giai đoạn 1** của Nhóm 5 cho đối tượng nuôi thử nghiệm là **Cá rô phi (*Oreochromis niloticus*)**, kết hợp vi điều khiển **ESP32-S3** và nền tảng **Blynk IoT**.

---

## 1. Thông số môi trường chuẩn cho Cá Rô Phi (*Oreochromis niloticus*)

Cá rô phi là loài cá nước ngọt chịu được biên độ môi trường tương đối rộng nhưng sinh trưởng tối ưu, ít nhiễm bệnh và ăn khỏe nhất trong vùng thông số chuẩn dưới đây. Hệ thống thiết kế theo **3 vùng ngưỡng** kết hợp **độ trễ (Hysteresis)** để chống hiện tượng đóng/ngắt Relay liên tục khi giá trị đo dao động quanh biên ngưỡng.

| Thông số | Vùng tối ưu (Bình thường) | Vùng cảnh báo (Bắt đầu can thiệp) | Vùng nguy hiểm (Khẩn cấp) | Độ trễ (Hysteresis) | Hành động tự động của hệ thống |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Nhiệt độ nước** | `25.0 – 30.0 °C` | `< 22.0 °C` hoặc `> 32.0 °C` | `< 18.0 °C` hoặc `> 35.0 °C` | `0.8 °C` | Khi `> 32.0 °C`: bật **Máy sục khí** (tăng oxy hòa tan) + mở **Bơm cấp** châm nước mát (dừng khi mực nước `≥ 85%`, chỉ cho bật lại khi `≤ 80%`). Khi `< 22.0 °C`: bật cảnh báo & cổng phụ `AUX` (nếu đấu sưởi). |
| **Độ pH** | `6.5 – 8.5` | `< 6.5` hoặc `> 8.5` | `< 5.5` hoặc `> 9.5` | `0.2 pH` | Khi lệch vùng `6.5–8.5` liên tục `> 5 giây`: kích hoạt cảnh báo Blynk + Còi/LED tại chỗ, bật **Máy sục khí** để ổn định tuần hoàn khí $CO_2$/oxy (tránh châm hóa chất tự động gây sốc cá trên mô hình nhỏ). |
| **Độ đục (Turbidity)** | `≤ 50 NTU` | `> 80 NTU` | `> 150 NTU` | `10.0 NTU` | Khi `> 80 NTU`: bật **Bơm xả / Lọc tuần hoàn** + **Máy sục khí**, phát cảnh báo; tắt khi độ đục giảm về `≤ 70 NTU`. |
| **Mực nước bể mô phỏng** | `40% – 85%` | `< 30%` (thiếu nước) hoặc `> 90%` (cao) | `< 15%` (cạn khẩn cấp) hoặc `≥ 95%` (sắp tràn) | Bơm cấp: bật `< 30%`, tắt `≥ 75%`<br>Bơm xả: bật `> 90%`, tắt `≤ 80%` | **Khóa an toàn (Safety Interlock)** luôn có hiệu lực ở cả chế độ Auto lẫn Manual: cấm **Bơm xả/lọc** khi `< 15%` (chống cháy bơm chạy khô); cấm **Bơm cấp** khi `≥ 95%` (chống tràn bể). |

### Nguyên tắc chống nhiễu và bảo vệ thiết bị
1. **Lọc số 2 lớp:** Mỗi chu kỳ lấy mẫu sử dụng bộ lọc trung vị 7 mẫu (`Median Filter`, loại bỏ xung gai đột biến, có chặn `NaN`/`Inf`) kết hợp trung bình trượt hàm mũ (`EMA`, $\alpha = 0.30$ cho Nhiệt độ & Mực nước; $\alpha = 0.25$ cho pH & Độ đục) làm mượt tín hiệu.
2. **Bù nhiệt độ cho đầu dò pH:** Điện cực thủy tinh pH thay đổi độ dốc theo phương trình Nernst:
   $$S(T) = S_{25^\circ C} \times \frac{T + 273.15}{298.15}$$
   Giá trị nhiệt độ $T$ lấy trực tiếp từ cảm biến `DS18B20` để hiệu chỉnh pH chính xác hơn.
3. **Xác nhận vượt ngưỡng (`ALERT_CONFIRM_MS = 5000 ms`):** Thông số phải vượt ngưỡng liên tục tối thiểu 5 giây mới chuyển trạng thái cảnh báo/đóng tải, tránh kích hoạt nhầm do sóng nước hoặc bọt khí đi ngang đầu dò.
4. **Giới hạn thời gian chạy bơm (`PUMP_MAX_RUNTIME_MS = 180000 ms`):** Nếu bơm cấp hoặc bơm xả chạy liên tục quá 3 phút mà mực nước không đổi (nguy cơ kẹt cảm biến hoặc tuột ống), hệ thống tự ngắt bơm, khóa interlock và báo lỗi lên Blynk.

---

## 2. Kiến trúc hệ thống tổng thể & Kiến trúc phần mềm FreeRTOS

### 2.1. Sơ đồ khối phần cứng

```mermaid
flowchart LR
    subgraph PWR["Khối Nguồn Tách Biệt"]
        P12["Nguồn 12V DC"] --> BUCK["Mạch hạ áp Buck 5V / 3A"]
        P12 --> RELAY_PWR["Nguồn 12V cho Bơm & Sục khí"]
        BUCK --> AMS["Ổn áp 3.3V trên Board ESP32-S3"]
    end

    subgraph SENS["Khối Cảm Biến & Giao Tiếp Tại Chỗ"]
        DS["DS18B20 (OneWire - GPIO 7)"]
        PH["Module pH + Chia áp / ADS1115"]
        TURB["Độ đục + Chia áp / ADS1115"]
        WL["Mực nước mạch in đỏ (GPIO 6 & 10)"]
        UI["LCD I2C + Nút nhấn + Còi/LED"]
    end

    subgraph MCU["Bộ Điều Khiển Trung Tâm ESP32-S3"]
        C1["Core 1: Cảm biến, Lọc nhiễu, Thuật toán Auto, Safety Interlock, LCD/Nút, NVS, Watchdog"]
        C0["Core 0: Wi-Fi Non-blocking, Kết nối Blynk Cloud, Sync V0..V9, LogEvent"]
        C1 <-->|"SharedState + FreeRTOS Mutex"| C0
    end

    subgraph ACT["Khối Chấp Hành (Cách ly quang Opto)"]
        RL1["Relay 1: Bơm cấp 12V"]
        RL2["Relay 2: Bơm xả/lọc 12V"]
        RL3["Relay 3: Máy sục khí 12V"]
        RL4["Relay 4: Dự phòng AUX"]
    end

    SENS --> C1
    C1 --> ACT
    C0 <-->|"Internet / TLS"| BLYNK["Blynk Cloud & Mobile/Web App"]
```

### 2.2. Vì sao tách Core 1 và Core 0 trên ESP32-S3?
* **Đảm bảo tính năng "Chạy độc lập khi mất Internet" (Cái mới của đề tài):** Mọi tác vụ đọc cảm biến, tính ngưỡng, bật tắt relay, đọc nút nhấn và hiển thị LCD chạy hoàn toàn trên **Core 1** với độ ưu tiên cao hơn (`priority = 2`).
* **Không bao giờ treo điều khiển vì Wi-Fi yếu:** Task mạng trên **Core 0** (`priority = 1`) sử dụng cơ chế kết nối lại không chặn (`non-blocking`). Nếu mất Wi-Fi ở ao nuôi hoặc ở hội đồng bảo vệ, Core 1 vẫn kiểm soát bể cá rô phi bình thường và tự động đồng bộ lại ngay khi có mạng.
* **Hardware Watchdog Timer (TWDT):** Core 1 giám sát bằng Watchdog phần cứng (`10 giây`), tự khởi động lại chip về trạng thái an toàn nếu xảy ra treo ngoại vi hiếm gặp.

---

## 3. Bảng phân chân GPIO an toàn cho ESP32-S3 (Pinout Map)

> **Lưu ý quan trọng về phần cứng ESP32-S3:**
> - **Tuyệt đối tránh** các chân Strapping boot (`GPIO 0, 3, 45, 46`), chân Flash/PSRAM SPI (`GPIO 26–37` trên nhiều biến thể WROOM-1 N8R8 / Octal PSRAM) và chân USB JTAG (`GPIO 19, 20`).
> - **Cấm dùng kênh ADC2 (`GPIO 11–20`)** để đọc cảm biến Analog vì `ADC2` xung đột phần cứng hoặc bị vô hiệu hóa khi bật Wi-Fi trên ESP32. Tất cả chân Analog dưới đây đều nằm trên **`ADC1` (`GPIO 1–10`)**.

| GPIO ESP32-S3 | Chức năng trong hệ thống | Giao tiếp / Đặc tính | Ghi chú đấu nối & bảo vệ |
| :---: | :--- | :--- | :--- |
| **GPIO 4** | Cảm biến **pH** (ngõ ra Analog `Po`) | `ADC1_CH3` (Analog in) | Nếu dùng ADC nội ESP32-S3 (`USE_ADS1115 = 0`), **bắt buộc dùng cầu chia áp `10kΩ / 10kΩ`** (`DEFAULT_DIV_RATIO = 2.00f`) để hạ áp `0–5.0V` về `0–2.50V` an toàn cho chân `3.3V`. Nếu dùng `ADS1115` (`USE_ADS1115 = 1`), đấu về `A0` của ADS1115. |
| **GPIO 5** | Cảm biến **Độ đục** (`AO`) | `ADC1_CH4` (Analog in) | Module độ đục cấp nguồn `5V` xuất áp `0–4.5V` → **bắt buộc dùng cầu chia áp `10kΩ / 10kΩ`** (`DEFAULT_DIV_RATIO = 2.00f`, áp vào `≤ 2.25V`) trước khi vào `GPIO 5`, hoặc đấu vào `A1` của `ADS1115`. |
| **GPIO 6** | Cảm biến **Mực nước mạch in đỏ** (ngõ ra `S`) | `ADC1_CH5` (Analog in) | Nối **trực tiếp** chân `S` vào `GPIO 6` (KHÔNG cần chia áp vì nguồn cấp từ `GPIO 10` là `3.3V`). Đã lọc `Median-7 + EMA`. |
| **GPIO 7** | Cảm biến **Nhiệt độ nước DS18B20** | OneWire (DQ) | Dùng **điện trở kéo lên `4.7kΩ` nối giữa `GPIO 7` và `3.3V`**. Không nối kéo lên `5V`. |
| **GPIO 8** | Bus **I2C SDA** (Màn hình LCD + ADS1115) | I2C Data (chân I2C mặc định của ESP32-S3) | Dùng chung cho `LCD I2C` (`0x20`/`0x27`/`0x3F`) và `ADS1115` (`0x48`). Khuyên dùng mạch chuyển mức I2C hoặc nối kéo lên `3.3V` cho ADS1115. |
| **GPIO 9** | Bus **I2C SCL** (Màn hình LCD + ADS1115) | I2C Clock (chân I2C mặc định của ESP32-S3) | Đi dây ngắn (`< 20 cm`), tránh đi sát dây nguồn động cơ 12V. |
| **GPIO 10** | Nguồn xung **Cảm biến Mực nước (`PIN_WL_PWR`)** | Digital Output (`3.3V`) | Nối vào chân **`+` (VCC)** của module cảm biến mực nước đỏ. Chỉ bật `HIGH` trong `15 ms` lúc đo (sau khi đọc xong pH & Độ đục) để **chống ăn mòn điện phân** và **chống nhiễu chéo sang đầu dò pH**! |
| **GPIO 11** | *(Trống / Dự phòng)* | – | Đã bỏ cảm biến siêu âm, không cần mạch chia áp ECHO. |
| **GPIO 12** | **Relay 1 – Bơm cấp nước (`PUMP_IN`)** | Digital Output | Khởi tạo mức OFF trước khi cấu hình OUTPUT để chống nháy bơm khi bật nguồn. |
| **GPIO 13** | **Relay 2 – Bơm xả / Lọc nước (`PUMP_OUT`)** | Digital Output | Có khóa an toàn cấm chạy khi mực nước `< 15%`. |
| **GPIO 14** | **Relay 3 – Máy sục khí (`AERATOR`)** | Digital Output | Chạy khi nhiệt độ cao, độ đục cao, pH lệch ngưỡng hoặc điều khiển tay. |
| **GPIO 15** | **Relay 4 – Thiết bị phụ (`AUX`)** | Digital Output | Dự phòng cho sưởi bể mùa lạnh hoặc đèn/lọc phụ. |
| **GPIO 16** | **Còi cảnh báo tại chỗ (`BUZZER`)** | Digital Output | Hỗ trợ tắt tiếng tạm thời bằng nút `BTN_ACTION` hoặc hết báo động. |
| **GPIO 17** | **Đèn LED trạng thái cảnh báo (`ALERT_LED`)** | Digital Output | Nhấp nháy chậm khi cảnh báo, nhanh khi vượt ngưỡng khẩn cấp / khóa an toàn. |
| **GPIO 18** | **Nút nhấn chế độ (`BTN_MODE`)** | Digital Input (`INPUT_PULLUP`) | Đấu nút nhấn giữa `GPIO 18` và `GND`. Nhấn ngắn: đổi trang LCD; Nhấn giữ ≥ 1.5s: đổi `AUTO ↔ MANUAL`. |
| **GPIO 21** | **Nút nhấn tác vụ (`BTN_ACTION`)** | Digital Input (`INPUT_PULLUP`) | Đấu nút nhấn giữa `GPIO 21` và `GND`. Khi có còi: nhấn để tắt còi. Khi ở `MANUAL`: nhấn ngắn để luân phiên bật/tắt tải tại chỗ. |

---

## 4. Danh mục linh kiện kiểm tra thực tế (BOM Checklist)

Trước khi bước sang Giai đoạn 2 đấu nối, nhóm kiểm tra đối chiếu bộ linh kiện đang có với danh sách chuẩn sau:

- [ ] **Vi điều khiển:** 01 x Board `ESP32-S3 DevKit` (chân 44-pin thông dụng có cổng USB-C/UART).
- [ ] **Cảm biến nhiệt độ:** 01 x `DS18B20` đầu dò inox chống nước + 01 x điện trở `4.7kΩ`.
- [ ] **Cảm biến pH:** 01 x Board khuếch đại pH (thường là `PH-4502C` hoặc DFRobot) + Đầu dò BNC + Bộ gói bột/dung dịch chuẩn **pH 4.01, 6.86, 9.18**.
- [ ] **Cảm biến độ đục:** 01 x Cảm biến độ đục quang học (`TSW-20M` / `SEN0189` kèm mạch chuyển đổi).
- [ ] **Cảm biến mực nước:** 01 x Module cảm biến mực nước mạch in đỏ 3 chân (`S / + / -`, vùng đo ~40 mm, cấp nguồn xung `3.3V` từ `GPIO 10`).
- [ ] **Mở rộng ADC (khuyến nghị nếu có):** 01 x Module `ADS1115` 16-bit I2C. *(Firmware hỗ trợ cả `USE_ADS1115 = 1` và đọc trực tiếp qua `ADC1` `USE_ADS1115 = 0`)*.
- [ ] **Giao tiếp tại chỗ:** 01 x `LCD 16x2` (hoặc `20x4`) kèm mạch `I2C PCF8574`, 02 x nút nhấn nhả, 01 x Còi chip 3.3V/5V, 01 x LED + điện trở `220Ω–330Ω`.
- [ ] **Khối công suất & Chấp hành:** 01 x Module Relay 4 kênh có cách ly quang (`Optocoupler`, jumper `JD-VCC`), 02 x Bơm chìm mini `12V DC`, 01 x Máy sục khí `12V DC` (hoặc bơm khí 5V/12V).
- [ ] **Khối nguồn & Bảo vệ tín hiệu:** 01 x Nguồn tổ ong/Adapter `12V DC (≥ 3A–5A)`, 01 x Mạch hạ áp `Buck LM2596 / XL4015` chỉnh chuẩn `5.0V`, các cặp điện trở chia áp `10kΩ / 10kΩ` (`div = 2.0`), tụ lọc `100µF` & `0.1µF`, hộp nhựa kỹ thuật chống bắn nước.

---

## 5. Bảng thông số ngưỡng & cấu hình đang cài đặt trong Firmware hiện tại

Bảng dưới đây đồng bộ trực tiếp với [config.h](../firmware/aquaculture_esp32s3/config.h), [storage.cpp](../firmware/aquaculture_esp32s3/storage.cpp), [sensors.cpp](../firmware/aquaculture_esp32s3/sensors.cpp) và [ds18b20_driver.cpp](../firmware/aquaculture_esp32s3/ds18b20_driver.cpp):

### 5.1. Ngưỡng kiểm soát môi trường & Khóa an toàn (NVS `aqua_cfg`)

| Module / Thông số | Ngưỡng cảnh báo mặc định | Ngưỡng tắt (Hysteresis) | Ngưỡng khẩn cấp (`CRITICAL`) | Miền cho phép đổi qua Blynk `V9` |
| :--- | :---: | :---: | :---: | :---: |
| **Nhiệt độ (DS18B20)** | `< 22.0 °C` / `> 32.0 °C` | `≥ 22.8 °C` / `≤ 31.2 °C` (`±0.8 °C`) | `< 18.0 °C` / `> 35.0 °C` | `10.0 – 45.0 °C` (`high - low > 1.0`) |
| **Độ pH (PH-4502C)** | `< 6.5` / `> 8.5` | `≥ 6.7` / `≤ 8.3` (`±0.2 pH`) | `< 5.5` / `> 9.5` | `3.0 – 11.0` (`high - low > 0.3`) |
| **Độ đục (TSW-20M)** | `> 80.0 NTU` | `≤ 70.0 NTU` (`-10.0 NTU`) | `> 150.0 NTU` | `10.0 – 800.0 NTU` |
| **Mực nước (Mạch in đỏ)** | `< 30%` / `> 90%` | Bơm cấp tắt `≥ 75%`<br>Bơm xả tắt `≤ 80%`<br>Hạ nhiệt dừng `≥ 85%` (bật lại `≤ 80%`) | `< 15%` (khóa Bơm xả)<br>`≥ 95%` (khóa Bơm cấp) | `15% – 95%` (`high - low > 10%`) |

### 5.2. Ngưỡng hợp lệ tín hiệu, Hiệu chuẩn mặc định (NVS `aqua_cal`) & Định thời

| Nhóm tham số | Hằng số / Trường | Giá trị hiện tại | Ý nghĩa vận hành |
| :--- | :--- | :---: | :--- |
| **Cầu chia áp ADC1** | `DEFAULT_DIV_RATIO` | `2.00f` (`10kΩ / 10kΩ`) | Áp dụng cho pH (`GPIO 4`) & Độ đục (`GPIO 5`); `1.00f` nếu bật `USE_ADS1115` |
| **Dải ADC hợp lệ** | `readAnalogVolts()` | pH: `(0.02V .. 3.15V)`<br>Độ đục: `(0.005V .. 3.15V)`<br>Mực nước: `≤ 3.25V` | Ngoài dải → đánh dấu `Valid = false`, LCD báo `ERR`, ngừng đẩy số giả lên Blynk |
| **Chẩn đoán DS18B20** | `Ds18b20Driver` | Chờ `800 ms`, loại `85.0 °C`, `ALL_ZERO`, `ALL_FF`, `BUS_SHORT_LOW`, lỗi sau `4` lần liên tiếp | Tự retry `startConversion()` mỗi giây, tự phục hồi khi cắm lại dây |
| **Hiệu chuẩn mặc định** | `phV7` / `phSlope` | `2.500 V` / `-0.171 V/pH` (`25 °C`) | Bù nhiệt Nernst tự động theo DS18B20 |
| **Hiệu chuẩn mặc định** | `turbClearV` / `turbScale` | `4.100 V` / `250.0 NTU/V` | Dải quy đổi `0 – 1000 NTU` |
| **Hiệu chuẩn mặc định** | `wlVoltMin` / `wlVoltMax` | `0.100 V` / `2.100 V` (`4.0 cm`) | Cấp nguồn xung `3.3V` (`GPIO 10`) trong `15 ms` |
| **Định thời điều khiển** | `SENSOR_SAMPLE_INTERVAL_MS` / `ALERT_CONFIRM_MS` | `1 s` / `5 s` | Lấy mẫu mỗi giây, xác nhận vượt ngưỡng liên tục 5 giây |
| **Định thời bảo vệ** | `PUMP_MAX_RUNTIME_MS` / `WDT_TIMEOUT_SEC` | `180 s` (3 phút) / `10 s` | Timeout bơm cấp/xả chống kẹt cảm biến; Watchdog phần cứng Core 1 |
| **Sục khí định kỳ** | `AERATOR_PERIOD_ON_MS` / `CYCLE_MS` | `5 phút BẬT` / `15 phút chu kỳ` | Chạy duy trì oxy hòa tan khi mọi thông số bình thường |
| **Truyền thông Blynk** | `BLYNK_PUBLISH_INTERVAL_MS` / `WRITE_PACE_MS` / `EVENT_COOLDOWN_MS` | `5 s` / `120 ms` / `5 phút` | Tối ưu gói Blynk Free `V0–V9`, chống flood & spam thông báo |
