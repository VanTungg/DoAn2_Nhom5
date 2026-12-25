"""
serial_logger.py
Nhom 5 - Do an 2: Thu thap du lieu thuc nghiem tu dong qua Serial (ESP32-S3) ra file CSV.

Ho tro 2 che do:
  - status : Gui lenh 'status' dinh ky va phan tich khoi trang thai tu firmware chinh (aquaculture_esp32s3.ino)
  - live   : Doc cac dong 'LIVE | T=... | pH=... | Turb=... | WL=...' tu sketch hieu chuan (02_sensor_calibration.ino)

Cach dung:
  python tools/serial_logger.py --list-ports
  python tools/serial_logger.py --port COM11 --mode status --interval 2 --out tools/burnin_log_raw.csv
  python tools/serial_logger.py --port COM11 --mode live --duration 60 --out tools/calib_live_raw.csv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
import serial.tools.list_ports

CSV_FIELDS = [
    "timestamp",
    "temp_c",
    "ph",
    "turbidity_ntu",
    "water_level_pct",
    "water_level_cm",
    "pump_in",
    "pump_out",
    "aerator",
    "mode",
    "wifi",
    "blynk",
    "interlock",
]

# Regex khop dinh dang LIVE tu 02_sensor_calibration.ino
LIVE_RE = re.compile(
    r"LIVE\s*\|\s*T=([\-0-9.]+)\s*C(?:\s*\[[^\]]*\])?\s*\|\s*pH=([\-0-9.]+).*?"
    r"\|\s*Turb=([\-0-9.]+)\s*NTU.*?\|\s*WL=([\-0-9.]+)\s*cm\s*\(([0-9]+)%\)"
)

# Regex khop cac dong trong printStatusReport() cua aquaculture_esp32s3.ino
RE_MODE = re.compile(r"Che do\s*:\s*(AUTO|MANUAL)")
RE_NET = re.compile(r"Mang\s*:\s*WiFi=(OK|OFF)\s*\|\s*Blynk=(OK|OFF)")
RE_TEMP = re.compile(r"Nhiet do\s*:\s*([\-0-9.]+)\s*C")
RE_PH = re.compile(r"Do pH\s*:\s*([\-0-9.]+)")
RE_TURB = re.compile(r"Do duc\s*:\s*([\-0-9.]+)\s*NTU")
RE_WL = re.compile(r"Muc nuoc\s*:\s*([0-9]+)%\s*\(([\-0-9.]+)cm")
RE_ACT = re.compile(
    r"Chap hanh\s*:\s*BomCap=([01])\s*\|\s*BomXa=([01])\s*\|\s*SucKhi=([01])"
)
RE_LOCK = re.compile(r"Khoa an toan\s*:\s*(DA KICH HOAT|KHONG)\s*\(([^)]*)\)")


def list_serial_ports() -> int:
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("Khong tim thay cong COM nao dang ket noi.")
        return 0

    print("Danh sach cong Serial/COM hien co:")
    for p in ports:
        desc = p.description or "Unknown"
        hwid = p.hwid or ""
        hint = ""
        upper = f"{desc} {hwid}".upper()
        if any(k in upper for k in ("CP210", "CH340", "CH343", "USB JTAG", "303A:1001", "ESP32")):
            hint = "  <-- [Goi y ESP32-S3]"
        print(f"  - {p.device:<8} | {desc} | {hwid}{hint}")
    return 0


def parse_status_block(lines: list[str]) -> dict[str, object] | None:
    text = "\n".join(lines)
    m_temp = RE_TEMP.search(text)
    m_ph = RE_PH.search(text)
    m_turb = RE_TURB.search(text)
    m_wl = RE_WL.search(text)
    if not (m_temp and m_ph and m_turb and m_wl):
        return None

    m_mode = RE_MODE.search(text)
    m_net = RE_NET.search(text)
    m_act = RE_ACT.search(text)
    m_lock = RE_LOCK.search(text)

    interlock_str = "OK"
    if m_lock:
        if m_lock.group(1) == "DA KICH HOAT":
            interlock_str = m_lock.group(2).strip() or "LOCKED"
        else:
            interlock_str = m_lock.group(2).strip() or "KHONG"

    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "temp_c": float(m_temp.group(1)),
        "ph": float(m_ph.group(1)),
        "turbidity_ntu": float(m_turb.group(1)),
        "water_level_pct": int(m_wl.group(1)),
        "water_level_cm": float(m_wl.group(2)),
        "pump_in": int(m_act.group(1)) if m_act else "",
        "pump_out": int(m_act.group(2)) if m_act else "",
        "aerator": int(m_act.group(3)) if m_act else "",
        "mode": m_mode.group(1) if m_mode else "",
        "wifi": m_net.group(1) if m_net else "",
        "blynk": m_net.group(2) if m_net else "",
        "interlock": interlock_str,
    }


def parse_live_line(line: str) -> dict[str, object] | None:
    m = LIVE_RE.search(line)
    if not m:
        return None
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "temp_c": float(m.group(1)),
        "ph": float(m.group(2)),
        "turbidity_ntu": float(m.group(3)),
        "water_level_pct": int(m.group(5)),
        "water_level_cm": float(m.group(4)),
        "pump_in": "",
        "pump_out": "",
        "aerator": "",
        "mode": "CALIB_LIVE",
        "wifi": "",
        "blynk": "",
        "interlock": "",
    }


def run_logger(args: argparse.Namespace) -> int:
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = out_path.exists() and out_path.stat().st_size > 0

    print(
        f"Mo cong {args.port} ({args.baud} baud) | che do={args.mode} | "
        f"luu vao: {out_path} (Nhan Ctrl+C de dung)"
    )

    count = 0
    start_ts = time.monotonic()
    last_poll_ts = 0.0
    collecting_block = False
    block_lines: list[str] = []

    with (
        serial.Serial(args.port, args.baud, timeout=0.25) as ser,
        out_path.open("a", encoding="utf-8-sig", newline="") as f,
    ):
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if not file_exists:
            writer.writeheader()
            f.flush()

        # Cho ESP32 on dinh neu vua mo cong COM
        time.sleep(0.5)
        ser.reset_input_buffer()

        if args.mode == "live":
            ser.write(b"live\n")

        try:
            while True:
                now = time.monotonic()
                if args.duration > 0 and (now - start_ts) >= args.duration:
                    break

                if args.mode == "status" and (now - last_poll_ts) >= args.interval:
                    last_poll_ts = now
                    ser.write(b"status\n")

                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue

                if args.mode == "live":
                    row = parse_live_line(line)
                    if row is not None:
                        writer.writerow(row)
                        f.flush()
                        count += 1
                        print(
                            f"[{count}] {row['timestamp']} | T={row['temp_c']}C | "
                            f"pH={row['ph']} | Turb={row['turbidity_ntu']} NTU | "
                            f"WL={row['water_level_pct']}%"
                        )
                else:
                    if "TRANG THAI HE THONG" in line:
                        collecting_block = True
                        block_lines = [line]
                    elif collecting_block:
                        block_lines.append(line)
                        if line.startswith("===="):
                            collecting_block = False
                            row = parse_status_block(block_lines)
                            block_lines = []
                            if row is not None:
                                writer.writerow(row)
                                f.flush()
                                count += 1
                                print(
                                    f"[{count}] {row['timestamp']} | {row['mode']} | "
                                    f"T={row['temp_c']}C | pH={row['ph']} | "
                                    f"Turb={row['turbidity_ntu']} NTU | "
                                    f"WL={row['water_level_pct']}% | "
                                    f"C/X/K={row['pump_in']}/{row['pump_out']}/{row['aerator']}"
                                )
        except KeyboardInterrupt:
            print("\nDa dung ghi du lieu theo yeu cau nguoi dung.")

    print(f"Hoan tat! Da ghi tong cong {count} ban ghi vao {out_path}")
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Ghi log du lieu ESP32-S3 qua cong Serial ra CSV de phan tich va chay burn-in."
    )
    parser.add_argument("--list-ports", action="store_true", help="Liet ke cac cong COM hien co va thoat")
    parser.add_argument("--port", help="Ten cong COM (vd: COM11)")
    parser.add_argument("--baud", type=int, default=115200, help="Toc do baud (mac dinh 115200)")
    parser.add_argument(
        "--mode",
        choices=["status", "live"],
        default="status",
        help="Che do doc: 'status' (firmware chinh) hoac 'live' (sketch hieu chuan)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Chu ky gui lenh status tinh bang giay (mac dinh 2.0s)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=0.0,
        help="Thoi luong ghi tinh bang giay (0 = chay lien tuc den khi nhan Ctrl+C)",
    )
    parser.add_argument(
        "--out",
        default="tools/burnin_log_raw.csv",
        help="Duong dan file CSV dau ra",
    )
    args = parser.parse_args()

    if args.list_ports:
        return list_serial_ports()

    if not args.port:
        parser.error("Can chi dinh --port <COMx> (hoac dung --list-ports de xem danh sach).")

    return run_logger(args)


if __name__ == "__main__":
    raise SystemExit(main())
