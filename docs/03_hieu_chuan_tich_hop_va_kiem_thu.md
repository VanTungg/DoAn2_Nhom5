# Giai đoạn 3–8: Hiệu chuẩn Cảm biến, Tích hợp Mô hình & Kiểm thử Định lượng

Tài liệu này hướng dẫn Nhóm 5 hoàn tất hiệu chuẩn thực tế (`02_sensor_calibration.ino`), lắp đặt bể mô phỏng nuôi **cá rô phi**, chạy thử bền bỉ và đo kiểm lấy bảng số liệu chuẩn đưa vào **Chương 2 của báo cáo Đồ án 2**.

---

## Phần 1: Quy trình hiệu chuẩn cảm biến (`02_sensor_calibration.ino`)

Mở sketch [02_sensor_calibration.ino](../firmware/02_sensor_calibration/02_sensor_calibration.ino), kiểm tra macro `USE_ADS1115` khớp với phần cứng, rồi nạp lên ESP32-S3 và mở **Serial Monitor (`115200 baud`, `Both NL & CR`)**.

### Bước 1.1: Kiểm tra hệ số chia áp (`divRatio`)
- Nếu dùng **ADS1115 (`USE_ADS1115 = 1`)**: gửi lệnh `div 1.0`.
- Nếu dùng **ADC1 nội với cầu phân áp `10kΩ / 10kΩ`**: đo điện áp thực tế trước và sau cầu chia áp (ví dụ `4.50V / 2.25V = 2.00`), gửi lệnh `div 2.00` (hoặc tỉ số thực đo).

### Bước 1.2: Hiệu chuẩn cảm biến pH (2 điểm có bù nhiệt độ)
1. Nhúng đầu dò **DS18B20** và đầu dò **pH** vào cốc dung dịch đệm chuẩn **pH 6.86** (hoặc `7.00`), khuấy nhẹ và đợi 30 giây cho giá trị ổn định.
2. Gửi lệnh **`p7`** → hệ thống tự lấy 30 mẫu trung bình để lưu điểm giữa `phV7`.
3. Rửa sạch đầu dò pH bằng nước cất/nước sạch, thấm nhẹ bằng khăn giấy mềm (không chà xát bầu thủy tinh).
4. Nhúng cả DS18B20 và đầu dò pH vào cốc dung dịch chuẩn **pH 4.01**, đợi 30 giây → gửi lệnh **`p4`** (hoặc dùng dung dịch **pH 9.18** và gửi lệnh **`p9`**). Firmware sẽ tự đo nhiệt độ tức thời để quy đổi độ dốc điện cực về chuẩn $25^\circ\text{C}$ (`phSlope`).

### Bước 1.3: Hiệu chuẩn cảm biến Độ đục (Turbidity)
1. Nhúng đầu dò độ đục vào cốc **nước sạch / nước tinh khiết (`0 NTU`)** (che ánh sáng gắt chiếu thẳng vào đầu dò quang), đợi ổn định 10 giây → gửi lệnh **`tc`**.
2. Pha cốc nước đục tham chiếu (dùng bút/máy đo độ đục chuẩn để biết trước giá trị NTU, ví dụ `100 NTU`) → gửi lệnh **`td 100`**.

### Bước 1.4: Hiệu chuẩn Cảm biến Mực nước đỏ (`S = GPIO 6`, `+ = GPIO 10`)
1. Lau khô hoàn toàn phần vạch đồng của cảm biến mực nước đỏ (mốc **0%**) → gửi lệnh **`we`** để lưu `wlVoltMin`.
2. Nhúng phần vạch đồng ngập đều tới vạch tối đa `40 mm` (không nhúng phần linh kiện phía trên, mốc **100%**) → gửi lệnh **`wf`** để lưu `wlVoltMax`.

### Bước 1.5: Lưu cố định vào bộ nhớ Flash (NVS)
1. Gửi lệnh **`live`** để kiểm tra thử các giá trị quy đổi trong vài giây.
2. Gửi lệnh **`save`** để ghi vĩnh viễn toàn bộ hệ số vào phân vùng NVS `"aqua_cal"`.
3. Nạp lại firmware chính [aquaculture_esp32s3.ino](../firmware/aquaculture_esp32s3/aquaculture_esp32s3.ino) — firmware sẽ tự động nạp lại các hệ số vừa lưu.

---

## Phần 2: Tích hợp bể mô phỏng & Chạy thử bền bỉ (Giai đoạn 5–6)

