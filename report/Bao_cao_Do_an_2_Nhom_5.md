# BÁO CÁO ĐỒ ÁN 2

**TÊN ĐỀ TÀI:**  
**NGHIÊN CỨU, THIẾT KẾ HỆ THỐNG GIÁM SÁT VÀ QUẢN LÝ MÔI TRƯỜNG TRONG NUÔI TRỒNG THỦY SẢN SỬ DỤNG CÔNG NGHỆ IoT**  
*(Áp dụng thử nghiệm cho đối tượng Cá rô phi – Oreochromis niloticus)*

- **Giảng viên hướng dẫn:** ThS. Chu Thị Ngọc Quỳnh
- **Nhóm thực hiện:** Nhóm 5
  - **SV1:** La Quang Tuấn – Mã SV: `DT070248` *(Thiết kế phần cứng, cảm biến & mô hình bể)*
  - **SV2:** Lê Văn Dương – Mã SV: `DT070211` *(Lập trình nhúng ESP32-S3, lọc nhiễu & điều khiển tự động)*
  - **SV3:** Trịnh Văn Tùng – Mã SV: `DT070249` *(Hệ thống Blynk IoT, giám sát từ xa & phân tích số liệu)*

---

## LỜI MỞ ĐẦU

Trong bối cảnh ngành thủy sản Việt Nam đang chuyển dịch mạnh mẽ từ mô hình nuôi quảng canh sang bán thâm canh và thâm canh mật độ cao, chất lượng môi trường nước đóng vai trò quyết định đến tốc độ tăng trưởng, hệ số chuyển đổi thức ăn (FCR) và tỷ lệ sống của vật nuôi. Các yếu tố thủy lý – thủy hóa cơ bản như nhiệt độ nước, độ pH, độ đục và mực nước nếu biến động vượt ngưỡng cho phép mà không được phát hiện kịp thời sẽ gây sốc sinh lý, suy giảm sức đề kháng và dẫn tới thiệt hại lớn về kinh tế.

Phương pháp đo kiểm thủ công bằng thiết bị cầm tay hoặc quan sát cảm quan truyền thống bộc lộ nhiều hạn chế: thiếu tính liên tục theo thời gian thực, khó cảnh báo sớm vào ban đêm hoặc khi người nuôi vắng mặt, và việc vận hành máy sục khí hay bơm cấp/xả còn phụ thuộc hoàn toàn vào kinh nghiệm chủ quan.

Xuất phát từ thực tiễn đó, Nhóm 5 thực hiện đề tài **“Nghiên cứu, thiết kế hệ thống giám sát và quản lý môi trường trong nuôi trồng thủy sản sử dụng công nghệ IoT”**, sử dụng vi điều khiển lõi kép **ESP32-S3**, bộ cảm biến đo đồng thời 4 thông số nước, giao diện tại chỗ kết hợp nền tảng **Blynk IoT**. Hệ thống không chỉ cho phép theo dõi trực tuyến, lưu trữ lịch sử, phát cảnh báo và chỉnh ngưỡng linh hoạt từ xa, mà còn đảm bảo **tự động vận hành độc lập tại chỗ ngay cả khi mất kết nối Internet**, tích hợp các **khóa an toàn (Safety Interlock)** bảo vệ cơ cấu chấp hành.

---

## DANH MỤC CHỮ VIẾT TẮT

| Chữ viết tắt | Tiếng Anh / Giải nghĩa đầy đủ | Ý nghĩa trong đề tài |
| :---: | :--- | :--- |
| **ADC** | Analog-to-Digital Converter | Bộ chuyển đổi tín hiệu tương tự sang số |
| **DO** | Dissolved Oxygen | Oxy hòa tan trong nước |
| **EMA** | Exponential Moving Average | Bộ lọc trung bình trượt hàm mũ |
| **GPIO** | General-Purpose Input/Output | Chân vào/ra đa năng của vi điều khiển |
| **I2C** | Inter-Integrated Circuit | Chuẩn truyền thông nối tiếp 2 dây (SDA, SCL) |
| **IoT** | Internet of Things | Mạng vạn vật kết nối Internet |
| **MAE** | Mean Absolute Error | Sai số tuyệt đối trung bình |
| **MCU** | Microcontroller Unit | Vi điều khiển trung tâm (ESP32-S3) |
| **NTU** | Nephelometric Turbidity Unit | Đơn vị đo độ đục của nước |
| **NVS** | Non-Volatile Storage | Bộ nhớ Flash không mất dữ liệu khi tắt nguồn |
| **RMSE** | Root Mean Square Error | Căn bậc hai trung bình bình phương sai số |
| **TWDT** | Task Watchdog Timer | Bộ định thời giám sát treo tác vụ phần cứng |

---

# CHƯƠNG 1: CƠ SỞ LÝ THUYẾT

## 1.1. Tổng quan về nuôi trồng thủy sản và đối tượng cá rô phi

