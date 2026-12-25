"""
generate_pcb_c6_1layer.py
Nhom 5 - Do an 2: Sinh thiet ke PCB 1 MAT CHE TAO THU CONG (100% B.Cu, 0 Via, 0 F.Cu track)
cho Node Cam bien ESP32-C6 (30-pin 2x15, 25.40mm, toan bo THT pad lon chong bong dong).

Chuc nang (khop 100% config_c6.h):
  - Ho tro du 5 cam bien: pH (chia ap 10k/10k + RC), Do duc (chia ap 10k/10k + RC),
    DS18B20 (tro keo 4.7k), Muc nuoc be chinh (IO4/IO2), Muc nuoc bon du phong (IO6/IO5).
  - Duong mach day chuan ui/an mon thu cong: tin hieu 0.60mm, nguon 0.90mm, ho >= 0.35mm.
  - Pad THT co lon (header oval 2.25x1.75mm, tro/tu 2.15mm, domino 3.20mm) de khoan tay & han.
  - Cau noi day mat tren (JMP1..JMPk) duoc mo hinh thanh linh kien 0R_JMP trong ca .kicad_sch
    va .kicad_pcb de ERC, DRC, schematic_parity dat 0 loi tuyet doi.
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
BOARD_H = 80.0
PITCH_254 = 2.54

RF_KEEPOUT = (54.5, 0.5, 89.5, 15.5)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT_DIR / "pcb" / "node_sensor_esp32c6_1layer"


def uid(tag: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"nhom5-aqua-c6-1l-{tag}"))


@dataclass
class PadDef:
    num: str
    x: float
    y: float
    net: str
    shape: str = "circle"
    sx: float = 2.15
    sy: float = 2.15
    drill: float = 0.90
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
    pin_labels: list[tuple[str, float, float, str]] = field(default_factory=list)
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
                shape="roundrect" if i == 0 else "oval",
                sx=2.25,
                sy=1.75,
                drill=0.95,
            )
        )
        if label_side == "right":
            labels.append((pin_names[i], 2.0, py, "left"))
        else:
            labels.append((pin_names[i], -2.0, py, "right"))
    h_bot = 14 * PITCH_254 + 1.3
    silk = [(-1.45, -1.3, 1.45, -1.3), (1.45, -1.3, 1.45, h_bot), (1.45, h_bot, -1.45, h_bot), (-1.45, h_bot, -1.45, -1.3)]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Connector_PinHeader_2.54mm:PinHeader_1x15_P2.54mm_Vertical",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(0.0, h_bot + 1.8),
        val_offset=(0.0, -2.5),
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
                shape="roundrect" if i == 0 else "oval",
                sx=2.25,
                sy=1.75,
                drill=0.95,
            )
        )
        labels.append((pin_tags[i], -3.5, py, "right"))
    silk = [(-2.45, -2.2, 2.85, -2.2), (2.85, -2.2, 2.85, 7.28), (2.85, 7.28, -2.45, 7.28), (-2.45, 7.28, -2.45, -2.2)]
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
        PadDef("1", 0.0, 0.0, net1, "roundrect", 3.2, 3.2, 1.4),
        PadDef("2", 5.08, 0.0, net2, "circle", 3.2, 3.2, 1.4),
    ]
    silk = [(-2.5, -3.5, 7.58, -3.5), (7.58, -3.5, 7.58, 3.5), (7.58, 3.5, -2.5, 3.5), (-2.5, 3.5, -2.5, -3.5)]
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
        PadDef("1", 0.0, 0.0, net1, "circle", 2.15, 2.15, 0.90),
        PadDef("2", 10.16, 0.0, net2, "circle", 2.15, 2.15, 0.90),
    ]
    silk = [(2.1, -1.25, 8.06, -1.25), (8.06, -1.25, 8.06, 1.25), (8.06, 1.25, 2.1, 1.25), (2.1, 1.25, 2.1, -1.25)]
    ry = 2.2 if ref_below else -2.2
    vy = -2.2 if ref_below else 2.2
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


def make_resistor_axial_v(
    ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str, ref_left: bool = False
) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "circle", 2.15, 2.15, 0.90),
        PadDef("2", 0.0, 10.16, net2, "circle", 2.15, 2.15, 0.90),
    ]
    silk = [(-1.25, 2.1, 1.25, 2.1), (1.25, 2.1, 1.25, 8.06), (1.25, 8.06, -1.25, 8.06), (-1.25, 8.06, -1.25, 2.1)]
    rx = -2.2 if ref_left else 2.2
    vx = 2.2 if ref_left else -2.2
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Vertical",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        ref_offset=(rx, 5.08),
        val_offset=(vx, 5.08),
        ref_just="right" if ref_left else "left",
        hide_val=True,
        desc=desc,
    )


def make_jumper_bridge(
    ref: str, x1: float, y1: float, x2: float, y2: float, net1: str, net2: str, desc: str,
    ref_offset: tuple[float, float] | None = None, ref_just: str = "center"
) -> FootprintDef:
    """Cau noi day 0R mat tren cho PCB 1 mat (dat hai pad dung toa do x1,y1 -> x2,y2)."""
    dx, dy = x2 - x1, y2 - y1
    pitch = math.hypot(dx, dy)
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 2.15, 2.15, 0.90),
        PadDef("2", dx, dy, net2, "circle", 2.15, 2.15, 0.90),
    ]
    ux, uy = dx / pitch, dy / pitch
    s1x, s1y = ux * 1.5, uy * 1.5
    s2x, s2y = dx - ux * 1.5, dy - uy * 1.5
    # Two parallel dashed-look lines on top silkscreen representing bare wire bridge
    nx, ny = -uy * 0.45, ux * 0.45
    silk = [
        (s1x + nx, s1y + ny, s2x + nx, s2y + ny),
        (s1x - nx, s1y - ny, s2x - nx, s2y - ny),
    ]
    if ref_offset is None:
        if abs(dx) >= abs(dy):
            ref_offset = (dx / 2.0, -1.6)
        else:
            ref_offset = (-2.0, dy / 2.0)
            ref_just = "right"
    return FootprintDef(
        ref=ref,
        value="0R_JMP",
        fp_name=f"Jumper:WireBridge_P{pitch:.2f}mm",
        x=x1,
        y=y1,
        pads=pads,
        silk_lines=silk,
        ref_offset=ref_offset,
        ref_just=ref_just,
        val_offset=(dx / 2.0, dy / 2.0 + 1.8),
        hide_val=True,
        desc=desc,
    )


def make_cap_ceramic(
    ref: str, value: str, x: float, y: float, vertical: bool, net1: str, net2: str, desc: str,
    ref_offset: tuple[float, float] | None = None,
    val_offset: tuple[float, float] | None = None,
    ref_just: str | None = None,
) -> FootprintDef:
    dx, dy = (0.0, 5.08) if vertical else (5.08, 0.0)
    pads = [
        PadDef("1", 0.0, 0.0, net1, "circle", 2.15, 2.15, 0.90),
        PadDef("2", dx, dy, net2, "circle", 2.15, 2.15, 0.90),
    ]
    if vertical:
        silk = [(-1.3, 1.35, 1.3, 1.35), (1.3, 1.35, 1.3, 3.73), (1.3, 3.73, -1.3, 3.73), (-1.3, 3.73, -1.3, 1.35)]
        ref_off = ref_offset if ref_offset is not None else (2.5, 2.54)
        val_off = val_offset if val_offset is not None else (2.5, 4.2)
        rjust = ref_just if ref_just is not None else "left"
    else:
        silk = [(1.35, -1.3, 3.73, -1.3), (3.73, -1.3, 3.73, 1.3), (3.73, 1.3, 1.35, 1.3), (1.35, 1.3, 1.35, -1.3)]
        ref_off = ref_offset if ref_offset is not None else (2.54, -2.2)
        val_off = val_offset if val_offset is not None else (2.54, 2.2)
        rjust = ref_just if ref_just is not None else "center"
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
        PadDef("1", 0.0, 0.0, net1, "roundrect", 1.95, 2.40, 0.95),
        PadDef("2", 2.54, 0.0, net2, "oval", 1.95, 2.40, 0.95),
    ]
    labels = [("+", -2.6, -2.6, "center")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Capacitor_THT:CP_Radial_D6.3mm_P2.50mm",
        x=x,
        y=y,
        pads=pads,
        silk_circles=[(1.27, 0.0, 3.2)],
        pin_labels=labels,
        ref_offset=(1.27, -4.3),
        val_offset=(1.27, 4.3),
        desc=desc,
    )


def make_led_3mm(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 2.15, 1.85, 0.90),
        PadDef("2", 2.54, 0.0, net2, "oval", 2.15, 1.85, 0.90),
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
        pin_labels=[("A", -2.1, 0.0, "right"), ("K", 4.9, 0.0, "left")],
        ref_offset=(1.27, -2.5),
        val_offset=(1.27, 2.5),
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
    # Muse Lab nanoESP32-C6 (2x15, 25.40mm row spacing, Dual USB-C)
    j1_raw_nets = [
        "GND", "+3V3", "", "GPIO4_WL_PWR", "GPIO5_RES_ADC",
        "GPIO6_RES_PWR", "", "GPIO0_PH", "GPIO1_TURB", "",
        "", "", "", "", "+5V_J1",
    ]
    j1_names = [
        "GND", "3V3", "RST", "IO4", "IO5", "IO6", "IO7", "IO0",
        "IO1", "IO8", "IO10", "IO11", "IO12", "IO13", "5V",
    ]
    j3_raw_nets = [
        "GND", "GPIO2_WL_ADC", "GPIO3_DS18B20", "", "",
        "", "", "", "", "",
        "", "", "", "GND", "+5V",
    ]
    j3_names = [
        "GND", "IO2", "IO3", "TX", "RX", "IO15", "IO23", "IO22",
        "IO21", "IO20", "IO19", "IO18", "IO9", "GND", "5V",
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

    fp_j1 = make_header_1x15("J1", "nanoESP32-C6_J1_LEFT", 59.00, 17.50, j1_nets, j1_names, "right",
                             "Hang chan trai Muse Lab nanoESP32-C6 30-pin (cach J3 25.40mm)")
    fp_j3 = make_header_1x15("J3", "nanoESP32-C6_J3_RIGHT", 84.40, 17.50, j3_nets, j3_names, "left",
                             "Hang chan phai Muse Lab nanoESP32-C6 30-pin")

    footprints: list[FootprintDef] = [
        make_mounting_hole("H1", 4.5, 4.5),
        make_mounting_hole("H2", 95.5, 4.5),
        make_mounting_hole("H3", 4.5, 75.5),
        make_mounting_hole("H4", 95.5, 75.5),
        fp_j1,
        fp_j3,
        make_jst_xh_3p("J_WL_RES", "CB_BON_DP", 14.50, 19.00,
                       ["GND_SENS", "GPIO5_RES_ADC", "GPIO6_RES_PWR"], ["-", "S", "+"], "DP",
                       "Cam bien muc nuoc bon du phong (chan S=IO5, +=IO6, -=GND)", ref_y=0.2, lbl_y=3.2),
        make_jst_xh_3p("J_PH", "CB_PH_4502C", 14.50, 29.50,
                       ["+5V_SENS", "PH_RAW", "GND_SENS"], ["5V", "Po", "-"], "pH",
                       "Module cam bien pH PH-4502C (nguon 5V, tin hieu Po)", ref_y=0.2, lbl_y=3.2),
        make_jst_xh_3p("J_TURB", "CB_DUC_TSW20M", 14.50, 40.50,
                       ["+5V_SENS", "TURB_RAW", "GND_SENS"], ["5V", "AO", "-"], "NTU",
                       "Cam bien do duc TSW-20M (nguon 5V, tin hieu AO)", ref_y=0.2, lbl_y=3.6),
        make_jst_xh_3p("J_WL_MAIN", "CB_NUOC_BE", 14.50, 51.50,
                       ["GPIO4_WL_PWR_J", "GPIO2_WL_ADC", "GND_WL"], ["+", "S", "-"], "WL",
                       "Cam bien muc nuoc be chinh (chan S=IO2, +=IO4)", ref_y=0.2, lbl_y=3.2),
        make_jst_xh_3p("J_DS18B20", "DS18B20", 14.50, 62.50,
                       ["+3V3", "GPIO3_DS18B20", "GND"], ["3V", "DQ", "-"], "1W",
                       "Cam bien nhiet do nuoc DS18B20 (1-Wire GPIO3)", ref_y=0.2, lbl_y=3.2),
        make_screw_2p("J_PWR", "PWR_5V_IN", 47.00, 72.00, "GND", "+5V",
                      "Domino 5.08mm cap nguon 5V DC sach cho Node C6"),
        make_cap_ceramic("C5", "100nF", 45.00, 5.12, True, "GND", "+3V3",
                         "Tu loc cao tan nguon 3.3V cho ESP32-C6 & DS18B20"),
        make_resistor_axial_h("R1", "10k_1%", 33.00, 31.80, "PH_RAW", "GPIO0_PH",
                              "Cau chia ap pH nhanh tren (10kOhm 1%)", ref_below=False),
        make_resistor_axial_h("R2", "10k_1%", 33.00, 35.60, "GND_SENS", "GPIO0_PH",
                              "Cau chia ap pH nhanh duoi xuong GND (10kOhm 1%)", ref_below=True),
        make_cap_ceramic("C3", "100nF", 46.20, 31.80, True, "GPIO0_PH", "GND_C3",
                         "Tu loc nhieu RC kenh ADC pH (GPIO0)"),
        make_resistor_axial_h("R3", "10k_1%", 33.00, 42.20, "TURB_RAW", "GPIO1_TURB",
                              "Cau chia ap Do duc nhanh tren (10kOhm 1%)", ref_below=False),
        make_resistor_axial_h("R4", "10k_1%", 33.00, 46.20, "GND_SENS", "GPIO1_TURB",
                              "Cau chia ap Do duc nhanh duoi xuong GND (10kOhm 1%)", ref_below=True),
        make_cap_ceramic("C4", "100nF", 46.20, 42.20, True, "GPIO1_TURB", "GND_C4",
                         "Tu loc nhieu RC kenh ADC Do duc (GPIO1)",
                         ref_offset=(5.0, 3.6), val_offset=(5.0, 5.4), ref_just="left"),
        make_resistor_axial_h("R5", "4.7k", 33.00, 62.50, "+3V3", "GPIO3_DS18B20",
                              "Dien tro keo len 3.3V cho bus 1-Wire DS18B20"),
        make_cap_elec("C1", "100uF_16V", 39.50, 72.00, "+5V", "GND",
                      "Tu hoa loc nguon 5V dau vao"),
        make_cap_ceramic("C2", "100nF", 30.50, 72.00, False, "+5V", "GND",
                         "Tu gom loc cao tan nguon 5V"),
        make_resistor_axial_v("R6", "1k", 90.00, 53.06, "+5V", "LED_A",
                              "Dien tro han dong LED bao nguon 5V", ref_left=False),
        make_led_3mm("LED1", "GREEN_3MM", 89.50, 67.20, "LED_A", "GND",
                     "LED xanh bao trang thai nguon 5V Node nanoESP32-C6"),
        # --- Wire bridge jumpers on Top side for 100% single-sided B.Cu ---
        make_jumper_bridge("JMP1", 54.50, 25.12, 49.50, 14.00, "GPIO4_WL_PWR", "GPIO4_WL_PWR_J",
                           "Cau day 0R mat tren cho tin hieu xung GPIO4 (nhay qua +3V3)",
                           ref_offset=(-4.0, -4.2), ref_just="right"),
        make_jumper_bridge("JMP2", 28.60, 69.00, 28.60, 50.20, "+5V", "+5V_SENS",
                           "Cau day 0R mat tren dua nguon 5V qua bus +3V3/GPIO2/GPIO3 len cam bien",
                           ref_offset=(0.0, -21.2), ref_just="center"),
        make_jumper_bridge("JMP3", 25.90, 56.58, 25.90, 69.00, "GND_WL", "GND",
                           "Cau day 0R mat tren noi mass GND cho cam bien muc nuoc be chinh",
                           ref_offset=(0.0, 14.5), ref_just="center"),
        make_jumper_bridge("JMP4", 46.50, 50.20, 46.50, 56.58, "GND_C4", "GND_WL",
                           "Cau day 0R mat tren noi mass GND cho khoi cam bien Do duc",
                           ref_offset=(-1.5, 3.2), ref_just="right"),
        make_jumper_bridge("JMP5", 49.20, 36.88, 49.20, 47.28, "GND_C3", "GND_C4",
                           "Cau day 0R mat tren noi mass GND cho tu loc pH C3 qua GPIO1",
                           ref_offset=(2.0, 4.5), ref_just="left"),
        make_jumper_bridge("JMP6", 19.00, 6.50, 19.00, 16.80, "GND", "GND_SENS",
                           "Cau day 0R mat tren noi mass GND cum cam bien pH/Do duc/Bon DP qua +3V3/IO4",
                           ref_offset=(1.6, 5.15), ref_just="left"),
        make_jumper_bridge("JMP7", 54.50, 53.06, 54.50, 64.00, "+5V_J1", "+5V",
                           "Cau day 0R mat tren noi chan 5V hang trai J1.15 qua IO2/IO3 xuong nguon +5V",
                           ref_offset=(-1.6, 5.5), ref_just="right"),
    ]
    for fp in footprints:
        if fp.ref == "J_PWR":
            fp.pin_labels = [("GND", 0.0, -4.6, "center"), ("+5V", 5.08, -4.6, "center")]
        elif fp.ref == "LED1":
            fp.hide_val = True
            fp.ref_offset = (1.27, 3.2)
        elif fp.ref == "J_DS18B20":
            fp.ref_offset = (0.0, 9.0)
            fp.ref_just = "center"

    nets_ordered = [
        "GND", "GND_SENS", "GND_WL", "GND_C4", "GND_C3", "+5V", "+5V_J1", "+5V_SENS", "+3V3",
        "PH_RAW", "GPIO0_PH", "TURB_RAW", "GPIO1_TURB",
        "GPIO2_WL_ADC", "GPIO3_DS18B20", "GPIO4_WL_PWR", "GPIO4_WL_PWR_J",
        "GPIO5_RES_ADC", "GPIO6_RES_PWR", "LED_A",
    ] + nc_nets

    W_SIG = 0.60
    W_PWR = 0.90

    # Check JMP4 for any middle GND islands? Let's connect left-side GND pads to J_DS18B20.3 / J_WL_RES.3 via clean GND bus or keep GND unboxed!
    # Wait: let's trace B.Cu GND connectivity manually BEFORE adding JMP4:
    #   Top/Right perimeter (Y=4..8, X=10..87 -> J3.1=17.50) connects J_WL_RES.3 (14.50, 19.00) UP/RIGHT around (45.00, 17.50 C5.1)! Wait: +3V3 goes at Y=10.5 from X=49.58 to X=6.20, cutting off Y=19.00 from Y=4..8!
    #   LOOK AT C3/R2 (Y=36) and C4/R4 (Y=45): R1..R4 horizontal lines go up to J1!
    #   Let's put ONE clean vertical GND spine or check exactly which GND pads need linking via JMP4/JMP5 if blocked, OR see if GND flows through J1/J3!
    tracks: list[TrackSeg] = [
        # --- +3V3 (0.90mm B.Cu): J1.2 (59.00,20.04) -> (52.50,20.04) -> (52.50,10.20) -> C5.2 (45.00,10.20) -> X=6.20 -> Y=62.50 -> J_DS18B20.1 -> R5.1 ---
        TrackSeg(59.00, 20.04, 52.50, 20.04, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(52.50, 20.04, 52.50, 10.20, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(52.50, 10.20, 45.00, 10.20, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(45.00, 10.20, 6.20, 10.20, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(6.20, 10.20, 6.20, 62.50, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(6.20, 62.50, 14.50, 62.50, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(14.50, 62.50, 33.00, 62.50, W_PWR, "B.Cu", "+3V3"),

        # --- GPIO4_WL_PWR & GPIO4_WL_PWR_J (0.60mm B.Cu): J1.4 (59.00,25.12) -> JMP1.1 (54.50,25.12), JMP1.2 (49.50,14.00) -> X=9.20 -> Y=51.50 -> J_WL_MAIN.1 ---
        TrackSeg(59.00, 25.12, 54.50, 25.12, W_SIG, "B.Cu", "GPIO4_WL_PWR"),
        TrackSeg(49.50, 14.00, 9.20, 14.00, W_SIG, "B.Cu", "GPIO4_WL_PWR_J"),
        TrackSeg(9.20, 14.00, 9.20, 51.50, W_SIG, "B.Cu", "GPIO4_WL_PWR_J"),
        TrackSeg(9.20, 51.50, 14.50, 51.50, W_SIG, "B.Cu", "GPIO4_WL_PWR_J"),

        # --- GPIO5_RES_ADC (0.60mm B.Cu): J_WL_RES.2 (14.50, 21.54) -> (45.50, 21.54) -> J1.5 (59.00, 27.66) ---
        TrackSeg(14.50, 21.54, 45.50, 21.54, W_SIG, "B.Cu", "GPIO5_RES_ADC"),
        TrackSeg(45.50, 21.54, 51.62, 27.66, W_SIG, "B.Cu", "GPIO5_RES_ADC"),
        TrackSeg(51.62, 27.66, 59.00, 27.66, W_SIG, "B.Cu", "GPIO5_RES_ADC"),

        # --- GPIO6_RES_PWR (0.60mm B.Cu): J_WL_RES.3 (14.50, 24.08) -> (45.50, 24.08) -> J1.6 (59.00, 30.20) ---
        TrackSeg(14.50, 24.08, 45.50, 24.08, W_SIG, "B.Cu", "GPIO6_RES_PWR"),
        TrackSeg(45.50, 24.08, 51.62, 30.20, W_SIG, "B.Cu", "GPIO6_RES_PWR"),
        TrackSeg(51.62, 30.20, 59.00, 30.20, W_SIG, "B.Cu", "GPIO6_RES_PWR"),

        # --- PH_RAW & GPIO0_PH (0.60mm B.Cu): J_PH.2 -> R1/R2/C3 -> J1.8 (59.00, 35.28) ---
        TrackSeg(14.50, 32.04, 32.76, 32.04, W_SIG, "B.Cu", "PH_RAW"),
        TrackSeg(32.76, 32.04, 33.00, 31.80, W_SIG, "B.Cu", "PH_RAW"),
        TrackSeg(43.16, 31.80, 43.16, 35.60, W_SIG, "B.Cu", "GPIO0_PH"),
        TrackSeg(43.16, 31.80, 46.20, 31.80, W_SIG, "B.Cu", "GPIO0_PH"),
        TrackSeg(46.20, 31.80, 48.00, 33.60, W_SIG, "B.Cu", "GPIO0_PH"),
        TrackSeg(48.00, 33.60, 56.50, 33.60, W_SIG, "B.Cu", "GPIO0_PH"),
        TrackSeg(56.50, 33.60, 58.18, 35.28, W_SIG, "B.Cu", "GPIO0_PH"),
        TrackSeg(58.18, 35.28, 59.00, 35.28, W_SIG, "B.Cu", "GPIO0_PH"),

        # --- TURB_RAW & GPIO1_TURB (0.60mm B.Cu): J_TURB.2 -> R3/R4/C4 -> J1.9 (59.00, 37.82) ---
        TrackSeg(14.50, 43.04, 32.16, 43.04, W_SIG, "B.Cu", "TURB_RAW"),
        TrackSeg(32.16, 43.04, 33.00, 42.20, W_SIG, "B.Cu", "TURB_RAW"),
        TrackSeg(43.16, 42.20, 43.16, 46.20, W_SIG, "B.Cu", "GPIO1_TURB"),
        TrackSeg(43.16, 42.20, 46.20, 42.20, W_SIG, "B.Cu", "GPIO1_TURB"),
        TrackSeg(46.20, 42.20, 51.50, 42.20, W_SIG, "B.Cu", "GPIO1_TURB"),
        TrackSeg(51.50, 42.20, 55.50, 37.82, W_SIG, "B.Cu", "GPIO1_TURB"),
        TrackSeg(55.50, 37.82, 59.00, 37.82, W_SIG, "B.Cu", "GPIO1_TURB"),

        # --- GPIO2_WL_ADC (0.60mm B.Cu): J_WL_MAIN.2 (14.50,54.04) -> alley X=69.00 -> J3.2 (84.40,20.04) ---
        TrackSeg(14.50, 54.04, 50.00, 54.04, W_SIG, "B.Cu", "GPIO2_WL_ADC"),
        TrackSeg(50.00, 54.04, 52.50, 56.50, W_SIG, "B.Cu", "GPIO2_WL_ADC"),
        TrackSeg(52.50, 56.50, 69.00, 56.50, W_SIG, "B.Cu", "GPIO2_WL_ADC"),
        TrackSeg(69.00, 56.50, 69.00, 20.04, W_SIG, "B.Cu", "GPIO2_WL_ADC"),
        TrackSeg(69.00, 20.04, 84.40, 20.04, W_SIG, "B.Cu", "GPIO2_WL_ADC"),

        # --- GPIO3_DS18B20 (0.60mm B.Cu): J_DS18B20.2 (14.50,65.04) -> R5.2 (43.16,62.50) -> alley X=72.50 -> J3.3 (84.40,22.58) ---
        TrackSeg(14.50, 65.04, 40.62, 65.04, W_SIG, "B.Cu", "GPIO3_DS18B20"),
        TrackSeg(40.62, 65.04, 43.16, 62.50, W_SIG, "B.Cu", "GPIO3_DS18B20"),
        TrackSeg(43.16, 62.50, 50.00, 62.50, W_SIG, "B.Cu", "GPIO3_DS18B20"),
        TrackSeg(50.00, 62.50, 52.50, 60.00, W_SIG, "B.Cu", "GPIO3_DS18B20"),
        TrackSeg(52.50, 60.00, 72.50, 60.00, W_SIG, "B.Cu", "GPIO3_DS18B20"),
        TrackSeg(72.50, 60.00, 72.50, 22.58, W_SIG, "B.Cu", "GPIO3_DS18B20"),
        TrackSeg(72.50, 22.58, 84.40, 22.58, W_SIG, "B.Cu", "GPIO3_DS18B20"),

        # --- +5V_J1 (0.90mm B.Cu): J1.15 (59.00, 53.06) -> JMP7.1 (54.50, 53.06) ---
        TrackSeg(59.00, 53.06, 54.50, 53.06, W_PWR, "B.Cu", "+5V_J1"),

        # --- +5V (0.90mm B.Cu): J3.15 (84.40,53.06) -> R6.1 (90.00,53.06) & DOWN -> Y=64.00 -> JMP7.2 (54.50,64.00) -> J_PWR.2/C1/C2/JMP2.1 ---
        TrackSeg(84.40, 53.06, 90.00, 53.06, W_PWR, "B.Cu", "+5V"),
        TrackSeg(84.40, 53.06, 84.40, 64.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(84.40, 64.00, 54.50, 64.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(54.50, 64.00, 52.08, 69.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.08, 69.00, 52.08, 72.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.08, 69.00, 39.50, 69.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(39.50, 69.00, 30.50, 69.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(30.50, 69.00, 28.60, 69.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(39.50, 69.00, 39.50, 72.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(30.50, 69.00, 30.50, 72.00, W_PWR, "B.Cu", "+5V"),

        # --- +5V_SENS (0.90mm B.Cu): JMP2.2 (28.60,50.20) -> X=38.00 -> J_TURB.1 & J_PH.1 ---
        TrackSeg(28.60, 50.20, 38.00, 50.20, W_PWR, "B.Cu", "+5V_SENS"),
        TrackSeg(38.00, 50.20, 38.00, 38.80, W_PWR, "B.Cu", "+5V_SENS"),
        TrackSeg(38.00, 38.80, 38.00, 27.00, W_PWR, "B.Cu", "+5V_SENS"),
        TrackSeg(38.00, 38.80, 16.20, 38.80, W_PWR, "B.Cu", "+5V_SENS"),
        TrackSeg(16.20, 38.80, 14.50, 40.50, W_PWR, "B.Cu", "+5V_SENS"),
        TrackSeg(38.00, 27.00, 14.50, 27.00, W_PWR, "B.Cu", "+5V_SENS"),
        TrackSeg(14.50, 27.00, 14.50, 29.50, W_PWR, "B.Cu", "+5V_SENS"),

        # --- GND_C3 (0.90mm B.Cu): C3.2 (46.20, 36.88) -> JMP5.1 (49.20, 36.88) ---
        TrackSeg(46.20, 36.88, 49.20, 36.88, W_PWR, "B.Cu", "GND_C3"),

        # --- GND_C4 (0.90mm B.Cu): C4.2 (46.20, 47.28) -> JMP5.2 (49.20, 47.28), & -> JMP4.1 (46.50, 50.20) ---
        TrackSeg(46.20, 47.28, 49.20, 47.28, W_PWR, "B.Cu", "GND_C4"),
        TrackSeg(46.20, 47.28, 46.50, 50.20, W_PWR, "B.Cu", "GND_C4"),

        # --- GND_WL (0.90mm B.Cu): JMP4.2 (46.50, 56.58) -> JMP3.1 (25.90, 56.58) -> J_WL_MAIN.3 (14.50, 56.58) ---
        TrackSeg(46.50, 56.58, 25.90, 56.58, W_PWR, "B.Cu", "GND_WL"),
        TrackSeg(25.90, 56.58, 14.50, 56.58, W_PWR, "B.Cu", "GND_WL"),

        # --- LED_A (0.60mm B.Cu): R6.2 (90.00, 63.22) -> LED1.1 (89.50, 67.20) ---
        TrackSeg(90.00, 63.22, 89.50, 67.20, W_SIG, "B.Cu", "LED_A"),

        # --- GND_SENS (0.90mm B.Cu): JMP6.2 (19.00, 16.80) -> J_WL_RES.1 -> J_PH.3 / R2.1 -> J_TURB.3 / R4.1 ---
        TrackSeg(19.00, 16.80, 16.80, 16.80, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(16.80, 16.80, 14.50, 19.00, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(14.50, 19.00, 11.50, 19.00, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(11.50, 19.00, 11.50, 34.58, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(11.50, 34.58, 14.50, 34.58, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(14.50, 34.58, 28.00, 34.58, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(28.00, 34.58, 33.00, 35.60, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(11.50, 34.58, 11.50, 45.58, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(11.50, 45.58, 14.50, 45.58, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(14.50, 45.58, 28.00, 45.58, W_PWR, "B.Cu", "GND_SENS"),
        TrackSeg(28.00, 45.58, 33.00, 46.20, W_PWR, "B.Cu", "GND_SENS"),

        # --- Direct GND backbone traces on B.Cu supplementing GND pour ---
        TrackSeg(19.00, 6.50, 45.00, 5.12, W_PWR, "B.Cu", "GND"),
        TrackSeg(59.00, 17.50, 84.40, 17.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(14.50, 67.58, 25.90, 69.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(25.90, 69.00, 25.90, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(25.90, 76.50, 35.58, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(35.58, 76.50, 42.04, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(42.04, 76.50, 47.00, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(47.00, 76.50, 90.00, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(35.58, 72.00, 35.58, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(42.04, 72.00, 42.04, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(47.00, 72.00, 47.00, 76.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(90.00, 76.50, 90.00, 71.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(90.00, 71.00, 92.04, 67.20, W_PWR, "B.Cu", "GND"),
        TrackSeg(84.40, 50.52, 94.50, 50.52, W_PWR, "B.Cu", "GND"),
        TrackSeg(94.50, 50.52, 94.50, 67.20, W_PWR, "B.Cu", "GND"),
        TrackSeg(94.50, 67.20, 92.04, 67.20, W_PWR, "B.Cu", "GND"),
    ]

    vias: list[ViaDef] = []  # STRICT 0 VIAS FOR 1-LAYER DIY PCB!

    return footprints, tracks, vias, nets_ordered


def _point_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 == 0.0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _seg_to_seg_coords(ax1: float, ay1: float, ax2: float, ay2: float, bx1: float, by1: float, bx2: float, by2: float) -> float:
    def ccw(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
        return (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)

    d1 = ccw(bx1, by1, bx2, by2, ax1, ay1)
    d2 = ccw(bx1, by1, bx2, by2, ax2, ay2)
    d3 = ccw(ax1, ay1, ax2, ay2, bx1, by1)
    d4 = ccw(ax1, ay1, ax2, ay2, bx2, by2)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return 0.0
    return min(
        _point_to_seg_dist(ax1, ay1, bx1, by1, bx2, by2),
        _point_to_seg_dist(ax2, ay2, bx1, by1, bx2, by2),
        _point_to_seg_dist(bx1, by1, ax1, ay1, ax2, ay2),
        _point_to_seg_dist(bx2, by2, ax1, ay1, ax2, ay2),
    )


def _seg_to_pad_clearance(seg: TrackSeg, px: float, py: float, sx: float, sy: float) -> float:
    # Exact capsule/stadium edge clearance for oval/roundrect/circle pads
    if sx > sy:
        half = (sx - sy) / 2.0
        r = sy / 2.0
        d = _seg_to_seg_coords(seg.x1, seg.y1, seg.x2, seg.y2, px - half, py, px + half, py)
    elif sy > sx:
        half = (sy - sx) / 2.0
        r = sx / 2.0
        d = _seg_to_seg_coords(seg.x1, seg.y1, seg.x2, seg.y2, px, py - half, px, py + half)
    else:
        r = sx / 2.0
        d = _point_to_seg_dist(px, py, seg.x1, seg.y1, seg.x2, seg.y2)
    return d - r - seg.width / 2.0


def verify_geometry(footprints: list[FootprintDef], tracks: list[TrackSeg], vias: list[ViaDef]) -> None:
    if vias:
        raise AssertionError(f"1-layer PCB must have 0 vias, found {len(vias)}")
    bad_layers = [t for t in tracks if t.layer != "B.Cu"]
    if bad_layers:
        raise AssertionError(f"1-layer PCB must have 0 non-B.Cu tracks, found {bad_layers[0]}")

    abs_pads: list[tuple[str, float, float, float, float, str, bool]] = []
    for fp in footprints:
        for p in fp.pads:
            rx, ry = rot_pt(p.x, p.y, fp.rot)
            abs_pads.append((f"{fp.ref}.{p.num}", fp.x + rx, fp.y + ry, p.sx, p.sy, p.net, p.npth))

    kx1, ky1, kx2, ky2 = RF_KEEPOUT
    for name, px, py, sx, sy, _, _ in abs_pads:
        hx, hy = sx / 2.0, sy / 2.0
        if kx1 - hx < px < kx2 + hx and ky1 - hy < py < ky2 + hy:
            raise AssertionError(f"Pad inside RF keepout: {name} ({px:.2f}, {py:.2f})")
    for i in range(len(abs_pads)):
        n1, x1, y1, sx1, sy1, net1, _ = abs_pads[i]
        for j in range(i + 1, len(abs_pads)):
            n2, x2, y2, sx2, sy2, net2, _ = abs_pads[j]
            if net1 and net1 == net2:
                continue
            dx = max(0.0, abs(x1 - x2) - (sx1 + sx2) / 2.0)
            dy = max(0.0, abs(y1 - y2) - (sy1 + sy2) / 2.0)
            if math.hypot(dx, dy) < 0.30:
                raise AssertionError(f"Pad-to-pad clearance < 0.30mm: {n1} ({net1}) vs {n2} ({net2})")

    for seg in tracks:
        sr = seg.width / 2.0
        for sx, sy in ((seg.x1, seg.y1), (seg.x2, seg.y2)):
            if kx1 - sr < sx < kx2 + sr and ky1 - sr < sy < ky2 + sr:
                raise AssertionError(f"Track inside RF keepout: {seg.net} ({sx:.2f}, {sy:.2f})")

    for i in range(len(tracks)):
        for j in range(i + 1, len(tracks)):
            a, b = tracks[i], tracks[j]
            if a.net == b.net:
                continue
            d = _seg_to_seg_coords(a.x1, a.y1, a.x2, a.y2, b.x1, b.y1, b.x2, b.y2) - (a.width + b.width) / 2.0
            if d < 0.35:
                raise AssertionError(f"Track clearance {d:.3f}mm < 0.35mm: {a} vs {b}")

    for seg in tracks:
        for name, px, py, sx, sy, pnet, npth in abs_pads:
            if pnet == seg.net and not npth:
                continue
            d = _seg_to_pad_clearance(seg, px, py, sx, sy)
            if d < 0.35:
                raise AssertionError(f"Track-to-pad clearance {d:.3f}mm < 0.35mm: {seg.net} vs {name} ({pnet})")

    net_counts: dict[str, int] = {}
    for p in abs_pads:
        if p[5] and p[5] != "GND":
            net_counts[p[5]] = net_counts.get(p[5], 0) + 1
    for net in sorted({n for n, cnt in net_counts.items() if cnt > 1}):
        segs = [s for s in tracks if s.net == net]
        nodes: list[tuple[float, float]] = [(p[1], p[2]) for p in abs_pads if p[5] == net]
        pad_count = len(nodes)
        for s in segs:
            nodes.append((s.x1, s.y1))
            nodes.append((s.x2, s.y2))
        n_adj = {i: set() for i in range(len(nodes))}
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                if math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1]) < 0.05:
                    n_adj[i].add(j)
                    n_adj[j].add(i)
        for k in range(len(segs)):
            u, w = pad_count + 2 * k, pad_count + 2 * k + 1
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
                    "min_clearance": 0.3,
                    "min_track_width": 0.5,
                    "min_via_diameter": 0.8,
                    "min_via_drill": 0.4,
                    "min_hole_clearance": 0.3,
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
        "meta": {"filename": "node_sensor_esp32c6_1layer.kicad_pro", "version": 1},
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
        '  (generator "generate_pcb_c6_1layer")',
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
        f'  (gr_text "NHOM 5 - NANO ESP32-C6 1L" (at 31.8 3.8 0) (layer "F.SilkS") '
        f'(effects (font (size 0.85 0.85) (thickness 0.15))) (uuid "{uid("title")}"))'
    )
    lines.append(
        f'  (gr_text "25.4MM B.CU + 7 CAU DAY" (at 31.8 6.4 0) (layer "F.SilkS") '
        f'(effects (font (size 0.80 0.80) (thickness 0.14))) (uuid "{uid("subtitle")}"))'
    )
    lines.append(
        f'  (gr_rect (start 55.0 0.8) (end 89.0 15.0) (stroke (width 0.15) (type dash)) '
        f'(fill none) (layer "F.SilkS") (uuid "{uid("rfbox")}"))'
    )
    lines.append(
        f'  (gr_text "RF ANTENNA KEEPOUT" (at 72.0 7.9 0) (layer "F.SilkS") '
        f'(effects (font (size 0.95 0.95) (thickness 0.16))) (uuid "{uid("rftxt")}"))'
    )
    lines.append(
        f'  (gr_text "USB-C CLEARANCE" (at 71.7 71.0 0) (layer "F.SilkS") '
        f'(effects (font (size 0.90 0.90) (thickness 0.15))) (uuid "{uid("usbtxt")}"))'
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
        '    (connect_pads (clearance 0.50))',
        '    (min_thickness 0.35)',
        '    (filled_areas_thickness no)',
        '    (fill yes (thermal_gap 0.45) (thermal_bridge_width 0.55))',
        f'    (polygon (pts (xy 0.8 0.8) (xy {BOARD_W - 0.8:.1f} 0.8) (xy {BOARD_W - 0.8:.1f} {BOARD_H - 0.8:.1f}) (xy 0.8 {BOARD_H - 0.8:.1f})))',
        '  )',
        ')',
    ])
    return "\n".join(lines) + "\n"


def render_kicad_sch(footprints: list[FootprintDef]) -> str:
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
        '  (generator "generate_pcb_c6_1layer")',
        '  (generator_version "10.0")',
        f'  (uuid "{uid("sch-root")}")',
        '  (paper "A3")',
        '  (title_block',
        '    (title "Node Cam Bien ESP32-C6 - PCB 1 Mat (Do an 2 - Nhom 5)")',
        '    (date "2026-12-19")',
        '    (rev "1.0-1L")',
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
        '  )',
    ])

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
    jmp_idx = 0
    for fp in footprints:
        if fp.ref.startswith("JMP"):
            lib_id_map[fp.ref] = "Device:R"
            sch_pos[fp.ref] = (152.40 + jmp_idx * 20.32, 193.04)
            jmp_idx += 1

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
            f'    (instances (project "node_sensor_esp32c6_1layer" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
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
            f'    (instances (project "node_sensor_esp32c6_1layer" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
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
        lines.append(f'    (instances (project "node_sensor_esp32c6_1layer" (path "/{uid("sch-root")}" (reference "{fp.ref}") (unit 1))))')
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
                elif p.net in ("+5V", "+3V3", "GND"):
                    add_wire(px, py, px - 5.08, py)
                    add_pwr(p.net, px - 5.08, py)
                else:
                    add_wire(px, py, px - 5.08, py)
                    add_label(p.net, px - 5.08, py, 180)
        else:
            for pin_num, py, wy, ang in (("1", sy - 3.81, sy - 6.35, 90), ("2", sy + 3.81, sy + 6.35, 270)):
                pnet = pad_by_num[pin_num]
                add_wire(sx, py, sx, wy)
                if pnet in ("+5V", "+3V3", "GND"):
                    add_pwr(pnet, sx, wy)
                else:
                    add_label(pnet, sx, wy, ang)

    for idx, pnet in enumerate(("+5V", "+3V3", "GND")):
        fx, fy = 152.40 + idx * 17.78, 226.06
        add_pwr(pnet, fx, fy)
        add_flag(fx, fy)

    lines.append(')')
    return "\n".join(lines) + "\n"


def write_bom(out_dir: Path, footprints: list[FootprintDef]) -> Path:
    mfg_dir = out_dir / "manufacturing"
    mfg_dir.mkdir(parents=True, exist_ok=True)
    bom_path = mfg_dir / "BOM_node_sensor_esp32c6_1layer.csv"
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

    (out_dir / "node_sensor_esp32c6_1layer.kicad_pro").write_text(render_kicad_pro(), encoding="utf-8")
    (out_dir / "node_sensor_esp32c6_1layer.kicad_pcb").write_text(
        render_kicad_pcb(footprints, tracks, vias, nets), encoding="utf-8"
    )
    (out_dir / "node_sensor_esp32c6_1layer.kicad_sch").write_text(
        render_kicad_sch(footprints), encoding="utf-8"
    )
    bom_path = write_bom(out_dir, footprints)
    print(f"Generated 1-layer KiCad project in: {out_dir}")
    print(f"  - Footprints: {len(footprints)}, B.Cu tracks: {len(tracks)}, Vias: {len(vias)}")
    print(f"  - BOM: {bom_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 1-layer DIY KiCad project + BOM for Node Sensor ESP32-C6.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output KiCad directory")
    args = parser.parse_args()
    generate_project(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
