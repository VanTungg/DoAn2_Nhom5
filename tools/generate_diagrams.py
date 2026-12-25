"""
generate_diagrams.py
Nhom 5 - Do an 2: Sinh 3 so do ky thuat chat luong cao (300 DPI PNG) cho bao cao Do an 2.

Dau ra mac dinh trong report/figures/:
  - fig1_so_do_khoi_he_thong.png
  - fig2_so_do_dau_noi_gpio.png
  - fig3_luu_do_thuat_toan.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon

plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Segoe UI"]
plt.rcParams["axes.unicode_minus"] = False


def draw_rect_basic(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    fc: str = "#FFFFFF",
    ec: str = "#1B2A41",
    tc: str = "#111827",
    fs: float = 10.5,
    bold: bool = False,
    lw: float = 1.8,
    zorder: int = 3,
):
    rect = patches.Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder)
    ax.add_patch(rect)
    ax.text(
        x + w / 2.0,
        y + h / 2.0,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight="bold" if bold else "normal",
        color=tc,
        zorder=zorder + 1,
        linespacing=1.28,
    )
    return rect


def draw_oval(
    ax,
    cx: float,
    cy: float,
    w: float,
    h: float,
    text: str,
    fc: str = "#1B2A41",
    ec: str = "#1B2A41",
    tc: str = "#FFFFFF",
    fs: float = 11.0,
    bold: bool = True,
    lw: float = 1.8,
    zorder: int = 3,
):
    pill = FancyBboxPatch(
        (cx - w / 2.0, cy - h / 2.0),
        w,
        h,
        boxstyle=f"round,pad=0.0,rounding_size={h / 2.0}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=zorder,
    )
    ax.add_patch(pill)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else "normal", color=tc, zorder=zorder + 1)
    return pill


def draw_parallelogram(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    skew: float = 0.022,
    fc: str = "#EFF6FF",
    ec: str = "#1D4ED8",
    tc: str = "#111827",
    fs: float = 10.0,
    bold: bool = False,
    lw: float = 1.8,
    zorder: int = 3,
):
    pts = [
        (x + skew, y + h),
        (x + w, y + h),
        (x + w - skew, y),
        (x, y),
    ]
    poly = Polygon(pts, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder)
    ax.add_patch(poly)
    ax.text(
        x + w / 2.0,
        y + h / 2.0,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight="bold" if bold else "normal",
        color=tc,
        zorder=zorder + 1,
        linespacing=1.25,
    )
    return poly


def draw_diamond(
    ax,
    cx: float,
    cy: float,
    w: float,
    h: float,
    text: str,
    fc: str = "#FEF3C7",
    ec: str = "#B45309",
    tc: str = "#111827",
    fs: float = 9.8,
    bold: bool = True,
    lw: float = 1.8,
    zorder: int = 3,
):
    pts = [
        (cx, cy + h / 2.0),
        (cx + w / 2.0, cy),
        (cx, cy - h / 2.0),
        (cx - w / 2.0, cy),
    ]
    poly = Polygon(pts, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder)
    ax.add_patch(poly)
    ax.text(
        cx,
        cy,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight="bold" if bold else "normal",
        color=tc,
        zorder=zorder + 1,
        linespacing=1.2,
    )
    return poly


def draw_ortho_arrow(
    ax,
    pts: list[tuple[float, float]],
    color: str = "#1E293B",
    lw: float = 1.7,
    style: str = "-|>",
    label: str | None = None,
    label_pos: tuple[float, float] | None = None,
    fs: float = 9.0,
    zorder: int = 4,
):
    if len(pts) > 2:
        xs = [p[0] for p in pts[:-1]]
        ys = [p[1] for p in pts[:-1]]
        ax.plot(xs, ys, color=color, linewidth=lw, solid_capstyle="round", solid_joinstyle="round", zorder=zorder)
    arr = FancyArrowPatch(
        pts[-2],
        pts[-1],
        arrowstyle=style,
        mutation_scale=14,
        linewidth=lw,
        color=color,
        zorder=zorder,
    )
    ax.add_patch(arr)
    if label and label_pos:
        ax.text(
            label_pos[0],
            label_pos[1],
            label,
            ha="center",
            va="center",
            fontsize=fs,
            fontweight="bold",
            color=color,
            bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="none", alpha=0.92),
            zorder=zorder + 1,
        )


def draw_box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    fc: str = "#FFFFFF",
    ec: str = "#1F4E79",
    tc: str = "#111111",
    fs: float = 9.0,
    bold: bool = False,
    lw: float = 1.4,
    radius: float = 0.015,
    zorder: int = 3,
):
    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.005,rounding_size={radius}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=zorder,
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2.0,
        y + h / 2.0,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight="bold" if bold else "normal",
        color=tc,
        zorder=zorder + 1,
        linespacing=1.28,
    )
    return box


def draw_group(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    fc: str,
    ec: str,
    title_bg: str,
    fs: float = 9.8,
):
    rect = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.004,rounding_size=0.018",
        facecolor=fc,
        edgecolor=ec,
        linewidth=1.6,
        linestyle="-",
        zorder=1,
    )
    ax.add_patch(rect)
    th = 0.048
    title_rect = FancyBboxPatch(
        (x, y + h - th),
        w,
        th,
        boxstyle="round,pad=0.004,rounding_size=0.014",
        facecolor=title_bg,
        edgecolor=ec,
        linewidth=1.4,
        zorder=2,
    )
    ax.add_patch(title_rect)
    ax.text(
        x + w / 2.0,
        y + h - th / 2.0,
        title,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight="bold",
        color="#FFFFFF",
        zorder=3,
    )


def draw_arrow(
    ax,
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: str = "#2C3E50",
    lw: float = 1.6,
    style: str = "-|>",
    rad: float = 0.0,
    label: str | None = None,
    label_pos: tuple[float, float] | None = None,
    fs: float = 8.0,
):
    arr = FancyArrowPatch(
        p1,
        p2,
        arrowstyle=style,
        mutation_scale=13,
        linewidth=lw,
        color=color,
        connectionstyle=f"arc3,rad={rad}",
        zorder=4,
    )
    ax.add_patch(arr)
    if label:
        lx, ly = label_pos if label_pos else ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
        ax.text(
            lx,
            ly,
            label,
            ha="center",
            va="center",
            fontsize=fs,
            color=color,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.88),
            zorder=5,
        )


def build_fig1_block_diagram(out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(13.5, 7.6), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Tieu de gon, ro rang
    ax.text(
        0.50,
        0.955,
        "SƠ ĐỒ KHỐI TỔNG THỂ HỆ THỐNG GIÁM SÁT & QUẢN LÝ NUÔI CÁ RÔ PHI",
        ha="center",
        va="center",
        fontsize=14.0,
        fontweight="bold",
        color="#1B2A41",
    )

    # 1. KHOI NGUON (TOP CENTER)
    draw_rect_basic(
        ax, 0.35, 0.77, 0.30, 0.125,
        "KHỐI NGUỒN CÁCH LY\n12V DC → Buck 5V → 3.3V\n(Tách nguồn JD-VCC cho Relay)",
        fc="#FFF7ED", ec="#C2410C", fs=10.2, bold=True, lw=2.0,
    )

    # 2. KHOI CAM BIEN (LEFT) - khung bao dut net + 4 khoi co ban
    sens_frame = patches.Rectangle((0.03, 0.25), 0.24, 0.56, facecolor="#F8FAFC", edgecolor="#1D4ED8", linewidth=1.6, linestyle="--", zorder=1)
    ax.add_patch(sens_frame)
    ax.text(0.15, 0.78, "KHỐI CẢM BIẾN", ha="center", va="center", fontsize=10.8, fontweight="bold", color="#1D4ED8", zorder=2)

    draw_rect_basic(ax, 0.05, 0.65, 0.20, 0.095, "Nhiệt độ (DS18B20)\n1-Wire · GPIO 7", fc="#EFF6FF", ec="#1D4ED8", fs=9.8, bold=True)
    draw_rect_basic(ax, 0.05, 0.525, 0.20, 0.095, "Độ pH (PH-4502C)\nADC1 · GPIO 4", fc="#EFF6FF", ec="#1D4ED8", fs=9.8, bold=True)
    draw_rect_basic(ax, 0.05, 0.40, 0.20, 0.095, "Độ đục (TSW-20M)\nADC1 · GPIO 5", fc="#EFF6FF", ec="#1D4ED8", fs=9.8, bold=True)
    draw_rect_basic(ax, 0.05, 0.275, 0.20, 0.095, "Mực nước (Mạch đỏ)\nGPIO 6 & Xung GPIO 10", fc="#EFF6FF", ec="#1D4ED8", fs=9.5, bold=True)

    # 3. KHOI XU LY TRUNG TAM ESP32-S3 (CENTER)
    mcu_frame = patches.Rectangle((0.35, 0.29), 0.30, 0.38, facecolor="#F0FDF4", edgecolor="#15803D", linewidth=2.2, zorder=1)
    ax.add_patch(mcu_frame)
    ax.text(0.50, 0.635, "VI ĐIỀU KHIỂN ESP32-S3", ha="center", va="center", fontsize=11.2, fontweight="bold", color="#15803D", zorder=2)

    draw_rect_basic(ax, 0.375, 0.48, 0.25, 0.115, "CORE 1 (Real-time)\nLọc · Auto · Interlock · NVS", fc="#FFFFFF", ec="#15803D", fs=9.8, bold=True)
    draw_rect_basic(ax, 0.375, 0.315, 0.25, 0.105, "CORE 0 (Mạng)\nWi-Fi & Blynk Non-blocking", fc="#FFFFFF", ec="#0F766E", fs=9.8, bold=True)
    draw_arrow(ax, (0.50, 0.48), (0.50, 0.42), color="#15803D", lw=1.7, style="<->", label="Mutex", fs=8.8)

    # 4. KHOI GIAO TIEP TAI CHO (BOTTOM CENTER)
    draw_rect_basic(
        ax, 0.35, 0.06, 0.30, 0.13,
        "GIAO TIẾP TẠI CHỖ (OFFLINE)\nLCD I2C 16x2 · 2 Nút nhấn\nCòi Buzzer · LED cảnh báo",
        fc="#EFF6FF", ec="#1E40AF", fs=10.0, bold=True, lw=2.0,
    )

    # 5. KHOI CHAP HANH (RIGHT TOP)
    act_frame = patches.Rectangle((0.73, 0.44), 0.24, 0.37, facecolor="#FEF2F2", edgecolor="#B91C1C", linewidth=1.8, linestyle="--", zorder=1)
    ax.add_patch(act_frame)
    ax.text(0.85, 0.78, "KHỐI CHẤP HÀNH (12V)", ha="center", va="center", fontsize=10.6, fontweight="bold", color="#B91C1C", zorder=2)

    draw_rect_basic(ax, 0.75, 0.64, 0.20, 0.095, "Relay 4 kênh Opto\n(Active-LOW · G12–15)", fc="#FEE2E2", ec="#B91C1C", fs=9.5, bold=True)
    draw_rect_basic(ax, 0.75, 0.465, 0.20, 0.125, "Bơm cấp · Bơm xả/lọc\nMáy sục khí · Cổng AUX\n(Tải 12V DC)", fc="#FFFFFF", ec="#B91C1C", fs=9.6)
    draw_ortho_arrow(ax, [(0.85, 0.64), (0.85, 0.59)], color="#B91C1C", lw=1.8)

    # 6. NEN TANG BLYNK IOT (RIGHT BOTTOM - can thang hang voi CORE 0 de noi mui ten ngang sach)
    draw_rect_basic(
        ax, 0.73, 0.16, 0.24, 0.24,
        "BLYNK IoT CLOUD\nWeb & Mobile App\n(V0–V9 · 4 Events)\nGiám sát & Đổi ngưỡng",
        fc="#F5F3FF", ec="#6D28D9", fs=10.0, bold=True, lw=2.0,
    )

    # DUONG KET NOI VUONG GOC SACH SE
    # Nguon -> ESP32-S3
    draw_ortho_arrow(ax, [(0.50, 0.77), (0.50, 0.67)], color="#C2410C", lw=1.9, label="5V / 3.3V", label_pos=(0.50, 0.72), fs=9.0)
    # Nguon -> Khoi chap hanh (12V & JD-VCC)
    draw_ortho_arrow(ax, [(0.65, 0.84), (0.85, 0.84), (0.85, 0.81)], color="#B91C1C", lw=1.9, label="12V & JD-VCC", label_pos=(0.76, 0.865), fs=8.8)
    # Nguon -> Khoi cam bien (5V / 3.3V)
    draw_ortho_arrow(ax, [(0.35, 0.84), (0.15, 0.84), (0.15, 0.81)], color="#C2410C", lw=1.7, label="5V / 3.3V", label_pos=(0.24, 0.865), fs=8.8)

    # Cam bien -> ESP32-S3 (Core 1)
    draw_ortho_arrow(ax, [(0.27, 0.535), (0.35, 0.535)], color="#1D4ED8", lw=2.0, label="ADC1 /\n1-Wire", label_pos=(0.31, 0.585), fs=8.6)
    # ESP32-S3 <-> Giao tiep tai cho
    draw_arrow(ax, (0.50, 0.29), (0.50, 0.19), color="#1E40AF", lw=2.0, style="<->", label="I2C / GPIO", label_pos=(0.50, 0.24), fs=8.8)
    # ESP32-S3 -> Khoi chap hanh
    draw_ortho_arrow(ax, [(0.65, 0.55), (0.73, 0.55)], color="#B91C1C", lw=2.0, label="4 Relay", label_pos=(0.69, 0.585), fs=8.8)
    # ESP32-S3 <-> Blynk Cloud (duong ngang 2 chieu thang hang)
    draw_arrow(ax, (0.65, 0.35), (0.73, 0.35), color="#6D28D9", lw=2.0, style="<->", label="Wi-Fi", label_pos=(0.69, 0.382), fs=8.8)

    out_path = out_dir / "fig1_so_do_khoi_he_thong.png"
    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def build_fig2_pinout_wiring(out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(13.5, 8.6), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(
        0.50,
        0.965,
        "SƠ ĐỒ PHÂN CHÂN GPIO AN TOÀN & ĐẤU NỐI PHẦN CỨNG ESP32-S3",
        ha="center",
        va="center",
        fontsize=13.5,
        fontweight="bold",
        color="#1F4E79",
    )
    ax.text(
        0.50,
        0.933,
        "Tránh hoàn toàn ADC2 (GPIO 11-20 khi đọc Analog), Strapping Pins (0,3,45,46) & Flash/PSRAM (26-37)",
        ha="center",
        va="center",
        fontsize=9.3,
        color="#444444",
    )

    # Board ESP32-S3 o giua
    draw_box(
        ax,
        0.37,
        0.22,
        0.26,
        0.67,
        "",
        fc="#1E293B",
        ec="#0F172A",
        lw=2.0,
        radius=0.02,
        zorder=2,
    )
    ax.text(0.50, 0.855, "ESP32-S3 DevKit", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#FFFFFF", zorder=4)
    ax.text(0.50, 0.823, "Dual-Core LX7 | Wi-Fi | 3.3V Logic", ha="center", va="center", fontsize=8.3, color="#93C5FD", zorder=4)

    left_pins = [
        ("GPIO 4 (ADC1_CH3)", "Cảm biến pH (ngõ ra Po)\nQua cầu chia áp 10kΩ/10kΩ (div=2.0) hoặc ADS1115 A0", "#E3F2FD", "#1565C0"),
        ("GPIO 5 (ADC1_CH4)", "Cảm biến Độ đục (AO)\nQua cầu chia áp 10kΩ/10kΩ (div=2.0) hoặc ADS1115 A1", "#E3F2FD", "#1565C0"),
        ("GPIO 6 (ADC1_CH5)", "Cảm biến Mực nước đỏ (chân S)\nNối thẳng 0–3.3V (không cần chia áp)", "#E3F2FD", "#1565C0"),
        ("GPIO 7 (OneWire)", "Nhiệt độ DS18B20 (DQ)\nBắt buộc trở kéo lên 4.7kΩ tới 3.3V", "#E8F5E9", "#2E7D32"),
        ("GPIO 8 (I2C SDA)", "Bus I2C Data (Dùng chung)\nLCD 16x2/20x4 (0x20) & ADS1115 (0x48)", "#FFF3E0", "#E65100"),
        ("GPIO 9 (I2C SCL)", "Bus I2C Clock (Dùng chung)\nĐi dây < 20 cm, tránh nhiễu tải bơm", "#FFF3E0", "#E65100"),
        ("GPIO 10 (Digital Out)", "Nguồn xung 3.3V Mực nước (chân '+')\nChỉ bật 15ms khi đo: chống ăn mòn & nhiễu pH", "#F3E5F5", "#6A1B9A"),
        ("GPIO 11 (Dự phòng)", "Chân trống / Dự phòng mở rộng\n(Đã bỏ cảm biến siêu âm)", "#ECEFF1", "#607D8B"),
    ]

    right_pins = [
        ("GPIO 12 (Relay 1)", "Bơm cấp nước 12V (PUMP_IN)\nActive LOW (mức tắt lúc khởi động)", "#FFEBEE", "#B71C1C"),
        ("GPIO 13 (Relay 2)", "Bơm xả / Lọc nước 12V (PUMP_OUT)\nCó khóa an toàn chống chạy khô (<15%)", "#FFEBEE", "#B71C1C"),
        ("GPIO 14 (Relay 3)", "Máy sục khí 12V (AERATOR)\nChạy theo ngưỡng & định kỳ oxy", "#FFEBEE", "#B71C1C"),
        ("GPIO 15 (Relay 4)", "Cổng phụ dự phòng (AUX)\nCó thể đấu sưởi khi lạnh < 22°C", "#FFEBEE", "#B71C1C"),
        ("GPIO 16 (Buzzer)", "Còi cảnh báo tại chỗ\nKêu theo mức Warning / Critical", "#FFF8E1", "#F57F17"),
        ("GPIO 17 (Alert LED)", "Đèn LED báo động (+ R 220–330Ω)\nNháy chậm/nhanh báo trạng thái", "#FFF8E1", "#F57F17"),
        ("GPIO 18 (BTN_MODE)", "Nút MODE (nối GND, PULLUP)\nNhấn ngắn: trang LCD | Giữ 1.5s: AUTO/MAN", "#ECEFF1", "#37474F"),
        ("GPIO 21 (BTN_ACTION)", "Nút ACTION (nối GND, PULLUP)\nTắt còi hoặc xoay tua tải khi MANUAL", "#ECEFF1", "#37474F"),
    ]

    y_top = 0.755
    step_y = 0.072

    for idx, (pin_lbl, desc, fc, ec) in enumerate(left_pins):
        y = y_top - idx * step_y
        # Pin label ben trong chip
        draw_box(ax, 0.382, y, 0.105, 0.048, pin_lbl.split(" ")[0] + " " + pin_lbl.split(" ")[1], fc="#334155", ec="#64748B", tc="#F8FAFC", fs=7.7, bold=True, radius=0.008, zorder=4)
        # Khoi ngoai vi ben trai
        draw_box(ax, 0.03, y - 0.005, 0.295, 0.058, f"{pin_lbl}\n{desc}", fc=fc, ec=ec, fs=7.8, bold=False, radius=0.01)
        lstyle = "<-" if "Digital Out" in pin_lbl else "->"
        draw_arrow(ax, (0.325, y + 0.024), (0.382, y + 0.024), color=ec, lw=1.35, style=lstyle)

    for idx, (pin_lbl, desc, fc, ec) in enumerate(right_pins):
        y = y_top - idx * step_y
        draw_box(ax, 0.513, y, 0.105, 0.048, pin_lbl.split(" ")[0] + " " + pin_lbl.split(" ")[1], fc="#334155", ec="#64748B", tc="#F8FAFC", fs=7.7, bold=True, radius=0.008, zorder=4)
        draw_box(ax, 0.675, y - 0.005, 0.295, 0.058, f"{pin_lbl}\n{desc}", fc=fc, ec=ec, fs=7.8, bold=False, radius=0.01)
        style = "<-" if "BTN" in pin_lbl else "->"
        draw_arrow(ax, (0.618, y + 0.024), (0.675, y + 0.024), color=ec, lw=1.35, style=style)

    # Hop luu y cach ly nguon va bao ve dien ap (BOTTOM)
    draw_box(
        ax,
        0.03,
        0.04,
        0.94,
        0.135,
        "NGUYÊN TẮC BẢO VỆ MẠCH & CHỐNG NHIỄU BẮT BUỘC\n"
        "1. Nguồn Relay: Rút jumper VCC–JD-VCC trên module Relay; cấp JD-VCC bằng nguồn 5V riêng từ mạch Buck (không lấy dòng cuộn hút từ chân 3.3V ESP32-S3).\n"
        "2. Bảo vệ ngõ vào 3.3V: Cảm biến Độ đục & pH (5V) qua cầu chia áp 10kΩ/10kΩ (div=2.0, áp ≤ 2.5V); cảm biến mực nước đỏ dùng nguồn xung 3.3V (GPIO 10) nối thẳng GPIO 6.\n"
        "3. Chống ăn mòn & nhiễu nước: Nguồn cảm biến mực nước đỏ tắt 98% thời gian (chỉ bật 15ms sau khi đọc pH); gắn diode 1N4007 ngược cực song song bơm 12V; tách đầu dò pH ≥ 15 cm.",
        fc="#FFFDE7",
        ec="#F57F17",
        tc="#212121",
        fs=8.2,
        bold=False,
        radius=0.015,
    )

    out_path = out_dir / "fig2_so_do_dau_noi_gpio.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def build_fig3_flowchart(out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(13.5, 9.2), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(
        0.50,
        0.968,
        "LƯU ĐỒ THUẬT TOÁN HỆ THỐNG (DUAL-CORE FREERTOS)",
        ha="center",
        va="center",
        fontsize=14.0,
        fontweight="bold",
        color="#1B2A41",
    )

    # 1. BAT DAU & KHOI TAO CHUNG (TOP CENTER)
    draw_oval(ax, 0.50, 0.905, 0.18, 0.052, "BẮT ĐẦU", fc="#1B2A41", ec="#1B2A41", tc="#FFFFFF", fs=11.0)
    draw_rect_basic(
        ax, 0.30, 0.785, 0.40, 0.072,
        "Khởi tạo hệ thống\nNạp NVS · Cảm biến · LCD · Relay OFF · WDT 10s",
        fc="#F1F5F9", ec="#1B2A41", fs=9.8, bold=True,
    )
    draw_ortho_arrow(ax, [(0.50, 0.879), (0.50, 0.857)], color="#1B2A41", lw=1.8)

    # Khung dut net phan tach 2 Core (thanh tieu de rieng de mui ten khong cat qua chu)
    c1_box = patches.Rectangle((0.03, 0.04), 0.53, 0.71, facecolor="#F8FAFC", edgecolor="#15803D", linewidth=1.6, linestyle="--", zorder=1)
    ax.add_patch(c1_box)
    draw_rect_basic(ax, 0.03, 0.712, 0.53, 0.038, "CORE 1: ĐIỀU KHIỂN THỜI GIAN THỰC (Độc lập Internet)", fc="#15803D", ec="#15803D", tc="#FFFFFF", fs=9.8, bold=True, lw=1.4, zorder=2)

    c0_box = patches.Rectangle((0.61, 0.04), 0.36, 0.71, facecolor="#FAF5FF", edgecolor="#6D28D9", linewidth=1.6, linestyle="--", zorder=1)
    ax.add_patch(c0_box)
    draw_rect_basic(ax, 0.61, 0.712, 0.36, 0.038, "CORE 0: MẠNG WI-FI & BLYNK", fc="#6D28D9", ec="#6D28D9", tc="#FFFFFF", fs=9.8, bold=True, lw=1.4, zorder=2)

    # Re nhanh tu Khoi tao -> dinh khung Core 1 & Core 0 (khong cat chu)
    draw_ortho_arrow(ax, [(0.42, 0.785), (0.42, 0.768), (0.25, 0.768), (0.25, 0.75)], color="#15803D", lw=1.8)
    draw_ortho_arrow(ax, [(0.25, 0.712), (0.25, 0.688)], color="#15803D", lw=1.7)
    draw_ortho_arrow(ax, [(0.58, 0.785), (0.58, 0.768), (0.76, 0.768), (0.76, 0.75)], color="#6D28D9", lw=1.8)
    draw_ortho_arrow(ax, [(0.76, 0.712), (0.76, 0.685)], color="#6D28D9", lw=1.7)

    # ==================== CORE 1 (TRAI) ====================
    # I/O: Doc 4 cam bien
    draw_parallelogram(
        ax, 0.10, 0.615, 0.30, 0.072,
        "Đọc 4 cảm biến (1s)\nT, pH, Độ đục, Mực nước",
        fc="#EFF6FF", ec="#1D4ED8", fs=9.8, bold=True,
    )
    # Process: Loc nhieu & bu nhiet
    draw_rect_basic(
        ax, 0.10, 0.505, 0.30, 0.070,
        "Lọc Median-7 + EMA\nBù nhiệt Nernst cho pH",
        fc="#FFFFFF", ec="#15803D", fs=9.8,
    )
    draw_ortho_arrow(ax, [(0.25, 0.615), (0.25, 0.575)], color="#15803D", lw=1.7)

    # Decision: Che do AUTO?
    draw_diamond(ax, 0.25, 0.415, 0.21, 0.095, "Chế độ\nAUTO?", fc="#FEF3C7", ec="#B45309", fs=10.0)
    draw_ortho_arrow(ax, [(0.25, 0.505), (0.25, 0.4625)], color="#15803D", lw=1.7)

    # Nhanh DUNG (xuong): Tinh AUTO
    draw_rect_basic(
        ax, 0.11, 0.275, 0.28, 0.068,
        "Điều khiển AUTO\nDebounce 5s + Hysteresis",
        fc="#DCFCE7", ec="#15803D", fs=9.6, bold=True,
    )
    draw_ortho_arrow(ax, [(0.25, 0.3675), (0.25, 0.343)], color="#15803D", lw=1.7, label="Đúng", label_pos=(0.285, 0.356), fs=8.8)

    # Nhanh SAI (phai): Nhan lenh MANUAL
    draw_rect_basic(
        ax, 0.405, 0.38, 0.14, 0.070,
        "Chế độ\nMANUAL\n(App / Nút)",
        fc="#E0E7FF", ec="#3730A3", fs=9.1, bold=True,
    )
    draw_ortho_arrow(ax, [(0.355, 0.415), (0.405, 0.415)], color="#3730A3", lw=1.7, label="Sai", label_pos=(0.378, 0.435), fs=8.8)

    # Safety Interlock (ca 2 nhanh hop lai)
    draw_rect_basic(
        ax, 0.11, 0.172, 0.28, 0.068,
        "Khóa an toàn (Interlock)\n<15% · ≥95% · Timeout 180s",
        fc="#FEE2E2", ec="#B91C1C", fs=9.5, bold=True,
    )
    draw_ortho_arrow(ax, [(0.25, 0.275), (0.25, 0.240)], color="#B91C1C", lw=1.7)
    draw_ortho_arrow(ax, [(0.475, 0.38), (0.475, 0.206), (0.39, 0.206)], color="#3730A3", lw=1.7)

    # I/O: Xuat Relay, LCD, Coi/LED
    draw_parallelogram(
        ax, 0.10, 0.068, 0.30, 0.068,
        "Xuất 4 Relay, LCD & Còi\nReset Watchdog (25 ms)",
        fc="#EFF6FF", ec="#1D4ED8", fs=9.6, bold=True,
    )
    draw_ortho_arrow(ax, [(0.25, 0.172), (0.25, 0.136)], color="#15803D", lw=1.7)

    # Vong lap Core 1 vuong goc ben mep trai
    draw_ortho_arrow(
        ax,
        [(0.10, 0.102), (0.062, 0.102), (0.062, 0.651), (0.11, 0.651)],
        color="#15803D",
        lw=1.7,
        label="Lặp",
        label_pos=(0.062, 0.38),
        fs=9.0,
    )

    # ==================== CORE 0 (PHAI) ====================
    # Decision: Da co Wi-Fi & Blynk?
    draw_diamond(ax, 0.76, 0.625, 0.22, 0.12, "Đã kết nối\nWi-Fi & Blynk?", fc="#FEF3C7", ec="#B45309", fs=9.6)

    # Nhanh SAI: Thu ket noi lai Non-blocking
    draw_rect_basic(
        ax, 0.835, 0.435, 0.12, 0.088,
        "Thử nối lại\nNon-blocking\n(15s / 10s)",
        fc="#FFF7ED", ec="#C2410C", fs=8.8, bold=True,
    )
    draw_ortho_arrow(ax, [(0.87, 0.625), (0.895, 0.625), (0.895, 0.523)], color="#C2410C", lw=1.7, label="Sai", label_pos=(0.895, 0.646), fs=8.8)

    # Nhanh DUNG: Dong bo Blynk
    draw_parallelogram(
        ax, 0.635, 0.39, 0.185, 0.095,
        "Đồng bộ Blynk\nV0–V9 (5s)\nEvents & Lệnh",
        fc="#F3E8FF", ec="#6D28D9", fs=9.4, bold=True,
    )
    draw_ortho_arrow(ax, [(0.76, 0.565), (0.76, 0.52), (0.728, 0.52), (0.728, 0.485)], color="#6D28D9", lw=1.7, label="Đúng", label_pos=(0.715, 0.542), fs=8.8)

    # Process: Cap nhat trang thai mang & nghi 30ms
    draw_rect_basic(
        ax, 0.645, 0.195, 0.25, 0.072,
        "Cập nhật trạng thái mạng\nNghỉ vTaskDelay (30 ms)",
        fc="#FFFFFF", ec="#6D28D9", fs=9.4,
    )
    draw_ortho_arrow(ax, [(0.728, 0.39), (0.728, 0.267)], color="#6D28D9", lw=1.7)
    draw_ortho_arrow(ax, [(0.895, 0.435), (0.895, 0.305), (0.77, 0.305), (0.77, 0.267)], color="#C2410C", lw=1.7)

    # Vong lap Core 0 vuong goc ben phai
    draw_ortho_arrow(
        ax,
        [(0.77, 0.195), (0.77, 0.105), (0.955, 0.105), (0.955, 0.685), (0.76, 0.685)],
        color="#6D28D9",
        lw=1.7,
        label="Lặp 30ms",
        label_pos=(0.91, 0.125),
        fs=8.6,
    )

    # Mui ten trao doi Mutex giua 2 Core (duong ngang sach)
    draw_arrow(
        ax,
        (0.56, 0.435),
        (0.61, 0.435),
        color="#0F766E",
        lw=2.2,
        style="<->",
        label="Mutex",
        label_pos=(0.585, 0.475),
        fs=9.0,
    )

    out_path = out_dir / "fig3_luu_do_thuat_toan.png"
    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def build_fig5_logic_table(out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(17.36, 7.6), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # ==================== BANG 1 (TOP): RANG BUOC CAM BIEN -> CHAP HANH ====================
    ax.text(
        0.005, 0.975,
        "1. RÀNG BUỘC CẢM BIẾN → CƠ CẤU CHẤP HÀNH (CHẾ ĐỘ AUTO · XÁC NHẬN VƯỢT NGƯỠNG ≥ 5 GIÂY)",
        ha="left", va="center", fontsize=12.0, fontweight="bold", color="#1B2A41",
    )

    cols_x = [0.005, 0.215, 0.495, 0.755, 0.995]
    headers_1 = ["Thiết bị (GPIO)", "Điều kiện BẬT (≥ 5s)", "Điều kiện TẮT (Hysteresis)", "Ràng buộc bổ sung"]
    rows_1 = [
        (
            "Relay 1 · Bơm cấp\n(GPIO 12)",
            "Mực nước < 30%\nHOẶC (T > 32.0°C & WL < 85%)",
            "Cấp: WL ≥ 75%\nHạ nhiệt: T ≤ 31.2°C hoặc WL ≥ 85%",
            "Dừng hạ nhiệt ở 85%, chỉ cho\nbật lại khi WL ≤ 80% (chống nháy)",
        ),
        (
            "Relay 2 · Bơm xả/lọc\n(GPIO 13)",
            "Mực nước > 90%\nHOẶC Độ đục > 80 NTU",
            "Mực nước ≤ 80%\nVÀ Độ đục ≤ 70 NTU",
            "Ép tắt khi đang thiếu nước (<30%)\nhoặc kích Khóa an toàn (<15%)",
        ),
        (
            "Relay 3 · Máy sục khí\n(GPIO 14)",
            "T > 32°C · Đục > 80 · pH ∉ [6.5–8.5]\nHOẶC định kỳ 5 phút / 15 phút",
            "Mọi thông số về vùng an toàn\n(T≤31.2, Đục≤70, pH 6.7–8.3) & hết 5p",
            "Duy trì oxy định kỳ khi bình thường;\nkhông bị khóa bởi mực nước",
        ),
    ]

    y_top = 0.94
    hdr_h = 0.066
    row_h = 0.120

    # Header Bang 1
    for c in range(4):
        w = cols_x[c + 1] - cols_x[c]
        rect = patches.Rectangle((cols_x[c], y_top - hdr_h), w, hdr_h, facecolor="#1B2A41", edgecolor="#FFFFFF", linewidth=1.2, zorder=2)
        ax.add_patch(rect)
        ax.text(cols_x[c] + w / 2.0, y_top - hdr_h / 2.0, headers_1[c], ha="center", va="center", fontsize=11.2, fontweight="bold", color="#FFFFFF", zorder=3)

    # Rows Bang 1
    for r_idx, row in enumerate(rows_1):
        ry = y_top - hdr_h - (r_idx + 1) * row_h
        bg = "#F8FAFC" if r_idx % 2 == 0 else "#EFF6FF"
        for c in range(4):
            w = cols_x[c + 1] - cols_x[c]
            rect = patches.Rectangle((cols_x[c], ry), w, row_h, facecolor=bg, edgecolor="#CBD5E1", linewidth=1.0, zorder=2)
            ax.add_patch(rect)
            ax.text(
                cols_x[c] + (0.012 if c > 0 else w / 2.0),
                ry + row_h / 2.0,
                row[c],
                ha="left" if c > 0 else "center",
                va="center",
                fontsize=10.6,
                fontweight="bold" if c == 0 else "normal",
                color="#1B2A41" if c == 0 else "#1E293B",
                linespacing=1.30,
                zorder=3,
            )

    # ==================== BANG 2 (BOTTOM LEFT): KHOA AN TOAN SAFETY INTERLOCK ====================
    y2_title = 0.455
    ax.text(
        0.005, y2_title,
        "2. KHÓA AN TOÀN BẮT BUỘC (SAFETY INTERLOCK — GHI ĐÈ MỌI LỆNH)",
        ha="left", va="center", fontsize=11.8, fontweight="bold", color="#B81D2B",
    )

    c2_x = [0.005, 0.165, 0.285, 0.565]
    headers_2 = ["Điều kiện kích hoạt", "Phạm vi", "Hành động cưỡng bức & Mở khóa"]
    rows_2 = [
        ("Mực nước < 15%", "AUTO & MAN", "Khóa Bơm xả (OFF) chống chạy khô · Tự mở khi ≥ 15%"),
        ("Mực nước ≥ 95%", "AUTO & MAN", "Khóa Bơm cấp (OFF) chống tràn bể · Tự mở khi < 95%"),
        ("Bơm chạy ≥ 180s", "AUTO & MAN", "Khóa timeout bơm · Mở: unlock / đổi mode / tắt OFF"),
        ("Lỗi CB mực nước", "Chỉ AUTO", "Khóa cả Bơm cấp & Bơm xả (OFF) · MANUAL vẫn cho tay"),
        ("Thiếu nước + Đục", "AUTO & MAN", "Ưu tiên Bơm cấp, ép tắt Bơm xả (không tính timeout)"),
    ]

    y2_top = 0.422
    hdr2_h = 0.056
    row2_h = 0.068

    for c in range(3):
        w = c2_x[c + 1] - c2_x[c]
        rect = patches.Rectangle((c2_x[c], y2_top - hdr2_h), w, hdr2_h, facecolor="#B81D2B", edgecolor="#FFFFFF", linewidth=1.2, zorder=2)
        ax.add_patch(rect)
        ax.text(c2_x[c] + w / 2.0, y2_top - hdr2_h / 2.0, headers_2[c], ha="center", va="center", fontsize=10.3, fontweight="bold", color="#FFFFFF", zorder=3)

    for r_idx, row in enumerate(rows_2):
        ry = y2_top - hdr2_h - (r_idx + 1) * row2_h
        bg = "#FEF2F2" if r_idx % 2 == 0 else "#FFFFFF"
        for c in range(3):
            w = c2_x[c + 1] - c2_x[c]
            rect = patches.Rectangle((c2_x[c], ry), w, row2_h, facecolor=bg, edgecolor="#FECACA", linewidth=1.0, zorder=2)
            ax.add_patch(rect)
            ax.text(
                c2_x[c] + (0.010 if c == 2 else w / 2.0),
                ry + row2_h / 2.0,
                row[c],
                ha="left" if c == 2 else "center",
                va="center",
                fontsize=9.6,
                fontweight="bold" if c < 2 else "normal",
                color="#991B1B" if c == 0 else ("#1B2A41" if c == 1 else "#1E293B"),
                zorder=3,
            )

    # ==================== KHUNG 3 (BOTTOM RIGHT): CANH BAO & RANG BUOC CHEO ====================
    ax.text(
        0.59, y2_title,
        "3. MỨC CẢNH BÁO & RÀNG BUỘC CHÉO CẢM BIẾN",
        ha="left", va="center", fontsize=11.8, fontweight="bold", color="#1B2A41",
    )

    box3 = patches.Rectangle((0.59, 0.026), 0.405, 0.396, facecolor="#F8FAFC", edgecolor="#1B2A41", linewidth=1.5, zorder=2)
    ax.add_patch(box3)

    notes_3 = [
        ("• WARNING (Cảnh báo):", "Vượt ngưỡng ≥5s / lỗi CB → LED nháy 1.5s, còi 3s,\nLCD báo ERR & ngừng đẩy số giả lên Blynk V0–V3."),
        ("• CRITICAL (Khẩn cấp):", "T <18/>35°C, pH <5.5/>9.5, Đục >150, WL <15/≥95%\nhoặc Interlock → LED & còi nháy nhanh 500 ms."),
        ("• Nhiệt độ → Độ pH:", "Tự bù độ dốc Nernst theo DS18B20; khi DS18B20\nlỗi tự fallback 25.0°C để tránh lệch phép đo pH."),
        ("• Mực nước → Độ pH:", "Nguồn xung G10 TẮT khi đọc T/pH/Đục, chỉ bật\n15 ms cuối chu kỳ chống ăn mòn & Ground Loop."),
        ("• Chuyển AUTO ↔ MAN:", "AUTO→MAN giữ Relay thực; MAN→AUTO mở khóa\ntimeout; App tự đẩy ngược nút khi lệnh bị chặn."),
    ]

    ny = 0.409
    for title_n, body_n in notes_3:
        ax.text(0.602, ny, title_n, ha="left", va="top", fontsize=10.1, fontweight="bold", color="#1B2A41", zorder=3)
        ax.text(0.612, ny - 0.025, body_n, ha="left", va="top", fontsize=9.4, color="#334155", linespacing=1.20, zorder=3)
        ny -= 0.077

    out_path = out_dir / "fig5_bang_logic_dieu_khien.png"
    fig.tight_layout(pad=0.15)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Sinh 3 so do ky thuat 300 DPI cho bao cao Do an 2.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "report" / "figures",
        help="Thu muc luu anh dau ra",
    )
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    f1 = build_fig1_block_diagram(args.out_dir)
    f2 = build_fig2_pinout_wiring(args.out_dir)
    f3 = build_fig3_flowchart(args.out_dir)
    f5 = build_fig5_logic_table(args.out_dir)

    print("Da tao xong cac so do ky thuat:")
    for p in (f1, f2, f3, f5):
        print(f"  - {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