Cá rô phi (*Oreochromis niloticus*) là một trong những loài cá nuôi nước ngọt chủ lực tại Việt Nam và nhiều quốc gia nhiệt đới nhờ tốc độ sinh trưởng nhanh, khả năng thích nghi tốt và giá trị thương phẩm ổn định. Tuy nhiên, để cá đạt năng suất cao và hạn chế dịch bệnh (như liên cầu khuẩn *Streptococcus* khi nhiệt độ cao kết hợp chất lượng nước kém), môi trường ao nuôi cần được duy trì ổn định trong khoảng thích hợp.

Mối quan hệ giữa các yếu tố môi trường nước là mối quan hệ tương tác chéo: khi nhiệt độ nước tăng cao, hàm lượng oxy hòa tan ($DO$) bão hòa trong nước giảm trong khi tốc độ trao đổi chất và nhu cầu hô hấp của cá tăng lên; khi độ đục tăng đột biến do tảo tàn hoặc bùn lơ lửng, quá trình quang hợp suy giảm làm pH dao động mạnh giữa ngày và đêm. Do đó, việc giám sát đồng thời nhiều thông số và phản ứng kịp thời bằng máy sục khí, bơm cấp/xả là giải pháp kỹ thuật cốt lõi trong nuôi trồng thủy sản hiện đại.

## 1.2. Các thông số môi trường nước cần giám sát cho cá rô phi

Dựa trên tài liệu kỹ thuật khuyến nông nuôi cá rô phi thương phẩm, nhóm xác định ngưỡng làm việc cho 4 thông số mục tiêu như Bảng 1.1.

| Thông số | Vùng tối ưu | Vùng cảnh báo (Can thiệp Auto) | Vùng nguy hiểm (Khẩn cấp) | Ảnh hưởng sinh học tới cá rô phi |
| :--- | :---: | :---: | :---: | :--- |
| **Nhiệt độ nước** | `25.0 – 30.0 °C` | `< 22.0 °C` hoặc `> 32.0 °C` | `< 18.0 °C` hoặc `> 35.0 °C` | Dưới `20°C` cá giảm ăn, chậm lớn; trên `33°C` oxy hòa tan giảm mạnh dễ gây ngạt và stress nhiệt. |
| **Độ pH** | `6.5 – 8.5` | `< 6.5` hoặc `> 8.5` | `< 5.5` hoặc `> 9.5` | pH quá thấp gây ăn mòn mang; pH cao (`> 9.0`) làm tăng độc tính của khí $NH_3$ tự do trong ao. |
| **Độ đục** | `≤ 50 NTU` | `> 80 NTU` | `> 150 NTU` | Phù sa, chất thải hữu cơ lơ lửng cao làm bít mang cá, cản ánh sáng và tăng tiêu hao oxy sinh hóa. |
| **Mực nước (bể mô phỏng)** | `40% – 85%` | `< 30%` hoặc `> 90%` | `< 15%` hoặc `≥ 95%` | Mực nước thấp làm thu hẹp không gian sống và tăng biên độ biến thiên nhiệt; quá cao gây tràn bể. |

## 1.3. Tổng quan về công nghệ IoT và nền tảng Blynk

Hệ thống IoT trong nông nghiệp – thủy sản gồm 3 lớp chính:
1. **Lớp cảm nhận & chấp hành (Perception/Actuation Layer):** Cảm biến thu thập đại lượng vật lý/hóa học của nước và các relay đóng/ngắt máy bơm, máy sục khí.
2. **Lớp mạng & xử lý biên (Edge & Network Layer):** Vi điều khiển ESP32-S3 lọc nhiễu, ra quyết định điều khiển tức thời tại biên và đóng gói dữ liệu truyền qua kết nối Wi-Fi/TCP-IP.
3. **Lớp ứng dụng (Application Layer):** Nền tảng **Blynk IoT Cloud** cung cấp hạ tầng máy chủ đám mây bảo mật, hệ thống Virtual Pin hai chiều (`V0`–`V9`), biểu đồ lịch sử thời gian thực (SuperChart) và hệ thống cảnh báo sự kiện (`Blynk.logEvent`) đẩy thông báo trực tiếp tới điện thoại và Web Dashboard.

Nhóm lựa chọn **Blynk IoT** vì khả năng triển khai nhanh, giao diện trực quan trên cả Web lẫn Mobile (Android/iOS), hỗ trợ lưu trữ lịch sử đo và tối ưu chi phí (thiết kế gói gọn trong hạn mức **10 Datastreams** và **4 Events** của gói miễn phí).

## 1.4. Vi điều khiển ESP32-S3 và các giao tiếp sử dụng

