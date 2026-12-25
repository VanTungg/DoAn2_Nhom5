"""
generate_pcb_s3.py
Nhom 5 - Do an 2: Sinh thiet ke mach in KiCad 8/9/10 day du (.kicad_pro, .kicad_sch,
.kicad_pcb) + BOM cho bo Gateway Trung tam ESP32-S3 N16R8 (44-pin 2x22, 22.86mm, THT).

Chuc nang (khop 100% config.h che do 2-Node ESP-NOW):
  - De cam ESP32-S3-DevKitC-1 N16R8 (2x22 chan, khoang cach 2 hang 22.86mm).
  - Cong LCD I2C 16x2/20x4 (J_LCD 4-pin JST-XH) + tro keo I2C 4.7k + jumper chon nguon JP_LCD (3V3/5V).
  - 2 cong cho 2 module Relay 2 kenh 5V Opto (J_RLY_A: IN1=GPIO12, IN2=GPIO13; J_RLY_B: IN1=GPIO14, IN2=GPIO15).
  - Khoi coi bao dong 5V kich qua transistor NPN S8050/2N2222A (GPIO16 + R_BZ 1k + D1 1N4148 dap xung).
  - LED canh bao do (GPIO17 + R_ALERT 330R) & LED bao nguon xanh (R_PWR 1k).
  - 2 nut nhan tai cho BTN_MODE (GPIO18) & BTN_ACTION (GPIO21) + tu chong doi 100nF.
  - 2 domino 5.08mm cap nguon 5V MCU (J_PWR_MCU) & 5V Relay cach ly (J_PWR_RLY) + jumper ghep nguon JP_5V.
  - Vung cam dong RF Antenna Keepout (X=58.0..90.0, Y=0.5..16.5) & khoang trong cam cap USB-C phia duoi.
  - Tich hop bo kiem tra khoang cach, RF keepout & lien thong noi bo truoc khi xuat file.

Cach dung:
  python tools/generate_pcb_s3.py
  python tools/generate_pcb_s3.py --out-dir C:\\Temp\\aqua_pcb_s3
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path

BOARD_W = 100.0
BOARD_H = 90.0
PITCH_254 = 2.54

RF_KEEPOUT = (58.0, 0.5, 90.0, 16.5)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT_DIR / "pcb" / "gateway_esp32s3"


def uid(tag: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"nhom5-aqua-s3-{tag}"))


@dataclass
class PadDef:
    num: str
    x: float  # relative to footprint origin
    y: float
    net: str
    shape: str = "circle"
    sx: float = 1.8
    sy: float = 1.8
    drill: float = 1.0
    npth: bool = False


@dataclass
class FootprintDef:
    ref: str
    value: str
    fp_name: str
    x: float
    y: float
    rot: float = 0.0
    pads: list[PadDef] = field(default_factory=list)
    silk_lines: list[tuple[float, float, float, float]] = field(default_factory=list)
    silk_circles: list[tuple[float, float, float]] = field(default_factory=list)
    pin_labels: list[tuple[str, float, float, str]] = field(default_factory=list)  # text, rx, ry, just
    ref_offset: tuple[float, float] = (0.0, -3.0)
    val_offset: tuple[float, float] = (0.0, 3.0)
    ref_just: str = "center"
    hide_val: bool = False
    desc: str = ""


@dataclass
class TrackSeg:
    x1: float
    y1: float
    x2: float
    y2: float
    width: float
    layer: str
    net: str


@dataclass
class ViaDef:
    x: float
    y: float
    net: str
    size: float = 0.8
    drill: float = 0.4


def rot_pt(x: float, y: float, deg: float) -> tuple[float, float]:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (x * c - y * s, x * s + y * c)


def make_header_1xN(
    ref: str,
    value: str,
    x: float,
    y: float,
    pins_net: list[str],
    pin_names: list[str],
    label_side: str,
    desc: str,
    show_box: bool = True,
) -> FootprintDef:
    n = len(pins_net)
    pads = []
    labels = []
    for i in range(n):
        py = i * PITCH_254
        pads.append(
            PadDef(
                num=str(i + 1),
                x=0.0,
                y=py,
                net=pins_net[i],
                shape="roundrect" if i == 0 else "circle",
                sx=1.8,
                sy=1.8,
                drill=1.0,
            )
        )
        if label_side == "right":
            labels.append((pin_names[i], 1.85, py, "left"))
        elif label_side == "left":
            labels.append((pin_names[i], -1.85, py, "right"))
    h_bot = (n - 1) * PITCH_254 + 1.3
    silk = [(-1.3, -1.3, 1.3, -1.3), (1.3, -1.3, 1.3, h_bot), (1.3, h_bot, -1.3, h_bot), (-1.3, h_bot, -1.3, -1.3)] if show_box else []
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name=f"Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_Vertical",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(0.0, -2.5),
        val_offset=(0.0, h_bot + 1.6),
        hide_val=True,
        desc=desc,
    )


def make_jst_xh_4p(
    ref: str,
    value: str,
    x: float,
    y: float,
    nets: list[str],
    pin_tags: list[str],
    title_label: str,
    desc: str,
    ref_y: float = 0.0,
    lbl_y: float = 5.5,
) -> FootprintDef:
    pads = []
    labels = []
    for i in range(4):
        py = i * PITCH_254
        pads.append(
            PadDef(
                num=str(i + 1),
                x=0.0,
                y=py,
                net=nets[i],
                shape="roundrect" if i == 0 else "circle",
                sx=1.8,
                sy=1.8,
                drill=1.0,
            )
        )
        labels.append((pin_tags[i], -3.3, py, "right"))
    h_bot = 3 * PITCH_254 + 2.3
    silk = [(-2.45, -2.3, 2.85, -2.3), (2.85, -2.3, 2.85, h_bot), (2.85, h_bot, -2.45, h_bot), (-2.45, h_bot, -2.45, -2.3)]
    labels.append((title_label, 3.6, lbl_y, "left"))
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Connector_JST:JST_XH_B4B-XH-A_1x04_P2.54mm_Vertical",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(3.6, ref_y),
        ref_just="left",
        val_offset=(0.0, h_bot + 1.0),
        hide_val=True,
        desc=desc,
    )


def make_screw_2p(
    ref: str,
    value: str,
    x: float,
    y: float,
    net1: str,
    net2: str,
    pin1_lbl: str,
    pin2_lbl: str,
    desc: str,
    lbl_above: bool = True,
) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 2.8, 2.8, 1.4),
        PadDef("2", 5.08, 0.0, net2, "circle", 2.8, 2.8, 1.4),
    ]
    silk = [(-2.5, -3.5, 7.58, -3.5), (7.58, -3.5, 7.58, 3.5), (7.58, 3.5, -2.5, 3.5), (-2.5, 3.5, -2.5, -3.5)]
    ly = -4.5 if lbl_above else 4.5
    ry = 4.6 if lbl_above else -4.6
    labels = [(pin1_lbl, 0.0, ly, "center"), (pin2_lbl, 5.08, ly, "center")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(2.54, ry),
        val_offset=(2.54, ry + 1.5),
        hide_val=True,
        desc=desc,
    )


def make_resistor_axial_h(
    ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str, ref_below: bool = False
) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "circle", 1.8, 1.8, 0.9),
        PadDef("2", 10.16, 0.0, net2, "circle", 1.8, 1.8, 0.9),
    ]
    silk = [(2.1, -1.25, 8.06, -1.25), (8.06, -1.25, 8.06, 1.25), (8.06, 1.25, 2.1, 1.25), (2.1, 1.25, 2.1, -1.25)]
    ry = 2.1 if ref_below else -2.1
    vy = -2.1 if ref_below else 2.1
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        ref_offset=(5.08, ry),
        val_offset=(5.08, vy),
        desc=desc,
    )


def make_diode_h(ref: str, value: str, x: float, y: float, net_k: str, net_a: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net_k, "roundrect", 1.8, 1.8, 0.9),  # Cathode (K)
        PadDef("2", 10.16, 0.0, net_a, "circle", 1.8, 1.8, 0.9),   # Anode (A)
    ]
    silk = [
        (2.1, -1.25, 8.06, -1.25), (8.06, -1.25, 8.06, 1.25), (8.06, 1.25, 2.1, 1.25), (2.1, 1.25, 2.1, -1.25),
        (2.85, -1.25, 2.85, 1.25), (3.15, -1.25, 3.15, 1.25),  # Cathode band
    ]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Diode_THT:D_DO-35_SOD27_P10.16mm_Horizontal",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=[("K", -1.6, 0.0, "right"), ("A", 11.76, 0.0, "left")],
        ref_offset=(5.08, -2.1),
        val_offset=(5.08, 2.1),
        desc=desc,
    )


def make_cap_ceramic(
    ref: str, value: str, x: float, y: float, vertical: bool, net1: str, net2: str, desc: str
) -> FootprintDef:
    dx, dy = (0.0, 5.08) if vertical else (5.08, 0.0)
    pads = [
        PadDef("1", 0.0, 0.0, net1, "circle", 1.8, 1.8, 0.9),
        PadDef("2", dx, dy, net2, "circle", 1.8, 1.8, 0.9),
    ]
    if vertical:
        silk = [(-1.3, 1.2, 1.3, 1.2), (1.3, 1.2, 1.3, 3.88), (1.3, 3.88, -1.3, 3.88), (-1.3, 3.88, -1.3, 1.2)]
        ref_off = (2.4, 2.54)
        val_off = (2.4, 4.2)
        rjust = "left"
    else:
        silk = [(1.2, -1.3, 3.88, -1.3), (3.88, -1.3, 3.88, 1.3), (3.88, 1.3, 1.2, 1.3), (1.2, 1.3, 1.2, -1.3)]
        ref_off = (2.54, -2.2)
        val_off = (2.54, 2.2)
        rjust = "center"
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        ref_offset=ref_off,
        val_offset=val_off,
        ref_just=rjust,
        desc=desc,
    )


def make_cap_elec(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 1.9, 1.9, 1.0),
        PadDef("2", 2.54, 0.0, net2, "circle", 1.9, 1.9, 1.0),
    ]
    labels = [("+", -2.1, -2.6, "center")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Capacitor_THT:CP_Radial_D6.3mm_P2.50mm",
        x=x,
        y=y,
        pads=pads,
        silk_circles=[(1.27, 0.0, 3.2)],
        pin_labels=labels,
        ref_offset=(1.27, -4.2),
        val_offset=(1.27, 4.2),
        desc=desc,
    )


def make_led_3mm(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 1.8, 1.8, 0.9),  # Anode
        PadDef("2", 2.54, 0.0, net2, "circle", 1.8, 1.8, 0.9),     # Cathode
    ]
    silk = [
        (-1.25, -1.25, 3.80, -1.25),
        (3.80, -1.25, 3.80, 1.25),
        (3.80, 1.25, -1.25, 1.25),
        (-1.25, 1.25, -1.25, -1.25),
        (4.15, -1.00, 4.15, 1.00),
    ]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="LED_THT:LED_D3.0mm",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=[("A", -1.9, 0.0, "right"), ("K", 4.7, 0.0, "left")],
        ref_offset=(1.27, 2.35),
        val_offset=(1.27, -2.35),
        desc=desc,
    )


def make_buzzer_12mm(ref: str, value: str, x: float, y: float, net_pos: str, net_neg: str, desc: str) -> FootprintDef:
    # Center (0, 0), pins at (-3.81, 0) [+] and (+3.81, 0) [-], 7.62mm pitch
    pads = [
        PadDef("1", -3.81, 0.0, net_pos, "roundrect", 2.1, 2.1, 1.0),
        PadDef("2", 3.81, 0.0, net_neg, "circle", 2.1, 2.1, 1.0),
    ]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Buzzer_Beeper:Buzzer_12x9.5RM7.6",
        x=x,
        y=y,
        pads=pads,
        silk_circles=[(0.0, 0.0, 6.1)],
        pin_labels=[("+", -7.0, 0.0, "right"), ("-", 7.0, 0.0, "left")],
        ref_offset=(0.0, -7.2),
        val_offset=(0.0, 7.2),
        hide_val=True,
        desc=desc,
    )


def make_npn_to92_wide_vert(ref: str, value: str, x: float, y: float, net_c: str, net_b: str, net_e: str, desc: str) -> FootprintDef:
    # Vertical TO-92_Inline_Wide (2.54mm pitch): Pin 3 (C) top, Pin 2 (B) mid, Pin 1 (E) bot
    pads = [
        PadDef("3", 0.0, 0.0, net_c, "circle", 1.7, 1.7, 0.8),
        PadDef("2", 0.0, 2.54, net_b, "circle", 1.7, 1.7, 0.8),
        PadDef("1", 0.0, 5.08, net_e, "roundrect", 1.7, 1.7, 0.8),
    ]
    silk = [
        (-1.5, -1.2, 2.0, -1.2),
        (2.0, -1.2, 2.0, 6.2),
        (2.0, 6.2, -1.5, 6.2),
        (-1.5, 6.2, -1.5, -1.2),
    ]
    labels = [("C", 2.6, 0.0, "left"), ("B", 2.6, 2.54, "left"), ("E", 2.6, 5.08, "left")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Package_TO_SOT_THT:TO-92_Inline_Wide",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(2.6, -2.0),
        ref_just="left",
        val_offset=(0.0, 7.6),
        hide_val=True,
        desc=desc,
    )


def make_tact_switch_6mm(
    ref: str, value: str, x: float, y: float, net_io: str, net_gnd: str, btn_lbl: str, desc: str,
    ref_offset: tuple[float, float] = (-4.8, 0.0), ref_just: str = "right",
) -> FootprintDef:
    # Centered at (0, 0): 1=(-3.25, -2.25), 2=(+3.25, -2.25), 3=(-3.25, +2.25), 4=(+3.25, +2.25)
    pads = [
        PadDef("1", -3.25, -2.25, net_io, "roundrect", 1.9, 1.9, 1.0),
        PadDef("2", 3.25, -2.25, net_io, "circle", 1.9, 1.9, 1.0),
        PadDef("3", -3.25, 2.25, net_gnd, "circle", 1.9, 1.9, 1.0),
        PadDef("4", 3.25, 2.25, net_gnd, "circle", 1.9, 1.9, 1.0),
    ]
    # Gap-broken perimeter keeping >=0.25mm away from all 4 pad solder masks
    silk = [
        (-1.8, -3.0, 1.8, -3.0),
        (-1.8, 3.0, 1.8, 3.0),
        (-3.2, -0.9, -3.2, 0.9),
        (3.2, -0.9, 3.2, 0.9),
    ]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Button_Switch_THT:SW_PUSH_6mm",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        silk_circles=[(0.0, 0.0, 1.65)],
        pin_labels=[(btn_lbl, 0.0, -4.0, "center")],
        ref_offset=ref_offset,
        ref_just=ref_just,
        val_offset=(0.0, 4.2),
        hide_val=True,
        desc=desc,
    )


def make_mounting_hole(ref: str, x: float, y: float) -> FootprintDef:
    return FootprintDef(
        ref=ref,
        value="M3",
        fp_name="MountingHole:MountingHole_3.2mm_M3",
        x=x,
        y=y,
        pads=[PadDef("", 0.0, 0.0, "", "circle", 3.2, 3.2, 3.2, npth=True)],
        silk_circles=[(0.0, 0.0, 2.9)],
        ref_offset=(0.0, -3.7),
        val_offset=(0.0, 3.7),
        hide_val=True,
        desc="Lo bat vit co khi M3 (khong ma dong)",
    )


def build_design() -> tuple[list[FootprintDef], list[TrackSeg], list[ViaDef], list[str]]:
    # ESP32-S3-DevKitC-1 N16R8 (44-pin: J1 left, J3 right, 22.86mm row spacing)
    j1_raw_nets = [
        "+3V3", "+3V3", "", "", "", "", "",
        "GPIO15_RLY_AUX", "GPIO16_BUZZER", "GPIO17_ALERT", "GPIO18_BTN_MODE", "I2C_SDA",
        "", "", "I2C_SCL", "", "",
        "GPIO12_RLY_IN", "GPIO13_RLY_OUT", "GPIO14_RLY_AER", "+5V", "GND",
    ]
    j1_names = [
        "3V3", "3V3", "RST", "IO4", "IO5", "IO6", "IO7",
        "IO15", "IO16", "IO17", "IO18", "IO8",
        "IO3", "IO46", "IO9", "IO10", "IO11",
        "IO12", "IO13", "IO14", "5V", "GND",
    ]
    j3_raw_nets = [
        "GND", "", "", "", "", "", "", "", "", "", "",
        "", "", "", "", "", "", "GPIO21_BTN_ACT", "", "", "GND", "GND",
    ]
    j3_names = [
        "GND", "TX", "RX", "IO1", "IO2", "IO42", "IO41", "IO40", "IO39", "IO38", "IO37",
        "IO36", "IO35", "IO0", "IO45", "IO48", "IO47", "IO21", "IO20", "IO19", "GND", "GND",
    ]

    nc_nets: list[str] = []
    j1_nets: list[str] = []
    for i, n in enumerate(j1_raw_nets):
        if n:
            j1_nets.append(n)
        else:
            nc_name = f"unconnected-(J1-Pin_{i + 1}-Pad{i + 1})"
            j1_nets.append(nc_name)
            nc_nets.append(nc_name)

    j3_nets: list[str] = []
    for i, n in enumerate(j3_raw_nets):
        if n:
            j3_nets.append(n)
        else:
            nc_name = f"unconnected-(J3-Pin_{i + 1}-Pad{i + 1})"
            j3_nets.append(nc_name)
            nc_nets.append(nc_name)

    fp_j1 = make_header_1xN("J1", "ESP32-S3_J1_LEFT", 63.00, 18.50, j1_nets, j1_names, "right",
                            "Hang chan trai ESP32-S3-DevKitC-1 N16R8 (cach J3 22.86mm)")
    fp_j1.ref_offset = (0.0, 21 * PITCH_254 + 2.4)
    fp_j3 = make_header_1xN("J3", "ESP32-S3_J3_RIGHT", 85.86, 18.50, j3_nets, j3_names, "left",
                            "Hang chan phai ESP32-S3-DevKitC-1 N16R8 (22 pins)")
    fp_j3.ref_offset = (0.0, 21 * PITCH_254 + 2.4)

    fp_jp_lcd = make_header_1xN(
        "JP_LCD", "LCD_3V3_5V", 22.00, 14.50,
        ["+3V3", "LCD_VCC", "+5V"], ["3V3", "VCC", "5V"], "right",
        "Jumper chon nguon cho man hinh LCD I2C (mac dinh 5V hoac 3.3V)"
    )
    fp_jp_lcd.ref_offset = (0.0, -2.5)

    fp_jp_5v = make_header_1xN(
        "JP_5V", "LINK_5V_SEL", 23.00, 77.50,
        ["+5V_RLY", "+5V"], ["R", "M"], "left",
        "Jumper ghep chung nguon 5V MCU & 5V Relay (thao neu cap 2 nguon 5V rieng)"
    )
    fp_jp_5v.ref_offset = (-1.6, -2.0)
    fp_jp_5v.ref_just = "right"

    footprints: list[FootprintDef] = [
        make_mounting_hole("H1", 4.5, 4.5),
        make_mounting_hole("H2", 95.5, 4.5),
        make_mounting_hole("H3", 4.5, 85.5),
        make_mounting_hole("H4", 95.5, 85.5),
        fp_j1,
        fp_j3,
        make_jst_xh_4p("J_LCD", "LCD_I2C_1602", 10.50, 14.50,
                       ["GND", "LCD_VCC", "I2C_SDA", "I2C_SCL"], ["GND", "VCC", "SDA", "SCL"], "LCD",
                       "Cong man hinh LCD I2C 16x2/20x4 (SDA=IO8, SCL=IO9)", ref_y=0.0, lbl_y=5.6),
        fp_jp_lcd,
        make_jst_xh_4p("J_RLY_A", "RELAY_2CH_A", 10.50, 33.50,
                       ["+5V_RLY", "GND", "GPIO12_RLY_IN", "GPIO13_RLY_OUT"], ["DC+", "DC-", "IN1", "IN2"], "RLY-A",
                       "Module Relay 2 kenh A (IN1=IO12 Bom cap, IN2=IO13 Bom xa)", ref_y=0.0, lbl_y=5.6),
        make_jst_xh_4p("J_RLY_B", "RELAY_2CH_B", 10.50, 50.50,
                       ["+5V_RLY", "GND", "GPIO14_RLY_AER", "GPIO15_RLY_AUX"], ["DC+", "DC-", "IN1", "IN2"], "RLY-B",
                       "Module Relay 2 kenh B (IN1=IO14 Suc khi, IN2=IO15 Phu/AUX)", ref_y=0.0, lbl_y=5.6),
        make_screw_2p("J_PWR_RLY", "PWR_5V_RLY", 11.50, 70.00, "+5V_RLY", "GND", "+5VR", "GND",
                      "Domino 5.08mm cap nguon 5V rieng cho 2 module Relay", lbl_above=True),
        make_screw_2p("J_PWR_MCU", "PWR_5V_MCU", 11.50, 82.50, "+5V", "GND", "+5V", "GND",
                      "Domino 5.08mm cap nguon 5V DC cho Gateway ESP32-S3", lbl_above=True),
        fp_jp_5v,
        make_resistor_axial_h("R_SDA", "4.7k", 30.00, 19.58, "I2C_SDA", "+3V3",
                              "Dien tro keo len 3.3V cho duong I2C SDA (GPIO8)", ref_below=False),
        make_resistor_axial_h("R_SCL", "4.7k", 30.00, 24.50, "I2C_SCL", "+3V3",
                              "Dien tro keo len 3.3V cho duong I2C SCL (GPIO9)", ref_below=True),
        make_cap_ceramic("C3", "100nF", 51.00, 18.50, False, "GND", "+3V3",
                         "Tu loc cao tan nguon 3.3V sat chan J1 ESP32-S3"),
        make_buzzer_12mm("BZ1", "Buzzer_5V_Active", 48.00, 35.00, "+5V", "BZ_DRV",
                         "Coi bao dong chu dong 5V 12mm (kich qua Q1)"),
        make_diode_h("D1", "1N4148", 41.50, 44.50, "+5V", "BZ_DRV",
                     "Diode dap xung nguoc bao ve transistor kich coi"),
        make_npn_to92_wide_vert("Q1", "S8050_2N2222A", 50.00, 48.50, "BZ_DRV", "BZ_BASE", "GND",
                                "Transistor NPN S8050/2N2222A khuech dai dong kich coi"),
        make_resistor_axial_h("R_BZ", "1k", 35.00, 51.04, "GPIO16_BUZZER", "BZ_BASE",
                              "Dien tro han dong cuc B transistor Q1 (GPIO16)", ref_below=False),
        make_resistor_axial_h("R_ALERT", "330R", 35.00, 56.80, "GPIO17_ALERT", "LED_ALERT_A",
                              "Dien tro han dong LED canh bao do (GPIO17)", ref_below=False),
        make_led_3mm("LED_ALERT", "RED_3MM", 50.00, 56.80, "LED_ALERT_A", "GND",
                     "LED do canh bao loi/vuot nguong tai cho"),
        make_resistor_axial_h("R_PWR", "1k", 35.00, 61.80, "+5V", "LED_PWR_A",
                              "Dien tro han dong LED bao nguon 5V", ref_below=False),
        make_led_3mm("LED_PWR", "GREEN_3MM", 50.00, 61.80, "LED_PWR_A", "GND",
                     "LED xanh bao trang thai nguon 5V Gateway"),
        make_cap_elec("C4", "100uF_16V", 23.00, 70.00, "+5V_RLY", "GND",
                      "Tu hoa loc nguon 5V Relay"),
        make_cap_ceramic("C5", "100nF", 30.50, 70.00, False, "+5V_RLY", "GND",
                         "Tu gom loc cao tan nguon 5V Relay"),
        make_cap_elec("C1", "100uF_16V", 29.00, 82.50, "+5V", "GND",
                      "Tu hoa loc nguon 5V ESP32-S3"),
        make_cap_ceramic("C2", "100nF", 35.50, 82.50, False, "+5V", "GND",
                         "Tu gom loc cao tan nguon 5V ESP32-S3"),
        make_tact_switch_6mm("SW1", "BTN_MODE", 48.00, 74.50, "GPIO18_BTN_MODE", "GND", "BTN_MODE",
                             "Nut nhan doi trang LCD / giu >= 1.5s doi AUTO-MANUAL (GPIO18)"),
        make_cap_ceramic("C_SW1", "100nF", 55.50, 72.25, True, "GPIO18_BTN_MODE", "GND",
                         "Tu chong doi phan cung nut BTN_MODE"),
        make_tact_switch_6mm("SW2", "BTN_ACTION", 48.00, 83.50, "GPIO21_BTN_ACT", "GND", "BTN_ACT",
                             "Nut tat coi tam thoi 2 phut / dieu khien tai cho MANUAL (GPIO21)",
                             ref_offset=(0.0, 4.1), ref_just="center"),
        make_cap_ceramic("C_SW2", "100nF", 55.50, 81.25, True, "GPIO21_BTN_ACT", "GND",
                         "Tu chong doi phan cung nut BTN_ACTION"),
    ]

    nets_ordered = [
        "GND", "+5V", "+5V_RLY", "+3V3", "LCD_VCC",
        "I2C_SDA", "I2C_SCL",
        "GPIO12_RLY_IN", "GPIO13_RLY_OUT", "GPIO14_RLY_AER", "GPIO15_RLY_AUX",
        "GPIO16_BUZZER", "BZ_BASE", "BZ_DRV",
        "GPIO17_ALERT", "LED_ALERT_A", "LED_PWR_A",
        "GPIO18_BTN_MODE", "GPIO21_BTN_ACT",
    ] + nc_nets

    W_SIG = 0.30
    W_PWR = 0.60
    W_RLY = 0.80

    # Vertical buses stay on B.Cu; horizontal/local taps on F.Cu so crossings have huge clearance.
    tracks: list[TrackSeg] = [
        # --- +3V3 (0.60mm): J1.1/J1.2 (63.00,18.50/21.04) -> C3.2 (56.08,18.50) -> go under C3.1 -> R_SDA.2 (40.16,19.58) -> R_SCL.2 (40.16,24.50) ---
        TrackSeg(63.00, 18.50, 63.00, 21.04, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(63.00, 18.50, 56.08, 18.50, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(56.08, 18.50, 56.08, 22.00, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(56.08, 22.00, 42.58, 22.00, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(42.58, 22.00, 40.16, 19.58, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(40.16, 19.58, 40.16, 24.50, W_PWR, "F.Cu", "+3V3"),
        # +3V3 to JP_LCD.1 via F.Cu above R_SDA
        TrackSeg(40.16, 18.50, 38.00, 16.34, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(38.00, 16.34, 23.84, 16.34, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(23.84, 16.34, 22.00, 14.50, W_PWR, "F.Cu", "+3V3"),

        # --- LCD_VCC (0.60mm): J_LCD.2 (10.50, 17.04) -> JP_LCD.2 (22.00, 17.04) ---
        TrackSeg(10.50, 17.04, 22.00, 17.04, W_PWR, "F.Cu", "LCD_VCC"),

        # --- I2C_SDA (0.30mm): J_LCD.3 (10.50,19.58) -> R_SDA.1 (30.00,19.58), down B.Cu at X=27.50 -> Y=29.00 -> X=59.50 -> Y=46.44 -> J1.12 (63.00,46.44) ---
        TrackSeg(10.50, 19.58, 27.50, 19.58, W_SIG, "F.Cu", "I2C_SDA"),
        TrackSeg(27.50, 19.58, 30.00, 19.58, W_SIG, "F.Cu", "I2C_SDA"),
        TrackSeg(27.50, 19.58, 27.50, 29.00, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(27.50, 29.00, 59.50, 29.00, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(59.50, 29.00, 59.50, 46.44, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(59.50, 46.44, 63.00, 46.44, W_SIG, "F.Cu", "I2C_SDA"),

        # --- I2C_SCL (0.30mm): J_LCD.4 (10.50,22.12) -> via (25.50,22.12) -> R_SCL.1 (30.00,24.50) & B.Cu down X=25.50 -> Y=31.00 -> X=57.50 -> Y=54.06 -> J1.15 (63.00,54.06) ---
        TrackSeg(10.50, 22.12, 25.50, 22.12, W_SIG, "F.Cu", "I2C_SCL"),
        TrackSeg(25.50, 22.12, 27.88, 24.50, W_SIG, "F.Cu", "I2C_SCL"),
        TrackSeg(27.88, 24.50, 30.00, 24.50, W_SIG, "F.Cu", "I2C_SCL"),
        TrackSeg(25.50, 22.12, 25.50, 31.00, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(25.50, 31.00, 57.50, 31.00, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(57.50, 31.00, 57.50, 54.06, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(57.50, 54.06, 63.00, 54.06, W_SIG, "F.Cu", "I2C_SCL"),

        # --- GPIO12_RLY_IN (0.30mm): J_RLY_A.3 (10.50,38.58) -> via (22.50,38.58) -> B.Cu along Y=64.00 -> (55.50, 61.68) -> J1.18 (63.00,61.68) ---
        TrackSeg(10.50, 38.58, 22.50, 38.58, W_SIG, "F.Cu", "GPIO12_RLY_IN"),
        TrackSeg(22.50, 38.58, 22.50, 64.00, W_SIG, "B.Cu", "GPIO12_RLY_IN"),
        TrackSeg(22.50, 64.00, 53.18, 64.00, W_SIG, "B.Cu", "GPIO12_RLY_IN"),
        TrackSeg(53.18, 64.00, 55.50, 61.68, W_SIG, "B.Cu", "GPIO12_RLY_IN"),
        TrackSeg(55.50, 61.68, 63.00, 61.68, W_SIG, "F.Cu", "GPIO12_RLY_IN"),

        # --- GPIO13_RLY_OUT (0.30mm): J_RLY_A.4 (10.50,41.12) -> via (19.50,41.12) -> B.Cu along Y=65.40 -> J1.19 (63.00,64.22) ---
        TrackSeg(10.50, 41.12, 19.50, 41.12, W_SIG, "F.Cu", "GPIO13_RLY_OUT"),
        TrackSeg(19.50, 41.12, 19.50, 65.40, W_SIG, "B.Cu", "GPIO13_RLY_OUT"),
        TrackSeg(19.50, 65.40, 54.32, 65.40, W_SIG, "B.Cu", "GPIO13_RLY_OUT"),
        TrackSeg(54.32, 65.40, 55.50, 64.22, W_SIG, "B.Cu", "GPIO13_RLY_OUT"),
        TrackSeg(55.50, 64.22, 63.00, 64.22, W_SIG, "F.Cu", "GPIO13_RLY_OUT"),

        # --- GPIO14_RLY_AER (0.30mm): J_RLY_B.3 (10.50,55.58) -> via (17.00,55.58) -> B.Cu down to Y=66.76 -> J1.20 (63.00,66.76) ---
        TrackSeg(10.50, 55.58, 17.00, 55.58, W_SIG, "F.Cu", "GPIO14_RLY_AER"),
        TrackSeg(17.00, 55.58, 17.00, 66.76, W_SIG, "B.Cu", "GPIO14_RLY_AER"),
        TrackSeg(17.00, 66.76, 55.50, 66.76, W_SIG, "B.Cu", "GPIO14_RLY_AER"),
        TrackSeg(55.50, 66.76, 63.00, 66.76, W_SIG, "F.Cu", "GPIO14_RLY_AER"),

        # --- GPIO15_RLY_AUX (0.30mm): J_RLY_B.4 (10.50,58.12) -> via (26.50,58.12) -> B.Cu up to Y=37.60 -> X=54.18 -> J1.8 (63.00,36.28) ---
        TrackSeg(10.50, 58.12, 26.50, 58.12, W_SIG, "F.Cu", "GPIO15_RLY_AUX"),
        TrackSeg(26.50, 58.12, 26.50, 37.60, W_SIG, "B.Cu", "GPIO15_RLY_AUX"),
        TrackSeg(26.50, 37.60, 54.18, 37.60, W_SIG, "B.Cu", "GPIO15_RLY_AUX"),
        TrackSeg(54.18, 37.60, 55.50, 36.28, W_SIG, "B.Cu", "GPIO15_RLY_AUX"),
        TrackSeg(55.50, 36.28, 63.00, 36.28, W_SIG, "F.Cu", "GPIO15_RLY_AUX"),

        # --- GPIO16_BUZZER (0.30mm): R_BZ.1 (35.00, 51.04) -> via (33.20, 51.04) -> B.Cu along Y=39.20 -> (55.50, 38.82) -> J1.9 (63.00, 38.82) ---
        TrackSeg(35.00, 51.04, 33.20, 51.04, W_SIG, "F.Cu", "GPIO16_BUZZER"),
        TrackSeg(33.20, 51.04, 33.20, 39.20, W_SIG, "B.Cu", "GPIO16_BUZZER"),
        TrackSeg(33.20, 39.20, 55.12, 39.20, W_SIG, "B.Cu", "GPIO16_BUZZER"),
        TrackSeg(55.12, 39.20, 55.50, 38.82, W_SIG, "B.Cu", "GPIO16_BUZZER"),
        TrackSeg(55.50, 38.82, 63.00, 38.82, W_SIG, "F.Cu", "GPIO16_BUZZER"),

        # --- BZ_BASE (0.30mm): R_BZ.2 (45.16, 51.04) -> Q1.B (50.00, 51.04) ---
        TrackSeg(45.16, 51.04, 50.00, 51.04, W_SIG, "F.Cu", "BZ_BASE"),

        # --- BZ_DRV (0.50mm): Q1.C (50.00, 48.50) -> D1.A (51.66, 44.50) -> BZ1.- (51.81, 35.00) ---
        TrackSeg(50.00, 48.50, 51.66, 46.84, 0.50, "F.Cu", "BZ_DRV"),
        TrackSeg(51.66, 46.84, 51.66, 44.50, 0.50, "F.Cu", "BZ_DRV"),
        TrackSeg(51.66, 44.50, 51.81, 44.35, 0.50, "F.Cu", "BZ_DRV"),
        TrackSeg(51.81, 44.35, 51.81, 35.00, 0.50, "F.Cu", "BZ_DRV"),

        # --- GPIO17_ALERT (0.30mm): R_ALERT.1 (35.00, 56.80) -> via (33.20, 56.80) -> B.Cu along Y=58.90 -> X=54.30 -> (55.50, 41.36) -> J1.10 (63.00, 41.36) ---
        TrackSeg(35.00, 56.80, 33.20, 56.80, W_SIG, "F.Cu", "GPIO17_ALERT"),
        TrackSeg(33.20, 56.80, 33.20, 58.90, W_SIG, "B.Cu", "GPIO17_ALERT"),
        TrackSeg(33.20, 58.90, 54.30, 58.90, W_SIG, "B.Cu", "GPIO17_ALERT"),
        TrackSeg(54.30, 58.90, 54.30, 42.56, W_SIG, "B.Cu", "GPIO17_ALERT"),
        TrackSeg(54.30, 42.56, 55.50, 41.36, W_SIG, "B.Cu", "GPIO17_ALERT"),
        TrackSeg(55.50, 41.36, 63.00, 41.36, W_SIG, "F.Cu", "GPIO17_ALERT"),

        # --- LED_ALERT_A (0.30mm): R_ALERT.2 (45.16, 56.80) -> LED_ALERT.1 (50.00, 56.80) ---
        TrackSeg(45.16, 56.80, 50.00, 56.80, W_SIG, "F.Cu", "LED_ALERT_A"),

        # --- LED_PWR_A (0.30mm): R_PWR.2 (45.16, 61.80) -> LED_PWR.1 (50.00, 61.80) ---
        TrackSeg(45.16, 61.80, 50.00, 61.80, W_SIG, "F.Cu", "LED_PWR_A"),

        # --- GPIO18_BTN_MODE (0.30mm): SW1.1 (44.75,72.25) -> SW1.2 (51.25,72.25) -> C_SW1.1 (55.50,72.25) -> via (59.20,72.25) -> B.Cu? No, F.Cu X=60.50 -> Y=43.90 -> J1.11 (63.00,43.90)! ---
        # Wait: at J1 (X=63.00), F.Cu X=60.50 has J1 pads at Y=46.44..69.30 in the way! Route from C_SW1.1 (55.50, 72.25) up on B.Cu along X=55.50 to Y=58.00? Wait, GPIO17/15/SDA/SCL occupy X=53.5..59.2!
        # Let's place GPIO18 on F.Cu? Wait J1.11..22 pads are along X=63.00, so X=60.50 is 2.5mm LEFT of J1 pads (pad edge 62.1)! Let's check what F.Cu horizontal stubs leave J1:
        #   I2C_SDA leaves J1.12 at 63.00 -> via at 59.20 (crosses 60.50!)
        #   GPIO12 leaves J1.18 -> via at 55.68 (crosses 60.50!)
        #   GPIO13 -> via at 56.00 (crosses 60.50!)
        #   GPIO14 -> via at 56.00 (crosses 60.50!)
        # Easy! Just run GPIO18 on F.Cu UP at X = 60.50... wait NO, run GPIO18 on B.Cu along X=55.00? No, put SW1.1/SW1.2/C_SW1.1 via to B.Cu at (57.50, 72.25), go DOWN? No, go LEFT around X=36.0 -> NO, let's check B.Cu at X=60.50! Nothing uses B.Cu at X=60.50 from Y=43.90 to Y=72.25!
        # Wait: I2C_SDA had B.Cu via at (59.20, 46.44) -> F.Cu to (63.00, 46.44). Moving I2C_SDA via to (60.60, 46.44)? Then (59.20, 72.25) going up on B.Cu along X=58.20 misses ALL other vias if we assign neat X lanes!
        # Let's assign NON-OVERLAPPING B.Cu vertical lanes cleanly between X=53.0 and X=60.5:
        #   Lane X=55.0: GPIO12/13/14? Wait:
        #     Y=36.28 (J1.8): GPIO15 via at X=60.50 (goes LEFT above Y=36.28!)
        #     Y=38.82 (J1.9): GPIO16 via at X=60.50 -> wait GPIO16 goes LEFT along Y=38.82/41.50
        #     Y=41.36 (J1.10): GPIO17 via at X=58.20
        #     Y=43.90 (J1.11): GPIO18 via at X=60.60 -> goes STRAIGHT DOWN on B.Cu along X=60.60 to Y=72.25! (Since F.Cu takes horizontal stubs from J1.12..J1.20 to their vias at X<=59.0, B.Cu X=60.60 only passes UNDER F.Cu horizontal stubs, never hitting a pad or B.Cu trace!)
        # GENIUS! Because via pads occupy BOTH F.Cu & B.Cu, if GPIO18 via is at (60.60, 43.90) going DOWN on B.Cu, any net ABOVE/BELOW on J1 simply places its via to the LEFT of 60.60 (say X<=58.5) on F.Cu, crossing OVER B.Cu X=60.60 harmlessly on F.Cu!
        TrackSeg(44.75, 72.25, 51.25, 72.25, W_SIG, "F.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(51.25, 72.25, 55.50, 72.25, W_SIG, "F.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(55.50, 72.25, 60.60, 72.25, W_SIG, "F.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(60.60, 72.25, 60.60, 43.90, W_SIG, "B.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(60.60, 43.90, 63.00, 43.90, W_SIG, "F.Cu", "GPIO18_BTN_MODE"),

        # --- GPIO21_BTN_ACT (0.30mm): SW2.1 (44.75,81.25) -> SW2.2 (51.25,81.25) -> C_SW2.1 (55.50,81.25) -> F.Cu (59.50,81.25) -> (60.50,80.25) -> (85.86,80.25)? ---
        # Wait: J3.18 is at (85.86, 61.68)! Below J3.18 are J3.19 (IO20, 64.22), J3.20 (IO19, 66.76), J3.21 (GND, 69.30), J3.22 (GND, 71.84).
        # Going RIGHT along Y = 74.50 (below J1.22/J3.22 at Y=71.84) to X = 89.20 (outside J3 pads!), then UP along X = 89.20 to Y = 61.68 -> left to J3.18 (85.86, 61.68) ALL ON F.Cu! Zero vias, zero crossings!
        TrackSeg(44.75, 81.25, 51.25, 81.25, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(51.25, 81.25, 55.50, 81.25, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(55.50, 81.25, 62.00, 74.75, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(62.00, 74.75, 88.20, 74.75, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(88.20, 74.75, 89.50, 73.45, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(89.50, 73.45, 89.50, 61.68, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(89.50, 61.68, 85.86, 61.68, W_SIG, "F.Cu", "GPIO21_BTN_ACT"),

        # --- +5V_RLY (0.80mm): J_PWR_RLY.1 (11.50,70.00) -> Y=73.60 bus under J_PWR_RLY.2/C4.2 -> C4.1 (23.00,70.00), C5.1 (30.50,70.00), JP_5V.1 (23.00,77.50), and up left side X=6.00 ---
        TrackSeg(11.50, 70.00, 11.50, 73.60, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(11.50, 73.60, 23.00, 73.60, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(23.00, 73.60, 30.50, 73.60, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(23.00, 73.60, 23.00, 70.00, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(30.50, 73.60, 30.50, 70.00, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(23.00, 73.60, 23.00, 77.50, W_RLY, "F.Cu", "+5V_RLY"),
        # Up left edge X=6.00 (safe from J_RLY pins/silkscreen X=10.50 and H3 at Y=85.5!) on F.Cu:
        TrackSeg(11.50, 70.00, 6.00, 70.00, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(6.00, 70.00, 6.00, 50.50, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(6.00, 50.50, 6.00, 33.50, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(6.00, 50.50, 10.50, 50.50, W_RLY, "F.Cu", "+5V_RLY"),
        TrackSeg(6.00, 33.50, 10.50, 33.50, W_RLY, "F.Cu", "+5V_RLY"),

        # --- +5V (0.60mm): J_PWR_MCU.1 (11.50,82.50) -> Y=86.20 under GND pad -> JP_5V.2 (23.00,80.04) -> Y=79.20 above C1.2 -> C1.1 & C2.1 -> R_PWR.1 -> D1.K -> BZ1.+ -> JP_LCD.3 ---
        TrackSeg(11.50, 82.50, 11.50, 86.20, W_PWR, "F.Cu", "+5V"),
        TrackSeg(11.50, 86.20, 20.54, 86.20, W_PWR, "F.Cu", "+5V"),
        TrackSeg(20.54, 86.20, 20.54, 82.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(20.54, 82.50, 23.00, 80.04, W_PWR, "F.Cu", "+5V"),
        TrackSeg(23.00, 80.04, 26.54, 80.04, W_PWR, "F.Cu", "+5V"),
        TrackSeg(26.54, 80.04, 29.00, 79.20, W_PWR, "F.Cu", "+5V"),
        TrackSeg(29.00, 79.20, 29.00, 82.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(29.00, 79.20, 35.50, 79.20, W_PWR, "F.Cu", "+5V"),
        TrackSeg(35.50, 79.20, 35.50, 82.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(35.50, 79.20, 39.50, 79.20, W_PWR, "F.Cu", "+5V"),
        TrackSeg(39.50, 79.20, 39.50, 69.30, W_PWR, "F.Cu", "+5V"),
        TrackSeg(39.50, 69.30, 63.00, 69.30, W_PWR, "F.Cu", "+5V"),
        TrackSeg(39.50, 69.30, 39.50, 66.30, W_PWR, "F.Cu", "+5V"),
        TrackSeg(39.50, 66.30, 35.00, 61.80, W_PWR, "F.Cu", "+5V"),
        TrackSeg(35.00, 61.80, 31.00, 61.80, W_PWR, "F.Cu", "+5V"),
        TrackSeg(31.00, 61.80, 31.00, 44.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(31.00, 44.50, 41.50, 44.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(41.50, 44.50, 41.50, 37.69, W_PWR, "F.Cu", "+5V"),
        TrackSeg(41.50, 37.69, 44.19, 35.00, W_PWR, "F.Cu", "+5V"),
        TrackSeg(44.19, 35.00, 42.19, 33.00, W_PWR, "F.Cu", "+5V"),
        TrackSeg(42.19, 33.00, 22.00, 33.00, W_PWR, "F.Cu", "+5V"),
        TrackSeg(22.00, 33.00, 22.00, 16.08, W_PWR, "B.Cu", "+5V"),
        TrackSeg(22.00, 16.08, 20.00, 16.08, W_PWR, "F.Cu", "+5V"),

        # --- Direct GND backbone traces on F.Cu supplementing B.Cu copper pour ---
        TrackSeg(63.00, 71.84, 85.86, 71.84, W_RLY, "F.Cu", "GND"),
        TrackSeg(85.86, 69.30, 85.86, 71.84, W_RLY, "F.Cu", "GND"),
    ]

    vias: list[ViaDef] = [
        ViaDef(27.50, 19.58, "I2C_SDA"),
        ViaDef(59.50, 46.44, "I2C_SDA"),
        ViaDef(25.50, 22.12, "I2C_SCL"),
        ViaDef(57.50, 54.06, "I2C_SCL"),
        ViaDef(22.50, 38.58, "GPIO12_RLY_IN"),
        ViaDef(55.50, 61.68, "GPIO12_RLY_IN"),
        ViaDef(19.50, 41.12, "GPIO13_RLY_OUT"),
        ViaDef(55.50, 64.22, "GPIO13_RLY_OUT"),
        ViaDef(17.00, 55.58, "GPIO14_RLY_AER"),
        ViaDef(55.50, 66.76, "GPIO14_RLY_AER"),
        ViaDef(26.50, 58.12, "GPIO15_RLY_AUX"),
        ViaDef(55.50, 36.28, "GPIO15_RLY_AUX"),
        ViaDef(33.20, 51.04, "GPIO16_BUZZER"),
        ViaDef(55.50, 38.82, "GPIO16_BUZZER"),
        ViaDef(33.20, 56.80, "GPIO17_ALERT"),
        ViaDef(55.50, 41.36, "GPIO17_ALERT"),
        ViaDef(60.60, 72.25, "GPIO18_BTN_MODE"),
        ViaDef(60.60, 43.90, "GPIO18_BTN_MODE"),
        ViaDef(22.00, 33.00, "+5V"),
        ViaDef(22.00, 16.08, "+5V"),
    ]

    for fp in footprints:
        if fp.ref in ("C_SW1", "C_SW2"):
            fp.ref_offset = (0.0, 7.0) if fp.ref == "C_SW2" else (0.0, -1.9)
            fp.ref_just = "center"
            fp.hide_val = True
    fp_jp_lcd.x = 20.00
    fp_jp_lcd.y = 11.00
    # Replace earlier JP_LCD +3V3 and LCD_VCC stubs cleanly:
    tracks = [
        t for t in tracks
        if not (t.net == "+3V3" and (22.00 in (t.x1, t.x2) or 23.84 in (t.x1, t.x2) or 38.00 in (t.x1, t.x2)))
        and not t.net == "LCD_VCC"
    ]
    tracks.extend([
        TrackSeg(40.16, 19.58, 40.16, 13.00, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(40.16, 13.00, 38.16, 11.00, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(38.16, 11.00, 20.00, 11.00, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(10.50, 17.04, 16.50, 17.04, W_PWR, "F.Cu", "LCD_VCC"),
        TrackSeg(16.50, 17.04, 20.00, 13.54, W_PWR, "F.Cu", "LCD_VCC"),
    ])

    return footprints, tracks, vias, nets_ordered


def _point_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 == 0.0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _seg_to_seg_dist(a: TrackSeg, b: TrackSeg) -> float:
    def ccw(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
        return (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)

    def intersect(p1x: float, p1y: float, p2x: float, p2y: float, q1x: float, q1y: float, q2x: float, q2y: float) -> bool:
        d1 = ccw(q1x, q1y, q2x, q2y, p1x, p1y)
        d2 = ccw(q1x, q1y, q2x, q2y, p2x, p2y)
        d3 = ccw(p1x, p1y, p2x, p2y, q1x, q1y)
        d4 = ccw(p1x, p1y, p2x, p2y, q2x, q2y)
        return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))

    if intersect(a.x1, a.y1, a.x2, a.y2, b.x1, b.y1, b.x2, b.y2):
        return 0.0
    return min(
        _point_to_seg_dist(a.x1, a.y1, b.x1, b.y1, b.x2, b.y2),
        _point_to_seg_dist(a.x2, a.y2, b.x1, b.y1, b.x2, b.y2),
        _point_to_seg_dist(b.x1, b.y1, a.x1, a.y1, a.x2, a.y2),
        _point_to_seg_dist(b.x2, b.y2, a.x1, a.y1, a.x2, a.y2),
    )


def verify_geometry(footprints: list[FootprintDef], tracks: list[TrackSeg], vias: list[ViaDef]) -> None:
    abs_pads: list[tuple[str, float, float, float, str, bool]] = []
    for fp in footprints:
        for p in fp.pads:
            rx, ry = rot_pt(p.x, p.y, fp.rot)
            abs_pads.append((f"{fp.ref}.{p.num}", fp.x + rx, fp.y + ry, max(p.sx, p.sy) / 2.0, p.net, p.npth))

    kx1, ky1, kx2, ky2 = RF_KEEPOUT
    for name, px, py, pr, _, _ in abs_pads:
        if kx1 - pr < px < kx2 + pr and ky1 - pr < py < ky2 + pr:
            raise AssertionError(f"Pad inside RF keepout: {name} ({px:.2f}, {py:.2f})")
    for v in vias:
        vr = v.size / 2.0
        if kx1 - vr < v.x < kx2 + vr and ky1 - vr < v.y < ky2 + vr:
            raise AssertionError(f"Via inside RF keepout: {v.net} ({v.x:.2f}, {v.y:.2f})")
    for seg in tracks:
        sr = seg.width / 2.0
        for sx, sy in ((seg.x1, seg.y1), (seg.x2, seg.y2)):
            if kx1 - sr < sx < kx2 + sr and ky1 - sr < sy < ky2 + sr:
                raise AssertionError(f"Track inside RF keepout: {seg.net} ({sx:.2f}, {sy:.2f})")

    for i in range(len(tracks)):
        for j in range(i + 1, len(tracks)):
            a, b = tracks[i], tracks[j]
            if a.layer != b.layer or a.net == b.net:
                continue
            d = _seg_to_seg_dist(a, b) - (a.width + b.width) / 2.0
            if d < 0.25:
                raise AssertionError(f"Track clearance {d:.3f}mm < 0.25mm: {a} vs {b}")

    for seg in tracks:
        for name, px, py, pr, pnet, npth in abs_pads:
            if pnet == seg.net and not npth:
                continue
            d = _point_to_seg_dist(px, py, seg.x1, seg.y1, seg.x2, seg.y2) - pr - seg.width / 2.0
            if d < 0.25:
                raise AssertionError(f"Track-to-pad clearance {d:.3f}mm < 0.25mm: {seg.net} ({seg.layer}) vs {name} ({pnet})")

    for v in vias:
        for name, px, py, pr, pnet, npth in abs_pads:
            if pnet == v.net and not npth:
                continue
            d = math.hypot(v.x - px, v.y - py) - pr - v.size / 2.0
            if d < 0.25:
                raise AssertionError(f"Via-to-pad clearance {d:.3f}mm < 0.25mm: via {v.net} vs {name}")
        for seg in tracks:
            if seg.net == v.net:
                continue
            d = _point_to_seg_dist(v.x, v.y, seg.x1, seg.y1, seg.x2, seg.y2) - v.size / 2.0 - seg.width / 2.0
            if d < 0.25:
                raise AssertionError(f"Via-to-track clearance {d:.3f}mm < 0.25mm: via {v.net} vs track {seg.net}")

    net_counts: dict[str, int] = {}
    for p in abs_pads:
        if p[4] and p[4] != "GND":
            net_counts[p[4]] = net_counts.get(p[4], 0) + 1
    nets = {n for n, cnt in net_counts.items() if cnt > 1}
    for net in sorted(nets):
        segs = [s for s in tracks if s.net == net]
        nodes: list[tuple[float, float, str]] = []
        for p in abs_pads:
            if p[4] == net:
                nodes.append((p[1], p[2], "ALL"))
        for v in vias:
            if v.net == net:
                nodes.append((v.x, v.y, "ALL"))
        for s in segs:
            nodes.append((s.x1, s.y1, s.layer))
            nodes.append((s.x2, s.y2, s.layer))
        n_adj = {i: set() for i in range(len(nodes))}
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                xi, yi, li = nodes[i]
                xj, yj, lj = nodes[j]
                if (li == "ALL" or lj == "ALL" or li == lj) and math.hypot(xi - xj, yi - yj) < 0.05:
                    n_adj[i].add(j)
                    n_adj[j].add(i)
        base = sum(1 for p in abs_pads if p[4] == net) + sum(1 for v in vias if v.net == net)
        for k in range(len(segs)):
            u, w = base + 2 * k, base + 2 * k + 1
            n_adj[u].add(w)
            n_adj[w].add(u)
        seen = {0}
        q = [0]
        while q:
            cur = q.pop()
            for nxt in n_adj[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        pad_count = sum(1 for p in abs_pads if p[4] == net)
        missing = [idx for idx in range(pad_count) if idx not in seen]
        if missing:
            raise AssertionError(f"Net {net} has disconnected pads: {missing}")


def render_kicad_pro() -> str:
    pro = {
        "board": {
            "design_settings": {
                "rule_severities": {
                    "lib_footprint_issues": "ignore",
                    "lib_footprint_mismatch": "ignore",
                },
                "rules": {
                    "min_clearance": 0.2,
                    "min_track_width": 0.25,
                    "min_via_diameter": 0.8,
                    "min_via_drill": 0.4,
                    "min_hole_clearance": 0.25,
                    "min_copper_edge_clearance": 0.5,
                    "min_silk_clearance": 0.1,
                    "solder_mask_clearance": 0.05,
                },
            }
        },
        "erc": {
            "rule_severities": {
                "footprint_link_issues": "ignore",
                "lib_symbol_issues": "ignore",
                "lib_symbol_mismatch": "ignore",
            }
        },
        "meta": {"filename": "gateway_esp32s3.kicad_pro", "version": 1},
    }
    return json.dumps(pro, indent=2) + "\n"


def render_kicad_pcb(
    footprints: list[FootprintDef],
    tracks: list[TrackSeg],
    vias: list[ViaDef],
    nets: list[str],
) -> str:
    net_map = {"": 0}
    for idx, n in enumerate(nets, start=1):
        net_map[n] = idx

    lines = [
        '(kicad_pcb',
        '  (version 20240108)',
        '  (generator "generate_pcb_s3")',
        '  (generator_version "10.0")',
        '  (general (thickness 1.6) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '    (46 "B.CrtYd" user)',
        '    (47 "F.CrtYd" user)',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup',
        '    (pad_to_mask_clearance 0.05)',
        '    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000))',
        '  )',
        '  (net 0 "")',
    ]
    for n in nets:
        lines.append(f'  (net {net_map[n]} "{n}")')

    lines.append(
        f'  (gr_rect (start 0 0) (end {BOARD_W:.2f} {BOARD_H:.2f}) '
        f'(stroke (width 0.15) (type solid)) (fill none) (layer "Edge.Cuts") (uuid "{uid("edge")}"))'
    )
    lines.append(
        f'  (gr_text "NHOM 5 - GATEWAY ESP32-S3 N16R8" (at 33.5 4.2 0) (layer "F.SilkS") '
        f'(effects (font (size 1.00 1.00) (thickness 0.18))) (uuid "{uid("title")}"))'
    )
    lines.append(
        f'  (gr_text "ESP-NOW -> LCD + 2x RELAY 2CH" (at 33.5 6.8 0) (layer "F.SilkS") '
        f'(effects (font (size 0.88 0.88) (thickness 0.15))) (uuid "{uid("subtitle")}"))'
    )
    lines.append(
        f'  (gr_rect (start 58.5 0.8) (end 89.5 16.0) (stroke (width 0.15) (type dash)) '
        f'(fill none) (layer "F.SilkS") (uuid "{uid("rfbox")}"))'
    )
    lines.append(
        f'  (gr_text "RF ANTENNA KEEPOUT" (at 74.0 8.4 0) (layer "F.SilkS") '
        f'(effects (font (size 0.95 0.95) (thickness 0.16))) (uuid "{uid("rftxt")}"))'
    )
    lines.append(
        f'  (gr_rect (start 61.5 76.2) (end 87.3 88.8) (stroke (width 0.15) (type dash)) '
        f'(fill none) (layer "F.SilkS") (uuid "{uid("usbbox")}"))'
    )
    lines.append(
        f'  (gr_text "USB-C CLEARANCE" (at 74.4 82.5 0) (layer "F.SilkS") '
        f'(effects (font (size 0.95 0.95) (thickness 0.16))) (uuid "{uid("usbtxt")}"))'
    )

    for fp in footprints:
        lines.append(f'  (footprint "{fp.fp_name}" (layer "F.Cu") (at {fp.x:.3f} {fp.y:.3f} {fp.rot:.1f}) (uuid "{uid("fp-" + fp.ref)}")')
        if fp.ref.startswith("H"):
            lines.append('    (attr board_only exclude_from_bom)')
        rj_clause = f' (justify {fp.ref_just})' if fp.ref_just != "center" else ''
        lines.append(f'    (property "Reference" "{fp.ref}" (at {fp.ref_offset[0]:.3f} {fp.ref_offset[1]:.3f} 0) (layer "F.SilkS") (uuid "{uid("ref-" + fp.ref)}") (effects (font (size 0.92 0.92) (thickness 0.15)){rj_clause}))')
        val_hide = ' (hide yes)' if fp.hide_val else ''
        lines.append(f'    (property "Value" "{fp.value}" (at {fp.val_offset[0]:.3f} {fp.val_offset[1]:.3f} 0) (layer "F.Fab") (uuid "{uid("val-" + fp.ref)}") (effects (font (size 0.85 0.85) (thickness 0.14))){val_hide})')

        for idx, (x1, y1, x2, y2) in enumerate(fp.silk_lines):
            lines.append(f'    (fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{uid(f"sl-{fp.ref}-{idx}")}"))')
        for idx, (cx, cy, r) in enumerate(fp.silk_circles):
            lines.append(f'    (fp_circle (center {cx:.3f} {cy:.3f}) (end {cx + r:.3f} {cy:.3f}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f"sc-{fp.ref}-{idx}")}"))')
        for idx, (txt, lx, ly, just) in enumerate(fp.pin_labels):
            j_clause = f' (justify {just})' if just != "center" else ''
            lines.append(f'    (fp_text user "{txt}" (at {lx:.3f} {ly:.3f} 0) (layer "F.SilkS") (uuid "{uid(f"pt-{fp.ref}-{idx}")}") (effects (font (size 0.85 0.85) (thickness 0.15)){j_clause}))')

        for idx, p in enumerate(fp.pads):
            if p.npth:
                lines.append(
                    f'    (pad "{p.num}" np_thru_hole {p.shape} (at {p.x:.3f} {p.y:.3f}) '
                    f'(size {p.sx:.3f} {p.sy:.3f}) (drill {p.drill:.3f}) (layers "*.Cu" "*.Mask") (uuid "{uid(f"pad-{fp.ref}-{idx}")}"))'
                )
            else:
                rr = ' (roundrect_rratio 0.25)' if p.shape == "roundrect" else ''
                net_clause = f' (net {net_map[p.net]} "{p.net}")' if p.net else ''
                lines.append(
                    f'    (pad "{p.num}" thru_hole {p.shape} (at {p.x:.3f} {p.y:.3f}) '
                    f'(size {p.sx:.3f} {p.sy:.3f}) (drill {p.drill:.3f}) (layers "*.Cu" "*.Mask"){rr}{net_clause} (uuid "{uid(f"pad-{fp.ref}-{idx}")}"))'
                )
        lines.append('  )')

    for idx, s in enumerate(tracks):
        lines.append(
            f'  (segment (start {s.x1:.3f} {s.y1:.3f}) (end {s.x2:.3f} {s.y2:.3f}) '
            f'(width {s.width:.3f}) (layer "{s.layer}") (net {net_map[s.net]}) (uuid "{uid(f"seg-{idx}")}"))'
        )

    for idx, v in enumerate(vias):
        lines.append(
            f'  (via (at {v.x:.3f} {v.y:.3f}) (size {v.size:.3f}) (drill {v.drill:.3f}) '
            f'(layers "F.Cu" "B.Cu") (net {net_map[v.net]}) (uuid "{uid(f"via-{idx}")}"))'
        )

    lines.extend([
        '  (zone',
        '    (net 0)',
        '    (net_name "")',
        '    (layers "F.Cu" "B.Cu")',
        f'    (uuid "{uid("rf-keepout")}")',
        '    (hatch edge 0.5)',
        '    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints not_allowed))',
        '    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))',
        f'    (polygon (pts (xy {RF_KEEPOUT[0]} {RF_KEEPOUT[1]}) (xy {RF_KEEPOUT[2]} {RF_KEEPOUT[1]}) (xy {RF_KEEPOUT[2]} {RF_KEEPOUT[3]}) (xy {RF_KEEPOUT[0]} {RF_KEEPOUT[3]})))',
        '  )',
        '  (zone',
        f'    (net {net_map["GND"]})',
        '    (net_name "GND")',
        '    (layer "B.Cu")',
        f'    (uuid "{uid("gnd-zone")}")',
        '    (hatch edge 0.5)',
        '    (connect_pads (clearance 0.30))',
        '    (min_thickness 0.25)',
        '    (filled_areas_thickness no)',
        '    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.45))',
        '    (polygon (pts (xy 0.6 0.6) (xy 57.5 0.6) (xy 57.5 16.8) (xy 99.4 16.8) (xy 99.4 89.4) (xy 0.6 89.4)))',
        '  )',
        ')',
    ])
    return "\n".join(lines) + "\n"


def render_kicad_sch(footprints: list[FootprintDef]) -> str:
    """Sinh file .kicad_sch (KiCad 8/9/10) khop 100% Reference, Footprint va Net voi .kicad_pcb."""
    def lib_conn(n: int) -> list[str]:
        lib = f"Conn:Conn_01x{n:02d}"
        out = [f'    (symbol "{lib}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
               '      (property "Reference" "J" (at 0 2.54 0) (effects (font (size 1.27 1.27))))',
               f'      (property "Value" "Conn_01x{n:02d}" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))',
               '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
               f'      (symbol "Conn_01x{n:02d}_1_1"']
        top_y = 2.54
        bot_y = -(n * 2.54)
        out.append(f'        (rectangle (start -1.27 {top_y:.2f}) (end 2.54 {bot_y:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))')
        for i in range(n):
            py = -i * 2.54
            out.append(f'        (pin passive line (at -3.81 {py:.2f} 0) (length 2.54) (name "Pin_{i+1}" (effects (font (size 1.0 1.0)))) (number "{i+1}" (effects (font (size 1.0 1.0)))))')
        out.append('      )')
        out.append('    )')
        return out

    def lib_two_pin(name: str, ref_pfx: str) -> list[str]:
        sname = name.split(":")[-1]
        return [
            f'    (symbol "{name}" (pin_numbers (hide yes)) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
            f'      (property "Reference" "{ref_pfx}" (at 2.032 0 90) (effects (font (size 1.27 1.27))))',
            f'      (property "Value" "{sname}" (at -2.032 0 90) (effects (font (size 1.27 1.27))))',
            '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'      (symbol "{sname}_0_1"',
            '        (rectangle (start -1.016 -2.54) (end 1.016 2.54) (stroke (width 0.254) (type default)) (fill (type none)))',
            '      )',
            f'      (symbol "{sname}_1_1"',
            '        (pin passive line (at 0 3.81 270) (length 1.27) (name "~" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at 0 -3.81 90) (length 1.27) (name "~" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
            '      )',
            '    )',
        ]

    def lib_npn() -> list[str]:
        return [
            '    (symbol "Device:Q_NPN_EBC" (pin_numbers (hide yes)) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
            '      (property "Reference" "Q" (at 3.81 0 0) (effects (font (size 1.27 1.27))))',
            '      (property "Value" "Q_NPN_EBC" (at 3.81 -2.54 0) (effects (font (size 1.27 1.27))))',
            '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            '      (symbol "Q_NPN_EBC_0_1"',
            '        (circle (center 0 0) (radius 2.794) (stroke (width 0.254) (type default)) (fill (type none)))',
            '      )',
            '      (symbol "Q_NPN_EBC_1_1"',
            '        (pin passive line (at 0 -5.08 90) (length 2.54) (name "E" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at -5.08 0 0) (length 2.54) (name "B" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at 0 5.08 270) (length 2.54) (name "C" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))',
            '      )',
            '    )',
        ]

    def lib_sw_4pin() -> list[str]:
        return [
            '    (symbol "Switch:SW_Push_4pin" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
            '      (property "Reference" "SW" (at 0 5.08 0) (effects (font (size 1.27 1.27))))',
            '      (property "Value" "SW_Push_4pin" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))',
            '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            '      (symbol "SW_Push_4pin_0_1"',
            '        (rectangle (start -2.54 -3.81) (end 2.54 3.81) (stroke (width 0.254) (type default)) (fill (type background)))',
            '      )',
            '      (symbol "SW_Push_4pin_1_1"',
            '        (pin passive line (at -5.08 2.54 0) (length 2.54) (name "1" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at -5.08 -2.54 0) (length 2.54) (name "2" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at 5.08 2.54 180) (length 2.54) (name "3" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at 5.08 -2.54 180) (length 2.54) (name "4" (effects (font (size 1.0 1.0)))) (number "4" (effects (font (size 1.0 1.0)))))',
            '      )',
            '    )',
        ]

    def lib_power(pname: str) -> list[str]:
        return [
            f'    (symbol "power:{pname}" (power) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
            '      (property "Reference" "#PWR" (at 0 -3.81 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'      (property "Value" "{pname}" (at 0 3.556 0) (effects (font (size 1.27 1.27))))',
            '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'      (symbol "{pname}_0_1"',
            '        (polyline (pts (xy -0.762 1.27) (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0) (type default)) (fill (type none)))',
            '      )',
            f'      (symbol "{pname}_1_1"',
            '        (pin power_in line (at 0 0 90) (length 0) (name "~" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
            '      )',
            '    )',
        ]

    lines = [
        '(kicad_sch',
        '  (version 20231120)',
        '  (generator "generate_pcb_s3")',
        '  (generator_version "10.0")',
        f'  (uuid "{uid("sch-root")}")',
        '  (paper "A3")',
        '  (title_block',
        '    (title "Gateway Trung Tam ESP32-S3 N16R8 (Do an 2 - Nhom 5)")',
        '    (date "2026-12-19")',
        '    (rev "1.0")',
        '  )',
        '  (lib_symbols',
    ]
    lines.extend(lib_conn(22))
    lines.extend(lib_conn(4))
    lines.extend(lib_conn(3))
    lines.extend(lib_conn(2))
    lines.extend(lib_two_pin("Device:R", "R"))
    lines.extend(lib_two_pin("Device:C", "C"))
    lines.extend(lib_two_pin("Device:C_Polarized", "C"))
    lines.extend(lib_two_pin("Device:LED", "LED"))
    lines.extend(lib_two_pin("Device:D", "D"))
    lines.extend(lib_two_pin("Device:Buzzer", "BZ"))
    lines.extend(lib_npn())
    lines.extend(lib_sw_4pin())
    lines.extend([
        '    (symbol "Mechanical:MountingHole" (pin_names (offset 0)) (exclude_from_sim no) (in_bom no) (on_board yes)',
        '      (property "Reference" "H" (at 0 2.54 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "M3" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (symbol "MountingHole_0_1" (circle (center 0 0) (radius 1.27) (stroke (width 0.254) (type default)) (fill (type none))))',
        '    )',
    ])
    for pn in ("+5V", "+5V_RLY", "+3V3", "GND"):
        lines.extend(lib_power(pn))
    lines.extend([
        '    (symbol "power:PWR_FLAG" (power) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
        '      (property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (symbol "PWR_FLAG_0_1" (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none))))',
        '      (symbol "PWR_FLAG_1_1" (pin power_out line (at 0 0 90) (length 0) (name "~" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0))))) )',
        '    )',
        '  )',
    ])

    lib_id_map = {
        "J1": "Conn:Conn_01x22",
        "J3": "Conn:Conn_01x22",
        "J_LCD": "Conn:Conn_01x04",
        "JP_LCD": "Conn:Conn_01x03",
        "J_RLY_A": "Conn:Conn_01x04",
        "J_RLY_B": "Conn:Conn_01x04",
        "J_PWR_RLY": "Conn:Conn_01x02",
        "J_PWR_MCU": "Conn:Conn_01x02",
        "JP_5V": "Conn:Conn_01x02",
        "R_SDA": "Device:R", "R_SCL": "Device:R", "R_BZ": "Device:R",
        "R_ALERT": "Device:R", "R_PWR": "Device:R",
        "C1": "Device:C_Polarized", "C4": "Device:C_Polarized",
        "C2": "Device:C", "C3": "Device:C", "C5": "Device:C",
        "C_SW1": "Device:C", "C_SW2": "Device:C",
        "LED_ALERT": "Device:LED", "LED_PWR": "Device:LED",
        "D1": "Device:D",
        "BZ1": "Device:Buzzer",
        "Q1": "Device:Q_NPN_EBC",
        "SW1": "Switch:SW_Push_4pin", "SW2": "Switch:SW_Push_4pin",
        "H1": "Mechanical:MountingHole", "H2": "Mechanical:MountingHole",
        "H3": "Mechanical:MountingHole", "H4": "Mechanical:MountingHole",
    }

    sch_pos: dict[str, tuple[float, float]] = {
        "H1": (30.48, 25.40), "H2": (50.80, 25.40), "H3": (71.12, 25.40), "H4": (91.44, 25.40),
        "J_LCD": (48.26, 63.50),
        "JP_LCD": (76.20, 63.50),
        "R_SDA": (109.22, 63.50),
        "R_SCL": (127.00, 63.50),
        "J_RLY_A": (48.26, 101.60),
        "J_RLY_B": (48.26, 134.62),
        "BZ1": (109.22, 106.68),
        "D1": (127.00, 106.68),
        "Q1": (127.00, 134.62),
        "R_BZ": (96.52, 134.62),
        "R_ALERT": (96.52, 165.10),
        "LED_ALERT": (119.38, 165.10),
        "R_PWR": (142.24, 165.10),
        "LED_PWR": (165.10, 165.10),
        "J_PWR_RLY": (48.26, 172.72),
        "C4": (76.20, 172.72),
        "C5": (91.44, 172.72),
        "J_PWR_MCU": (48.26, 208.28),
        "JP_5V": (66.04, 208.28),
        "C1": (83.82, 208.28),
        "C2": (99.06, 208.28),
        "C3": (152.40, 63.50),
        "SW1": (137.16, 208.28),
        "C_SW1": (162.56, 208.28),
        "SW2": (137.16, 236.22),
        "C_SW2": (162.56, 236.22),
        "J1": (236.22, 55.88),
        "J3": (299.72, 55.88),
    }

    pwr_counter = 1
    flg_counter = 1

    def add_pwr(pname: str, px: float, py: float) -> None:
        nonlocal pwr_counter
        ref = f"#PWR{pwr_counter:03d}"
        pwr_counter += 1
        lines.extend([
            f'  (symbol (lib_id "power:{pname}") (at {px:.2f} {py:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (uuid "{uid("p-" + ref)}")',
            f'    (property "Reference" "{ref}" (at {px:.2f} {py - 3.81:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'    (property "Value" "{pname}" (at {px:.2f} {py + 3.556:.2f} 0) (effects (font (size 1.0 1.0))))',
            f'    (property "Footprint" "" (at {px:.2f} {py:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'    (instances (project "gateway_esp32s3" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
            '  )',
        ])

    def add_flag(px: float, py: float) -> None:
        nonlocal flg_counter
        ref = f"#FLG{flg_counter:03d}"
        flg_counter += 1
        lines.extend([
            f'  (symbol (lib_id "power:PWR_FLAG") (at {px:.2f} {py:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (uuid "{uid("f-" + ref)}")',
            f'    (property "Reference" "{ref}" (at {px:.2f} {py + 1.905:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'    (property "Value" "PWR_FLAG" (at {px:.2f} {py + 3.81:.2f} 0) (effects (font (size 1.0 1.0))))',
            f'    (property "Footprint" "" (at {px:.2f} {py:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'    (instances (project "gateway_esp32s3" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
            '  )',
        ])

    def add_label(net: str, lx: float, ly: float, ang: int = 0) -> None:
        lines.append(
            f'  (global_label "{net}" (shape bidirectional) (at {lx:.2f} {ly:.2f} {ang}) '
            f'(fields_autoplaced yes) (effects (font (size 1.0 1.0))) (uuid "{uid(f"gl-{net}-{lx:.2f}-{ly:.2f}")}"))'
        )

    def add_wire(x1: float, y1: float, x2: float, y2: float) -> None:
        lines.append(
            f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) '
            f'(stroke (width 0) (type default)) (uuid "{uid(f"w-{x1:.2f}-{y1:.2f}-{x2:.2f}-{y2:.2f}")}"))'
        )

    def add_nc(px: float, py: float) -> None:
        lines.append(f'  (no_connect (at {px:.2f} {py:.2f}) (uuid "{uid(f"nc-{px:.2f}-{py:.2f}")}"))')

    for fp in footprints:
        sx, sy = sch_pos[fp.ref]
        lib_id = lib_id_map[fp.ref]
        in_bom = "no" if fp.ref.startswith("H") else "yes"
        lines.extend([
            f'  (symbol (lib_id "{lib_id}") (at {sx:.2f} {sy:.2f} 0) (unit 1) (in_bom {in_bom}) (on_board yes) (uuid "{uid("sch-" + fp.ref)}")',
            f'    (property "Reference" "{fp.ref}" (at {sx + 3.81:.2f} {sy - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{fp.value}" (at {sx + 3.81:.2f} {sy + 2.54:.2f} 0) (effects (font (size 1.1 1.1))))',
            f'    (property "Footprint" "{fp.fp_name}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))',
        ])
        for p in fp.pads:
            if p.num:
                lines.append(f'    (pin "{p.num}" (uuid "{uid("sp-" + fp.ref + "-" + p.num)}"))')
        lines.append(f'    (instances (project "gateway_esp32s3" (path "/{uid("sch-root")}" (reference "{fp.ref}") (unit 1))))')
        lines.append('  )')

        if fp.ref.startswith("H"):
            continue

        pad_by_num = {p.num: p.net for p in fp.pads}

        if lib_id.startswith("Conn:"):
            for i, p in enumerate(fp.pads):
                px = sx - 3.81
                py = sy + i * 2.54
                if not p.net or p.net.startswith("unconnected-("):
                    add_nc(px, py)
                elif p.net in ("+5V", "+5V_RLY", "+3V3", "GND"):
                    add_wire(px, py, px - 5.08, py)
                    add_pwr(p.net, px - 5.08, py)
                else:
                    add_wire(px, py, px - 5.08, py)
                    add_label(p.net, px - 5.08, py, 180)
        elif lib_id == "Device:Q_NPN_EBC":
            # Pin 1 (E) bot=(sx, sy+5.08), Pin 2 (B) left=(sx-5.08, sy), Pin 3 (C) top=(sx, sy-5.08)
            e_net, b_net, c_net = pad_by_num["1"], pad_by_num["2"], pad_by_num["3"]
            add_wire(sx, sy + 5.08, sx, sy + 7.62)
            add_pwr(e_net, sx, sy + 7.62) if e_net in ("+5V", "+5V_RLY", "+3V3", "GND") else add_label(e_net, sx, sy + 7.62, 270)
            add_wire(sx - 5.08, sy, sx - 10.16, sy)
            add_label(b_net, sx - 10.16, sy, 180)
            add_wire(sx, sy - 5.08, sx, sy - 7.62)
            add_label(c_net, sx, sy - 7.62, 90)
        elif lib_id == "Switch:SW_Push_4pin":
            # 1=(-5.08, -2.54), 2=(-5.08, +2.54), 3=(+5.08, -2.54), 4=(+5.08, +2.54) in world Y-down
            io_net, g_net = pad_by_num["1"], pad_by_num["3"]
            add_wire(sx - 5.08, sy - 2.54, sx - 7.62, sy - 2.54)
            add_wire(sx - 5.08, sy + 2.54, sx - 7.62, sy + 2.54)
            add_wire(sx - 7.62, sy - 2.54, sx - 7.62, sy + 2.54)
            add_wire(sx - 7.62, sy - 2.54, sx - 10.16, sy - 2.54)
            add_label(io_net, sx - 10.16, sy - 2.54, 180)
            add_wire(sx + 5.08, sy - 2.54, sx + 7.62, sy - 2.54)
            add_wire(sx + 5.08, sy + 2.54, sx + 7.62, sy + 2.54)
            add_wire(sx + 7.62, sy - 2.54, sx + 7.62, sy + 2.54)
            add_pwr(g_net, sx + 7.62, sy + 2.54)
        else:
            # 2-pin device (explicitly look up pin "1" top = sy-3.81 and pin "2" bot = sy+3.81!)
            for pin_num, py, wy, ang in (("1", sy - 3.81, sy - 6.35, 90), ("2", sy + 3.81, sy + 6.35, 270)):
                pnet = pad_by_num[pin_num]
                add_wire(sx, py, sx, wy)
                if pnet in ("+5V", "+5V_RLY", "+3V3", "GND"):
                    add_pwr(pnet, sx, wy)
                else:
                    add_label(pnet, sx, wy, ang)

    for idx, pnet in enumerate(("+5V", "+5V_RLY", "+3V3", "GND")):
        fx, fy = 190.50 + idx * 17.78, 226.06
        add_pwr(pnet, fx, fy)
        add_flag(fx, fy)

    lines.append(')')
    return "\n".join(lines) + "\n"


def write_bom(out_dir: Path, footprints: list[FootprintDef]) -> Path:
    mfg_dir = out_dir / "manufacturing"
    mfg_dir.mkdir(parents=True, exist_ok=True)
    bom_path = mfg_dir / "BOM_gateway_esp32s3.csv"
    with bom_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Designator", "Value", "Footprint", "Quantity", "Function_Notes"])
        for fp in footprints:
            if fp.ref.startswith("H"):
                continue
            writer.writerow([fp.ref, fp.value, fp.fp_name, 1, fp.desc])
    return bom_path


def generate_project(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    footprints, tracks, vias, nets = build_design()
    verify_geometry(footprints, tracks, vias)

    (out_dir / "gateway_esp32s3.kicad_pro").write_text(render_kicad_pro(), encoding="utf-8")
    (out_dir / "gateway_esp32s3.kicad_pcb").write_text(
        render_kicad_pcb(footprints, tracks, vias, nets), encoding="utf-8"
    )
    (out_dir / "gateway_esp32s3.kicad_sch").write_text(
        render_kicad_sch(footprints), encoding="utf-8"
    )
    bom_path = write_bom(out_dir, footprints)
    print(f"Generated KiCad project in: {out_dir}")
    print(f"  - Footprints: {len(footprints)}, Track segments: {len(tracks)}, Vias: {len(vias)}")
    print(f"  - BOM: {bom_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate KiCad project + BOM for Gateway ESP32-S3 N16R8.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output KiCad directory")
    args = parser.parse_args()
    generate_project(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
