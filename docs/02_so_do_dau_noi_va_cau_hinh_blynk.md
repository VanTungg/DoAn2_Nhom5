# Giai đoạn 2: Sơ đồ Đấu nối Phần cứng & Cấu hình Nền tảng Blynk IoT

Tài liệu hướng dẫn chi tiết từng dây đấu nối (an toàn cho ESP32-S3, chống nhiễu, chống cháy chân IO) và cách tạo Dashboard + Virtual Pins trên **Blynk Cloud** khớp 100% với firmware của Nhóm 5.

---

## Phần A: Đấu nối phần cứng chuẩn & Chống nhiễu

### 1. Nguyên tắc an toàn nguồn (Bắt buộc kiểm tra trước khi cấp điện)
1. **Chỉnh áp mạch hạ áp Buck trước khi nối vào ESP32-S3:** Cấp `12V` vào mạch Buck, dùng đồng hồ VOM đo đầu ra chỉnh biến trở về đúng **`5.00V`** trước khi hàn hoặc cắm vào chân `5V`/`VIN` của ESP32-S3 và cảm biến.
2. **Cách ly nguồn cuộn hút Relay (`JD-VCC`):**
   * Rút jumper nối giữa `VCC` và `JD-VCC` trên module Relay 4 kênh.
   * Chân `VCC` (logic) của module Relay nối về `3.3V` hoặc `5V` cùng mạch ESP32-S3; các chân `IN1..IN4` nối tới `GPIO 12..15`.
   * Chân `JD-VCC` và `GND` công suất cấp bằng nhánh `5V` riêng lấy từ đầu ra Buck (hoặc nguồn 5V phụ), **không lấy dòng kích relay qua chân 3.3V của board ESP32-S3**.
3. **Nguồn tải 12V DC (Bơm & Sục khí):**
   * Nối cực dương `+12V` từ Adapter/Nguồn tổ ong qua tiếp điểm thường mở **`COM` → `NO`** của từng Relay tới dây đỏ của Bơm/Sục khí; dây đen nối về `GND 12V`.
   * Khuyến khích lắp thêm **diode xung/chống ngược (như 1N4007 hoặc 1N5819)** mắc song song ngược chiều ngay tại hai đầu dây mỗi máy bơm DC 12V (cực vạch trắng Cathode nối phía `+`, Anode nối phía `-`) để dập xung điện áp ngược khi relay nhả, tránh treo LCD và reset ESP32-S3.

---

### 2. Bảng đấu nối từng khối linh kiện

#### 2.1. Cảm biến Nhiệt độ DS18B20 (`GPIO 7`)
| Chân DS18B20 | Màu dây phổ biến | Đấu tới ESP32-S3 |
| :--- | :--- | :--- |
| `VCC` | Đỏ | `3.3V` (ưu tiên dùng `3.3V` để đồng mức logic) |
| `DATA (DQ)` | Vàng hoặc Trắng | `GPIO 7` **+ 1 điện trở `4.7kΩ` kéo từ `GPIO 7` lên `3.3V`** |
| `GND` | Đen hoặc Xanh dương | `GND` |

#### 2.2. Cảm biến pH & Độ đục Analog
Hai module này thường sử dụng nguồn `5V` để mạch op-amp hoạt động ổn định, nên **điện áp ngõ ra có thể vượt quá `3.3V`** (đặc biệt độ đục ở nước trong đạt `~4.1–4.5V`, pH ở dung dịch kiềm có thể vượt `3.5V`).

* **Phương án 1: Dùng ADC nội ESP32-S3 (`#define USE_ADS1115 0`) — Bắt buộc gắn cầu chia áp**
  Mắc cầu phân áp $R_1 = 10\text{k}\Omega$ (từ ngõ ra cảm biến vào chân GPIO) và $R_2 = 10\text{k}\Omega$ (từ chân GPIO xuống `GND`), tỉ lệ chia $\frac{10}{10+10} = \frac{1}{2}$:
  - Khi cảm biến xuất `5.0V` → điện áp vào ESP32-S3 là `2.50V` (hoặc `4.5V` → `2.25V`, an toàn tuyệt đối và nằm trọn trong vùng tuyến tính tốt nhất của `ADC_11db`).
  - Trong `config.h`, giữ `#define DEFAULT_DIV_RATIO 2.00f` (hoặc cập nhật đúng tỉ số đo thực tế $(R_1 + R_2)/R_2$ qua lệnh Serial `div <x>`) để firmware tự nhân trả về điện áp gốc.
  - **Cảm biến pH (`Po`)** → qua chia áp → **`GPIO 4` (`ADC1_CH3`)**
  - **Cảm biến Độ đục (`AO`)** → qua chia áp → **`GPIO 5` (`ADC1_CH4`)**