**ESP32-S3** (kiến trúc Xtensa® Dual-Core 32-bit LX7, xung nhịp tối đa `240 MHz`, tích hợp Wi-Fi `802.11 b/g/n` 2.4 GHz và Bluetooth LE) được chọn làm bộ xử lý trung tâm vì các ưu điểm kỹ thuật vượt trội so với vi điều khiển đơn nhân thế hệ cũ:
* **Kiến trúc Dual-Core hỗ trợ FreeRTOS:** Cho phép tách riêng tác vụ điều khiển thời gian thực trên **Core 1** và tác vụ mạng Wi-Fi/Blynk trên **Core 0**, bảo đảm hệ thống không bị treo vòng lặp điều khiển khi Wi-Fi yếu hoặc mất Internet.
* **Bộ nhớ Flash & NVS bền vững:** Cho phép lưu hệ số hiệu chuẩn cảm biến (`aqua_cal`) và cấu hình ngưỡng (`aqua_cfg`) ổn định khi mất điện đột ngột.
* **Hệ thống ngoại vi phong phú:** Hỗ trợ nhiều kênh **ADC1** (`GPIO 1–10`) không bị xung đột khi bật Wi-Fi, giao tiếp **I2C** phần cứng tốc độ cao, chân số open-drain cho **OneWire (DS18B20)** và chân cấp nguồn xung cho cảm biến mực nước.
* **Lưu ý an toàn điện áp GPIO:** Điện áp logic tối đa trên tất cả các chân GPIO của ESP32-S3 là **`3.3 V`**, không chịu áp `5 V` trực tiếp; đồng thời phải tránh sử dụng các kênh `ADC2` (`GPIO 11–20` khi đọc Analog), chân Strapping boot (`GPIO 0, 3, 45, 46`) và các chân SPI Flash/PSRAM (`GPIO 26–37`).

## 1.5. Nguyên lý hoạt động của các cảm biến và thiết bị chấp hành

1. **Cảm biến nhiệt độ DS18B20 (chống nước):** Hoạt động theo chuẩn giao tiếp số 1 dây (**1-Wire**), cấu hình chân `GPIO_MODE_INPUT_OUTPUT_OD` kết hợp critical section FreeRTOS, độ phân giải `12-bit` (`0.0625 °C/LSB`), kiểm tra **CRC-8 Maxim**, chặn lỗi chập mass (`BUS_SHORT_LOW`/`ALL_ZERO`) và tự phục hồi khi cắm lại.
2. **Cảm biến độ pH:** Gồm đầu dò điện cực thủy tinh BNC tạo ra thế điện hóa tỷ lệ thuận với nồng độ ion $H^+$ theo phương trình Nernst và mạch khuếch đại/dịch mức (như `PH-4502C`) xuất ra điện áp tương tự.
3. **Cảm biến độ đục quang học (`TSW-20M` / `SEN0189`):** Hoạt động dựa trên nguyên lý truyền qua và tán xạ ánh sáng hồng ngoại giữa LED phát và Phototransistor thu; nước càng đục thì cường độ ánh sáng xuyên qua càng giảm, dẫn tới điện áp ngõ ra giảm tỷ lệ theo độ đục (`NTU`).
4. **Cảm biến mực nước mạch in đỏ 3 chân (`S / + / -`, vùng đo ~40 mm):** Gồm các đường dẫn đồng song song thay đổi độ dẫn theo độ sâu ngập nước, xuất điện áp tương tự tại chân `S` nối trực tiếp vào `GPIO 6` (`ADC1_CH5`). Để **triệt tiêu ăn mòn điện phân** và **chống nhiễu vòng đất (Ground Loop) sang đầu dò pH**, chân nguồn `+` được cấp bằng **nguồn xung `3.3V` từ `GPIO 10` (`PIN_WL_PWR`)** — chỉ bật đúng `15 ms` mỗi chu kỳ đo sau khi đã đọc xong `DS18B20`, `pH` và `Độ đục`, rồi tắt ngay về `LOW`.
5. **Module Relay 4 kênh cách ly quang (Optocoupler) & tải 12V DC:** Sử dụng cách ly quang học giữa tín hiệu điều khiển `3.3V` từ ESP32-S3 và cuộn hút `5V` (`JD-VCC`), đóng cắt an toàn cho các máy bơm chìm cấp/xả và máy sục khí sử dụng điện áp an toàn `12V DC`.

## 1.6. Cơ sở lý thuyết xử lý dữ liệu, cảnh báo và điều khiển tự động

* **Bộ lọc số 2 lớp (Median-7 + EMA):** Tín hiệu cảm biến trong môi trường nước thường xuất hiện nhiễu xung gai (spike) khi bọt khí hoặc động cơ đóng ngắt. Nhóm kết hợp cửa sổ lọc trung vị 7 mẫu liên tiếp (`Median Filter`, có chặn `NaN`/`Inf`) để triệt tiêu nhiễu gai đột biến, sau đó đưa qua bộ lọc trung bình trượt hàm mũ:
  $$y[n] = \alpha \cdot x_{\text{med}}[n] + (1 - \alpha) \cdot y[n-1], \quad \alpha = 0.30\text{ (Nhiệt độ, Mực nước)},\ \alpha = 0.25\text{ (pH, Độ đục)}$$
* **Bù nhiệt độ Nernst cho phép đo pH:** Độ dốc điện cực pH thay đổi tuyến tính theo nhiệt độ tuyệt đối $T_{\text{K}} = T(^\circ\text{C}) + 273.15$. Firmware sử dụng nhiệt độ thực từ `DS18B20` để chuẩn hóa độ dốc:
  $$S(T) = S_{25^\circ\text{C}} \times \frac{T(^\circ\text{C}) + 273.15}{298.15}, \qquad \text{pH} = 6.86 + \frac{V_{\text{pH}} - V_{\text{pH7}}}{S(T)}$$
