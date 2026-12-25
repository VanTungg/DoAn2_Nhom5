"""
generate_pcb_s3_1layer.py
Nhom 5 - Do an 2: Sinh thiet ke PCB 1 MAT CHE TAO THU CONG (100% B.Cu, 0 Via, 0 F.Cu track)
cho Gateway Trung tam YD-ESP32-S3 N16R8 (44-pin 2x22, 25.40mm, toan bo THT pad lon).

Chuc nang (khop 100% config.h che do 2-Node ESP-NOW):
  - De cam YD-ESP32-S3 N16R8 (2x22 chan, khoang cach 2 hang 25.40mm, 2 cong USB-C).
  - Cong LCD I2C 16x2/20x4 (J_LCD 4-pin JST-XH) + tro keo I2C 4.7k + jumper JP_LCD (5V/3V3).
  - 2 cong Relay 2 kenh 5V Opto (J_RLY_A: IO12/IO13, J_RLY_B: IO14/IO15).
  - Coi bao dong 5V kich qua S8050/2N2222A (IO16 + R_BZ 1k + D1 1N4148).
  - LED canh bao do (IO17 + R_ALERT 330R) & LED nguon xanh (R_PWR 1k).
  - 2 nut nhan tai cho BTN_MODE (IO18) & BTN_ACTION (IO21) + tu chong doi 100nF.
  - Cong J_PANEL (JST-XH 5P: GND, IO41, IO40, IO39, IO38) noi 4 nut bam doc lap mat tu.
  - 2 domino 5.08mm cap nguon 5V MCU (J_PWR_MCU) & 5V Relay (J_PWR_RLY) + jumper JP_5V.
  - Vung cam dong RF Antenna Keepout & khoang trong cam cap USB-C phia duoi.
  - Duong mach day chuan ui/an mon thu cong: tin hieu 0.60mm, nguon 0.90mm, relay 1.10mm, ho >= 0.35mm.
  - Cau noi day mat tren (JMP1..JMPk) mo hinh thanh 0R_JMP trong ca .kicad_sch va .kicad_pcb.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path

BOARD_W = 120.0
BOARD_H = 96.0
PITCH_254 = 2.54

RF_KEEPOUT = (69.0, 0.5, 105.0, 16.5)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT_DIR / "pcb" / "gateway_esp32s3_1layer"


def uid(tag: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"nhom5-aqua-s3-1l-{tag}"))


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


def make_header_1xN(
    ref: str,
    value: str,
    x: float,
    y: float,
    nets: list[str],
    pin_names: list[str],
    label_side: str,
    desc: str,
    horizontal: bool = False,
    label_above: bool = True,
) -> FootprintDef:
    n = len(nets)
    pads: list[PadDef] = []
    labels: list[tuple[str, float, float, str]] = []
    if horizontal:
        for i in range(n):
            px = i * PITCH_254
            pads.append(
                PadDef(
                    num=str(i + 1),
                    x=px,
                    y=0.0,
                    net=nets[i],
                    shape="roundrect" if i == 0 else "oval",
                    sx=1.75,
                    sy=2.25,
                    drill=0.95,
                )
            )
            ly = -2.2 if label_above else 2.2
            labels.append((pin_names[i], px, ly, "center"))
        w_right = (n - 1) * PITCH_254 + 1.4
        silk = [(-1.4, -1.35, w_right, -1.35), (w_right, -1.35, w_right, 1.35), (w_right, 1.35, -1.4, 1.35), (-1.4, 1.35, -1.4, -1.35)]
        ry = 2.4 if label_above else -2.4
        return FootprintDef(
            ref=ref,
            value=value,
            fp_name=f"Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_Vertical",
            x=x,
            y=y,
            pads=pads,
            silk_lines=silk,
            pin_labels=labels,
            ref_offset=((n - 1) * PITCH_254 / 2.0, ry),
            val_offset=((n - 1) * PITCH_254 / 2.0, ry + (1.5 if label_above else -1.5)),
            hide_val=True,
            desc=desc,
        )

    for i in range(n):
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
        lx = 2.1 if label_side == "right" else -2.1
        just = "left" if label_side == "right" else "right"
        labels.append((pin_names[i], lx, py, just))
    h_bot = (n - 1) * PITCH_254 + 1.4
    silk = [(-1.4, -1.4, 1.4, -1.4), (1.4, -1.4, 1.4, h_bot), (1.4, h_bot, -1.4, h_bot), (-1.4, h_bot, -1.4, -1.4)]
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


def make_jst_xh(
    ref: str,
    value: str,
    x: float,
    y: float,
    nets: list[str],
    pin_tags: list[str],
    title_label: str,
    desc: str,
    ref_offset: tuple[float, float] = (7.5, 2.5),
    lbl_pos: tuple[float, float] = (7.5, 5.2),
    tag_x: float = -3.3,
) -> FootprintDef:
    n = len(nets)
    pads = []
    labels = []
    for i in range(n):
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
        labels.append((pin_tags[i], tag_x, py, "right"))
    h_bot = (n - 1) * PITCH_254 + 2.2
    silk = [(-2.45, -2.2, 2.55, -2.2), (2.55, -2.2, 2.55, h_bot), (2.55, h_bot, -2.45, h_bot), (-2.45, h_bot, -2.45, -2.2)]
    if title_label:
        labels.append((title_label, lbl_pos[0], lbl_pos[1], "center" if lbl_pos[0] == 0.0 else "left"))
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name=f"Connector_JST:JST_XH_B{n}B-XH-A_1x{n:02d}_P2.54mm_Vertical",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=ref_offset,
        ref_just="center" if ref_offset[0] == 0.0 else "left",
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
        PadDef("1", 0.0, 0.0, net1, "roundrect", 3.20, 3.20, 1.40),
        PadDef("2", 5.08, 0.0, net2, "circle", 3.20, 3.20, 1.40),
    ]
    silk = [(-2.5, -3.5, 7.58, -3.5), (7.58, -3.5, 7.58, 3.5), (7.58, 3.5, -2.5, 3.5), (-2.5, 3.5, -2.5, -3.5)]
    ly = -4.6 if lbl_above else 4.6
    ry = 4.7 if lbl_above else -4.7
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


def make_diode_h(
    ref: str, value: str, x: float, y: float, net_k: str, net_a: str, desc: str, ref_below: bool = True
) -> FootprintDef:
    # Pin 1 (K - cathode band left) = 0, Pin 2 (A) = 10.16
    pads = [
        PadDef("1", 0.0, 0.0, net_k, "roundrect", 2.15, 2.15, 0.90),
        PadDef("2", 10.16, 0.0, net_a, "circle", 2.15, 2.15, 0.90),
    ]
    silk = [
        (2.3, -1.25, 7.86, -1.25),
        (7.86, -1.25, 7.86, 1.25),
        (7.86, 1.25, 2.3, 1.25),
        (2.3, 1.25, 2.3, -1.25),
        (3.1, -1.25, 3.1, 1.25),
    ]
    ry = 2.2 if ref_below else -2.2
    vy = -2.2 if ref_below else 2.2
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Diode_THT:D_DO-35_SOD27_P10.16mm_Horizontal",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        ref_offset=(5.08, ry),
        val_offset=(5.08, vy),
        desc=desc,
    )


def make_jumper_bridge(
    ref: str, x1: float, y1: float, x2: float, y2: float, net1: str, net2: str, desc: str,
    ref_offset: tuple[float, float] | None = None, ref_just: str = "center"
) -> FootprintDef:
    dx, dy = x2 - x1, y2 - y1
    pitch = math.hypot(dx, dy)
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 2.15, 2.15, 0.90),
        PadDef("2", dx, dy, net2, "circle", 2.15, 2.15, 0.90),
    ]
    ux, uy = dx / pitch, dy / pitch
    s1x, s1y = ux * 1.5, uy * 1.5
    s2x, s2y = dx - ux * 1.5, dy - uy * 1.5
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
    hide_val: bool = False,
) -> FootprintDef:
    dx, dy = (0.0, 5.08) if vertical else (5.08, 0.0)
    pads = [
        PadDef("1", 0.0, 0.0, net1, "circle", 2.15, 2.15, 0.90),
        PadDef("2", dx, dy, net2, "circle", 2.15, 2.15, 0.90),
    ]
    if vertical:
        silk = [(-1.3, 1.35, 1.3, 1.35), (1.3, 1.35, 1.3, 3.73), (1.3, 3.73, -1.3, 3.73), (-1.3, 3.73, -1.3, 1.35)]
        ref_off = ref_offset if ref_offset is not None else (2.4, 2.54)
        val_off = val_offset if val_offset is not None else (2.4, 4.2)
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
        hide_val=hide_val,
        desc=desc,
    )


def make_cap_elec(ref: str, value: str, x: float, y: float, net1: str, net2: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", 0.0, 0.0, net1, "roundrect", 1.95, 2.40, 0.95),
        PadDef("2", 2.54, 0.0, net2, "oval", 1.95, 2.40, 0.95),
    ]
    labels = [("+", -1.3, -3.7, "center")]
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
        hide_val=True,
        desc=desc,
    )


def make_led_3mm(
    ref: str, value: str, x: float, y: float, net_a: str, net_k: str, desc: str,
    cathode_left: bool = False,
) -> FootprintDef:
    # Upright silkscreen always; if cathode_left=True, pad 2 (K) is at x=0 and pad 1 (A) is at x=2.54
    if cathode_left:
        pads = [
            PadDef("2", 0.0, 0.0, net_k, "oval", 2.15, 1.85, 0.90),
            PadDef("1", 2.54, 0.0, net_a, "roundrect", 2.15, 1.85, 0.90),
        ]
        silk = [
            (-1.35, -1.45, 3.85, -1.45),
            (3.85, -1.45, 3.85, 1.45),
            (3.85, 1.45, -1.35, 1.45),
            (-1.35, 1.45, -1.35, -1.45),
            (-1.65, -1.10, -1.65, 1.10),
        ]
        labels = [("K", -2.3, 0.0, "right"), ("A", 4.6, 0.0, "left")]
    else:
        pads = [
            PadDef("1", 0.0, 0.0, net_a, "roundrect", 2.15, 1.85, 0.90),
            PadDef("2", 2.54, 0.0, net_k, "oval", 2.15, 1.85, 0.90),
        ]
        silk = [
            (-1.35, -1.45, 3.85, -1.45),
            (3.85, -1.45, 3.85, 1.45),
            (3.85, 1.45, -1.35, 1.45),
            (-1.35, 1.45, -1.35, -1.45),
            (4.15, -1.10, 4.15, 1.10),
        ]
        labels = [("A", -2.0, 0.0, "right"), ("K", 4.9, 0.0, "left")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="LED_THT:LED_D3.0mm",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(1.27, -2.5),
        val_offset=(1.27, 2.5),
        desc=desc,
    )


def make_buzzer_12mm(ref: str, value: str, x: float, y: float, net_pos: str, net_neg: str, desc: str) -> FootprintDef:
    pads = [
        PadDef("1", -3.81, 0.0, net_pos, "roundrect", 2.50, 2.50, 1.00),
        PadDef("2", 3.81, 0.0, net_neg, "circle", 2.50, 2.50, 1.00),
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


def make_npn_to92_wide_vert(
    ref: str, value: str, x: float, y: float, net_c: str, net_b: str, net_e: str, desc: str
) -> FootprintDef:
    pads = [
        PadDef("3", 0.0, 0.0, net_c, "circle", 2.10, 1.75, 0.85),
        PadDef("2", 0.0, 2.54, net_b, "circle", 2.10, 1.75, 0.85),
        PadDef("1", 0.0, 5.08, net_e, "roundrect", 2.10, 1.75, 0.85),
    ]
    silk = [
        (-1.5, -1.2, 2.0, -1.2),
        (2.0, -1.2, 2.0, 6.2),
        (2.0, 6.2, -1.5, 6.2),
        (-1.5, 6.2, -1.5, -1.2),
    ]
    labels = [("C", -2.2, 0.0, "right"), ("B", -2.2, 2.54, "right"), ("E", -2.2, 5.08, "right")]
    return FootprintDef(
        ref=ref,
        value=value,
        fp_name="Package_TO_SOT_THT:TO-92_Inline_Wide",
        x=x,
        y=y,
        pads=pads,
        silk_lines=silk,
        pin_labels=labels,
        ref_offset=(2.5, -1.5),
        ref_just="left",
        val_offset=(0.0, 7.4),
        hide_val=True,
        desc=desc,
    )


def make_tact_switch_6mm(
    ref: str, value: str, x: float, y: float, net_top: str, net_bot: str, btn_lbl: str, desc: str,
    ref_offset: tuple[float, float] = (-5.0, 0.0), ref_just: str = "right",
    flip_io_bottom: bool = False,
) -> FootprintDef:
    # Standard: 1,2 top (io), 3,4 bot (gnd). If flip_io_bottom=True: 3,4 top (gnd), 1,2 bot (io)
    if flip_io_bottom:
        pads = [
            PadDef("3", -3.25, -2.25, net_top, "circle", 2.20, 2.20, 1.00),
            PadDef("4", 3.25, -2.25, net_top, "circle", 2.20, 2.20, 1.00),
            PadDef("1", -3.25, 2.25, net_bot, "roundrect", 2.20, 2.20, 1.00),
            PadDef("2", 3.25, 2.25, net_bot, "circle", 2.20, 2.20, 1.00),
        ]
    else:
        pads = [
            PadDef("1", -3.25, -2.25, net_top, "roundrect", 2.20, 2.20, 1.00),
            PadDef("2", 3.25, -2.25, net_top, "circle", 2.20, 2.20, 1.00),
            PadDef("3", -3.25, 2.25, net_bot, "circle", 2.20, 2.20, 1.00),
            PadDef("4", 3.25, 2.25, net_bot, "circle", 2.20, 2.20, 1.00),
        ]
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
        pin_labels=[(btn_lbl, 0.0, -4.1, "center")],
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
        "GND", "", "", "", "", "",
        "GPIO41_BTN_FAN", "GPIO40_BTN_AER", "GPIO39_BTN_OUT", "GPIO38_BTN_IN",
        "", "", "", "", "", "", "", "GPIO21_BTN_ACT", "", "", "GND", "GND",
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

    fp_j1 = make_header_1xN("J1", "YD-ESP32-S3_J1_LEFT", 74.00, 19.00, j1_nets, j1_names, "right",
                            "Hang chan trai YD-ESP32-S3 N16R8 (cach J3 25.40mm)")
    fp_j1.ref_offset = (0.0, 21 * PITCH_254 + 2.4)
    fp_j3 = make_header_1xN("J3", "YD-ESP32-S3_J3_RIGHT", 99.40, 19.00, j3_nets, j3_names, "left",
                            "Hang chan phai YD-ESP32-S3 N16R8 (22 pins)")
    fp_j3.ref_offset = (0.0, 21 * PITCH_254 + 2.4)

    fp_jp_lcd = make_header_1xN(
        "JP_LCD", "LCD_5V_3V3", 21.50, 45.00,
        ["+5V_TOP", "LCD_VCC", "+3V3_LCD"], ["5V", "VCC", "3V3"], "right",
        "Jumper chon nguon man hinh LCD I2C (mac dinh 5V hoac 3.3V)",
        horizontal=True, label_above=False,
    )

    fp_jp_5v = make_header_1xN(
        "JP_5V", "LINK_5V_SEL", 38.50, 87.50,
        ["+5V_RLY", "+5V"], ["R", "M"], "right",
        "Jumper ghep chung nguon 5V MCU & 5V Relay (thao neu cap 2 nguon 5V rieng)",
        horizontal=True, label_above=False,
    )

    footprints: list[FootprintDef] = [
        make_mounting_hole("H1", 4.5, 4.5),
        make_mounting_hole("H2", 115.5, 4.5),
        make_mounting_hole("H3", 4.5, 91.5),
        make_mounting_hole("H4", 115.5, 91.5),
        fp_j1,
        fp_j3,
        make_cap_ceramic("C3", "100nF", 83.50, 19.00, False, "+3V3", "GND",
                         "Tu loc cao tan nguon 3.3V giua J1 & J3 ESP32-S3", hide_val=True),
        # Right side BTN_ACTION & J_PANEL 4-button port (0 crossings, clears DevKit & USB-C)
        make_jst_xh("J_PANEL", "PANEL_4BTN", 109.50, 31.70,
                    ["GND", "GPIO41_BTN_FAN", "GPIO40_BTN_AER", "GPIO39_BTN_OUT", "GPIO38_BTN_IN"],
                    ["GND", "FAN", "AIR", "OUT", "IN"], "",
                    "Cong 4 nut nhan doc lap mat tu (IO38 Bom cap, IO39 Bom xa, IO40 Suc khi, IO41 Quat AUX)",
                    ref_offset=(0.0, -3.5), tag_x=-3.0),
        make_tact_switch_6mm("SW2", "BTN_ACTION", 110.00, 62.18, "GPIO21_BTN_ACT", "GND", "BTN_ACT",
                             "Nut tat coi tam thoi 2 phut / dieu khien tai cho MANUAL (GPIO21)",
                             ref_offset=(0.0, 4.2), ref_just="center"),
        make_cap_ceramic("C_SW2", "100nF", 110.00, 48.00, True, "GND", "GPIO21_BTN_ACT",
                         "Tu chong doi phan cung nut BTN_ACTION", hide_val=True),
        # Upper-left Buzzer & Alert block (matches J1.9 IO16 & J1.10 IO17)
        make_buzzer_12mm("BZ1", "Buzzer_5V_Active", 28.00, 19.00, "+5V_TOP", "BZ_DRV",
                         "Coi bao dong chu dong 5V 12mm (kich qua Q1)"),
        make_diode_h("D1", "1N4148", 22.00, 28.00, "+5V_TOP", "BZ_DRV",
                     "Diode dap xung nguoc bao ve transistor kich coi", ref_below=True),
        make_npn_to92_wide_vert("Q1", "S8050_2N2222A", 39.00, 28.00, "BZ_DRV", "BZ_BASE", "GND_INT",
                                "Transistor NPN S8050/2N2222A khuech dai dong kich coi"),
        make_resistor_axial_h("R_BZ", "1k", 44.00, 30.54, "BZ_BASE", "GPIO16_BUZZER",
                              "Dien tro han dong cuc B transistor Q1 (GPIO16)", ref_below=False),
        make_led_3mm("LED_ALERT", "RED_3MM", 44.50, 36.50, "LED_ALERT_A", "GND_INT",
                     "LED do canh bao loi/vuot nguong tai cho", cathode_left=True),
        make_resistor_axial_h("R_ALERT", "330R", 48.00, 41.86, "LED_ALERT_A", "GPIO17_ALERT",
                              "Dien tro han dong LED canh bao do (GPIO17)", ref_below=False),
        # SW1 (BTN_MODE, IO18) rotated logically so GND_INT top & IO18 bottom align with J1.11
        make_tact_switch_6mm("SW1", "BTN_MODE", 31.50, 39.50, "GND_INT", "GPIO18_BTN_MODE", "BTN_MODE",
                             "Nut nhan doi trang LCD / giu >= 1.5s doi AUTO-MANUAL (GPIO18)",
                             ref_offset=(0.0, 4.2), ref_just="center", flip_io_bottom=True),
        make_cap_ceramic("C_SW1", "100nF", 38.00, 38.00, True, "GND_INT", "GPIO18_BTN_MODE",
                         "Tu chong doi phan cung nut BTN_MODE", ref_offset=(2.0, 2.54), ref_just="left", hide_val=True),
        # Left column peripherals top-to-bottom matching J1 pin order
        make_jst_xh("J_LCD", "LCD_I2C_1602", 12.50, 44.50,
                    ["GND_INT", "LCD_VCC", "I2C_SDA", "I2C_SCL"], ["GND", "VCC", "SDA", "SCL"], "LCD",
                    "Cong man hinh LCD I2C 16x2/20x4 (SDA=IO8, SCL=IO9)",
                    ref_offset=(0.0, -3.4), lbl_pos=(7.5, 6.2)),
        fp_jp_lcd,
        make_resistor_axial_h("R_SDA", "4.7k", 38.00, 48.20, "I2C_SDA", "+3V3_LCD",
                              "Dien tro keo len 3.3V cho duong I2C SDA (GPIO8)", ref_below=False),
        make_resistor_axial_h("R_SCL", "4.7k", 38.00, 56.50, "I2C_SCL", "+3V3_SCL",
                              "Dien tro keo len 3.3V cho duong I2C SCL (GPIO9)", ref_below=True),
        make_jst_xh("J_RLY_A", "RELAY_2CH_A", 12.50, 58.00,
                    ["+5V_RLY_A", "GND_INT", "GPIO12_RLY_IN", "GPIO13_RLY_OUT"], ["DC+", "DC-", "IN1", "IN2"], "RLY-A",
                    "Module Relay 2 kenh A (IN1=IO12 Bom cap, IN2=IO13 Bom xa)",
                    ref_offset=(7.5, 2.5), lbl_pos=(7.5, 5.2)),
        make_jst_xh("J_RLY_B", "RELAY_2CH_B", 12.50, 71.50,
                    ["+5V_RLY_B", "GND_INT", "GPIO14_RLY_AER", "GPIO15_RLY_AUX_J"], ["DC+", "DC-", "IN1", "IN2"], "RLY-B",
                    "Module Relay 2 kenh B (IN1=IO14 Suc khi, IN2=IO15 Quat lam mat AUX)",
                    ref_offset=(10.5, 3.0), lbl_pos=(10.5, 5.6)),
        # Bottom power row & Power LED (clear of J1/J3 USB-C zone X=72..102)
        make_screw_2p("J_PWR_RLY", "PWR_5V_RLY", 11.00, 87.50, "+5V_RLY", "GND", "+5VR", "GND",
                      "Domino 5.08mm cap nguon 5V rieng cho 2 module Relay", lbl_above=True),
        make_cap_elec("C4", "100uF_16V", 22.50, 87.50, "+5V_RLY", "GND",
                      "Tu hoa loc nguon 5V Relay"),
        make_cap_ceramic("C5", "100nF", 29.20, 87.50, False, "+5V_RLY", "GND",
                         "Tu gom loc cao tan nguon 5V Relay", hide_val=True),
        fp_jp_5v,
        make_screw_2p("J_PWR_MCU", "PWR_5V_MCU", 46.50, 87.50, "+5V", "GND", "+5V", "GND",
                      "Domino 5.08mm cap nguon 5V DC cho Gateway ESP32-S3", lbl_above=True),
        make_cap_elec("C1", "100uF_16V", 57.50, 87.50, "+5V", "GND",
                      "Tu hoa loc nguon 5V ESP32-S3"),
        make_cap_ceramic("C2", "100nF", 64.00, 87.50, False, "+5V", "GND",
                         "Tu gom loc cao tan nguon 5V ESP32-S3", hide_val=True),
        make_resistor_axial_h("R_PWR", "1k", 54.50, 78.50, "+5V", "LED_PWR_A",
                              "Dien tro han dong LED bao nguon 5V", ref_below=False),
        make_led_3mm("LED_PWR", "GREEN_3MM", 70.00, 78.50, "LED_PWR_A", "GND",
                     "LED xanh bao trang thai nguon 5V Gateway"),
        # --- Top-side 0R wire-bridge jumpers for 100% single-sided B.Cu ---
        make_jumper_bridge("JMP1", 67.50, 25.50, 67.50, 14.50, "GPIO15_RLY_AUX", "GPIO15_RLY_AUX_J",
                           "Cau day 0R mat tren cho tin hieu IO15 Relay B4 nhay qua bus +3V3",
                           ref_offset=(-1.8, 5.5), ref_just="right"),
        make_jumper_bridge("JMP2", 61.50, 34.50, 61.50, 48.00, "+3V3", "+3V3_LCD",
                           "Cau day 0R mat tren dua +3V3 qua IO16/IO17/IO18 xuong tro keo I2C",
                           ref_offset=(1.6, 1.5), ref_just="left"),
        make_jumper_bridge("JMP3", 51.20, 48.20, 51.20, 56.50, "+3V3_LCD", "+3V3_SCL",
                           "Cau day 0R mat tren noi +3V3 cho tro keo I2C SCL qua bus SDA/SCL",
                           ref_offset=(1.6, 4.2), ref_just="left"),
        make_jumper_bridge("JMP4", 20.50, 80.50, 20.50, 71.50, "+5V_RLY", "+5V_RLY_B",
                           "Cau day 0R mat tren cap nguon +5V_RLY vao J_RLY_B nhay qua IO14",
                           ref_offset=(-1.5, -4.8), ref_just="right"),
        make_jumper_bridge("JMP5", 17.20, 71.50, 17.20, 58.00, "+5V_RLY_B", "+5V_RLY_A",
                           "Cau day 0R mat tren cap nguon +5V_RLY tu J_RLY_B len J_RLY_A qua IO12/13",
                           ref_offset=(2.0, -3.5), ref_just="left"),
        make_jumper_bridge("JMP6", 29.50, 70.50, 29.50, 55.50, "+5V", "+5V_MID",
                           "Cau day 0R mat tren dua nguon 5V qua cac day tin hieu Relay (IO12/13/14)",
                           ref_offset=(1.6, 6.0), ref_just="left"),
        make_jumper_bridge("JMP7", 17.20, 55.50, 17.20, 41.00, "+5V_MID", "+5V_TOP",
                           "Cau day 0R mat tren dua nguon 5V qua SCL/SDA/VCC len JP_LCD, D1 va Coi BZ1",
                           ref_offset=(0.0, -16.8), ref_just="center"),
        make_jumper_bridge("JMP8", 9.20, 14.50, 9.20, 8.50, "GND_INT", "GND",
                           "Cau day 0R mat tren noi mass khu vuc noi bo ra GND chinh qua duong IO15",
                           ref_offset=(1.8, 3.0), ref_just="left"),
    ]

    nets_ordered = [
        "GND", "GND_INT",
        "+5V", "+5V_MID", "+5V_TOP",
        "+5V_RLY", "+5V_RLY_B", "+5V_RLY_A",
        "+3V3", "+3V3_LCD", "+3V3_SCL", "LCD_VCC",
        "I2C_SDA", "I2C_SCL",
        "GPIO12_RLY_IN", "GPIO13_RLY_OUT", "GPIO14_RLY_AER",
        "GPIO15_RLY_AUX", "GPIO15_RLY_AUX_J",
        "GPIO16_BUZZER", "BZ_BASE", "BZ_DRV",
        "GPIO17_ALERT", "LED_ALERT_A", "LED_PWR_A",
        "GPIO18_BTN_MODE", "GPIO21_BTN_ACT",
        "GPIO38_BTN_IN", "GPIO39_BTN_OUT", "GPIO40_BTN_AER", "GPIO41_BTN_FAN",
    ] + nc_nets

    W_SIG = 0.60
    W_PWR = 0.90
    W_RLY = 1.10

    tracks: list[TrackSeg] = [
        # --- +3V3 (0.90mm B.Cu): J1.1/2 (74.00,19.00/21.54) -> C3.1 (83.50,19.00) & LEFT -> JMP2.1 (61.50,34.50) ---
        TrackSeg(74.00, 19.00, 83.50, 19.00, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(74.00, 19.00, 74.00, 21.54, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(74.00, 21.54, 61.50, 21.54, W_PWR, "B.Cu", "+3V3"),
        TrackSeg(61.50, 21.54, 61.50, 34.50, W_PWR, "B.Cu", "+3V3"),

        # --- +3V3_LCD (0.90mm B.Cu): JMP2.2 (61.50,48.00) -> JMP3.1 (51.20,48.20) -> R_SDA.2 (48.16,48.20) -> JP_LCD.3 (26.58,45.00) ---
        TrackSeg(61.50, 48.00, 51.20, 48.20, W_PWR, "B.Cu", "+3V3_LCD"),
        TrackSeg(51.20, 48.20, 48.16, 48.20, W_PWR, "B.Cu", "+3V3_LCD"),
        TrackSeg(48.16, 48.20, 46.00, 46.20, W_PWR, "B.Cu", "+3V3_LCD"),
        TrackSeg(46.00, 46.20, 26.58, 46.20, W_PWR, "B.Cu", "+3V3_LCD"),
        TrackSeg(26.58, 46.20, 26.58, 45.00, W_PWR, "B.Cu", "+3V3_LCD"),

        # --- +3V3_SCL (0.90mm B.Cu): JMP3.2 (51.20,56.50) -> R_SCL.2 (48.16,56.50) ---
        TrackSeg(51.20, 56.50, 48.16, 56.50, W_PWR, "B.Cu", "+3V3_SCL"),

        # --- GPIO15_RLY_AUX & GPIO15_RLY_AUX_J (0.60mm B.Cu): J1.8 (74.00,36.78) -> JMP1 -> perimeter to J_RLY_B.4 (12.50,79.12) ---
        TrackSeg(74.00, 36.78, 67.50, 36.78, W_SIG, "B.Cu", "GPIO15_RLY_AUX"),
        TrackSeg(67.50, 36.78, 67.50, 25.50, W_SIG, "B.Cu", "GPIO15_RLY_AUX"),
        TrackSeg(67.50, 14.50, 67.50, 11.50, W_SIG, "B.Cu", "GPIO15_RLY_AUX_J"),
        TrackSeg(67.50, 11.50, 6.00, 11.50, W_SIG, "B.Cu", "GPIO15_RLY_AUX_J"),
        TrackSeg(6.00, 11.50, 6.00, 79.12, W_SIG, "B.Cu", "GPIO15_RLY_AUX_J"),
        TrackSeg(6.00, 79.12, 12.50, 79.12, W_SIG, "B.Cu", "GPIO15_RLY_AUX_J"),

        # --- GPIO16_BUZZER, BZ_BASE, BZ_DRV (0.60mm B.Cu) ---
        TrackSeg(74.00, 39.32, 56.50, 39.32, W_SIG, "B.Cu", "GPIO16_BUZZER"),
        TrackSeg(56.50, 39.32, 56.50, 30.54, W_SIG, "B.Cu", "GPIO16_BUZZER"),
        TrackSeg(56.50, 30.54, 54.16, 30.54, W_SIG, "B.Cu", "GPIO16_BUZZER"),
        TrackSeg(44.00, 30.54, 39.00, 30.54, W_SIG, "B.Cu", "BZ_BASE"),
        TrackSeg(39.00, 28.00, 32.16, 28.00, W_SIG, "B.Cu", "BZ_DRV"),
        TrackSeg(32.16, 28.00, 31.81, 19.00, W_SIG, "B.Cu", "BZ_DRV"),

        # --- GPIO17_ALERT & LED_ALERT_A (0.60mm B.Cu) ---
        TrackSeg(74.00, 41.86, 58.16, 41.86, W_SIG, "B.Cu", "GPIO17_ALERT"),
        TrackSeg(48.00, 41.86, 47.04, 36.50, W_SIG, "B.Cu", "LED_ALERT_A"),

        # --- GPIO18_BTN_MODE (0.60mm B.Cu): SW1.1 (28.25,41.75) -> SW1.2 (34.75,41.75) -> C_SW1.2 (38.00,43.08) -> J1.11 (74.00,44.40) ---
        TrackSeg(28.25, 41.75, 34.75, 41.75, W_SIG, "B.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(34.75, 41.75, 38.00, 43.08, W_SIG, "B.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(38.00, 43.08, 46.00, 44.40, W_SIG, "B.Cu", "GPIO18_BTN_MODE"),
        TrackSeg(46.00, 44.40, 74.00, 44.40, W_SIG, "B.Cu", "GPIO18_BTN_MODE"),

        # --- I2C_SDA (0.60mm B.Cu): J_LCD.3 (12.50,49.58) -> R_SDA.1 (38.00,48.20) -> J1.12 (74.00,46.94) ---
        TrackSeg(12.50, 49.58, 28.00, 50.20, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(28.00, 50.20, 38.00, 50.20, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(38.00, 50.20, 38.00, 48.20, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(38.00, 50.20, 65.50, 50.20, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(65.50, 50.20, 68.50, 46.94, W_SIG, "B.Cu", "I2C_SDA"),
        TrackSeg(68.50, 46.94, 74.00, 46.94, W_SIG, "B.Cu", "I2C_SDA"),

        # --- I2C_SCL (0.60mm B.Cu): J_LCD.4 (12.50,52.12) -> R_SCL.1 (38.00,56.50) -> J1.15 (74.00,54.56) ---
        TrackSeg(12.50, 52.12, 28.00, 52.60, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(28.00, 52.60, 38.00, 52.60, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(38.00, 52.60, 38.00, 56.50, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(38.00, 52.60, 68.50, 52.60, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(68.50, 52.60, 70.00, 54.56, W_SIG, "B.Cu", "I2C_SCL"),
        TrackSeg(70.00, 54.56, 74.00, 54.56, W_SIG, "B.Cu", "I2C_SCL"),

        # --- LCD_VCC (0.90mm B.Cu): JP_LCD.2 (24.04,45.00) -> J_LCD.2 (12.50,47.04) ---
        TrackSeg(24.04, 45.00, 24.04, 47.04, W_PWR, "B.Cu", "LCD_VCC"),
        TrackSeg(24.04, 47.04, 12.50, 47.04, W_PWR, "B.Cu", "LCD_VCC"),

        # --- Relay signals under JMP6 (0.60mm B.Cu): GPIO12, GPIO13, GPIO14 ---
        TrackSeg(12.50, 63.08, 24.00, 62.18, W_SIG, "B.Cu", "GPIO12_RLY_IN"),
        TrackSeg(24.00, 62.18, 74.00, 62.18, W_SIG, "B.Cu", "GPIO12_RLY_IN"),

        TrackSeg(12.50, 65.62, 24.00, 64.72, W_SIG, "B.Cu", "GPIO13_RLY_OUT"),
        TrackSeg(24.00, 64.72, 74.00, 64.72, W_SIG, "B.Cu", "GPIO13_RLY_OUT"),

        # GPIO14 climbs up at X=23.50 before JMP6 (X=29.50) so it hits J1.20 ABOVE +5V (69.80)!
        TrackSeg(12.50, 76.58, 23.50, 76.58, W_SIG, "B.Cu", "GPIO14_RLY_AER"),
        TrackSeg(23.50, 76.58, 23.50, 67.26, W_SIG, "B.Cu", "GPIO14_RLY_AER"),
        TrackSeg(23.50, 67.26, 74.00, 67.26, W_SIG, "B.Cu", "GPIO14_RLY_AER"),

        # --- +5V_RLY (1.10mm B.Cu): J_PWR_RLY.1 -> C4.1 -> C5.1 -> JP_5V.1 & JMP4.1 ---
        TrackSeg(11.00, 87.50, 11.00, 84.00, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(11.00, 84.00, 20.50, 84.00, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(20.50, 84.00, 22.50, 84.00, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(22.50, 84.00, 22.50, 87.50, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(22.50, 84.00, 29.20, 84.00, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(29.20, 84.00, 29.20, 87.50, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(29.20, 84.00, 38.50, 84.00, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(38.50, 84.00, 38.50, 87.50, W_RLY, "B.Cu", "+5V_RLY"),
        TrackSeg(20.50, 84.00, 20.50, 80.50, W_RLY, "B.Cu", "+5V_RLY"),

        # --- +5V_RLY_B & +5V_RLY_A (1.10mm B.Cu) ---
        TrackSeg(20.50, 71.50, 17.20, 71.50, W_RLY, "B.Cu", "+5V_RLY_B"),
        TrackSeg(17.20, 71.50, 12.50, 71.50, W_RLY, "B.Cu", "+5V_RLY_B"),
        TrackSeg(17.20, 58.00, 12.50, 58.00, W_RLY, "B.Cu", "+5V_RLY_A"),

        # --- +5V (0.90mm B.Cu): J1.21 (74.00,69.80) -> spine X=52.00 -> bottom row + R_PWR + JMP6.1 ---
        TrackSeg(74.00, 69.80, 52.00, 69.80, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 69.80, 52.00, 78.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 78.50, 52.00, 80.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 80.50, 52.00, 84.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 84.00, 46.50, 84.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(46.50, 84.00, 41.04, 84.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(41.04, 84.00, 41.04, 87.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(46.50, 84.00, 46.50, 87.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 84.00, 57.50, 84.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(57.50, 84.00, 64.00, 84.00, W_PWR, "B.Cu", "+5V"),
        TrackSeg(57.50, 84.00, 57.50, 87.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(64.00, 84.00, 64.00, 87.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 78.50, 54.50, 78.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(52.00, 80.50, 29.50, 80.50, W_PWR, "B.Cu", "+5V"),
        TrackSeg(29.50, 80.50, 29.50, 70.50, W_PWR, "B.Cu", "+5V"),

        # --- +5V_MID (0.90mm B.Cu): JMP6.2 (29.50,55.50) -> JMP7.1 (17.20,55.50) ---
        TrackSeg(29.50, 55.50, 17.20, 55.50, W_PWR, "B.Cu", "+5V_MID"),

        # --- +5V_TOP (0.90mm B.Cu): JMP7.2 (17.20,41.00) -> JP_LCD.1 (21.50,45.00) & UP to D1.1 (22.00,28.00) & BZ1.1 (24.19,19.00) ---
        TrackSeg(17.20, 41.00, 21.50, 45.00, W_PWR, "B.Cu", "+5V_TOP"),
        TrackSeg(17.20, 41.00, 17.20, 28.00, W_PWR, "B.Cu", "+5V_TOP"),
        TrackSeg(17.20, 28.00, 22.00, 28.00, W_PWR, "B.Cu", "+5V_TOP"),
        TrackSeg(22.00, 28.00, 24.19, 19.00, W_PWR, "B.Cu", "+5V_TOP"),

        # --- LED_PWR_A (0.60mm B.Cu) ---
        TrackSeg(64.66, 78.50, 70.00, 78.50, W_SIG, "B.Cu", "LED_PWR_A"),

        # --- GPIO21_BTN_ACT (0.60mm B.Cu): J3.18 (99.40,62.18) -> SW2 & C_SW2 ---
        TrackSeg(99.40, 62.18, 104.50, 62.18, W_SIG, "B.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(104.50, 62.18, 106.75, 59.93, W_SIG, "B.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(106.75, 59.93, 110.00, 59.93, W_SIG, "B.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(110.00, 59.93, 113.25, 59.93, W_SIG, "B.Cu", "GPIO21_BTN_ACT"),
        TrackSeg(110.00, 53.08, 110.00, 59.93, W_SIG, "B.Cu", "GPIO21_BTN_ACT"),

        # --- GND_INT (0.90mm B.Cu): interior mass bus linking J_RLY_B.2, J_RLY_A.2, J_LCD.1, SW1, C_SW1, LED_ALERT, Q1.1 -> JMP8.1 ---
        TrackSeg(12.50, 74.04, 9.20, 74.04, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(9.20, 74.04, 9.20, 60.54, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(9.20, 60.54, 12.50, 60.54, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(9.20, 60.54, 9.20, 44.50, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(9.20, 44.50, 12.50, 44.50, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(9.20, 44.50, 9.20, 14.50, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(9.20, 14.50, 28.00, 14.50, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(28.00, 14.50, 28.00, 33.08, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(28.00, 33.08, 39.00, 33.08, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(39.00, 33.08, 38.00, 38.00, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(38.00, 38.00, 44.50, 36.50, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(28.00, 33.08, 28.25, 37.25, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(28.25, 37.25, 34.75, 37.25, W_PWR, "B.Cu", "GND_INT"),
        TrackSeg(34.75, 37.25, 38.00, 38.00, W_PWR, "B.Cu", "GND_INT"),

        # --- J_PANEL 4 independent panel buttons (0.60mm B.Cu): J3.7..10 -> J_PANEL.2..5 ---
        TrackSeg(99.40, 34.24, 109.50, 34.24, W_SIG, "B.Cu", "GPIO41_BTN_FAN"),
        TrackSeg(99.40, 36.78, 109.50, 36.78, W_SIG, "B.Cu", "GPIO40_BTN_AER"),
        TrackSeg(99.40, 39.32, 109.50, 39.32, W_SIG, "B.Cu", "GPIO39_BTN_OUT"),
        TrackSeg(99.40, 41.86, 109.50, 41.86, W_SIG, "B.Cu", "GPIO38_BTN_IN"),

        # --- Direct GND backbone traces on B.Cu supplementing GND pour ---
        TrackSeg(9.20, 8.50, 14.00, 5.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(14.00, 5.00, 65.00, 5.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(88.58, 19.00, 99.40, 19.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(99.40, 19.00, 116.50, 19.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(116.50, 19.00, 116.50, 31.70, W_PWR, "B.Cu", "GND"),
        TrackSeg(116.50, 31.70, 109.50, 31.70, W_PWR, "B.Cu", "GND"),
        TrackSeg(116.50, 31.70, 116.50, 48.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(116.50, 48.00, 110.00, 48.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(116.50, 48.00, 116.50, 64.43, W_PWR, "B.Cu", "GND"),
        TrackSeg(116.50, 64.43, 113.25, 64.43, W_PWR, "B.Cu", "GND"),
        TrackSeg(106.75, 64.43, 113.25, 64.43, W_PWR, "B.Cu", "GND"),
        TrackSeg(106.75, 64.43, 106.75, 69.80, W_PWR, "B.Cu", "GND"),
        TrackSeg(106.75, 69.80, 99.40, 69.80, W_PWR, "B.Cu", "GND"),
        TrackSeg(99.40, 69.80, 99.40, 72.34, W_PWR, "B.Cu", "GND"),
        TrackSeg(106.75, 69.80, 106.75, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(16.08, 87.50, 16.08, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(25.04, 87.50, 25.04, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(34.28, 87.50, 34.28, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(51.58, 87.50, 51.58, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(60.04, 87.50, 60.04, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(69.08, 87.50, 69.08, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(16.08, 93.00, 106.75, 93.00, W_PWR, "B.Cu", "GND"),
        TrackSeg(72.54, 78.50, 74.00, 72.34, W_PWR, "B.Cu", "GND"),
        TrackSeg(72.54, 78.50, 72.54, 87.50, W_PWR, "B.Cu", "GND"),
        TrackSeg(72.54, 87.50, 69.08, 87.50, W_PWR, "B.Cu", "GND"),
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
        "meta": {"filename": "gateway_esp32s3_1layer.kicad_pro", "version": 1},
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
        '  (generator "generate_pcb_s3_1layer")',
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
        f'  (gr_text "NHOM 5 - GATEWAY ESP32-S3 1-LAYER" (at 41.0 4.2 0) (layer "F.SilkS") '
        f'(effects (font (size 0.92 0.92) (thickness 0.16))) (uuid "{uid("title")}"))'
    )
    lines.append(
        f'  (gr_text "1-MAT B.CU 25.4MM + 8 CAU DAY" (at 41.0 7.0 0) (layer "F.SilkS") '
        f'(effects (font (size 0.85 0.85) (thickness 0.15))) (uuid "{uid("subtitle")}"))'
    )
    lines.append(
        f'  (gr_rect (start 69.5 0.8) (end 104.5 16.0) (stroke (width 0.15) (type dash)) '
        f'(fill none) (layer "F.SilkS") (uuid "{uid("rfbox")}"))'
    )
    lines.append(
        f'  (gr_text "RF ANTENNA KEEPOUT" (at 87.0 8.4 0) (layer "F.SilkS") '
        f'(effects (font (size 0.95 0.95) (thickness 0.16))) (uuid "{uid("rftxt")}"))'
    )
    lines.append(
        f'  (gr_text "USB-C CLEARANCE" (at 86.70 84.5 0) (layer "F.SilkS") '
        f'(effects (font (size 0.90 0.90) (thickness 0.15))) (uuid "{uid("usbtxt")}"))'
    )

    for fp in footprints:
        lines.append(f'  (footprint "{fp.fp_name}" (layer "F.Cu") (at {fp.x:.3f} {fp.y:.3f} {fp.rot:.1f}) (uuid "{uid("fp-" + fp.ref)}")')
        if fp.ref.startswith("H"):
            lines.append('    (attr board_only exclude_from_bom)')
        rj_clause = f' (justify {fp.ref_just})' if fp.ref_just != "center" else ''
        lines.append(f'    (property "Reference" "{fp.ref}" (at {fp.ref_offset[0]:.3f} {fp.ref_offset[1]:.3f} 0) (layer "F.SilkS") (uuid "{uid("ref-" + fp.ref)}") (effects (font (size 0.90 0.90) (thickness 0.15)){rj_clause}))')
        val_hide = ' (hide yes)' if fp.hide_val else ''
        lines.append(f'    (property "Value" "{fp.value}" (at {fp.val_offset[0]:.3f} {fp.val_offset[1]:.3f} 0) (layer "F.Fab") (uuid "{uid("val-" + fp.ref)}") (effects (font (size 0.85 0.85) (thickness 0.14))){val_hide})')

        for idx, (x1, y1, x2, y2) in enumerate(fp.silk_lines):
            lines.append(f'    (fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{uid(f"sl-{fp.ref}-{idx}")}"))')
        for idx, (cx, cy, r) in enumerate(fp.silk_circles):
            lines.append(f'    (fp_circle (center {cx:.3f} {cy:.3f}) (end {cx + r:.3f} {cy:.3f}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f"sc-{fp.ref}-{idx}")}"))')
        for idx, (txt, lx, ly, just) in enumerate(fp.pin_labels):
            j_clause = f' (justify {just})' if just != "center" else ''
            lines.append(f'    (fp_text user "{txt}" (at {lx:.3f} {ly:.3f} 0) (layer "F.SilkS") (uuid "{uid(f"pt-{fp.ref}-{idx}")}") (effects (font (size 0.82 0.82) (thickness 0.14)){j_clause}))')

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
        '  (generator "generate_pcb_s3_1layer")',
        '  (generator_version "10.0")',
        f'  (uuid "{uid("sch-root")}")',
        '  (paper "A3")',
        '  (title_block',
        '    (title "Gateway ESP32-S3 N16R8 - PCB 1 Mat (Do an 2 - Nhom 5)")',
        '    (date "2026-12-19")',
        '    (rev "1L-1.0")',
        '  )',
        '  (lib_symbols',
    ]
    lines.extend(lib_conn(22))
    lines.extend(lib_conn(5))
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
        "J_PANEL": "Conn:Conn_01x05",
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
        "J_PANEL": (198.12, 134.62),
        "J1": (236.22, 55.88),
        "J3": (299.72, 55.88),
    }
    jmp_idx = 0
    for fp in footprints:
        if fp.ref.startswith("JMP"):
            lib_id_map[fp.ref] = "Device:R"
            sch_pos[fp.ref] = (190.50 + jmp_idx * 20.32, 193.04)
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
            f'    (instances (project "gateway_esp32s3_1layer" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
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
            f'    (instances (project "gateway_esp32s3_1layer" (path "/{uid("sch-root")}" (reference "{ref}") (unit 1))))',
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
        lines.append(f'    (instances (project "gateway_esp32s3_1layer" (path "/{uid("sch-root")}" (reference "{fp.ref}") (unit 1))))')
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
            e_net, b_net, c_net = pad_by_num["1"], pad_by_num["2"], pad_by_num["3"]
            add_wire(sx, sy + 5.08, sx, sy + 7.62)
            add_pwr(e_net, sx, sy + 7.62) if e_net in ("+5V", "+5V_RLY", "+3V3", "GND") else add_label(e_net, sx, sy + 7.62, 270)
            add_wire(sx - 5.08, sy, sx - 10.16, sy)
            add_label(b_net, sx - 10.16, sy, 180)
            add_wire(sx, sy - 5.08, sx, sy - 7.62)
            add_label(c_net, sx, sy - 7.62, 90)
        elif lib_id == "Switch:SW_Push_4pin":
            # Schematic symbol pins: 1=(-5.08,-2.54), 2=(-5.08,+2.54), 3=(+5.08,-2.54), 4=(+5.08,+2.54) in world Y-down
            left_net, right_net = pad_by_num["1"], pad_by_num["3"]
            add_wire(sx - 5.08, sy - 2.54, sx - 7.62, sy - 2.54)
            add_wire(sx - 5.08, sy + 2.54, sx - 7.62, sy + 2.54)
            add_wire(sx - 7.62, sy - 2.54, sx - 7.62, sy + 2.54)
            add_wire(sx - 7.62, sy - 2.54, sx - 10.16, sy - 2.54)
            if left_net in ("+5V", "+5V_RLY", "+3V3", "GND"):
                add_pwr(left_net, sx - 10.16, sy - 2.54)
            else:
                add_label(left_net, sx - 10.16, sy - 2.54, 180)
            add_wire(sx + 5.08, sy - 2.54, sx + 7.62, sy - 2.54)
            add_wire(sx + 5.08, sy + 2.54, sx + 7.62, sy + 2.54)
            add_wire(sx + 7.62, sy - 2.54, sx + 7.62, sy + 2.54)
            if right_net in ("+5V", "+5V_RLY", "+3V3", "GND"):
                add_pwr(right_net, sx + 7.62, sy + 2.54)
            else:
                add_label(right_net, sx + 7.62, sy + 2.54, 0)
        else:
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
    bom_path = mfg_dir / "BOM_gateway_esp32s3_1layer.csv"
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
    (out_dir / "gateway_esp32s3_1layer.kicad_pro").write_text(render_kicad_pro(), encoding="utf-8")
    (out_dir / "gateway_esp32s3_1layer.kicad_sch").write_text(render_kicad_sch(footprints), encoding="utf-8")
    (out_dir / "gateway_esp32s3_1layer.kicad_pcb").write_text(render_kicad_pcb(footprints, tracks, vias, nets), encoding="utf-8")
    bom = write_bom(out_dir, footprints)
    print(f"Generated 1-layer KiCad project in: {out_dir}")
    print(f"  - Footprints: {len(footprints)}, B.Cu tracks: {len(tracks)}, Vias: {len(vias)}")
    print(f"  - BOM: {bom}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    generate_project(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