* **Phương án 2: Dùng module ADS1115 16-bit (`#define USE_ADS1115 1`) — Khuyên dùng nếu có sẵn**
  - Cấp nguồn `ADS1115` bằng **`5.0V`** (nếu dùng chung nguồn cảm biến 5V) qua mạch chuyển mức I2C, **hoặc cấp `3.3V`** và vẫn gắn cầu chia áp nhẹ để tín hiệu vào `A0/A1` không vượt quá `VDD + 0.3V`.
  - Đấu `SDA` → `GPIO 8`, `SCL` → `GPIO 9`, `ADDR` → `GND` (địa chỉ I2C `0x48`).
  - Đấu `pH (Po)` → `A0`, `Turbidity (AO)` → `A1`, `WaterLevel Analog` (nếu có) → `A2`.

> **Cảnh báo nhiễu điện hóa trong cùng 1 bể nước:** Đầu dò `pH` rất nhạy với dòng rò từ các thiết bị khác trong nước (nhất là máy bơm chìm AC hoặc cảm biến điện dẫn). Vì nhóm dùng toàn bộ bơm `12V DC` và đầu dò `DS18B20` bọc inox cách điện tốt nên đã hạn chế phần lớn nhiễu. Nếu khi nhúng cả đầu dò pH và độ đục vào nước thấy giá trị pH nhảy loạn, hãy đặt hai đầu dò cách xa nhau tối thiểu `15 cm` và thêm tụ `0.1µF` lọc nhiễu ngay tại chân `Po` xuống `GND`.

#### 2.3. Cảm biến Mực nước mạch in đỏ 3 chân (`S / + / -`) — Cấp nguồn xung chống ăn mòn
> **Kỹ thuật tối ưu:** Không đấu chân `+` vào nguồn `3.3V`/`5V` thường trực! Thay vào đó đấu `+` vào **`GPIO 10` (`PIN_WL_PWR`)** để ESP32-S3 chỉ cấp điện `3.3V` đúng **`15 ms`** mỗi giây sau khi đã đo xong pH & Độ đục. Cách này **triệt tiêu ăn mòn điện phân** trên mạch đồng, **ngăn hoàn toàn nhiễu Ground Loop sang cảm biến pH**, và **không cần cầu chia áp** vì ngõ ra `S` luôn ≤ `3.3V`.

| Chân module mực nước đỏ | Đấu nối tới ESP32-S3 | Ghi chú quan trọng |
| :--- | :--- | :--- |
| **`S`** (Signal) | **`GPIO 6`** (`ADC1_CH5`) | Nối thẳng, không cần điện trở chia áp (`0 – 2.5V`). |
| **`+`** (VCC) | **`GPIO 10`** (`PIN_WL_PWR`) | Cấp nguồn xung `3.3V` (`< 10 mA`), tắt về `LOW` 98% thời gian. |
| **`-`** (GND) | **`GND`** | Nối chung mass với ESP32-S3. |

> **Lưu ý lắp đặt cơ khí:** Chỉ để phần **các vạch đồng song song dài 40 mm** nhúng nước; **tuyệt đối không nhúng ngập phần bo mạch phía trên có chân cắm `S/+/-` và linh kiện dán** (nên bọc keo nến/silicon chống ẩm ở phần đầu nối trên).

