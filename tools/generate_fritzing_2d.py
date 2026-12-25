"""
generate_fritzing_2d.py
Nhom 5 - Do an 2: Ve so do dau noi 2D dang Fritzing (hinh anh linh kien 2D chi tiet,
dung 100% tung chan GPIO ESP32-S3, dien tro chia ap, tro keo 4.7k, diode 1N4007, JD-VCC).

Dau ra:
  report/figures/so_do_dau_noi_2d_fritzing.png (300 DPI, 18.5 x 11.5 inch)
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Segoe UI"]
plt.rcParams["axes.unicode_minus"] = False


def rbox(ax, x, y, w, h, fc, ec="#222222", lw=1.2, r=0.4, z=2, alpha=1.0):
    p = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.05,rounding_size={r}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        alpha=alpha,
        zorder=z,
    )
    ax.add_patch(p)
    return p


def wire(ax, pts, color, lw=2.0, ls="-", z=8, dot_start=True, dot_end=True):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, solid_capstyle="round", solid_joinstyle="round", zorder=z)
    if dot_start:
        ax.add_patch(Circle(pts[0], 0.30, facecolor=color, edgecolor="#111111", linewidth=0.5, zorder=z + 1))
    if dot_end:
        ax.add_patch(Circle(pts[-1], 0.30, facecolor=color, edgecolor="#111111", linewidth=0.5, zorder=z + 1))


def draw_resistor(ax, cx, cy, label, horiz=True, z=10):
    if horiz:
        rbox(ax, cx - 1.25, cy - 0.48, 2.5, 0.96, "#E6C79C", "#7A5230", lw=1.0, r=0.25, z=z)
        for dx, c in ((-0.72, "#8B4513"), (-0.24, "#111111"), (0.24, "#D97706"), (0.72, "#D4AF37")):
            ax.add_patch(Rectangle((cx + dx - 0.11, cy - 0.45), 0.22, 0.90, facecolor=c, edgecolor="none", zorder=z + 1))
        ax.text(cx, cy + 0.80, label, ha="center", va="bottom", fontsize=6.6, fontweight="bold", color="#5D3A1A", zorder=z + 2)
    else:
        rbox(ax, cx - 0.48, cy - 1.20, 0.96, 2.4, "#E6C79C", "#7A5230", lw=1.0, r=0.25, z=z)
        for dy, c in ((0.68, "#B91C1C"), (0.22, "#111111"), (-0.22, "#D97706"), (-0.68, "#D4AF37")):
            ax.add_patch(Rectangle((cx - 0.45, cy + dy - 0.10), 0.90, 0.20, facecolor=c, edgecolor="none", zorder=z + 1))
        ax.text(cx + 0.75, cy, label, ha="left", va="center", fontsize=6.5, fontweight="bold", color="#5D3A1A", zorder=z + 2)


def draw_diode(ax, cx, cy, z=10):
    rbox(ax, cx - 0.9, cy - 0.34, 1.8, 0.68, "#262626", "#000000", lw=0.8, r=0.1, z=z)
    ax.add_patch(Rectangle((cx + 0.35, cy - 0.32), 0.28, 0.64, facecolor="#D1D5DB", edgecolor="none", zorder=z + 1))
    ax.text(cx, cy - 0.68, "1N4007", ha="center", va="top", fontsize=5.9, fontweight="bold", color="#374151", zorder=z + 2)


def draw_esp32_s3(ax, x, y, w, h):
    rbox(ax, x, y, w, h, "#1B222C", "#0B0F14", lw=2.0, r=1.0, z=3)
    rbox(ax, x + 2.8, y + h - 9.8, w - 5.6, 8.4, "#C8D1DC", "#64748B", lw=1.3, r=0.4, z=4)
    rbox(ax, x + 3.4, y + h - 1.5, w - 6.8, 1.6, "#111827", "#334155", lw=0.8, r=0.2, z=4)
    for ax_i in range(4):
        ax.plot([x + 4.4 + ax_i * 2.2, x + 4.4 + ax_i * 2.2], [y + h - 1.2, y + h - 0.1], color="#D4AF37", lw=1.2, zorder=5)
    ax.text(x + w / 2, y + h - 5.1, "ESP32-S3\nWROOM-1", ha="center", va="center", fontsize=9.0, fontweight="bold", color="#1E293B", zorder=5)
    ax.text(x + w / 2, y + h - 8.1, "Wi-Fi • Dual-Core 240MHz", ha="center", va="center", fontsize=6.4, color="#334155", zorder=5)

    # Nut RST & BOOT dat gon o day board (thap hon GPIO 10/11)
    rbox(ax, x + 4.2, y + 2.5, 2.2, 1.5, "#D1D5DB", "#4B5563", lw=0.8, r=0.2, z=4)
    ax.add_patch(Circle((x + 5.3, y + 3.25), 0.42, facecolor="#111111", zorder=5))
    ax.text(x + 5.3, y + 1.9, "RST", ha="center", va="top", fontsize=5.6, color="#E5E7EB", zorder=5)

    rbox(ax, x + w - 6.4, y + 2.5, 2.2, 1.5, "#D1D5DB", "#4B5563", lw=0.8, r=0.2, z=4)
    ax.add_patch(Circle((x + w - 5.3, y + 3.25), 0.42, facecolor="#111111", zorder=5))
    ax.text(x + w - 5.3, y + 1.9, "BOOT", ha="center", va="top", fontsize=5.6, color="#E5E7EB", zorder=5)

    rbox(ax, x + 3.2, y - 0.5, 3.8, 1.8, "#9CA3AF", "#4B5563", lw=1.0, r=0.25, z=5)
    ax.text(x + 5.1, y + 0.40, "USB", ha="center", va="center", fontsize=5.6, fontweight="bold", color="#111827", zorder=6)
    rbox(ax, x + w - 7.0, y - 0.5, 3.8, 1.8, "#9CA3AF", "#4B5563", lw=1.0, r=0.25, z=5)
    ax.text(x + w - 5.1, y + 0.40, "UART", ha="center", va="center", fontsize=5.6, fontweight="bold", color="#111827", zorder=6)

    left_labels = ["5V", "3.3V", "GND", "GPIO 4", "GPIO 5", "GPIO 6", "GPIO 7", "GPIO 8", "GPIO 9", "GPIO 10"]
    right_labels = ["GND", "GPIO 12", "GPIO 13", "GPIO 14", "GPIO 15", "GPIO 16", "GPIO 17", "GPIO 18", "GPIO 21", "GPIO 11"]

    pin_coords = {}
    y0 = y + h - 12.2
    dy = 2.50
    for idx, lbl in enumerate(left_labels):
        py = y0 - idx * dy
        ax.add_patch(Circle((x + 0.9, py), 0.40, facecolor="#F59E0B", edgecolor="#78350F", lw=0.7, zorder=6))
        ax.text(x + 1.9, py, lbl, ha="left", va="center", fontsize=7.0, fontweight="bold", color="#F8FAFC", zorder=6)
        pin_coords[f"L_{lbl}"] = (x + 0.9, py)

    for idx, lbl in enumerate(right_labels):
        py = y0 - idx * dy
        ax.add_patch(Circle((x + w - 0.9, py), 0.40, facecolor="#F59E0B", edgecolor="#78350F", lw=0.7, zorder=6))
        ax.text(x + w - 1.9, py, lbl, ha="right", va="center", fontsize=7.0, fontweight="bold", color="#F8FAFC", zorder=6)
        pin_coords[f"R_{lbl}"] = (x + w - 0.9, py)

    return pin_coords


def draw_power_section(ax):
    # 12V Adapter / PSU (shifted slightly down to y=51.5..58.5)
    rbox(ax, 3.5, 51.4, 17.5, 7.0, "#1F2937", "#111827", lw=1.6, r=0.8, z=3)
    ax.text(10.8, 55.9, "NGUỒN TỔ ONG / ADAPTER", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#FFFFFF", zorder=4)
    ax.text(10.8, 53.5, "12V DC (≥ 3A - 5A)", ha="center", va="center", fontsize=8.4, fontweight="bold", color="#FBBF24", zorder=4)
    ax.add_patch(Circle((20.4, 56.2), 0.44, facecolor="#EF4444", edgecolor="#111111", zorder=5))
    ax.text(19.4, 56.2, "+12V", ha="right", va="center", fontsize=6.4, fontweight="bold", color="#FCA5A5", zorder=5)
    ax.add_patch(Circle((20.4, 53.3), 0.44, facecolor="#374151", edgecolor="#FFFFFF", zorder=5))
    ax.text(19.4, 53.3, "GND", ha="right", va="center", fontsize=6.4, fontweight="bold", color="#D1D5DB", zorder=5)

    # Buck LM2596 (y=51.1..58.7)
    bx, by, bw, bh = 28.5, 51.1, 20.5, 7.6
    rbox(ax, bx, by, bw, bh, "#1D4ED8", "#1E3A8A", lw=1.6, r=0.6, z=3)
    ax.add_patch(Circle((bx + 4.8, by + 5.0), 1.30, facecolor="#E5E7EB", edgecolor="#4B5563", lw=1.0, zorder=4))
    ax.add_patch(Circle((bx + 15.6, by + 5.0), 1.30, facecolor="#E5E7EB", edgecolor="#4B5563", lw=1.0, zorder=4))
    rbox(ax, bx + 7.8, by + 4.0, 4.8, 2.8, "#111827", "#4B5563", lw=0.9, r=0.3, z=4)
    ax.text(bx + 10.2, by + 5.4, "330", ha="center", va="center", fontsize=6.5, fontweight="bold", color="#E5E7EB", zorder=5)
    rbox(ax, bx + 8.8, by + 1.0, 2.8, 2.0, "#2563EB", "#93C5FD", lw=0.8, r=0.15, z=4)
    ax.add_patch(Circle((bx + 10.2, by + 2.0), 0.44, facecolor="#F59E0B", edgecolor="#78350F", zorder=5))
    ax.text(bx + bw / 2, by + bh + 0.55, "MẠCH HẠ ÁP BUCK LM2596 (5.0V)", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="#1E3A8A", zorder=5)
    for tx, ty, lbl, col in (
        (bx + 0.7, by + 5.1, "IN+", "#EF4444"),
        (bx + 0.7, by + 2.2, "IN-", "#111111"),
        (bx + bw - 0.7, by + 5.1, "5V+", "#EF4444"),
        (bx + bw - 0.7, by + 2.2, "GND", "#111111"),
    ):
        ax.add_patch(Circle((tx, ty), 0.40, facecolor=col, edgecolor="#FFFFFF", lw=0.7, zorder=6))
        ha = "left" if tx < bx + 5 else "right"
        ox = 0.75 if ha == "left" else -0.75
        ax.text(tx + ox, ty, lbl, ha=ha, va="center", fontsize=6.2, fontweight="bold", color="#FFFFFF", zorder=6)

    wire(ax, [(20.4, 56.2), (bx + 0.7, by + 5.1)], "#DC2626", lw=2.3)
    wire(ax, [(20.4, 53.3), (bx + 0.7, by + 2.2)], "#111111", lw=2.3)

    return {
        "PSU_12V": (20.4, 56.2),
        "PSU_GND": (20.4, 53.3),
        "BUCK_5V": (bx + bw - 0.7, by + 5.1),
        "BUCK_GND": (bx + bw - 0.7, by + 2.2),
    }


def draw_left_sensors(ax):
    pts = {}

    # 1. Cam bien pH (PH-4502C + BNC Probe)
    px, py = 3.5, 41.8
    rbox(ax, px, py, 14.5, 6.8, "#1E40AF", "#1E3A8A", lw=1.4, r=0.5, z=3)
    rbox(ax, px - 2.2, py + 2.2, 2.3, 2.4, "#D1D5DB", "#4B5563", lw=1.0, r=0.2, z=4)
    ax.text(px + 5.8, py + 5.1, "MODULE pH", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#FFFFFF", zorder=4)
    ax.text(px + 6.4, py + 3.1, "PH-4502C (5V)\n+ Đầu dò BNC", ha="center", va="center", fontsize=6.5, color="#DBEAFE", zorder=4)
    rbox(ax, px + 1.0, py + 0.5, 1.5, 1.2, "#3B82F6", "#93C5FD", lw=0.7, r=0.1, z=4)
    rbox(ax, px + 3.0, py + 0.5, 1.5, 1.2, "#3B82F6", "#93C5FD", lw=0.7, r=0.1, z=4)
    for dy, lbl, col in ((5.4, "V+", "#EF4444"), (3.5, "G", "#111111"), (1.6, "Po", "#2563EB")):
        ax.add_patch(Circle((px + 14.0, py + dy), 0.36, facecolor=col, edgecolor="#FFFFFF", lw=0.6, zorder=6))
        ax.text(px + 13.1, py + dy, lbl, ha="right", va="center", fontsize=6.3, fontweight="bold", color="#FFFFFF", zorder=6)
    pts["PH_PO"] = (px + 14.0, py + 1.6)

    # 2. Cam bien Do duc
    tx, ty = 3.5, 31.8
    rbox(ax, tx, ty, 14.5, 6.8, "#15803D", "#14532D", lw=1.4, r=0.5, z=3)
    rbox(ax, tx - 2.3, ty + 1.2, 2.3, 4.4, "#1F2937", "#000000", lw=0.9, r=0.25, z=4)
    rbox(ax, tx - 2.3, ty + 2.4, 1.5, 2.0, "#F8FAFC", "#1F2937", lw=0.6, r=0.1, z=5)
    ax.text(tx + 6.0, ty + 4.8, "CẢM BIẾN ĐỘ ĐỤC", ha="center", va="center", fontsize=7.4, fontweight="bold", color="#FFFFFF", zorder=4)
    ax.text(tx + 6.0, ty + 2.3, "Quang học (5V)\nNgõ ra AO (0–4.5V)", ha="center", va="center", fontsize=6.5, color="#DCFCE7", zorder=4)
    for dy, lbl, col in ((5.4, "5V", "#EF4444"), (3.5, "G", "#111111"), (1.6, "AO", "#059669")):
        ax.add_patch(Circle((tx + 14.0, ty + dy), 0.36, facecolor=col, edgecolor="#FFFFFF", lw=0.6, zorder=6))
        ax.text(tx + 13.1, ty + dy, lbl, ha="right", va="center", fontsize=6.3, fontweight="bold", color="#FFFFFF", zorder=6)
    pts["TURB_AO"] = (tx + 14.0, ty + 1.6)

    # 3. Cam bien Muc nuoc mach in do 3 chan (S / + / -)
    wx, wy = 3.5, 21.6
    rbox(ax, wx, wy, 14.5, 7.2, "#B91C1C", "#7F1D1D", lw=1.6, r=0.45, z=3)
    for i in range(9):
        ty_line = wy + 0.9 + i * 0.68
        ax.plot([wx + 0.7, wx + 9.2], [ty_line, ty_line], color="#FBBF24", linewidth=1.35, zorder=4)
    rbox(ax, wx + 10.0, wy + 4.3, 1.4, 1.2, "#111827", "#6B7280", lw=0.6, r=0.1, z=4)
    ax.add_patch(Circle((wx + 10.7, wy + 2.5), 0.45, facecolor="#EF4444", edgecolor="#FCA5A5", lw=0.6, zorder=4))
    ax.text(wx + 7.2, wy - 0.85, "CẢM BIẾN MỰC NƯỚC ĐỎ (40mm)", ha="center", va="top", fontsize=6.7, fontweight="bold", color="#991B1B", zorder=5)
    for dy, lbl, col in ((5.6, "S", "#9333EA"), (3.6, "+", "#EA580C"), (1.6, "-", "#111111")):
        ax.add_patch(Circle((wx + 14.0, wy + dy), 0.38, facecolor=col, edgecolor="#FFFFFF", lw=0.6, zorder=6))
        ax.text(wx + 13.1, wy + dy, lbl, ha="right", va="center", fontsize=6.8, fontweight="bold", color="#FFFFFF", zorder=6)
    pts["WL_S"] = (wx + 14.0, wy + 5.6)
    pts["WL_PWR"] = (wx + 14.0, wy + 3.6)

    # 4. Cam bien Nhiet do DS18B20
    dx, dy_b = 3.5, 11.4
    rbox(ax, dx, dy_b + 1.6, 10.0, 2.7, "#D1D5DB", "#4B5563", lw=1.3, r=0.9, z=3)
    rbox(ax, dx + 9.5, dy_b + 2.0, 4.8, 1.9, "#1F2937", "#000000", lw=1.0, r=0.25, z=4)
    ax.text(dx + 5.0, dy_b + 2.95, "DS18B20 Inox", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#111827", zorder=5)
    ax.text(dx + 7.2, dy_b + 0.5, "Kéo trở 4.7kΩ lên 3.3V (GPIO 7)", ha="center", va="center", fontsize=6.6, fontweight="bold", color="#065F46", zorder=5)
    for ox, oy, col in ((14.3, 3.8, "#EF4444"), (14.3, 2.9, "#EAB308"), (14.3, 2.0, "#111111")):
        ax.add_patch(Circle((dx + ox, dy_b + oy), 0.34, facecolor=col, edgecolor="#111111", lw=0.5, zorder=6))
    pts["DS_DQ"] = (dx + 14.3, dy_b + 2.9)

    # 5. LCD 16x2 I2C (0x20)
    lx, ly = 3.5, 1.5
    rbox(ax, lx, ly, 23.0, 7.6, "#166534", "#052E16", lw=1.6, r=0.5, z=3)
    rbox(ax, lx + 1.4, ly + 1.3, 15.8, 5.0, "#84CC16", "#365314", lw=1.2, r=0.25, z=4)
    ax.text(lx + 9.3, ly + 4.75, "T:27.5C pH:7.35", ha="center", va="center", fontsize=8.4, family="monospace", fontweight="bold", color="#1A2E05", zorder=5)
    ax.text(lx + 9.3, ly + 2.65, "Duc: 24  WL: 65%", ha="center", va="center", fontsize=8.4, family="monospace", fontweight="bold", color="#1A2E05", zorder=5)
    rbox(ax, lx + 17.9, ly + 1.3, 4.3, 5.0, "#1E293B", "#0F172A", lw=0.9, r=0.2, z=4)
    ax.text(lx + 20.05, ly + 5.2, "I2C\n0x20", ha="center", va="center", fontsize=6.4, fontweight="bold", color="#F8FAFC", zorder=5)
    for dy_p, col in ((4.0, "#F97316"), (2.6, "#0284C7"), (1.6, "#EF4444")):
        ax.add_patch(Circle((lx + 22.4, ly + dy_p), 0.34, facecolor=col, edgecolor="#FFFFFF", lw=0.5, zorder=6))
    pts["LCD_SDA"] = (lx + 22.4, ly + 4.0)
    pts["LCD_SCL"] = (lx + 22.4, ly + 2.6)

    return pts


def draw_right_actuators_and_ui(ax):
    pts = {}

    rx, ry, rw, rh = 69.5, 25.5, 19.0, 22.5
    rbox(ax, rx, ry, rw, rh, "#1E40AF", "#1E3A8A", lw=1.7, r=0.6, z=3)
    ax.text(rx + rw / 2, ry + rh + 0.7, "MODULE RELAY 4 KÊNH OPTO", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#991B1B", zorder=5)

    relay_names = ["CH1: Bơm cấp", "CH2: Bơm xả/lọc", "CH3: Sục khí", "CH4: Phụ AUX"]
    for i in range(4):
        by_r = ry + rh - 4.7 - i * 4.75
        rbox(ax, rx + 5.8, by_r, 7.0, 3.8, "#0284C7", "#0C4A6E", lw=1.1, r=0.25, z=4)
        ax.text(rx + 9.3, by_r + 1.9, relay_names[i], ha="center", va="center", fontsize=6.2, fontweight="bold", color="#FFFFFF", zorder=5)
        rbox(ax, rx + 13.6, by_r + 0.3, 4.6, 3.2, "#15803D", "#14532D", lw=0.9, r=0.15, z=4)
        ax.add_patch(Circle((rx + 17.5, by_r + 2.55), 0.34, facecolor="#F59E0B", edgecolor="#111111", lw=0.5, zorder=6))
        ax.add_patch(Circle((rx + 17.5, by_r + 1.25), 0.34, facecolor="#EF4444", edgecolor="#111111", lw=0.5, zorder=6))
        ax.text(rx + 15.6, by_r + 2.55, "NO", ha="center", va="center", fontsize=5.4, fontweight="bold", color="#FFFFFF", zorder=5)
        ax.text(rx + 15.6, by_r + 1.25, "COM", ha="center", va="center", fontsize=5.2, fontweight="bold", color="#FFFFFF", zorder=5)
        rbox(ax, rx + 3.2, by_r + 1.1, 1.7, 1.6, "#111827", "#6B7280", lw=0.6, r=0.1, z=4)
        ax.add_patch(Circle((rx + 0.8, by_r + 1.9), 0.38, facecolor="#FACC15", edgecolor="#111111", lw=0.6, zorder=6))
        ax.text(rx + 1.5, by_r + 1.9, f"IN{i+1}", ha="left", va="center", fontsize=5.8, fontweight="bold", color="#FFFFFF", zorder=6)
        pts[f"RL_IN{i+1}"] = (rx + 0.8, by_r + 1.9)
        pts[f"RL_NO{i+1}"] = (rx + 17.5, by_r + 2.55)
        pts[f"RL_COM{i+1}"] = (rx + 17.5, by_r + 1.25)

    rbox(ax, rx + 2.5, ry + 0.6, 13.5, 2.5, "#FEF3C7", "#B45309", lw=1.0, r=0.25, z=4)
    ax.text(rx + 9.25, ry + 1.85, "Rút Jumper → Cấp 5V Buck vào JD-VCC", ha="center", va="center", fontsize=6.0, fontweight="bold", color="#92400E", zorder=5)
    pts["RL_JDVCC"] = (rx + 1.8, ry + rh)

    loads = [
        ("BƠM CẤP 12V\n(PUMP_IN)", 43.2, "#0369A1"),
        ("BƠM XẢ / LỌC 12V\n(PUMP_OUT)", 34.4, "#0F766E"),
        ("MÁY SỤC KHÍ 12V\n(AERATOR)", 25.6, "#4338CA"),
    ]
    for idx, (lbl, ly_l, col) in enumerate(loads):
        lx_l = 95.5
        rbox(ax, lx_l, ly_l, 15.5, 6.2, col, "#111827", lw=1.4, r=0.8, z=3)
        ax.text(lx_l + 7.75, ly_l + 3.1, lbl, ha="center", va="center", fontsize=7.2, fontweight="bold", color="#FFFFFF", zorder=4)
        p_in = (lx_l, ly_l + 4.3)
        p_gnd = (lx_l, ly_l + 1.8)
        no_pt = pts[f"RL_NO{idx+1}"]
        wire(ax, [no_pt, (91.5, no_pt[1]), (91.5, p_in[1]), p_in], "#DC2626", lw=2.0)
        wire(ax, [p_gnd, (93.2, p_gnd[1]), (93.2, 53.3)], "#111111", lw=1.6, dot_end=False)
        draw_diode(ax, lx_l + 7.75, ly_l - 0.50)

    # Local UI box (y=1.5..18.5; tieu de dat phia duoi de cac day tu tren xuong KHONG CAT CHU)
    ux, uy = 69.5, 1.5
    rbox(ax, ux, uy, 41.5, 16.5, "#F8FAFC", "#475569", lw=1.4, r=0.7, z=2)

    ax.add_patch(Circle((ux + 6.5, uy + 12.2), 2.0, facecolor="#1F2937", edgecolor="#000000", lw=1.2, zorder=4))
    ax.add_patch(Circle((ux + 6.5, uy + 12.2), 0.70, facecolor="#9CA3AF", edgecolor="#111111", lw=0.7, zorder=5))
    ax.text(ux + 6.5, uy + 8.8, "Còi Buzzer\n(GPIO 16)", ha="center", va="center", fontsize=6.6, fontweight="bold", color="#1F2937", zorder=5)
    pts["BUZZER"] = (ux + 6.5, uy + 14.2)

    ax.add_patch(Circle((ux + 16.5, uy + 12.2), 1.45, facecolor="#EF4444", edgecolor="#7F1D1D", lw=1.1, zorder=4))
    ax.add_patch(Circle((ux + 16.0, uy + 12.7), 0.38, facecolor="#FCA5A5", edgecolor="none", zorder=5))
    ax.text(ux + 16.5, uy + 8.8, "LED Cảnh báo\n(+220Ω, GPIO 17)", ha="center", va="center", fontsize=6.6, fontweight="bold", color="#991B1B", zorder=5)
    pts["LED"] = (ux + 16.5, uy + 13.65)

    rbox(ax, ux + 24.5, uy + 10.4, 3.6, 3.6, "#CBD5E1", "#334155", lw=1.1, r=0.3, z=4)
    ax.add_patch(Circle((ux + 26.3, uy + 12.2), 1.0, facecolor="#1E293B", zorder=5))
    ax.text(ux + 26.3, uy + 7.9, "Nút BTN_MODE\n(GPIO 18 ↔ GND)\nNgắn: LCD | Giữ: AUTO", ha="center", va="center", fontsize=6.1, fontweight="bold", color="#1E293B", zorder=5)
    pts["BTN_MODE"] = (ux + 26.3, uy + 14.0)

    rbox(ax, ux + 34.8, uy + 10.4, 3.6, 3.6, "#CBD5E1", "#334155", lw=1.1, r=0.3, z=4)
    ax.add_patch(Circle((ux + 36.6, uy + 12.2), 1.0, facecolor="#1E293B", zorder=5))
    ax.text(ux + 36.6, uy + 7.9, "Nút BTN_ACTION\n(GPIO 21 ↔ GND)\nTắt còi / Bật tải tay", ha="center", va="center", fontsize=6.1, fontweight="bold", color="#1E293B", zorder=5)
    pts["BTN_ACT"] = (ux + 36.6, uy + 14.0)

    ax.text(ux + 20.75, uy + 3.9, "GIAO TIẾP TẠI CHỖ (HOẠT ĐỘNG ĐỘC LẬP KHI MẤT WI-FI)", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#1E293B", zorder=5)
    ax.text(ux + 20.75, uy + 1.9, "Cực còn lại của Còi, LED và 2 Nút nhấn nối chung về GND (ESP32-S3 đã bật sẵn INPUT_PULLUP cho nút).",
            ha="center", va="center", fontsize=6.3, style="italic", color="#475569", zorder=5)

    return pts


def build_fritzing_2d(out_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(18.5, 11.5), dpi=300)
    ax.set_xlim(0, 115)
    ax.set_ylim(0, 67)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    ax.text(57.5, 65.2, "SƠ ĐỒ ĐẤU NỐI PHẦN CỨNG 2D THỰC TẾ — HỆ THỐNG NUÔI CÁ RÔ PHI (ESP32-S3)", ha="center", va="center", fontsize=14.0, fontweight="bold", color="#1F4E79")
    ax.text(57.5, 62.9, "Chính xác từng chân GPIO • Tách nguồn công suất 12V / Buck 5V • Cầu chia áp bảo vệ 3.3V • Nguồn xung GPIO 10 cho Cảm biến Mực nước đỏ", ha="center", va="center", fontsize=9.2, color="#475569")

    pwr = draw_power_section(ax)
    esp = draw_esp32_s3(ax, 42.5, 10.5, 19.0, 39.0)
    sens = draw_left_sensors(ax)
    right = draw_right_actuators_and_ui(ax)

    # Power distribution (routes clearly outside Buck text)
    wire(ax, [pwr["BUCK_5V"], (52.0, pwr["BUCK_5V"][1]), (52.0, 50.0), (38.8, 50.0), (38.8, esp["L_5V"][1]), esp["L_5V"]], "#DC2626", lw=2.2)
    wire(ax, [(52.0, pwr["BUCK_5V"][1]), (71.3, pwr["BUCK_5V"][1]), right["RL_JDVCC"]], "#DC2626", lw=2.0, ls="--")
    ax.text(65.0, 57.0, "5.0V Buck → JD-VCC Relay & Cảm biến 5V", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color="#B91C1C", zorder=9)

    wire(ax, [pwr["PSU_12V"], (20.4, 60.2), (91.5, 60.2), (91.5, right["RL_COM1"][1]), right["RL_COM1"]], "#B91C1C", lw=2.4)
    wire(ax, [(91.5, right["RL_COM1"][1]), (91.5, right["RL_COM2"][1]), right["RL_COM2"]], "#B91C1C", lw=2.0, dot_start=False)
    wire(ax, [(91.5, right["RL_COM2"][1]), (91.5, right["RL_COM3"][1]), right["RL_COM3"]], "#B91C1C", lw=2.0, dot_start=False)
    ax.text(72.0, 60.7, "Đường nguồn công suất +12V DC chung cấp vào chân COM Relay 1–3", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color="#991B1B", zorder=9)

    # GND bus routed cleanly below Buck PCB (y=50.5) so it doesn't cross "GND" label inside Buck
    wire(ax, [pwr["BUCK_GND"], (50.2, pwr["BUCK_GND"][1]), (50.2, 53.3), (93.2, 53.3)], "#111111", lw=2.0, dot_end=False)
    wire(ax, [(50.2, 50.0), (50.2, 53.3)], "#111111", lw=1.8, dot_start=False)
    wire(ax, [(50.2, 50.0), (40.5, 50.0), (40.5, esp["L_GND"][1]), esp["L_GND"]], "#111111", lw=1.8)

    # pH Po -> 10k -> mid (10k to GND) -> GPIO 4 (div = 2.0)
    ph_mid = (26.5, sens["PH_PO"][1])
    wire(ax, [sens["PH_PO"], ph_mid, (36.2, ph_mid[1]), (36.2, esp["L_GPIO 4"][1]), esp["L_GPIO 4"]], "#2563EB", lw=2.0)
    draw_resistor(ax, 22.0, ph_mid[1], "10kΩ", horiz=True)
    wire(ax, [ph_mid, (ph_mid[0], ph_mid[1] - 3.6)], "#111111", lw=1.4)
    draw_resistor(ax, ph_mid[0], ph_mid[1] - 1.9, "10kΩ", horiz=False)
    ax.text(ph_mid[0], ph_mid[1] - 4.1, "GND", ha="center", va="top", fontsize=5.8, fontweight="bold", color="#111111")

    # Turbidity AO -> 10k -> mid (10k to GND) -> GPIO 5 (div = 2.0)
    tb_mid = (26.5, sens["TURB_AO"][1])
    wire(ax, [sens["TURB_AO"], tb_mid, (34.4, tb_mid[1]), (34.4, esp["L_GPIO 5"][1]), esp["L_GPIO 5"]], "#059669", lw=2.0)
    draw_resistor(ax, 22.0, tb_mid[1], "10kΩ", horiz=True)
    wire(ax, [tb_mid, (tb_mid[0], tb_mid[1] - 3.6)], "#111111", lw=1.4)
    draw_resistor(ax, tb_mid[0], tb_mid[1] - 1.9, "10kΩ", horiz=False)
    ax.text(tb_mid[0], tb_mid[1] - 4.1, "GND", ha="center", va="top", fontsize=5.8, fontweight="bold", color="#111111")

    # Red Water Level Sensor: S -> GPIO 6 (Direct!), + -> GPIO 10 (Pulsed 3.3V!)
    wire(ax, [sens["WL_S"], (32.6, sens["WL_S"][1]), (32.6, esp["L_GPIO 6"][1]), esp["L_GPIO 6"]], "#9333EA", lw=2.2)
    wire(ax, [sens["WL_PWR"], (30.8, sens["WL_PWR"][1]), (30.8, esp["L_GPIO 10"][1]), esp["L_GPIO 10"]], "#EA580C", lw=2.2)

    # DS18B20 DQ -> GPIO 7 + 4.7k pull-up to 3.3V
    ds_node = (23.0, sens["DS_DQ"][1])
    wire(ax, [sens["DS_DQ"], ds_node, (29.0, ds_node[1]), (29.0, esp["L_GPIO 7"][1]), esp["L_GPIO 7"]], "#CA8A04", lw=2.0)
    wire(ax, [ds_node, (ds_node[0], ds_node[1] + 4.0)], "#DC2626", lw=1.4)
    draw_resistor(ax, ds_node[0], ds_node[1] + 2.0, "4.7kΩ", horiz=False)
    ax.text(ds_node[0], ds_node[1] + 4.3, "3.3V", ha="center", va="bottom", fontsize=5.9, fontweight="bold", color="#DC2626")

    # LCD I2C SDA -> GPIO 8, SCL -> GPIO 9 (routed LEFT of legend box at x=27.5 & 28.8 -> up -> right)
    wire(ax, [sens["LCD_SDA"], (27.4, sens["LCD_SDA"][1]), (27.4, esp["L_GPIO 8"][1]), esp["L_GPIO 8"]], "#F97316", lw=2.0)
    wire(ax, [sens["LCD_SCL"], (28.7, sens["LCD_SCL"][1]), (28.7, esp["L_GPIO 9"][1]), esp["L_GPIO 9"]], "#0284C7", lw=2.0)

    # Relay Control Signals (GPIO 12..15 -> IN1..IN4)
    rl_colors = ["#DC2626", "#0D9488", "#4F46E5", "#7C3AED"]
    for idx, gpio_lbl in enumerate(("R_GPIO 12", "R_GPIO 13", "R_GPIO 14", "R_GPIO 15")):
        p_src = esp[gpio_lbl]
        p_dst = right[f"RL_IN{idx+1}"]
        mid_x = 64.0 + idx * 1.15
        wire(ax, [p_src, (mid_x, p_src[1]), (mid_x, p_dst[1]), p_dst], rl_colors[idx], lw=1.9)

    # Local UI signals (GPIO 16, 17, 18, 21) drop cleanly straight down onto top of each component
    wire(ax, [esp["R_GPIO 16"], (66.8, esp["R_GPIO 16"][1]), (66.8, 22.8), (right["BUZZER"][0], 22.8), right["BUZZER"]], "#D97706", lw=1.8)
    wire(ax, [esp["R_GPIO 17"], (65.4, esp["R_GPIO 17"][1]), (65.4, 21.8), (right["LED"][0], 21.8), right["LED"]], "#EF4444", lw=1.8)
    wire(ax, [esp["R_GPIO 18"], (64.0, esp["R_GPIO 18"][1]), (64.0, 20.8), (right["BTN_MODE"][0], 20.8), right["BTN_MODE"]], "#475569", lw=1.8)
    wire(ax, [esp["R_GPIO 21"], (62.6, esp["R_GPIO 21"][1]), (62.6, 19.8), (right["BTN_ACT"][0], 19.8), right["BTN_ACT"]], "#334155", lw=1.8)

    # Legend bar at bottom-center (starts at x=30.8, completely clear of LCD wires at x=27.4/28.7!)
    rbox(ax, 30.8, 1.5, 36.8, 7.2, "#F1F5F9", "#94A3B8", lw=1.1, r=0.5, z=2)
    ax.text(49.2, 7.3, "CHÚ THÍCH MÀU DÂY & AN TOÀN MẠCH", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#1E293B", zorder=4)
    ax.text(
        32.0,
        4.1,
        "• Đỏ: Nguồn dương (+12V / +5V / +3.3V)    • Đen: GND chung\n"
        "• Xanh dương / Xanh lá: Tín hiệu pH (G4), Độ đục (G5) qua chia áp 10k/10k (div=2.0)\n"
        "• Tím / Cam: Mực nước đỏ (S→G6, nguồn xung +→G10); Vàng: DS18B20 (G7)\n"
        "• Cam đậm / Xanh trời: Bus I2C (SDA=G8, SCL=G9 → LCD 0x20)",
        ha="left",
        va="center",
        fontsize=6.4,
        color="#334155",
        linespacing=1.42,
        zorder=4,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out = Path(__file__).resolve().parent.parent / "report" / "figures" / "so_do_dau_noi_2d_fritzing.png"
    build_fritzing_2d(out)
    print(f"Da tao so do 2D Fritzing tai: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
