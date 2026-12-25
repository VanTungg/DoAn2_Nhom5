"""
generate_pcb_c6.py
Nhom 5 - Do an 2: Sinh thiet ke mach in KiCad 8/9/10 day du (.kicad_pro, .kicad_sch,
.kicad_pcb) + BOM cho bo Node Cam bien ESP32-C6 (30-pin 2x15, 25.40mm, linh kien THT).

Chuc nang:
  - Ho tro du 5 cam bien: pH (chia ap 10k/10k + RC), Do duc (chia ap 10k/10k + RC),
    DS18B20 (tro keo 4.7k), Muc nuoc be chinh (xung GPIO 4), Muc nuoc bon du phong (xung GPIO 6).
  - Coi, tu loc nguon 5V/3.3V, LED bao nguon, domino cap nguon 5V, 4 lo bat vit M3.
  - Vung cam dong RF Antenna Keepout (X=50..82, Y=0.5..14.5) duoi anten ESP32-C6-WROOM-1.
  - Tich hop bo kiem tra khoang cach & lien thong noi bo truoc khi xuat file.

Cach dung:
  python tools/generate_pcb_c6.py
  python tools/generate_pcb_c6.py --out-dir C:\\Temp\\aqua_pcb_c6
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path

BOARD_W = 90.0
BOARD_H = 72.0
PITCH_254 = 2.54

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT_DIR / "pcb" / "node_sensor_esp32c6"


def uid(tag: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"nhom5-aqua-c6-{tag}"))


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


def make_header_1x15(
    ref: str,
    value: str,
    x: float,
    y: float,
    pins_net: list[str],
    pin_names: list[str],
    label_side: str,
    desc: str,
) -> FootprintDef:
    pads = []
    labels = []
    for i in range(15):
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
            labels.append((pin_names[i], 1.9, py, "left"))
        else:
            labels.append((pin_names[i], -1.9, py, "right"))
    h_bot = 14 * PITCH_254 + 1.3
    silk = [(-1.3, -1.3, 1.3, -1.3), (1.3, -1.3, 1.3, h_bot), (1.3, h_bot, -1.3, h_bot), (-1.3, h_bot, -1.3, -1.3)]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Connector_PinHeader_2.54mm:PinHeader_1x15_P2.54mm_Vertical",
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


def make_jst_xh_3p(
    ref: str,
    value: str,
    x: float,
    y: float,
    nets: list[str],
    pin_tags: list[str],
    title_label: str,
    desc: str,
    ref_y: float = 0.2,
    lbl_y: float = 3.2,
) -> FootprintDef:
    pads = []
    labels = []
    for i in range(3):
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
        labels.append((pin_tags[i], -3.6, py, "right"))
    silk = [(-2.45, -2.3, 2.85, -2.3), (2.85, -2.3, 2.85, 7.38), (2.85, 7.38, -2.45, 7.38), (-2.45, 7.38, -2.45, -2.3)]
    labels.append((title_label, 3.6, lbl_y, "left"))
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Connector_JST:JST_XH_B3B-XH-A_1x03_P2.54mm_Vertical",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(3.6, ref_y),
        ref_just="left",
        val_offset=(0.0, 8.3),
        hide_val=True,
        desc=desc,
    )


def make_screw_2p(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 2.8, 2.8, 1.4),
        PadDef("2", 5.08, 0.0, net2, "circle", 2.8, 2.8, 1.4),
    ]
    silk = [(-2.5, -3.6, 7.58, -3.6), (7.58, -3.6, 7.58, 3.6), (7.58, 3.6, -2.5, 3.6), (-2.5, 3.6, -2.5, -3.6)]
    labels = [("+5V", 0.0, -4.6, "center"), ("GND", 5.08, -4.6, "center")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(2.54, 4.7),
        val_offset=(2.54, 6.2),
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
        ref_off = (2.4, 1.7)
        val_off = (2.4, 3.4)
    else:
        silk = [(1.2, -1.3, 3.88, -1.3), (3.88, -1.3, 3.88, 1.3), (3.88, 1.3, 1.2, 1.3), (1.2, 1.3, 1.2, -1.3)]
        ref_off = (2.54, -2.1)
        val_off = (2.54, 2.1)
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
        desc=desc,
    )


def make_cap_elec(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 1.9, 1.9, 1.0),
        PadDef("2", 2.54, 0.0, net2, "circle", 1.9, 1.9, 1.0),
    ]
    labels = [("+", -2.9, -2.5, "center")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Capacitor_THT:CP_Radial_D6.3mm_P2.50mm",
        x=x,
        y=y,
        pads=pads,
        silk_circles=[(1.27, 0.0, 3.2)],
        pin_labels=labels,
        ref_offset=(1.27, -4.1),
        val_offset=(1.27, 4.1),
        desc=desc,
    )


def make_led_3mm(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 1.8, 1.8, 0.9),  # Anode
        PadDef("2", 2.54, 0.0, net2, "circle", 1.8, 1.8, 0.9),     # Cathode
    ]
    silk = [
        (-1.35, -1.45, 3.85, -1.45),
        (3.85, -1.45, 3.85, 1.45),
        (3.85, 1.45, -1.35, 1.45),
        (-1.35, 1.45, -1.35, -1.45),
        (4.15, -1.10, 4.15, 1.10),
    ]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="LED_THT:LED_D3.0mm",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=[("A", -2.0, 0.0, "right"), ("K", 4.7, 0.0, "left")],
        ref_offset=(1.27, -2.6),
        val_offset=(1.27, 2.6),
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
    j1_raw_nets = [
        "+3V3", "", "GPIO4_WL_PWR", "GPIO5_RES_ADC", "GPIO6_RES_PWR",
        "", "GPIO0_PH", "GPIO1_TURB", "", "", "", "GPIO2_WL_ADC",
        "GPIO3_DS18B20", "+5V", "GND",
    ]
    j1_names = [
        "3V3", "RST", "IO4", "IO5", "IO6", "IO7", "IO0", "IO1",
        "IO8", "IO10", "IO11", "IO2", "IO3", "5V", "GND",
    ]
    j3_raw_nets = ["GND", "", "", "", "", "", "", "", "", "", "", "GND", "", "", "GND"]
    j3_names = ["GND", "TX", "RX", "IO15", "IO23", "IO22", "IO21", "IO20", "IO19", "IO18", "IO9", "GND", "IO13", "IO12", "GND"]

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

    fp_j1 = make_header_1x15("J1", "ESP32-C6_J1_LEFT", 54.00, 16.00, j1_nets, j1_names, "right",
                             "Hang chan trai ESP32-C6 DevKit 30-pin (cach J3 25.40mm)")
    fp_j1.ref_offset = (0.0, 14 * PITCH_254 + 2.4)
    fp_j3 = make_header_1x15("J3", "ESP32-C6_J3_RIGHT", 79.40, 16.00, j3_nets, j3_names, "left",
                             "Hang chan phai ESP32-C6 DevKit 30-pin")
    fp_j3.ref_offset = (0.0, 14 * PITCH_254 + 2.4)

    footprints: list[FootprintDef] = [
        make_mounting_hole("H1", 4.5, 4.5),
        make_mounting_hole("H2", 85.5, 4.5),
        make_mounting_hole("H3", 4.5, 67.5),
        make_mounting_hole("H4", 85.5, 67.5),
        fp_j1,
        fp_j3,
        make_jst_xh_3p("J_WL_RES", "CB_BON_DP", 10.50, 13.50,
                       ["GPIO6_RES_PWR", "GPIO5_RES_ADC", "GND"], ["+", "S", "-"], "DP",
                       "Cam bien muc nuoc bon du phong (chan S=IO5, +=IO6)", ref_y=0.2, lbl_y=3.0),
        make_jst_xh_3p("J_PH", "CB_PH_4502C", 10.50, 24.50,
                       ["+5V", "PH_RAW", "GND"], ["5V", "Po", "-"], "pH",
                       "Module cam bien pH PH-4502C (nguon 5V, tin hieu Po)", ref_y=0.0, lbl_y=2.5),
        make_jst_xh_3p("J_TURB", "CB_DUC_TSW20M", 10.50, 35.50,
                       ["+5V", "TURB_RAW", "GND"], ["5V", "AO", "-"], "NTU",
                       "Cam bien do duc TSW-20M (nguon 5V, tin hieu AO)", ref_y=0.0, lbl_y=4.8),
        make_jst_xh_3p("J_WL_MAIN", "CB_NUOC_BE", 10.50, 46.50,
                       ["GPIO4_WL_PWR", "GPIO2_WL_ADC", "GND"], ["+", "S", "-"], "WL",
                       "Cam bien muc nuoc be chinh (chan S=IO2, +=IO4)", ref_y=1.2, lbl_y=3.8),
        make_jst_xh_3p("J_DS18B20", "DS18B20", 10.50, 57.50,
                       ["+3V3", "GPIO3_DS18B20", "GND"], ["3V", "DQ", "-"], "1W",
                       "Cam bien nhiet do nuoc DS18B20 (1-Wire GPIO3)", ref_y=1.2, lbl_y=4.2),
        make_screw_2p("J_PWR", "PWR_5V_IN", 22.00, 65.50, "+5V", "GND",
                      "Domino 5.08mm cap nguon 5V DC sach cho Node C6"),
        make_cap_ceramic("C5", "100nF", 41.92, 16.00, False, "GND", "+3V3",
                         "Tu loc cao tan nguon 3.3V cho ESP32-C6 & DS18B20"),
        make_resistor_axial_h("R1", "10k_1%", 19.00, 28.50, "PH_RAW", "GPIO0_PH",
                              "Cau chia ap pH nhanh tren (10kOhm 1%)", ref_below=False),
        make_resistor_axial_h("R2", "10k_1%", 19.00, 32.50, "GND", "GPIO0_PH",
                              "Cau chia ap pH nhanh duoi xuong GND (10kOhm 1%)", ref_below=True),
        make_cap_ceramic("C3", "100nF", 34.00, 28.50, True, "GPIO0_PH", "GND",
                         "Tu loc nhieu RC kenh ADC pH (GPIO0)"),
        make_resistor_axial_h("R3", "10k_1%", 19.00, 38.04, "TURB_RAW", "GPIO1_TURB",
                              "Cau chia ap Do duc nhanh tren (10kOhm 1%)", ref_below=False),
        make_resistor_axial_h("R4", "10k_1%", 19.00, 42.24, "GND", "GPIO1_TURB",
                              "Cau chia ap Do duc nhanh duoi xuong GND (10kOhm 1%)", ref_below=True),
        make_cap_ceramic("C4", "100nF", 34.00, 38.04, True, "GPIO1_TURB", "GND",
                         "Tu loc nhieu RC kenh ADC Do duc (GPIO1)"),
        make_resistor_axial_h("R5", "4.7k", 19.00, 55.50, "+3V3", "GPIO3_DS18B20",
                              "Dien tro keo len 3.3V cho bus 1-Wire DS18B20"),
        make_cap_elec("C1", "100uF_16V", 34.50, 65.00, "+5V", "GND",
                      "Tu hoa loc nguon 5V dau vao"),
        make_cap_ceramic("C2", "100nF", 42.50, 65.00, False, "+5V", "GND",
                         "Tu gom loc cao tan nguon 5V"),
        make_resistor_axial_h("R6", "1k", 42.50, 59.50, "+5V", "LED_A",
                              "Dien tro han dong LED bao nguon 5V"),
        make_led_3mm("LED1", "GREEN_3MM", 56.50, 59.50, "LED_A", "GND",
                     "LED xanh bao trang thai nguon 5V Node ESP32-C6"),
    ]

    nets_ordered = [
        "GND", "+5V", "+3V3",
        "PH_RAW", "GPIO0_PH", "TURB_RAW", "GPIO1_TURB",
        "GPIO2_WL_ADC", "GPIO3_DS18B20", "GPIO4_WL_PWR",
        "GPIO5_RES_ADC", "GPIO6_RES_PWR", "LED_A",
    ] + nc_nets

    W_SIG = 0.30
    W_PWR = 0.60

    tracks: list[TrackSeg] = [
        # --- GPIO6_RES_PWR: F.Cu (10.50, 13.50)->(18.00, 13.50), via -> B.Cu (18.00,13.50)->(27.50,23.00)->(27.50,26.16), via -> F.Cu -> J1.5 (54.00, 26.16) ---
        TrackSeg(10.50, 13.50, 18.00, 13.50, W_SIG, "F.Cu", "GPIO6_RES_PWR"),
        TrackSeg(18.00, 13.50, 27.50, 23.00, W_SIG, "B.Cu", "GPIO6_RES_PWR"),
        TrackSeg(27.50, 23.00, 27.50, 26.16, W_SIG, "B.Cu", "GPIO6_RES_PWR"),
        TrackSeg(27.50, 26.16, 54.00, 26.16, W_SIG, "F.Cu", "GPIO6_RES_PWR"),

        # --- GPIO5_RES_ADC (F.Cu): J_WL_RES.2 (10.50, 16.04) -> J1.4 (54.00, 23.62) ---
        TrackSeg(10.50, 16.04, 21.00, 16.04, W_SIG, "F.Cu", "GPIO5_RES_ADC"),
        TrackSeg(21.00, 16.04, 28.58, 23.62, W_SIG, "F.Cu", "GPIO5_RES_ADC"),
        TrackSeg(28.58, 23.62, 54.00, 23.62, W_SIG, "F.Cu", "GPIO5_RES_ADC"),

        # --- PH_RAW (F.Cu): J_PH.2 (10.50, 27.04) -> R1.1 (19.00, 28.50) ---
        TrackSeg(10.50, 27.04, 17.54, 27.04, W_SIG, "F.Cu", "PH_RAW"),
        TrackSeg(17.54, 27.04, 19.00, 28.50, W_SIG, "F.Cu", "PH_RAW"),

        # --- GPIO0_PH (F.Cu): R1.2 (29.16, 28.50) / R2.2 (29.16, 32.50) / C3.1 (34.00, 28.50) -> J1.7 (54.00, 31.24) ---
        TrackSeg(29.16, 28.50, 29.16, 32.50, W_SIG, "F.Cu", "GPIO0_PH"),
        TrackSeg(29.16, 28.50, 34.00, 28.50, W_SIG, "F.Cu", "GPIO0_PH"),
        TrackSeg(34.00, 28.50, 49.80, 28.50, W_SIG, "F.Cu", "GPIO0_PH"),
        TrackSeg(49.80, 28.50, 52.54, 31.24, W_SIG, "F.Cu", "GPIO0_PH"),
        TrackSeg(52.54, 31.24, 54.00, 31.24, W_SIG, "F.Cu", "GPIO0_PH"),

        # --- TURB_RAW (F.Cu): J_TURB.2 (10.50, 38.04) -> R3.1 (19.00, 38.04) ---
        TrackSeg(10.50, 38.04, 19.00, 38.04, W_SIG, "F.Cu", "TURB_RAW"),

        # --- GPIO1_TURB (F.Cu): R3.2 (29.16, 38.04) / R4.2 (29.16, 42.24) / C4.1 (34.00, 38.04) -> J1.8 (54.00, 33.78) ---
        TrackSeg(29.16, 38.04, 29.16, 42.24, W_SIG, "F.Cu", "GPIO1_TURB"),
        TrackSeg(29.16, 38.04, 34.00, 38.04, W_SIG, "F.Cu", "GPIO1_TURB"),
        TrackSeg(34.00, 38.04, 49.74, 38.04, W_SIG, "F.Cu", "GPIO1_TURB"),
        TrackSeg(49.74, 38.04, 54.00, 33.78, W_SIG, "F.Cu", "GPIO1_TURB"),

        # --- GPIO2_WL_ADC (F.Cu): J_WL_MAIN.2 (10.50, 49.04) -> J1.12 (54.00, 43.94) ---
        TrackSeg(10.50, 49.04, 32.50, 49.04, W_SIG, "F.Cu", "GPIO2_WL_ADC"),
        TrackSeg(32.50, 49.04, 37.60, 43.94, W_SIG, "F.Cu", "GPIO2_WL_ADC"),
        TrackSeg(37.60, 43.94, 54.00, 43.94, W_SIG, "F.Cu", "GPIO2_WL_ADC"),

        # --- GPIO4_WL_PWR: F.Cu (10.50,46.50)->(29.50,46.50), B.Cu ->(37.00,46.50)->(37.00,21.08)->(42.00,21.08), F.Cu -> J1.3 (54.00, 21.08) ---
        TrackSeg(10.50, 46.50, 29.50, 46.50, W_SIG, "F.Cu", "GPIO4_WL_PWR"),
        TrackSeg(29.50, 46.50, 37.00, 46.50, W_SIG, "B.Cu", "GPIO4_WL_PWR"),
        TrackSeg(37.00, 46.50, 37.00, 21.08, W_SIG, "B.Cu", "GPIO4_WL_PWR"),
        TrackSeg(37.00, 21.08, 42.00, 21.08, W_SIG, "B.Cu", "GPIO4_WL_PWR"),
        TrackSeg(42.00, 21.08, 54.00, 21.08, W_SIG, "F.Cu", "GPIO4_WL_PWR"),

        # --- GPIO3_DS18B20 (F.Cu): J_DS18B20.2 (10.50, 60.04) -> R5.2 (29.16, 55.50) -> J1.13 (54.00, 46.48) ---
        TrackSeg(10.50, 60.04, 24.62, 60.04, W_SIG, "F.Cu", "GPIO3_DS18B20"),
        TrackSeg(24.62, 60.04, 29.16, 55.50, W_SIG, "F.Cu", "GPIO3_DS18B20"),
        TrackSeg(29.16, 55.50, 35.50, 55.50, W_SIG, "F.Cu", "GPIO3_DS18B20"),
        TrackSeg(35.50, 55.50, 44.52, 46.48, W_SIG, "F.Cu", "GPIO3_DS18B20"),
        TrackSeg(44.52, 46.48, 54.00, 46.48, W_SIG, "F.Cu", "GPIO3_DS18B20"),

        # --- +3V3 (0.60mm): J1.1 (54.00, 16.00) -> C5.2 (47.00, 16.00), B.Cu -> (47.00, 52.50) -> (22.00, 52.50) -> R5.1 (19.00, 55.50), F.Cu -> J_DS18B20.1 (10.50, 57.50) ---
        TrackSeg(54.00, 16.00, 47.00, 16.00, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(47.00, 16.00, 47.00, 52.50, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(47.00, 52.50, 22.00, 52.50, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(22.00, 52.50, 19.00, 55.50, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(19.00, 55.50, 12.50, 55.50, W_PWR, "F.Cu", "+3V3"),
        TrackSeg(12.50, 55.50, 10.50, 57.50, W_PWR, "F.Cu", "+3V3"),

        # --- +5V (0.60mm): J1.14 -> R6.1 -> C2.1 -> C1.1 -> J_PWR.1 (F.Cu), and B.Cu trunk to J_TURB.1 & J_PH.1 ---
        TrackSeg(54.00, 49.02, 50.00, 49.02, W_PWR, "F.Cu", "+5V"),
        TrackSeg(50.00, 49.02, 50.00, 52.00, W_PWR, "F.Cu", "+5V"),
        TrackSeg(50.00, 52.00, 42.50, 59.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(42.50, 59.50, 42.50, 65.00, W_PWR, "F.Cu", "+5V"),
        TrackSeg(42.50, 65.00, 42.50, 62.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(42.50, 62.50, 34.50, 62.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(34.50, 62.50, 34.50, 65.00, W_PWR, "F.Cu", "+5V"),
        TrackSeg(34.50, 65.00, 34.50, 68.80, W_PWR, "F.Cu", "+5V"),
        TrackSeg(34.50, 68.80, 25.30, 68.80, W_PWR, "F.Cu", "+5V"),
        TrackSeg(25.30, 68.80, 22.00, 65.50, W_PWR, "F.Cu", "+5V"),
        TrackSeg(22.00, 65.50, 15.20, 65.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(15.20, 65.50, 15.20, 35.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(15.20, 35.50, 10.50, 35.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(15.20, 35.50, 15.20, 24.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(15.20, 24.50, 10.50, 24.50, W_PWR, "B.Cu", "+5V"),

        # --- LED_A (F.Cu): R6.2 (52.66, 59.50) -> LED1.1 (56.50, 59.50) ---
        TrackSeg(52.66, 59.50, 56.50, 59.50, W_SIG, "F.Cu", "LED_A"),

        # --- Direct GND backbone traces on F.Cu/B.Cu supplementing B.Cu copper pour ---
        TrackSeg(54.00, 51.56, 79.40, 51.56, W_PWR, "F.Cu", "GND"),
        TrackSeg(79.40, 16.00, 83.00, 16.00, W_PWR, "F.Cu", "GND"),
        TrackSeg(83.00, 16.00, 83.00, 51.56, W_PWR, "F.Cu", "GND"),
        TrackSeg(83.00, 43.94, 79.40, 43.94, W_PWR, "F.Cu", "GND"),
        TrackSeg(83.00, 51.56, 79.40, 51.56, W_PWR, "F.Cu", "GND"),
    ]

    vias: list[ViaDef] = [
        ViaDef(18.00, 13.50, "GPIO6_RES_PWR"),
        ViaDef(27.50, 26.16, "GPIO6_RES_PWR"),
        ViaDef(29.50, 46.50, "GPIO4_WL_PWR"),
        ViaDef(42.00, 21.08, "GPIO4_WL_PWR"),
    ]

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
        if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
            return True
        return False

    if intersect(a.x1, a.y1, a.x2, a.y2, b.x1, b.y1, b.x2, b.y2):
        return 0.0
    return min(
        _point_to_seg_dist(a.x1, a.y1, b.x1, b.y1, b.x2, b.y2),
        _point_to_seg_dist(a.x2, a.y2, b.x1, b.y1, b.x2, b.y2),
        _point_to_seg_dist(b.x1, b.y1, a.x1, a.y1, a.x2, a.y2),
        _point_to_seg_dist(b.x2, b.y2, a.x1, a.y1, a.x2, a.y2),
    )


def verify_geometry(footprints: list[FootprintDef], tracks: list[TrackSeg], vias: list[ViaDef]) -> None:
    # 1. Collect absolute pads
    abs_pads: list[tuple[str, float, float, float, str, bool]] = []
    for fp in footprints:
        for p in fp.pads:
            rx, ry = rot_pt(p.x, p.y, fp.rot)
            abs_pads.append((f"{fp.ref}.{p.num}", fp.x + rx, fp.y + ry, max(p.sx, p.sy) / 2.0, p.net, p.npth))

    # Check different-net track-track clearances
    for i in range(len(tracks)):
        for j in range(i + 1, len(tracks)):
            a, b = tracks[i], tracks[j]
            if a.layer != b.layer or a.net == b.net:
                continue
            d = _seg_to_seg_dist(a, b) - (a.width + b.width) / 2.0
            if d < 0.25:
                raise AssertionError(f"Track clearance {d:.3f}mm < 0.25mm: {a} vs {b}")

    # Check track-pad and via-pad clearances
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

    # Check connectivity for all multi-pad non-GND nets
    net_counts: dict[str, int] = {}
    for p in abs_pads:
        if p[4] and p[4] != "GND":
            net_counts[p[4]] = net_counts.get(p[4], 0) + 1
    nets = {n for n, cnt in net_counts.items() if cnt > 1}
    for net in sorted(nets):
        pts: list[tuple[float, float]] = [(p[1], p[2]) for p in abs_pads if p[4] == net]
        segs = [s for s in tracks if s.net == net]
        adj: dict[int, set[int]] = {i: set() for i in range(len(pts))}
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                for s in segs:
                    # Both points connected to segment or bridged via endpoints
                    pass
        # Build graph of segment endpoints + pads + vias using spatial snap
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
        # Connect each segment's own two endpoints
        base = sum(1 for p in abs_pads if p[4] == net) + sum(1 for v in vias if v.net == net)
        for k in range(len(segs)):
            u, w = base + 2 * k, base + 2 * k + 1
            n_adj[u].add(w)
            n_adj[w].add(u)
        # BFS from node 0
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
        "meta": {"filename": "node_sensor_esp32c6.kicad_pro", "version": 1},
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
        '  (generator "generate_pcb_c6")',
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

    # Edge.Cuts + Board Silkscreen Labels + RF Keepout graphic box
    lines.append(
        f'  (gr_rect (start 0 0) (end {BOARD_W:.2f} {BOARD_H:.2f}) '
        f'(stroke (width 0.15) (type solid)) (fill none) (layer "Edge.Cuts") (uuid "{uid("edge")}"))'
    )
    lines.append(
        f'  (gr_text "NHOM 5 - NODE ESP32-C6" (at 28.0 5.0 0) (layer "F.SilkS") '
        f'(effects (font (size 1.05 1.05) (thickness 0.18))) (uuid "{uid("title")}"))'
    )
    lines.append(
        f'  (gr_text "5 CAM BIEN -> ESP-NOW" (at 28.0 7.6 0) (layer "F.SilkS") '
        f'(effects (font (size 0.90 0.90) (thickness 0.15))) (uuid "{uid("subtitle")}"))'
    )
    lines.append(
        f'  (gr_rect (start 50.5 0.8) (end 81.5 13.8) (stroke (width 0.15) (type dash)) '
        f'(fill none) (layer "F.SilkS") (uuid "{uid("rfbox")}"))'
    )
    lines.append(
        f'  (gr_text "RF ANTENNA KEEPOUT" (at 66.0 7.3 0) (layer "F.SilkS") '
        f'(effects (font (size 0.95 0.95) (thickness 0.16))) (uuid "{uid("rftxt")}"))'
    )

    for fp in footprints:
        lines.append(f'  (footprint "{fp.fp_name}" (layer "F.Cu") (at {fp.x:.3f} {fp.y:.3f} {fp.rot:.1f}) (uuid "{uid("fp-" + fp.ref)}")')
        if fp.ref.startswith("H"):
            lines.append('    (attr board_only exclude_from_bom)')
        rj_clause = f' (justify {fp.ref_just})' if fp.ref_just != "center" else ''
        lines.append(f'    (property "Reference" "{fp.ref}" (at {fp.ref_offset[0]:.3f} {fp.ref_offset[1]:.3f} 0) (layer "F.SilkS") (uuid "{uid("ref-" + fp.ref)}") (effects (font (size 0.95 0.95) (thickness 0.15)){rj_clause}))')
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

    # Keepout zone under ESP32-C6 RF Antenna
    lines.extend([
        '  (zone',
        '    (net 0)',
        '    (net_name "")',
        '    (layers "F.Cu" "B.Cu")',
        f'    (uuid "{uid("rf-keepout")}")',
        '    (hatch edge 0.5)',
        '    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints not_allowed))',
        '    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))',
        '    (polygon (pts (xy 50.0 0.5) (xy 82.0 0.5) (xy 82.0 14.5) (xy 50.0 14.5)))',
        '  )',
    ])

    # B.Cu GND Plane (L-shaped, excluding RF Antenna Keepout at X=49.5..89.5, Y=0.5..14.7)
    lines.extend([
        '  (zone',
        f'    (net {net_map["GND"]})',
        '    (net_name "GND")',
        '    (layer "B.Cu")',
        f'    (uuid "{uid("gnd-zone")}")',
        '    (hatch edge 0.5)',
        '    (connect_pads (clearance 0.30))',
        '    (min_thickness 0.25)',
        '    (filled_areas_thickness no)',
        '    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.40))',
        '    (polygon (pts (xy 0.6 0.6) (xy 49.5 0.6) (xy 49.5 14.7) (xy 89.4 14.7) (xy 89.4 71.4) (xy 0.6 71.4)))',
        '  )',
    ])

    lines.append(')')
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
        return [
            f'    (symbol "{name}" (pin_numbers (hide yes)) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
            f'      (property "Reference" "{ref_pfx}" (at 2.032 0 90) (effects (font (size 1.27 1.27))))',
            f'      (property "Value" "{name.split(":")[-1]}" (at -2.032 0 90) (effects (font (size 1.27 1.27))))',
            '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'      (symbol "{name.split(":")[-1]}_0_1"',
            '        (rectangle (start -1.016 -2.54) (end 1.016 2.54) (stroke (width 0.254) (type default)) (fill (type none)))',
            '      )',
            f'      (symbol "{name.split(":")[-1]}_1_1"',
            '        (pin passive line (at 0 3.81 270) (length 1.27) (name "~" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
            '        (pin passive line (at 0 -3.81 90) (length 1.27) (name "~" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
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
            f'        (pin power_in line (at 0 0 90) (length 0) (name "~" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
            '      )',
            '    )',
        ]

    lines = [
        '(kicad_sch',
        '  (version 20231120)',
        '  (generator "generate_pcb_c6")',
        '  (generator_version "10.0")',
        f'  (uuid "{uid("sch-root")}")',
        '  (paper "A3")',
        '  (title_block',
        '    (title "Node Cam Bien ESP32-C6 (Do an 2 - Nhom 5)")',
        '    (date "2026-12-18")',
        '    (rev "1.0")',
        '  )',
        '  (lib_symbols',
    ]
    lines.extend(lib_conn(15))
    lines.extend(lib_conn(3))
    lines.extend(lib_conn(2))
    lines.extend(lib_two_pin("Device:R", "R"))
    lines.extend(lib_two_pin("Device:C", "C"))
    lines.extend(lib_two_pin("Device:C_Polarized", "C"))
    lines.extend(lib_two_pin("Device:LED", "LED"))
    lines.extend([
        '    (symbol "Mechanical:MountingHole" (pin_names (offset 0)) (exclude_from_sim no) (in_bom no) (on_board yes)',
        '      (property "Reference" "H" (at 0 2.54 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "M3" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (symbol "MountingHole_0_1" (circle (center 0 0) (radius 1.27) (stroke (width 0.254) (type default)) (fill (type none))))',
        '    )',
    ])
    for pn in ("+5V", "+3V3", "GND"):
        lines.extend(lib_power(pn))
    lines.extend([
        '    (symbol "power:PWR_FLAG" (power) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
        '      (property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (symbol "PWR_FLAG_0_1" (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none))))',
        '      (symbol "PWR_FLAG_1_1" (pin power_out line (at 0 0 90) (length 0) (name "~" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0))))) )',
        '    )',
    ])
    lines.append('  )')

    lib_id_map = {
        "J1": "Conn:Conn_01x15",
        "J3": "Conn:Conn_01x15",
        "J_WL_RES": "Conn:Conn_01x03",
        "J_PH": "Conn:Conn_01x03",
        "J_TURB": "Conn:Conn_01x03",
        "J_WL_MAIN": "Conn:Conn_01x03",
        "J_DS18B20": "Conn:Conn_01x03",
        "J_PWR": "Conn:Conn_01x02",
        "R1": "Device:R", "R2": "Device:R", "R3": "Device:R",
        "R4": "Device:R", "R5": "Device:R", "R6": "Device:R",
        "C1": "Device:C_Polarized",
        "C2": "Device:C", "C3": "Device:C", "C4": "Device:C", "C5": "Device:C",
        "LED1": "Device:LED",
        "H1": "Mechanical:MountingHole", "H2": "Mechanical:MountingHole",
        "H3": "Mechanical:MountingHole", "H4": "Mechanical:MountingHole",
    }

    sch_pos: dict[str, tuple[float, float]] = {
        "H1": (30.48, 25.40), "H2": (50.80, 25.40), "H3": (71.12, 25.40), "H4": (91.44, 25.40),
        "J_WL_RES": (48.26, 63.50),
        "J_PH": (48.26, 93.98),
        "J_TURB": (48.26, 129.54),
        "J_WL_MAIN": (48.26, 165.10),
        "J_DS18B20": (48.26, 195.58),
        "J_PWR": (48.26, 231.14),
        "C1": (83.82, 236.22),
        "C2": (99.06, 236.22),
        "R6": (116.84, 226.06),
        "LED1": (116.84, 241.30),
        "R1": (93.98, 99.06),
        "R2": (114.30, 109.22),
        "C3": (129.54, 109.22),
        "R3": (93.98, 134.62),
        "R4": (114.30, 144.78),
        "C4": (129.54, 144.78),
        "R5": (93.98, 193.04),
        "C5": (193.04, 71.12),
        "J1": (236.22, 66.04),
        "J3": (294.64, 66.04),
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
            f'    (instances (project "node_sensor_esp32c6" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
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
            f'    (instances (project "node_sensor_esp32c6" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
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

    # Note: In KiCad .kicad_sch, Y-axis points DOWN, while pin coords in lib_symbols have Y pointing UP!
    # So a symbol pin at local (lx, ly) placed at (sx, sy) is at world (sx + lx, sy - ly).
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
        lines.append(f'    (instances (project "node_sensor_esp32c6" (path "/{uid("sch-root")}" (reference "{fp.ref}") (unit 1))))')
        lines.append('  )')

        if fp.ref.startswith("H"):
            continue
        if lib_id.startswith("Conn:"):
            for i, p in enumerate(fp.pads):
                px = sx - 3.81
                py = sy + i * 2.54
                if not p.net or p.net.startswith("unconnected-("):
                    add_nc(px, py)
                elif p.net in ("+5V", "+3V3", "GND"):
                    add_wire(px, py, px - 5.08, py)
                    add_pwr(p.net, px - 5.08, py)
                else:
                    add_wire(px, py, px - 5.08, py)
                    add_label(p.net, px - 5.08, py, 180)
        else:
            # 2-pin passive (pin 1 top = (sx, sy - 3.81), pin 2 bot = (sx, sy + 3.81))
            for idx, p in enumerate(fp.pads):
                px = sx
                py = sy - 3.81 if idx == 0 else sy + 3.81
                wy = py - 2.54 if idx == 0 else py + 2.54
                add_wire(px, py, px, wy)
                if p.net in ("+5V", "+3V3", "GND"):
                    add_pwr(p.net, px, wy)
                else:
                    add_label(p.net, px, wy, 90 if idx == 0 else 270)

    # Power flags on +5V, +3V3, GND so KiCad ERC passes cleanly
    for idx, pnet in enumerate(("+5V", "+3V3", "GND")):
        fx, fy = 152.40 + idx * 17.78, 226.06
        add_pwr(pnet, fx, fy)
        add_flag(fx, fy)

    lines.append(')')
    return "\n".join(lines) + "\n"


def write_bom(out_dir: Path, footprints: list[FootprintDef]) -> Path:
    mfg_dir = out_dir / "manufacturing"
    mfg_dir.mkdir(parents=True, exist_ok=True)
    bom_path = mfg_dir / "BOM_node_sensor_esp32c6.csv"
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

    (out_dir / "node_sensor_esp32c6.kicad_pro").write_text(render_kicad_pro(), encoding="utf-8")
    (out_dir / "node_sensor_esp32c6.kicad_pcb").write_text(
        render_kicad_pcb(footprints, tracks, vias, nets), encoding="utf-8"
    )
    (out_dir / "node_sensor_esp32c6.kicad_sch").write_text(
        render_kicad_sch(footprints), encoding="utf-8"
    )
    bom_path = write_bom(out_dir, footprints)
    print(f"Generated KiCad project in: {out_dir}")
    print(f"  - Footprints: {len(footprints)}, Track segments: {len(tracks)}, Vias: {len(vias)}")
    print(f"  - BOM: {bom_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate KiCad project + BOM for Node Sensor ESP32-C6.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output KiCad directory")
    args = parser.parse_args()
    generate_project(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