* **Xác nhận ngưỡng liên tục (`Debounce 5s`) & Độ trễ `Hysteresis`:** Giá trị phải vượt ngưỡng liên tục ít nhất `5 giây` mới kích hoạt cảnh báo/relay, và chỉ tắt khi thông số hồi phục qua ngưỡng có kèm dải trễ Hysteresis (ví dụ: bật bơm lọc khi `> 80 NTU` và chỉ tắt khi `≤ 70 NTU`) nhằm triệt tiêu dao động đóng/nhả relay liên tục (*chattering*).
* **Khóa an toàn (`Safety Interlock`):** Lớp bảo vệ ưu tiên cao nhất, can thiệp trực tiếp trước khi xuất xung ra Relay ở cả hai chế độ `AUTO` và `MANUAL` (cấm chạy bơm xả khi mực nước `< 15%`, cấm chạy bơm cấp khi `≥ 95%`, và ngắt khẩn cấp nếu bơm chạy liên tục quá `180 giây`).

---

# CHƯƠNG 2: THIẾT KẾ VÀ THỰC NGHIỆM HỆ THỐNG

## 2.1. Phân tích yêu cầu và xây dựng sơ đồ khối tổng thể

Hệ thống cần đáp ứng đồng thời 5 nhóm yêu cầu kỹ thuật:
1. Thu thập liên tục 4 thông số nước bể cá rô phi (`Nhiệt độ`, `pH`, `Độ đục`, `Mực nước`) chu kỳ `1 giây/lần`.
2. Hiển thị tại chỗ trên màn hình `LCD I2C`, cho phép chuyển trang, đổi chế độ `AUTO / MANUAL`, tắt còi và điều khiển tay bằng 2 nút nhấn ngay cả khi mất Internet.
3. Kết nối Blynk Cloud qua Wi-Fi với cơ chế gửi dãn nhịp `120 ms` (cập nhật cảm biến mỗi `5 giây`, chỉ gửi `V4–V9` khi thay đổi), hỗ trợ chỉnh ngưỡng từ xa lưu vào Flash NVS và gửi thông báo sự cố.
4. Điều khiển tự động 3 cơ cấu chấp hành chính (`Bơm cấp`, `Bơm xả/lọc`, `Máy sục khí`) kèm cổng `AUX` theo thuật toán Hysteresis và khóa an toàn tuyệt đối.
5. Thiết kế nguồn cách ly chống nhiễu, bảo vệ mức áp `3.3V` cho toàn bộ chân vào của ESP32-S3.

Sơ đồ khối tổng thể của hệ thống được trình bày ở **Hình 2.1**.

![Sơ đồ khối tổng thể hệ thống](../report/figures/fig1_so_do_khoi_he_thong.png)

*Hình 2.1: Sơ đồ khối tổng thể hệ thống giám sát và quản lý môi trường nuôi cá rô phi sử dụng ESP32-S3.*

## 2.2. Lựa chọn linh kiện, thiết kế phần cứng và sơ đồ kết nối

### 2.2.1. Danh mục linh kiện phần cứng chính

| STT | Tên linh kiện / Module | Thông số chính | Vai trò trong hệ thống |
| :-: | :--- | :--- | :--- |
| 1 | Board **ESP32-S3 DevKit** | Dual-Core LX7 240MHz, Wi-Fi, 3.3V | Vi điều khiển trung tâm |
| 2 | Cảm biến nhiệt độ **DS18B20** | Đầu dò inox chống nước, OneWire (`-55..125°C`) | Đo nhiệt độ nước và bù nhiệt Nernst cho pH |
| 3 | Module cảm biến **pH + Đầu dò BNC** | Ngõ ra analog (`0..5V`), dung dịch đệm 4.01/6.86/9.18 | Đo độ pH nước bể nuôi |
| 4 | Cảm biến **Độ đục quang học** | Nguồn 5V, ngõ ra analog (`0..4.5V`) | Đo mức độ đục (NTU) |
| 5 | **Cảm biến mực nước mạch in đỏ** | 3 chân (`S / + / -`), vùng đo `40 mm`, nguồn xung `3.3V` (`GPIO 10`) | Đo mực nước chống ăn mòn & chống nhiễu pH |
| 6 | Module **ADC ADS1115** *(tùy chọn)* | 16-bit, 4 kênh, I2C `0x48` | Tăng độ chính xác đọc pH/Độ đục |
| 7 | **LCD I2C 16x2** (hoặc 20x4) | IC PCF8574 (`0x20`), 2 nút nhấn, Buzzer, LED | Giao tiếp và cảnh báo tại chỗ |
| 8 | **Module Relay 4 kênh Opto** | Kích mức thấp (`RELAY_ACTIVE_LOW`), jumper `JD-VCC` | Đóng cắt cách ly cho các tải 12V |
| 9 | **2 Bơm chìm 12V + 1 Máy sục khí 12V** | Điện áp một chiều `12V DC`, kèm diode `1N4007` | Cấp nước, xả/lọc tuần hoàn, tạo oxy |
| 10 | **Nguồn 12V DC + Mạch hạ áp Buck 5V** | Đầu vào 12V (3–5A), đầu ra Buck `5.0V/3A` | Cấp nguồn riêng cho tải và mạch điều khiển |