### Checklist cơ khí & chống nhiễu bể nuôi
- [ ] **Tách vùng đặt cảm biến khỏi luồng xoáy bơm:** Đặt đầu dò `pH`, `Độ đục`, `DS18B20` ở góc tĩnh của bể; đặt cảm biến mực nước đỏ cách xa đầu dò pH và bọc keo silicon phần đầu cắm dây phía trên tránh bắn nước.
- [ ] **Bảo vệ đầu nối & hộp kỹ thuật:** Bo mạch ESP32-S3, Buck 5V, Relay 4 kênh và đầu nối BNC của pH phải nằm trong hộp nhựa khô ráo, dây cảm biến đi xuống có **vòng uốn nhỏ (drip loop)** để nước không chảy dọc theo dây vào mạch.
- [ ] **Chạy thử liên tục (Burn-in 24–72 giờ):** Để hệ thống chạy tự động trên bể nước sạch trong 1–3 ngày trước khi lấy số liệu chính thức, theo dõi `status` trên Serial và biểu đồ lịch sử trên Blynk để chắc chắn không bị rớt kết nối, không tự reset và độ trôi pH nhỏ.

---

## Phần 3: 5 Kịch bản Kiểm thử Định lượng (Cho Chương 2 Báo cáo)

### Kịch bản 1: Đánh giá sai số cảm biến so với thiết bị tham chiếu chuẩn
Đo tối thiểu 5–10 điểm/cảm biến, đối chiếu với nhiệt kế thủy ngân/điện tử chuẩn, bút đo pH chuẩn, máy đo độ đục chuẩn và thước đo chia vạch cm:

1. Ghi các cặp số đo vào file CSV theo định dạng của [sample_experiment_data.csv](../tools/sample_experiment_data.csv).
2. Chạy lệnh sau để tự động tính **MAE, RMSE, Sai số lớn nhất và % Sai số tương đối trung bình**:
   ```powershell
   python tools/analyze_test_data.py tools/sample_experiment_data.csv --out tools/ket_qua_sai_so.md
   ```
3. Dán bảng Markdown kết quả vào Mục *Đánh giá sai số cảm biến* của Chương 2.

### Kịch bản 2: Kiểm thử phản hồi điều khiển tự động (Chế độ AUTO)
| STT | Tình huống tạo lập thực tế | Ngưỡng kích hoạt | Thời gian từ lúc vượt ngưỡng đến lúc Relay đóng (giây) | Trạng thái Relay thực tế | Đạt / Không đạt |
| :-: | :--- | :---: | :---: | :--- | :---: |
| 1 | Rút bớt nước xuống `< 30%` | `< 30%` | *(mục tiêu ~5–6s)* | `PUMP_IN = ON`, tắt tại `75%` | `[ ]` |
| 2 | Pha thêm nước bùn/sữa tăng đục `> 80 NTU` | `> 80 NTU` | *(mục tiêu ~5–6s)* | `PUMP_OUT = ON`, `AERATOR = ON` | `[ ]` |
| 3 | Làm nóng nước lên `> 32.0 °C` | `> 32.0 °C` | *(mục tiêu ~5–6s)* | `AERATOR = ON`, `PUMP_IN = ON` | `[ ]` |
| 4 | Hạ/tăng pH ra ngoài `6.5 – 8.5` | `< 6.5` hoặc `> 8.5` | *(mục tiêu ~5–6s)* | `AERATOR = ON`, báo động | `[ ]` |

### Kịch bản 3: Kiểm thử truyền thông & điều khiển từ xa qua Blynk
| STT | Chỉ tiêu đo kiểm | Cách đo | Kết quả đo trung bình | Ghi chú |
| :-: | :--- | :--- | :---: | :--- |
| 1 | Độ trễ cập nhật thông số lên Blynk | So sánh lúc thay đổi ở Serial với lúc hiển thị trên Blynk Web | *(thường 5–6s)* | Chu kỳ đẩy mặc định `5s` (`BLYNK_PUBLISH_INTERVAL_MS`) |
| 2 | Độ trễ lệnh điều khiển từ App xuống Relay | Bấm Switch `V5..V7` ở chế độ MANUAL và bấm giờ | *(thường < 1s)* | — |
| 3 | Độ trễ nhận Notification Event | Tạo sự cố vượt ngưỡng > 5s và đo thời gian điện thoại báo | *(thường 2–5s)* | Có cooldown 5 phút/loại |
| 4 | Tỷ lệ gói tin thành công trong 1 giờ | Đếm số điểm dữ liệu lịch sử trên Blynk Export CSV (`720` mẫu/giờ) | `... %` | Chu kỳ `5s` → `720` mẫu/giờ |