#### 2.4. Khối giao tiếp tại chỗ & Relay
| Thiết bị | Chân ESP32-S3 | Ghi chú |
| :--- | :---: | :--- |
| LCD I2C (`SDA` / `SCL`) | `GPIO 8` / `GPIO 9` | Nguồn `5V` giúp đèn nền LCD sáng rõ; nếu gặp lỗi I2C, dùng nguồn `3.3V` hoặc mạch chuyển mức 3.3V↔5V. |
| Relay 1 (`PUMP_IN` – Bơm cấp) | `GPIO 12` | Mặc định module Relay kích mức thấp (`RELAY_ACTIVE_LOW = 1`). |
| Relay 2 (`PUMP_OUT` – Bơm xả/lọc) | `GPIO 13` | Đấu vào cổng `IN2`. |
| Relay 3 (`AERATOR` – Máy sục khí) | `GPIO 14` | Đấu vào cổng `IN3`. |
| Relay 4 (`AUX` – Dự phòng) | `GPIO 15` | Đấu vào cổng `IN4`. |
| Còi Buzzer (cực `+`) | `GPIO 16` | Cực `-` nối `GND` (nếu là còi 5V dòng lớn, nên kích qua 1 transistor NPN `C1815`/`S8050` + trở `1kΩ`). |
| Đèn LED cảnh báo (Anode `+`) | `GPIO 17` | Nối tiếp điện trở hạn dòng `220Ω–330Ω` về `GND`. |
| Nút `BTN_MODE` | `GPIO 18` | Chân còn lại nối `GND` (firmware bật sẵn `INPUT_PULLUP`). |
| Nút `BTN_ACTION` | `GPIO 21` | Chân còn lại nối `GND` (firmware bật sẵn `INPUT_PULLUP`). |

---

## Phần B: Cấu hình Nền tảng Blynk IoT (`blynk.cloud`)

Thiết kế hệ thống tối ưu để **chạy trọn vẹn trong gói Blynk Free** (tối đa **10 Datastreams** và **5 Events**): chỉ sử dụng đúng **`V0` đến `V9`** và **4 Events**.

### Bước 1: Tạo Template mới
1. Đăng nhập trang quản trị **https://blynk.cloud** → vào mục **Developer Zone → Templates → + New Template**.
2. Điền thông tin:
   - **Name:** `AquaTilapia_ESP32S3` (hoặc tên tương tự)
   - **Hardware:** `ESP32`
   - **Connection Type:** `WiFi`
3. Sau khi tạo, mở tab **Template Info** để lấy 2 dòng mã đầu tiên:
   - `BLYNK_TEMPLATE_ID` (ví dụ `"TMPL6xxxxxx"`)
   - `BLYNK_TEMPLATE_NAME` (ví dụ `"AquaTilapia_ESP32S3"`)

### Bước 2: Khai báo chính xác 10 Datastreams (Virtual Pins `V0`–`V9`)
Vào tab **Datastreams → + New Datastream → Virtual Pin** và tạo lần lượt đúng 10 chân sau:

| Virtual Pin | Tên Datastream | Data Type | Units | Min / Max | Default | Ghi chú sử dụng |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **`V0`** | `Nhiet do nuoc` | `Double` | `°C` | `0` / `50` | `27` | Giá trị nhiệt độ đã lọc (1 chữ số thập phân) |
| **`V1`** | `Do pH` | `Double` | `pH` | `0` / `14` | `7` | Giá trị pH đã bù nhiệt & lọc nhiễu |
| **`V2`** | `Do duc` | `Double` | `NTU` | `0` / `1000` | `20` | Độ đục nước (NTU) |
| **`V3`** | `Muc nuoc` | `Integer` | `%` | `0` / `100` | `60` | Phần trăm mực nước trong bể |
| **`V4`** | `Che do Auto` | `Integer` | *(None)* | `0` / `1` | `1` | `1 = AUTO` (tự động), `0 = MANUAL` (thủ công) |
| **`V5`** | `Bom cap nuoc` | `Integer` | *(None)* | `0` / `1` | `0` | Trạng thái & nút điều khiển `PUMP_IN` |
| **`V6`** | `Bom xa loc` | `Integer` | *(None)* | `0` / `1` | `0` | Trạng thái & nút điều khiển `PUMP_OUT` |
| **`V7`** | `May suc khi` | `Integer` | *(None)* | `0` / `1` | `0` | Trạng thái & nút điều khiển `AERATOR` |
| **`V8`** | `Trang thai he thong` | `String` | *(None)* | – | `OK` | Chuỗi tóm tắt cảnh báo, khóa an toàn & chế độ |
| **`V9`** | `Cau hinh nguong` | `String` | *(None)* | – | `T:22.0-32.0,PH:6.5-8.5,NTU:80,WL:30-90` | **Đổi ngưỡng linh hoạt từ xa** và lưu vào Flash NVS |