### 2.2.2. Sơ đồ phân chân GPIO và nguyên tắc bảo vệ mạch

![Sơ đồ phân chân GPIO và đấu nối ESP32-S3](../report/figures/fig2_so_do_dau_noi_gpio.png)

*Hình 2.2: Sơ đồ phân chân GPIO an toàn và đấu nối phần cứng trên board ESP32-S3.*

Để đảm bảo an toàn tuyệt đối cho ESP32-S3 (`logic 3.3V`), thiết kế phần cứng áp dụng 3 quy tắc bắt buộc:
1. **Không sử dụng chân `ADC2` cho cảm biến tương tự:** Các chân đọc Analog (`GPIO 4`, `GPIO 5`, `GPIO 6`) đều thuộc bộ **`ADC1`**, hoạt động ổn định song song với Wi-Fi.
2. **Bảo vệ điện áp `3.3V` bằng cầu chia áp `10kΩ / 10kΩ` (`DEFAULT_DIV_RATIO = 2.00f`):** Các tín hiệu từ module nguồn `5V` (ngõ ra độ đục và pH) đều được hạ áp theo tỉ lệ $\frac{10}{10 + 10} = \frac{1}{2}$ (khi nguồn xuất `4.5–5.0V`, áp vào chân ESP32-S3 chỉ còn `2.25–2.50V`, nằm trọn trong vùng tuyến tính tốt nhất của `ADC_11db`). Riêng cảm biến mực nước đỏ nhận nguồn xung `3.3V` từ `GPIO 10` nên ngõ ra `S` nối thẳng `GPIO 6` không cần cầu chia áp. Khi bật `USE_ADS1115 = 1`, firmware tự động đọc pH và độ đục qua `ADS1115` 16-bit tại địa chỉ I2C `0x48`.
3. **Chống nhiễu công suất và chống nháy Relay khi khởi động:** Nhánh `JD-VCC` của module Relay được tách jumper cấp nguồn `5V` riêng từ Buck; từng máy bơm `12V DC` gắn diode `1N4007` mắc ngược song song để dập xung điện áp ngược; trong phần mềm, chân Relay được ghi mức tắt (`HIGH` với Active-LOW) **trước khi** chuyển chế độ `pinMode(..., OUTPUT)`.

## 2.3. Thiết kế phần mềm nhúng Dual-Core FreeRTOS và thuật toán điều khiển

Mã nguồn firmware chính tại [aquaculture_esp32s3.ino](../firmware/aquaculture_esp32s3/aquaculture_esp32s3.ino) được tổ chức thành các module độc lập (`config.h`, `types.h`, `storage`, `ds18b20_driver`, `ads1115_driver`, `sensors`, `controller`, `local_ui`, `blynk_manager`). Lưu đồ vận hành song song 2 nhân được minh họa ở **Hình 2.3**.

![Lưu đồ thuật toán Dual-Core FreeRTOS](../report/figures/fig3_luu_do_thuat_toan.png)

*Hình 2.3: Lưu đồ thuật toán xử lý, lọc nhiễu và điều khiển Dual-Core FreeRTOS trên ESP32-S3.*

Các cơ chế kỹ thuật chính được hiện thực trong firmware gồm:
* **Tách nhân thời gian thực (`Core 1`) và nhân mạng (`Core 0`):** Task `taskControlAndSensors` (Core 1, priority 2) chịu trách nhiệm toàn bộ việc đọc cảm biến, lọc `Median-7 + EMA`, bù nhiệt pH, điều khiển Relay, LCD, nút nhấn, còi và giám sát `esp_task_wdt` (`10 giây`). Task `taskNetworkBlynk` (Core 0, priority 1) kết nối Wi-Fi và Blynk hoàn toàn không chặn (`non-blocking`), trao đổi dữ liệu qua cấu trúc `SharedState` được bảo vệ bằng `SemaphoreHandle_t g_stateMutex`.
* **Luật điều khiển tự động cho cá rô phi (`controller.cpp`):**
  * **Mực nước:** `< 30%` duy trì `≥ 5s` → bật `Bơm cấp`, tắt khi đạt `≥ 75%`; `> 90%` → bật `Bơm xả`, tắt khi giảm về `≤ 80%`.
  * **Độ đục:** `> 80 NTU` duy trì `≥ 5s` → bật `Bơm xả/lọc tuần hoàn` + `Máy sục khí`, tắt khi giảm về `≤ 70 NTU`.
  * **Nhiệt độ:** `> 32.0 °C` → bật `Máy sục khí` (tăng cường oxy hòa tan) + mở `Bơm cấp` châm nước mát (dừng khi mực nước `≥ 85%`, chỉ cho bật lại khi `≤ 80%` chống chattering); `< 22.0 °C` → kích hoạt cổng `AUX` (sưởi) và báo động.
  * **Độ pH:** Lệch vùng `[6.5, 8.5]` → bật `Máy sục khí` tăng tuần hoàn và gửi cảnh báo ngay cho người nuôi kiểm tra, tránh tự động châm hóa chất gây sốc cá.
  * **Sục khí duy trì định kỳ:** Khi mọi thông số bình thường, máy sục khí chạy theo chu kỳ `5 phút BẬT / 10 phút NGHỈ` (chu kỳ `15 phút`).
