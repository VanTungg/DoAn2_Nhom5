"""
analyze_test_data.py
Nhom 5 - Do an 2: Tinh toan chi so sai so thuc nghiem & ve bieu do doi chieu cho Chuong 2 bao cao.

Cach dung:
  python tools/analyze_test_data.py tools/sample_experiment_data.csv
  python tools/analyze_test_data.py tools/sample_experiment_data.csv --out tools/ket_qua_sai_so.md
  python tools/analyze_test_data.py tools/sample_experiment_data.csv --plot-dir report/figures
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def load_experiment_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"sensor", "reference_value", "measured_value"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"File CSV phai co cac cot toi thieu: {sorted(required)}"
            )
        rows = list(reader)
    if not rows:
        raise ValueError("File CSV khong co du lieu.")
    return rows


def compute_metrics(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    grouped: dict[str, dict[str, object]] = defaultdict(
        lambda: {"unit": "", "abs_err": [], "sq_err": [], "rel_err": [], "refs": [], "meas": []}
    )

    for idx, row in enumerate(rows, start=2):
        sensor = row["sensor"].strip()
        unit = row.get("unit", "").strip()
        try:
            ref = float(row["reference_value"])
            meas = float(row["measured_value"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Dong {idx} khong hop le: {row}") from exc

        err = abs(meas - ref)
        entry = grouped[sensor]
        if unit and not entry["unit"]:
            entry["unit"] = unit
        entry["abs_err"].append(err)
        entry["sq_err"].append(err * err)
        entry["refs"].append(ref)
        entry["meas"].append(meas)
        if abs(ref) > 1e-6:
            entry["rel_err"].append((err / abs(ref)) * 100.0)

    results = []
    for sensor, entry in grouped.items():
        abs_errs: list[float] = entry["abs_err"]
        sq_errs: list[float] = entry["sq_err"]
        rel_errs: list[float] = entry["rel_err"]
        results.append(
            {
                "sensor": sensor,
                "unit": entry["unit"],
                "n": len(abs_errs),
                "mae": statistics.mean(abs_errs),
                "rmse": math.sqrt(statistics.mean(sq_errs)),
                "max_err": max(abs_errs),
                "mre_pct": statistics.mean(rel_errs) if rel_errs else None,
                "refs": entry["refs"],
                "meas": entry["meas"],
            }
        )
    return results


def format_markdown(metrics: list[dict[str, object]]) -> str:
    lines = [
        "# Kết quả Đánh giá Sai số Cảm biến (Kịch bản 1)",
        "",
        "| Cảm biến | Đơn vị | Số mẫu ($n$) | MAE (Sai số tuyệt đối TB) | RMSE | Sai số lớn nhất | Sai số tương đối TB (%) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for m in metrics:
        mre_str = f"{m['mre_pct']:.2f}%" if m["mre_pct"] is not None else "N/A (ref=0)"
        lines.append(
            f"| {m['sensor']} | {m['unit']} | {m['n']} | "
            f"{m['mae']:.3f} | {m['rmse']:.3f} | {m['max_err']:.3f} | {mre_str} |"
        )
    lines.append("")
    return "\n".join(lines)


SENSOR_TITLES_VI = {
    "Temperature": "Nhiệt độ nước (DS18B20)",
    "pH": "Độ pH (Bù nhiệt Nernst)",
    "Turbidity": "Độ đục nước (NTU)",
    "WaterLevel": "Mực nước bể (%)",
}


def generate_error_plot(metrics: list[dict[str, object]], plot_dir: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Segoe UI"]
    plt.rcParams["axes.unicode_minus"] = False

    plot_dir.mkdir(parents=True, exist_ok=True)
    out_file = plot_dir / "fig4_ket_qua_sai_so_mau.png"

    n_sensors = len(metrics)
    cols = 2
    rows_grid = max(1, math.ceil(n_sensors / cols))
    fig, axes = plt.subplots(rows_grid, cols, figsize=(11.5, 4.6 * rows_grid), dpi=300)
    axes_flat = list(axes.flat) if hasattr(axes, "flat") else [axes]

    palette = ["#1F4E79", "#2E7D32", "#C65911", "#6A1B9A"]

    for i, m in enumerate(metrics):
        ax = axes_flat[i]
        refs = m["refs"]
        meas = m["meas"]
        unit = m["unit"]
        title = SENSOR_TITLES_VI.get(m["sensor"], str(m["sensor"]))
        color = palette[i % len(palette)]

        all_vals = list(refs) + list(meas)
        vmin, vmax = min(all_vals), max(all_vals)
        pad = max((vmax - vmin) * 0.12, 0.5)
        lo, hi = vmin - pad, vmax + pad

        ax.plot([lo, hi], [lo, hi], linestyle="--", linewidth=1.3, color="#666666", label="Đường chuẩn lý tưởng (y = x)")
        ax.scatter(refs, meas, s=58, color=color, edgecolors="white", linewidth=0.9, zorder=4, label="Giá trị hệ thống đo")

        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_title(title, fontsize=11.5, fontweight="bold", color="#1A1A1A", pad=8)
        ax.set_xlabel(f"Thiết bị tham chiếu ({unit})", fontsize=9.5)
        ax.set_ylabel(f"ESP32-S3 đo được ({unit})", fontsize=9.5)
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.legend(loc="lower right", fontsize=8.2, frameon=True, facecolor="white", framealpha=0.9)

        mre_txt = f"{m['mre_pct']:.2f}%" if m["mre_pct"] is not None else "N/A"
        stats_box = (
            f"n = {m['n']}\n"
            f"MAE = {m['mae']:.3f} {unit}\n"
            f"RMSE = {m['rmse']:.3f} {unit}\n"
            f"MRE = {mre_txt}"
        )
        ax.text(
            0.04,
            0.95,
            stats_box,
            transform=ax.transAxes,
            va="top",
            ha="left",
            fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#F4F7FA", edgecolor=color, linewidth=0.9),
        )

    for j in range(n_sensors, len(axes_flat)):
        axes_flat[j].axis("off")

    fig.suptitle(
        "Đối chiếu Giá trị Tham chiếu và Kết quả Đo của Hệ thống (Dữ liệu mẫu thực nghiệm)",
        fontsize=13,
        fontweight="bold",
        color="#1F4E79",
        y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_file, dpi=300)
    plt.close(fig)
    return out_file


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Tinh sai so MAE, RMSE, Max Error, %MRE va ve bieu do doi chieu tu file CSV."
    )
    parser.add_argument("csv_path", type=Path, help="Duong dan file CSV du lieu do")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Tep Markdown dau ra (neu khong chi dinh se in ra man hinh)",
    )
    parser.add_argument(
        "--plot-dir",
        type=Path,
        default=None,
        help="Thu muc luu bieu do PNG 300 DPI (fig4_ket_qua_sai_so_mau.png)",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Tep JSON chua chi so sai so (tuy chon)",
    )
    args = parser.parse_args()

    rows = load_experiment_rows(args.csv_path)
    metrics = compute_metrics(rows)
    report = format_markdown(metrics)
    print(report)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(f"Da ghi bao cao Markdown tai: {args.out}")

    if args.plot_dir is not None:
        plot_file = generate_error_plot(metrics, args.plot_dir)
        print(f"Da xuat bieu do sai so tai: {plot_file}")

    if args.json_out is not None:
        serializable = [
            {k: v for k, v in m.items() if k not in ("refs", "meas")} for m in metrics
        ]
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(serializable, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Da ghi JSON chi so tai: {args.json_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