### Kịch bản 4: Kiểm thử hoạt động độc lập khi mất Internet & mất điện ("Cái mới" của đề tài)
1. **Mất Wi-Fi / Internet:** Tắt bộ phát Wi-Fi → quan sát **LCD tại chỗ vẫn cập nhật từng giây**, rút bớt nước xuống `< 30%` → **Bơm cấp vẫn tự bật** và còi/LED vẫn cảnh báo → bật lại Wi-Fi → hệ thống tự kết nối lại Blynk trong `≤ 20 giây` không cần bấm nút reset.
2. **Mất điện đột ngột:** Đổi ngưỡng qua `V9` trên Blynk (ví dụ `NTU:90`) → rút nguồn ESP32-S3 → cắm lại → gõ `status` hoặc xem `V9` để xác nhận ngưỡng `NTU:90` và chế độ `AUTO/MANUAL` được giữ nguyên từ NVS.

### Kịch bản 5: Kiểm thử Khóa an toàn (Safety Interlock)
1. Chuyển sang `MANUAL`, hạ mực nước xuống `< 15%`, thử bật `Bơm xả (V6)` trên Blynk → hệ thống **từ chối đóng Relay bơm xả** và hiển thị `"Khoa bom xa: muc nuoc <15%"` trên LCD & `V8`.
2. Nâng mực nước lên `≥ 95%`, thử bật `Bơm cấp (V5)` → hệ thống **từ chối đóng Relay bơm cấp** chống tràn bể.

---

## Phần 4: Chuẩn bị Bảo vệ Đồ án (Giai đoạn 8)

### Checklist mang theo ngày bảo vệ
1. **Quay sẵn 01 video demo trọn vẹn 5 kịch bản** tại nhà/phòng lab làm phương án dự phòng nếu mạng Wi-Fi phòng hội đồng chập chờn.
2. Chuẩn bị sẵn **điểm phát Wi-Fi 4G từ điện thoại** đặt đúng tên/mật khẩu đã nạp trong `secrets.h` (để ESP32-S3 tự bắt ngay khi bật nguồn ở phòng bảo vệ mà không cần nạp lại code).
3. Mang theo **dung dịch chuẩn pH 4.01 / 6.86**, cốc nước đục pha sẵn, khăn giấy, bình nước châm/xả để demo trực tiếp cho hội đồng.

### Các câu hỏi phản biện thường gặp & Gợi ý trả lời
1. *“Tại sao chọn ESP32-S3 mà không dùng ESP8266 hoặc Arduino Uno + ESP01?”*
   → ESP32-S3 có **2 nhân (Dual-Core)** giúp tách biệt hoàn toàn task điều khiển thời gian thực (Core 1) với task mạng Wi-Fi/TLS Blynk (Core 0), nhiều chân `ADC1` độc lập với Wi-Fi, bộ nhớ NVS lưu cấu hình lớn và đủ GPIO cho 4 cảm biến + LCD + nút nhấn + 4 relay mà không cần mạch mở rộng phức tạp.
2. *“Nếu mất Wi-Fi ngoài ao nuôi thì hệ thống có ngừng điều khiển không?”*
   → Không. Thuật toán đọc cảm biến, lọc nhiễu, ngưỡng hysteresis, khóa an toàn, LCD và còi/nút nhấn chạy độc lập trên Core 1 với cấu hình lưu trong Flash NVS; Core 0 chỉ tự thử kết nối lại không chặn (`non-blocking`).
3. *“Làm thế nào giảm nhiễu và tránh đóng ngắt Relay liên tục quanh ngưỡng?”*
   → Kết hợp **lọc trung vị 7 mẫu + EMA**, bộ đếm xác nhận vượt ngưỡng liên tục **5 giây**, và cơ chế **độ trễ Hysteresis** (ngưỡng bật và ngưỡng tắt tách nhau, ví dụ độ đục bật lọc `> 80 NTU` và chỉ tắt khi giảm về `≤ 70 NTU`).
4. *“Hướng phát triển tiếp theo cho quy mô ao nuôi thực tế là gì?”*
   → Bổ sung cảm biến oxy hòa tan (`DO`) và độ mặn/tổng chất rắn hòa tan (`EC/TDS`), dùng truyền thông `LoRa` cho các node ngoài ao xa không có Wi-Fi, kết hợp pin năng lượng mặt trời và thuật toán dự báo suy giảm chất lượng nước theo chuỗi thời gian.