* **Lưu trữ bền vững trong Flash NVS (`storage.cpp`):** Hai phân vùng riêng biệt `"aqua_cal"` (hệ số hiệu chuẩn từ sketch `02_sensor_calibration.ino`) và `"aqua_cfg"` (ngưỡng môi trường + chế độ `AUTO/MANUAL`) tự động khôi phục mỗi khi khởi động lại hoặc mất điện.

## 2.4. Thiết kế hệ thống truyền thông IoT và giao diện giám sát trên Blynk

Hệ thống tối ưu hóa sơ đồ chân ảo để vận hành trọn vẹn trong hạn mức **gói Blynk Free (10 Datastreams, 4 Events)** mà không mất tính năng cấu hình linh hoạt từ xa (chi tiết cấu hình tại [02_so_do_dau_noi_va_cau_hinh_blynk.md](../docs/02_so_do_dau_noi_va_cau_hinh_blynk.md)):

| Virtual Pin | Tên Datastream | Kiểu / Đơn vị | Phạm vi | Chức năng đồng bộ hai chiều |
| :---: | :--- | :---: | :---: | :--- |
| **`V0`** | `Nhiet do nuoc` | `Double` (`°C`) | `0 .. 50` | Đẩy giá trị nhiệt độ nước lên Gauge & Chart |
| **`V1`** | `Do pH` | `Double` (`pH`) | `0 .. 14` | Đẩy giá trị pH đã bù nhiệt lên Gauge & Chart |
| **`V2`** | `Do duc` | `Double` (`NTU`) | `0 .. 1000` | Đẩy giá trị độ đục nước lên Gauge & Chart |
| **`V3`** | `Muc nuoc` | `Integer` (`%`) | `0 .. 100` | Đẩy phần trăm mực nước bể nuôi |
| **`V4`** | `Che do Auto` | `Integer` | `0 / 1` | Chuyển đổi chế độ `1 = AUTO`, `0 = MANUAL` |
| **`V5`** | `Bom cap nuoc` | `Integer` | `0 / 1` | Hiển thị trạng thái & bật/tắt `PUMP_IN` khi `MANUAL` |
| **`V6`** | `Bom xa loc` | `Integer` | `0 / 1` | Hiển thị trạng thái & bật/tắt `PUMP_OUT` khi `MANUAL` |
| **`V7`** | `May suc khi` | `Integer` | `0 / 1` | Hiển thị trạng thái & bật/tắt `AERATOR` khi `MANUAL` |
| **`V8`** | `Trang thai he thong` | `String` | – | Chuỗi tóm tắt cảnh báo, khóa an toàn và chế độ hiện hành |
| **`V9`** | `Cau hinh nguong` | `String` | – | Nhập chuỗi đổi ngưỡng từ xa (mặc định: `T:22.0-32.0,PH:6.5-8.5,NTU:80,WL:30-90`) và lưu NVS |

*Bốn sự kiện cảnh báo (`Events`) được kích hoạt qua `Blynk.logEvent()` kèm thời gian nghỉ (`Cooldown = 5 phút/sự kiện`) gồm: `temp_alert`, `ph_alert`, `turbidity_alert`, `water_level_alert`.*

## 2.5. Thi công, lắp ráp và tích hợp mô hình thực nghiệm

Quá trình thi công được chia thành 3 bước kiểm chứng độc lập nhằm loại trừ lỗi trước khi ghép chung toàn hệ thống:
1. **Kiểm tra từng khối phần cứng** bằng [01_hardware_test.ino](../firmware/01_hardware_test/01_hardware_test.ino): xác nhận địa chỉ I2C (`0x20` / `0x48`), kiểm tra mức áp ngõ vào trên `ADC1`, kiểm tra CRC của DS18B20, kiểm tra cảm biến mực nước đỏ nguồn xung (`GPIO 6/10`), đóng ngắt thử 4 relay và nút nhấn.
2. **Hiệu chuẩn cảm biến lưu NVS** bằng [02_sensor_calibration.ino](../firmware/02_sensor_calibration/02_sensor_calibration.ino): hiệu chuẩn 2 điểm pH bằng dung dịch chuẩn `6.86` và `4.01` (hoặc `9.18`), hiệu chuẩn độ đục tại `0 NTU` và mẫu chuẩn đục, đo mực bể cạn (`0%`) và đầy (`100%`).
3. **Lắp đặt mô hình bể nuôi cá rô phi & chống ẩm:** Bo mạch trung tâm, Buck `5V` và module Relay được đặt trong hộp kỹ thuật kín nước có vòng dây nhỏ chống nước chảy dọc cáp (*drip loop*); đầu dò `pH`, `Độ đục` và `DS18B20` đặt tại góc tĩnh tách xa đầu thổi khí để tránh bọt khí bám điện cực.