> **Cách đổi ngưỡng từ xa qua `V9` (Widget Text Input trên App/Web):**
> Người dùng chỉ cần nhập chuỗi đúng cú pháp `T:22.0-32.0,PH:6.5-8.5,NTU:80,WL:30-90` vào ô nhập liệu `V9` (hoặc chỉ nhập phần muốn đổi như `T:24-31` hay `NTU:90`). ESP32-S3 tự phân tích cú pháp, kiểm tra hợp lệ và **lưu ngay vào bộ nhớ NVS** để không bị mất khi cúp điện.
> *(Nếu bạn có tài khoản Blynk trả phí nhiều hơn 10 Datastreams và muốn dùng thanh trượt riêng từng ngưỡng ở `V10..V17`, hãy đặt `#define BLYNK_EXTENDED_THRESHOLD_PINS 1` trong `config.h`)*.

### Bước 3: Khai báo 4 Events cảnh báo (Tab Events & Notifications)
Vào tab **Events & Notifications → + Add New Event** và tạo đúng **Event Code** (phân biệt chữ hoa/thường):

| Event Code | Event Name | Type | Bật Notification | Nội dung mô tả gợi ý |
| :--- | :--- | :---: | :---: | :--- |
| `temp_alert` | `Canh bao Nhiet do` | `Warning` | Bật Push / Email | Nhiệt độ nước bể cá rô phi vượt ngưỡng cài đặt |
| `ph_alert` | `Canh bao Do pH` | `Warning` | Bật Push / Email | Độ pH nước vượt ngưỡng an toàn (6.5 - 8.5) |
| `turbidity_alert` | `Canh bao Do duc` | `Warning` | Bật Push / Email | Nước bể nuôi bị đục, cần lọc/thay nước |
| `water_level_alert` | `Canh bao Muc nuoc` | `Critical` | Bật Push / Email | Mực nước quá thấp/quá cao hoặc kích hoạt khóa an toàn |

> Firmware đã cài sẵn thời gian nghỉ giữa các lần gửi cảnh báo cùng loại (`EVENT_COOLDOWN_MS = 300000 ms` = 5 phút) để tránh spam thông báo và không bị vượt hạn mức sự kiện của gói Blynk Free.

### Bước 4: Thiết kế Giao diện Web Dashboard & Mobile App
* **Web Dashboard (dùng trình chiếu khi bảo vệ):**
  * Hàng 1: 4 widget **Gauge** gắn `V0` (Nhiệt độ), `V1` (pH), `V2` (Độ đục), `V3` (Mực nước) với vạch màu Xanh/Vàng/Đỏ đúng theo ngưỡng cá rô phi.
  * Hàng 2: 1 **Chart** nhiều đường theo dõi lịch sử `V0, V1, V2, V3` theo thời gian thực (1h / 6h / 1d).
  * Hàng 3: 4 **Switch** cho `V4` (Auto/Manual), `V5` (Bơm cấp), `V6` (Bơm xả/lọc), `V7` (Sục khí) + 1 **Label** cho `V8` (Trạng thái) + 1 **Text Input** cho `V9` (Chỉnh ngưỡng).
* **Mobile App (Blynk IoT trên điện thoại):** bố trí tương tự theo 2 màn hình hoặc cuộn dọc gọn gàng.

### Bước 5: Tạo Device & điền vào `secrets.h`
1. Vào mục **Devices → + New Device → From Template** → chọn Template `AquaTilapia_ESP32S3`.
2. Copy đủ 3 dòng mã ở góc phải màn hình:
   ```cpp
   #define BLYNK_TEMPLATE_ID   "TMPL..."
   #define BLYNK_TEMPLATE_NAME "AquaTilapia_ESP32S3"
   #define BLYNK_AUTH_TOKEN    "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
   ```
3. Dán vào file [secrets.h](../firmware/aquaculture_esp32s3/secrets.h) cùng tên Wi-Fi (`WIFI_SSID`) và mật khẩu (`WIFI_PASS`).