> **[CHÈN ẢNH CHỤP MÔ HÌNH THỰC TẾ VÀ GIAO DIỆN BLYNK]**  
> *(Nhóm chèn ảnh chụp hộp mạch ESP32-S3 đã đi dây gọn gàng, ảnh bố trí đầu dò trên bể nước và ảnh chụp màn hình Blynk Web/Mobile Dashboard vào vị trí này trước khi in nộp).*

## 2.6. Xây dựng các kịch bản thử nghiệm

Nhóm xây dựng 5 kịch bản kiểm thử chuẩn để đánh giá toàn diện độ chính xác, tốc độ phản hồi và độ tin cậy:
* **Kịch bản 1 – Đánh giá sai số cảm biến:** Đo đối chiếu 4 thông số ở nhiều mức khác nhau với thiết bị chuẩn (nhiệt kế chuẩn, bút đo pH chuẩn, máy đo độ đục chuẩn, thước chia cm), ghi CSV và tính `MAE`, `RMSE`, `Max Error`, `%MRE`.
* **Kịch bản 2 – Kiểm thử phản hồi điều khiển tự động:** Tạo các tình huống thiếu nước (`< 30%`), nước đục (`> 80 NTU`), tăng nhiệt (`> 32°C`), lệch pH; đo thời gian từ khi vượt ngưỡng tới khi đóng Relay.
* **Kịch bản 3 – Kiểm thử truyền thông Blynk:** Đo độ trễ cập nhật dữ liệu lên Dashboard, độ trễ lệnh điều khiển từ App, thời gian nhận thông báo Event và tỷ lệ gói tin thành công trong 1 giờ.
* **Kịch bản 4 – Kiểm thử mất Internet & mất điện:** Ngắt hoàn toàn Wi-Fi để xác minh hệ thống vẫn giám sát, hiển thị LCD, báo còi và đóng cắt bơm tự động; rút/cấp lại nguồn để xác minh cấu hình ngưỡng trong NVS không bị mất.
* **Kịch bản 5 – Kiểm thử khóa an toàn (`Safety Interlock`):** Ép bật `Bơm xả` ở chế độ `MANUAL` khi mực nước `< 15%` và ép bật `Bơm cấp` khi mực nước `≥ 95%` để xác minh cơ chế bảo vệ chống chạy khô và chống tràn.

## 2.7. Thu thập số liệu và đánh giá kết quả thực nghiệm

> **Lưu ý về dữ liệu minh họa dưới đây:** Bảng 2.2 và Hình 2.4 hiện được sinh tự động từ bộ dữ liệu mẫu [sample_experiment_data.csv](../tools/sample_experiment_data.csv) nhằm kiểm chứng quy trình tính toán và trình bày báo cáo. Khi nhóm hoàn tất đo trực tiếp trên bể mô hình, chỉ cần thay file CSV thực đo và chạy lại hai lệnh `analyze_test_data.py` và `build_report_docx.py` để cập nhật tự động toàn bộ bảng số liệu và biểu đồ.

| Cảm biến | Đơn vị | Số mẫu ($n$) | MAE (Sai số tuyệt đối TB) | RMSE | Sai số lớn nhất | Sai số tương đối TB (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Temperature** | °C | 5 | 0.120 | 0.126 | 0.200 | 0.43% |
| **pH** | pH | 5 | 0.038 | 0.040 | 0.060 | 0.57% |
| **Turbidity** | NTU | 5 | 2.340 | 2.685 | 4.400 | 3.68% |
| **WaterLevel** | % | 5 | 0.800 | 0.894 | 1.000 | 1.99% |

*Bảng 2.2: Bảng tổng hợp chỉ số sai số đối chiếu giữa thiết bị chuẩn và hệ thống ESP32-S3 (từ tập dữ liệu mẫu kiểm thử).*

![Biểu đồ đối chiếu sai số cảm biến](../report/figures/fig4_ket_qua_sai_so_mau.png)

*Hình 2.4: Biểu đồ đối chiếu giữa giá trị tham chiếu chuẩn và kết quả đo của hệ thống ESP32-S3.*

Đối với các kịch bản 2–5, khung bảng ghi nhận kết quả thực nghiệm chi tiết để nhóm điền khi đo kiểm thực tế trên mô hình đã được chuẩn bị sẵn trong tài liệu [03_hieu_chuan_tich_hop_va_kiem_thu.md](../docs/03_hieu_chuan_tich_hop_va_kiem_thu.md).

---

# CHƯƠNG 3: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 3.1. Tổng kết các kết quả đạt được

Sau quá trình nghiên cứu và triển khai đề tài, Nhóm 5 đã hoàn thành các nội dung cốt lõi sau:
1. Xây dựng hoàn chỉnh hệ thống giám sát và quản lý môi trường nước cho mô hình nuôi **cá rô phi** trên nền tảng vi điều khiển **ESP32-S3**.
2. Thiết kế phần cứng đảm bảo an toàn điện áp (`3.3V`), cách ly nguồn cuộn hút Relay (`JD-VCC`), chống nhiễu tải động cơ và tách chân `ADC1` hoàn toàn khỏi xung đột Wi-Fi.
3. Phát triển firmware theo kiến trúc **Dual-Core FreeRTOS**, tích hợp bộ lọc `Median-7 + EMA`, bù nhiệt Nernst cho cảm biến pH, điều khiển tự động theo vùng ngưỡng có `Hysteresis`, bộ nhớ bền vững **NVS** và **Hardware Watchdog Timer**.
4. Triển khai giao tiếp hai chiều với **Blynk Cloud** tối ưu trong 10 Virtual Pins (`V0`–`V9`) và 4 Event cảnh báo, hỗ trợ đổi ngưỡng từ xa nhưng vẫn giữ nguyên khả năng giám sát – điều khiển độc lập tại chỗ khi mất Internet.
5. Xây dựng bộ công cụ hỗ trợ thực nghiệm bằng Python (`serial_logger.py`, `analyze_test_data.py`, `generate_diagrams.py`, `build_report_docx.py`) giúp tự động hóa quá trình thu thập dữ liệu burn-in, đánh giá sai số định lượng và xuất báo cáo chuẩn.

## 3.2. Đánh giá mức độ hoàn thành mục tiêu

| Mục tiêu đề ra trong kế hoạch | Kết quả đáp ứng |
| :--- | :--- |
| Thiết kế phần cứng ESP32-S3 kết nối 4 cảm biến & 4 kênh Relay | Hoàn thành (`GPIO` an toàn, hỗ trợ cả `ADC1` nội lẫn `ADS1115` 16-bit) |
| Xử lý, lọc nhiễu và hiệu chuẩn cảm biến | Hoàn thành (lọc 2 lớp, bù nhiệt pH, có sketch hiệu chuẩn lưu NVS riêng) |
| Kết nối IoT, lưu lịch sử, cảnh báo & chỉnh ngưỡng từ xa | Hoàn thành trên Blynk Cloud (`V0–V9`, `4 Events`, `Cooldown 5 phút`) |
| Điều khiển tự động + hoạt động tại chỗ khi mất Internet | Hoàn thành (tách Core 1 / Core 0, LCD I2C + 2 nút nhấn + còi/LED + NVS) |

## 3.3. Ưu điểm và hạn chế còn tồn tại

* **Ưu điểm:**
  * Tính ổn định và an toàn vận hành cao nhờ tách lõi xử lý điều khiển khỏi mạng, có khóa an toàn chống chạy khô/chống tràn và giới hạn thời gian chạy bơm.
  * Chi phí phần cứng hợp lý, dễ lắp đặt và dễ mở rộng/tái cấu hình qua `config.h` và bộ công cụ hiệu chuẩn NVS mà không cần sửa code lõi.
* **Hạn chế:**
  * Hệ thống chưa tích hợp cảm biến đo trực tiếp nồng độ oxy hòa tan (**DO**) và độ mặn/tổng chất rắn hòa tan (**EC/TDS**) do chi phí các đầu dò công nghiệp còn cao.
  * Kết nối Wi-Fi phụ thuộc vào vùng phủ sóng của bộ phát, chưa phù hợp trực tiếp cho các khu vực ao nuôi ngoài đồng cách xa trạm điều hành hàng trăm mét nếu không có bộ lặp sóng.
  * Đầu dò pH và đầu dò độ đục quang học cần được vệ sinh định kỳ và hiệu chuẩn lại sau một thời gian ngâm nước để hạn chế bám rêu/tảo làm trôi điểm 0.

## 3.4. Hướng cải tiến và phát triển trong tương lai

1. **Bổ sung cảm biến chuyên sâu:** Tích hợp thêm cảm biến **DO (Oxy hòa tan)** và **TDS/EC** để điều khiển chính xác máy quạt nước/sục khí theo nồng độ oxy thực tế trong ao cá rô phi.
2. **Mở rộng truyền thông tầm xa & năng lượng sạch:** Thay thế hoặc kết hợp **LoRa / LoRaWAN** giữa các node cảm biến ngoài ao với trạm Gateway trung tâm có Wi-Fi/4G, kết hợp tấm pin năng lượng mặt trời và ắc quy dự phòng.
3. **Ứng dụng phân tích dữ liệu và cảnh báo sớm:** Thu thập chuỗi dữ liệu dài hạn để huấn luyện mô hình dự báo xu hướng biến động pH/oxy theo giờ trong ngày, giúp người nuôi chủ động xử lý trước khi thông số vượt ngưỡng nguy hiểm.

---

## TÀI LIỆU THAM KHẢO

1. Espressif Systems, *ESP32-S3 Series Datasheet & Technical Reference Manual*, 2024.
2. Blynk Inc., *Blynk IoT Platform Documentation – Templates, Datastreams, Virtual Pins & Events*, https://docs.blynk.io.
3. Maxim Integrated (Analog Devices), *DS18B20 Programmable Resolution 1-Wire Digital Thermometer Datasheet*.
4. Texas Instruments, *ADS1115 Ultra-Small, Low-Power, I2C-Compatible, 16-Bit ADC Datasheet*.
5. Tổng cục Thủy sản – Bộ Nông nghiệp & Phát triển Nông thôn, *Quy trình kỹ thuật nuôi cá rô phi thâm canh đảm bảo an toàn thực phẩm*.
6. FreeRTOS Kernel Documentation, *Task Management, Core Pinning and Mutex Synchronization on ESP32*.
