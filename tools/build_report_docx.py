"""
build_report_docx.py
Nhom 5 - Do an 2: Xuat bao cao Do an 2 dinh dang Word (.docx) chuan kho giay A4.

Tinh nang:
  - Kho A4, le trai 3.0 cm, phai/tren/duoi 2.0 cm, font Times New Roman 13 pt, gian dong 1.3.
  - Trang bia chuan hoc thuat co khung vien, bang phan cong Nhom 5 va GVHD.
  - Day du Chuong 1, Chuong 2, Chuong 3, Tai lieu tham khao.
  - Nhung truc tiep 4 hinh anh 300 DPI (fig1..fig4) va tinh bang sai so dong tu file CSV.

Cach dung:
  python tools/build_report_docx.py
  python tools/build_report_docx.py --csv tools/sample_experiment_data.csv --out report/Bao_cao_Do_an_2_Nhom_5.docx
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

# Cho phep import truc tiep compute_metrics tu tools/analyze_test_data.py
TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from analyze_test_data import compute_metrics, load_experiment_rows  # noqa: E402


NAVY_HEX = "1F4E79"
LIGHT_BG_HEX = "F4F7FA"
BORDER_HEX = "B0BEC5"
NAVY_RGB = RGBColor(0x1F, 0x4E, 0x79)
DARK_RGB = RGBColor(0x1A, 0x1A, 0x1A)
MUTED_RGB = RGBColor(0x4A, 0x4A, 0x4A)


def set_run_font(run, size_pt: float = 13.0, bold: bool = False, italic: bool = False, color: RGBColor = DARK_RGB):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rFonts.set(qn("w:eastAsia"), "Times New Roman")
    rFonts.set(qn("w:cs"), "Times New Roman")


def configure_document(doc: Document):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal.font.color.rgb = DARK_RGB
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), "Times New Roman")

    # So trang o chan trang
    footer = sec.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = fp.add_run("Đồ án 2 – Nhóm 5 | Hệ thống giám sát & quản lý môi trường nuôi cá rô phi (ESP32-S3 & Blynk)")
    set_run_font(r1, size_pt=9.5, italic=True, color=MUTED_RGB)


def add_body(doc: Document, text: str, bold_prefix: str = "", space_after: float = 6.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        set_run_font(rp, size_pt=13.0, bold=True)
    r = p.add_run(text)
    set_run_font(r, size_pt=13.0)
    return p


def add_bullet(doc: Document, text: str, bold_prefix: str = ""):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        set_run_font(rp, size_pt=13.0, bold=True)
    r = p.add_run(text)
    set_run_font(r, size_pt=13.0)
    return p


def add_chapter(doc: Document, title: str, page_break: bool = True):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run(title)
    set_run_font(r, size_pt=16.0, bold=True, color=NAVY_RGB)
    return p


def add_h2(doc: Document, title: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size_pt=14.0, bold=True, color=NAVY_RGB)
    return p


def add_h3(doc: Document, title: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size_pt=13.0, bold=True, color=DARK_RGB)
    return p


def set_cell_shading(cell, fill_hex: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def style_table_borders(table, color_hex: str = BORDER_HEX):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color_hex}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{color_hex}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{color_hex}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float] | None = None,
    center_cols: set[int] | None = None,
    caption: str = "",
):
    center_cols = center_cols or set()
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    style_table_borders(table)

    # Header row
    hdr_cells = table.rows[0].cells
    for c_idx, h_text in enumerate(headers):
        cell = hdr_cells[c_idx]
        if col_widths_cm and c_idx < len(col_widths_cm):
            cell.width = Cm(col_widths_cm[c_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, NAVY_HEX)
        set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h_text)
        set_run_font(r, size_pt=11.0, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))

    # Data rows
    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = LIGHT_BG_HEX if (r_idx % 2 == 1) else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row_cells[c_idx]
            if col_widths_cm and c_idx < len(col_widths_cm):
                cell.width = Cm(col_widths_cm[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=75, bottom=75, left=100, right=100)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            set_run_font(r, size_pt=11.0, bold=(c_idx == 0))

    if caption:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(4)
        cp.paragraph_format.space_after = Pt(8)
        cr = cp.add_run(caption)
        set_run_font(cr, size_pt=11.5, italic=True, color=MUTED_RGB)
    else:
        sp = doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(4)
    return table


def add_figure(doc: Document, img_path: Path, caption: str, width_in: float = 6.1):
    if not img_path.exists():
        raise FileNotFoundError(f"Khong tim thay anh minh hoa: {img_path}")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_before = Pt(0)
    cp.paragraph_format.space_after = Pt(10)
    cr = cp.add_run(caption)
    set_run_font(cr, size_pt=11.5, italic=True, color=MUTED_RGB)


def build_cover_page(doc: Document):
    # Tao khung vien trang bia bang bang 1 o lon
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.0)
    set_cell_margins(cell, top=220, bottom=220, left=220, right=220)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="double" w:sz="12" w:space="0" w:color="{NAVY_HEX}"/>'
        f'<w:bottom w:val="double" w:sz="12" w:space="0" w:color="{NAVY_HEX}"/>'
        f'<w:left w:val="double" w:sz="12" w:space="0" w:color="{NAVY_HEX}"/>'
        f'<w:right w:val="double" w:sz="12" w:space="0" w:color="{NAVY_HEX}"/>'
        f"</w:tcBorders>"
    )
    tcPr.append(borders)

    def add_cover_line(text: str, size: float, bold: bool = False, italic: bool = False, color: RGBColor = DARK_RGB, before: float = 4, after: float = 4):
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        r = p.add_run(text)
        set_run_font(r, size_pt=size, bold=bold, italic=italic, color=color)
        return p

    p0 = cell.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_after = Pt(2)
    r0 = p0.add_run("BÁO CÁO ĐỒ ÁN 2")
    set_run_font(r0, size_pt=18.0, bold=True, color=NAVY_RGB)

    add_cover_line("CHUYÊN NGÀNH ĐIỆN TỬ VIỄN THÔNG – HỆ THỐNG NHÚNG & IoT", 12.0, bold=True, color=MUTED_RGB, before=2, after=28)
    add_cover_line("TÊN ĐỀ TÀI:", 13.0, bold=True, color=DARK_RGB, before=8, after=4)
    add_cover_line(
        "NGHIÊN CỨU, THIẾT KẾ HỆ THỐNG GIÁM SÁT VÀ QUẢN LÝ MÔI TRƯỜNG\nTRONG NUÔI TRỒNG THỦY SẢN SỬ DỤNG CÔNG NGHỆ IoT",
        15.5,
        bold=True,
        color=NAVY_RGB,
        before=4,
        after=8,
    )
    add_cover_line("(Áp dụng thử nghiệm cho đối tượng Cá rô phi – Oreochromis niloticus)", 12.5, italic=True, color=MUTED_RGB, before=2, after=32)

    add_cover_line("Giảng viên hướng dẫn: ThS. Chu Thị Ngọc Quỳnh", 13.5, bold=True, color=DARK_RGB, before=6, after=18)
    add_cover_line("SINH VIÊN THỰC HIỆN – NHÓM 5", 13.0, bold=True, color=NAVY_RGB, before=8, after=8)

    members = [
        ("SV1:", "La Quang Tuấn – DT070248 (Phần cứng & Cảm biến)"),
        ("SV2:", "Lê Văn Dương – DT070211 (Lập trình nhúng & Điều khiển tự động)"),
        ("SV3:", "Trịnh Văn Tùng – DT070249 (Hệ thống Blynk IoT & Giám sát từ xa)"),
    ]
    for code, desc in members:
        pm = cell.add_paragraph()
        pm.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pm.paragraph_format.left_indent = Cm(1.4)
        pm.paragraph_format.space_before = Pt(3)
        pm.paragraph_format.space_after = Pt(3)
        rc = pm.add_run(f"{code} ")
        set_run_font(rc, size_pt=12.5, bold=True)
        rd = pm.add_run(desc)
        set_run_font(rd, size_pt=12.5)

    add_cover_line("", 12.0, before=24, after=24)
    add_cover_line("NĂM 2026", 13.0, bold=True, color=NAVY_RGB, before=12, after=4)


def build_report(csv_path: Path, fig_dir: Path, out_docx: Path) -> Path:
    rows = load_experiment_rows(csv_path)
    metrics = compute_metrics(rows)

    doc = Document()
    configure_document(doc)
    build_cover_page(doc)

    # ==================== LOI MO DAU ====================
    add_chapter(doc, "LỜI MỞ ĐẦU", page_break=True)
    add_body(
        doc,
        "Trong bối cảnh ngành thủy sản Việt Nam đang chuyển dịch mạnh mẽ từ mô hình nuôi quảng canh sang bán thâm canh và thâm canh mật độ cao, "
        "chất lượng môi trường nước đóng vai trò quyết định đến tốc độ tăng trưởng, hệ số chuyển đổi thức ăn và tỷ lệ sống của vật nuôi. "
        "Các yếu tố thủy lý – thủy hóa cơ bản như nhiệt độ nước, độ pH, độ đục và mực nước nếu biến động vượt ngưỡng mà không được phát hiện kịp thời "
        "sẽ gây sốc sinh lý, suy giảm sức đề kháng và dẫn tới thiệt hại lớn về kinh tế.",
    )
    add_body(
        doc,
        "Phương pháp đo kiểm thủ công bằng thiết bị cầm tay hoặc quan sát cảm quan truyền thống bộc lộ nhiều hạn chế: thiếu tính liên tục theo thời gian thực, "
        "khó cảnh báo sớm vào ban đêm hoặc khi người nuôi vắng mặt, và việc vận hành máy sục khí hay bơm cấp/xả còn phụ thuộc hoàn toàn vào kinh nghiệm chủ quan.",
    )
    add_body(
        doc,
        "Xuất phát từ nhu cầu thực tiễn đó, Nhóm 5 thực hiện đề tài “Nghiên cứu, thiết kế hệ thống giám sát và quản lý môi trường trong nuôi trồng thủy sản sử dụng công nghệ IoT” "
        "với vi điều khiển lõi kép ESP32-S3 và nền tảng Blynk Cloud, áp dụng thử nghiệm cho đối tượng cá rô phi (Oreochromis niloticus). "
        "Hệ thống không chỉ cho phép theo dõi, lưu trữ lịch sử, phát cảnh báo và chỉnh ngưỡng linh hoạt từ xa, mà còn bảo đảm tự động vận hành độc lập tại chỗ ngay cả khi mất Internet.",
    )

    add_h2(doc, "DANH MỤC CHỮ VIẾT TẮT")
    add_styled_table(
        doc,
        ["Chữ viết tắt", "Giải nghĩa đầy đủ", "Ý nghĩa trong đề tài"],
        [
            ["ADC", "Analog-to-Digital Converter", "Bộ chuyển đổi tín hiệu tương tự sang số"],
            ["DO", "Dissolved Oxygen", "Oxy hòa tan trong nước"],
            ["EMA", "Exponential Moving Average", "Bộ lọc trung bình trượt hàm mũ"],
            ["GPIO", "General-Purpose Input/Output", "Chân vào/ra đa năng trên ESP32-S3"],
            ["I2C", "Inter-Integrated Circuit", "Chuẩn giao tiếp nối tiếp 2 dây (SDA, SCL)"],
            ["MAE", "Mean Absolute Error", "Sai số tuyệt đối trung bình"],
            ["NTU", "Nephelometric Turbidity Unit", "Đơn vị đo độ đục của nước"],
            ["NVS", "Non-Volatile Storage", "Bộ nhớ Flash lưu cấu hình không mất khi cúp điện"],
            ["RMSE", "Root Mean Square Error", "Căn bậc hai trung bình bình phương sai số"],
            ["TWDT", "Task Watchdog Timer", "Bộ định thời giám sát treo tác vụ phần cứng"],
        ],
        col_widths_cm=[3.0, 6.0, 7.0],
        center_cols={0},
    )

    # ==================== CHUONG 1 ====================
    add_chapter(doc, "CHƯƠNG 1: CƠ SỞ LÝ THUYẾT", page_break=True)

    add_h2(doc, "1.1. Tổng quan về nuôi trồng thủy sản và đối tượng cá rô phi")
    add_body(
        doc,
        "Cá rô phi (Oreochromis niloticus) là loài cá nước ngọt chủ lực nhờ tốc độ sinh trưởng nhanh, khả năng thích nghi tốt và giá trị thương phẩm ổn định. "
        "Tuy nhiên, giữa các thông số môi trường nước luôn tồn tại mối quan hệ tương tác chéo: khi nhiệt độ tăng cao, lượng oxy hòa tan bão hòa giảm trong khi "
        "nhu cầu hô hấp của cá tăng mạnh; khi độ đục tăng đột biến do tảo tàn hoặc bùn lơ lửng, quá trình quang hợp suy giảm làm pH dao động mạnh. "
        "Do đó, giám sát đồng thời nhiều thông số và kích hoạt kịp thời máy sục khí, bơm cấp/xả là giải pháp cốt lõi.",
    )

    add_h2(doc, "1.2. Các thông số môi trường nước cần giám sát cho cá rô phi")
    add_body(
        doc,
        "Dựa trên tài liệu kỹ thuật khuyến nông nuôi cá rô phi, hệ thống thiết lập 3 vùng ngưỡng (Tối ưu, Cảnh báo, Nguy hiểm) cùng độ trễ Hysteresis như Bảng 1.1:",
    )
    add_styled_table(
        doc,
        ["Thông số", "Vùng tối ưu", "Vùng cảnh báo", "Vùng nguy hiểm", "Ảnh hưởng sinh học tới cá rô phi"],
        [
            ["Nhiệt độ nước", "25.0 – 30.0 °C", "< 22.0 hoặc > 32.0 °C", "< 18.0 hoặc > 35.0 °C", "Dưới 20°C cá giảm ăn; trên 33°C oxy giảm mạnh gây stress nhiệt."],
            ["Độ pH", "6.5 – 8.5", "< 6.5 hoặc > 8.5", "< 5.5 hoặc > 9.5", "pH thấp gây ăn mòn mang; pH > 9.0 làm tăng độc tính NH3 tự do."],
            ["Độ đục", "≤ 50 NTU", "> 80 NTU", "> 150 NTU", "Chất rắn lơ lửng cao gây bít mang cá và tăng tiêu hao oxy sinh hóa."],
            ["Mực nước bể", "40% – 85%", "< 30% hoặc > 90%", "< 15% hoặc ≥ 95%", "Mực nước thấp làm biến động nhiệt nhanh; quá cao gây tràn bể."],
        ],
        col_widths_cm=[2.6, 2.7, 3.2, 3.0, 4.5],
        center_cols={1, 2, 3},
        caption="Bảng 1.1: Bảng thông số môi trường chuẩn áp dụng cho mô hình nuôi cá rô phi.",
    )

    add_h2(doc, "1.3. Tổng quan về công nghệ IoT và nền tảng Blynk")
    add_body(
        doc,
        "Kiến trúc IoT trong đề tài gồm 3 lớp: (1) Lớp cảm nhận & chấp hành gồm cảm biến nước và relay đóng cắt bơm/sục khí; "
        "(2) Lớp xử lý biên với vi điều khiển ESP32-S3 lọc nhiễu và điều khiển tức thời; "
        "(3) Lớp ứng dụng dùng nền tảng Blynk IoT Cloud cung cấp Virtual Pins hai chiều (V0–V9), biểu đồ lịch sử và cảnh báo tức thời (Events) qua Web/Mobile.",
    )

    add_h2(doc, "1.4. Vi điều khiển ESP32-S3 và các giao tiếp ngoại vi")
    add_body(
        doc,
        "Vi điều khiển ESP32-S3 (Xtensa Dual-Core LX7 240 MHz, tích hợp Wi-Fi 802.11 b/g/n và bộ nhớ Flash NVS) cho phép tách biệt hoàn toàn tác vụ điều khiển thời gian thực "
        "trên Core 1 với tác vụ truyền thông Wi-Fi/Blynk trên Core 0. Mọi chân GPIO hoạt động ở mức logic 3.3V và tất cả kênh cảm biến tương tự được bố trí trên ADC1 (GPIO 1–10) "
        "để tránh xung đột phần cứng với Wi-Fi trên ADC2.",
    )

    add_h2(doc, "1.5. Nguyên lý hoạt động của cảm biến và cơ cấu chấp hành")
    add_bullet(doc, "Cảm biến nhiệt độ kỹ thuật số 1-Wire (chế độ open-drain GPIO_MODE_INPUT_OUTPUT_OD + FreeRTOS critical section) độ phân giải 12-bit, kiểm tra CRC-8 Maxim, chặn lỗi chập mass và tự phục hồi khi cắm lại.", bold_prefix="DS18B20 chống nước: ")
    add_bullet(doc, "Đầu dò thủy tinh BNC đo thế điện hóa ion H+ kết hợp mạch khuếch đại và công thức bù nhiệt độ Nernst.", bold_prefix="Cảm biến pH: ")
    add_bullet(doc, "Đo độ suy giảm và tán xạ tia hồng ngoại trong nước để quy đổi sang đơn vị NTU.", bold_prefix="Cảm biến độ đục quang học: ")
    add_bullet(doc, "Cảm biến điện trở 3 chân (S/+/−, vùng đo 40 mm) được cấp nguồn xung 3.3V từ GPIO 10 đúng 15 ms khi đo sau khi đọc pH, giúp chống ăn mòn điện phân và triệt tiêu nhiễu vòng đất sang đầu dò pH.", bold_prefix="Cảm biến mực nước mạch in đỏ: ")
    add_bullet(doc, "Đóng ngắt cách ly quang (tách nguồn cuộn hút JD-VCC) cho bơm cấp, bơm xả/lọc tuần hoàn và máy sục khí 12V DC.", bold_prefix="Relay 4 kênh Opto & tải 12V: ")

    add_h2(doc, "1.6. Cơ sở lý thuyết xử lý tín hiệu và điều khiển tự động")
    add_body(
        doc,
        "Để triệt tiêu gai nhiễu do bọt khí và xung đóng ngắt tải, dữ liệu thô đi qua bộ lọc 2 lớp gồm Median-7 (lấy trung vị 7 mẫu liên tiếp, chặn NaN/Inf) kết hợp bộ lọc EMA "
        "(α = 0.30 cho Nhiệt độ & Mực nước; α = 0.25 cho pH & Độ đục). Phép đo pH được bù nhiệt độ theo phương trình Nernst S(T) = S_25°C · (T + 273.15) / 298.15. "
        "Bộ điều khiển sử dụng thời gian xác nhận vượt ngưỡng 5 giây, độ trễ Hysteresis để chống đóng ngắt liên tục, cùng lớp khóa an toàn (Safety Interlock) bảo vệ thiết bị.",
    )

    # ==================== CHUONG 2 ====================
    add_chapter(doc, "CHƯƠNG 2: THIẾT KẾ VÀ THỰC NGHIỆM HỆ THỐNG", page_break=True)

    add_h2(doc, "2.1. Phân tích yêu cầu và xây dựng sơ đồ khối tổng thể")
    add_body(
        doc,
        "Hệ thống thu thập đồng thời 4 thông số nước chu kỳ 1 giây/lần, hiển thị trên LCD I2C tại chỗ, hỗ trợ 2 nút nhấn đổi trang và chuyển chế độ AUTO/MANUAL không cần Internet, "
        "đồng bộ dữ liệu lên Blynk dãn nhịp 120 ms (chu kỳ 5 giây, chống flood), lưu cấu hình vào Flash NVS và thực thi khóa an toàn tuyệt đối. Sơ đồ khối tổng thể được trình bày trên Hình 2.1.",
    )
    add_figure(
        doc,
        fig_dir / "fig1_so_do_khoi_he_thong.png",
        "Hình 2.1: Sơ đồ khối tổng thể hệ thống giám sát và quản lý môi trường nuôi cá rô phi.",
        width_in=6.15,
    )

    add_h2(doc, "2.2. Lựa chọn linh kiện, thiết kế phần cứng và sơ đồ kết nối")
    add_body(
        doc,
        "Danh mục linh kiện và sơ đồ phân chân GPIO an toàn trên board ESP32-S3 được thể hiện tại Hình 2.2 và Bảng 2.1. "
        "Toàn bộ ngõ ra cảm biến dùng nguồn 5V (độ đục, pH) đều đi qua cầu phân áp 10kΩ/10kΩ (tỉ số DEFAULT_DIV_RATIO = 2.00, giới hạn áp vào ≤ 2.50V) hoặc ADC rời ADS1115 16-bit qua I2C; riêng cảm biến mực nước đỏ dùng nguồn xung 3.3V từ GPIO 10 nên nối thẳng GPIO 6.",
    )
    add_figure(
        doc,
        fig_dir / "fig2_so_do_dau_noi_gpio.png",
        "Hình 2.2: Sơ đồ phân chân GPIO an toàn và đấu nối phần cứng trên ESP32-S3.",
        width_in=6.15,
    )
    add_styled_table(
        doc,
        ["GPIO ESP32-S3", "Chức năng", "Giao tiếp / Đặc tính", "Lưu ý đấu nối & bảo vệ"],
        [
            ["GPIO 4", "Cảm biến pH (Po)", "ADC1_CH3", "Qua cầu chia áp 10kΩ/10kΩ (div=2.0) hoặc ADS1115 A0"],
            ["GPIO 5", "Cảm biến Độ đục (AO)", "ADC1_CH4", "Qua cầu chia áp 10kΩ/10kΩ (div=2.0) hoặc ADS1115 A1"],
            ["GPIO 6", "Cảm biến Mực nước (chân S)", "ADC1_CH5 (Analog In)", "Nối thẳng 0–3.3V (không cần chia áp), đã lọc Median+EMA"],
            ["GPIO 7", "Nhiệt độ DS18B20", "OneWire (DQ)", "Bắt buộc điện trở kéo lên 4.7kΩ tới 3.3V"],
            ["GPIO 8 / 9", "Bus I2C (SDA / SCL)", "I2C phần cứng", "Dùng chung cho LCD (0x20) & ADS1115 (0x48)"],
            ["GPIO 10", "Nguồn xung Mực nước (+)", "Digital Out (3.3V)", "Chỉ bật 15ms khi đo sau pH: chống ăn mòn & chống nhiễu pH"],
            ["GPIO 12 – 15", "4 Kênh Relay Opto", "Digital Output", "Bơm cấp, Bơm xả/lọc, Sục khí, AUX (tách JD-VCC)"],
            ["GPIO 16 / 17", "Còi Buzzer / Alert LED", "Digital Output", "Cảnh báo mức độ Warning / Critical tại chỗ"],
            ["GPIO 18 / 21", "BTN_MODE / BTN_ACTION", "INPUT_PULLUP", "Đổi trang LCD, giữ 1.5s AUTO/MAN, tắt còi, bật tay"],
        ],
        col_widths_cm=[2.6, 3.8, 3.6, 6.0],
        center_cols={0},
        caption="Bảng 2.1: Bảng phân chân GPIO chính thức trong firmware aquaculture_esp32s3.",
    )

    add_h2(doc, "2.3. Thiết kế phần mềm nhúng Dual-Core FreeRTOS và thuật toán điều khiển")
    add_body(
        doc,
        "Chương trình nhúng được tách thành 2 tác vụ FreeRTOS ghim trên 2 nhân riêng biệt của ESP32-S3 (Hình 2.3). "
        "Core 1 chạy vòng lặp thời gian thực 25 ms (đọc cảm biến mỗi 1s, lọc Median-7 + EMA, tính Hysteresis + Debounce 5s, áp đặt Safety Interlock, cập nhật LCD/nút nhấn, ghi NVS và reset Hardware Watchdog 10s). "
        "Core 0 đảm nhận kết nối Wi-Fi/Blynk non-blocking và đồng bộ dữ liệu hai chiều qua SharedState Mutex.",
    )
    add_figure(
        doc,
        fig_dir / "fig3_luu_do_thuat_toan.png",
        "Hình 2.3: Lưu đồ thuật toán xử lý, lọc nhiễu và điều khiển Dual-Core FreeRTOS.",
        width_in=6.15,
    )

    add_h2(doc, "2.4. Thiết kế hệ thống truyền thông IoT và giao diện Blynk")
    add_body(
        doc,
        "Hệ thống sử dụng trọn vẹn 10 Datastreams (V0–V9) và 4 Events trong hạn mức gói Blynk Free để hiển thị trực tuyến, vẽ biểu đồ lịch sử và cho phép chỉnh ngưỡng động từ xa qua chuỗi V9:",
    )
    add_styled_table(
        doc,
        ["Virtual Pin", "Tên Datastream", "Kiểu / Đơn vị", "Chức năng đồng bộ trên Blynk Web & App"],
        [
            ["V0", "Nhiet do nuoc", "Double (°C)", "Hiển thị Gauge & Biểu đồ nhiệt độ (0..50 °C)"],
            ["V1", "Do pH", "Double (pH)", "Hiển thị Gauge & Biểu đồ pH đã bù nhiệt (0..14)"],
            ["V2", "Do duc", "Double (NTU)", "Hiển thị Gauge & Biểu đồ độ đục (0..1000 NTU)"],
            ["V3", "Muc nuoc", "Integer (%)", "Hiển thị mực nước bể mô phỏng (0..100%)"],
            ["V4", "Che do Auto", "Integer (0/1)", "Chuyển đổi từ xa giữa AUTO (1) và MANUAL (0)"],
            ["V5 – V7", "BomCap / BomXa / SucKhi", "Integer (0/1)", "Trạng thái và nút bật/tắt 3 thiết bị khi ở MANUAL"],
            ["V8", "Trang thai he thong", "String", "Thông báo tóm tắt cảnh báo, khóa an toàn và chế độ"],
            ["V9", "Cau hinh nguong", "String", "Đổi ngưỡng từ xa (mặc định T:22.0-32.0,PH:6.5-8.5,NTU:80,WL:30-90) lưu NVS"],
        ],
        col_widths_cm=[2.2, 4.2, 3.0, 6.6],
        center_cols={0, 2},
        caption="Bảng 2.2: Ánh xạ 10 Virtual Pins (V0–V9) giữa ESP32-S3 và Blynk Cloud.",
    )

    add_h2(doc, "2.5. Thi công, lắp ráp và tích hợp mô hình thực nghiệm")
    add_body(
        doc,
        "Nhóm thực hiện tuần tự 3 giai đoạn kiểm chứng trước khi tích hợp lên bể: "
        "(1) Nạp sketch 01_hardware_test.ino để quét bus I2C, đo thử từng kênh ADC1, DS18B20, cảm biến mực nước đỏ nguồn xung, đóng cắt 4 relay; "
        "(2) Nạp sketch 02_sensor_calibration.ino để hiệu chuẩn pH 2 điểm (6.86 và 4.01/9.18), độ đục (0 NTU & mẫu chuẩn) và mực nước (0% & 100%) lưu vào Flash NVS 'aqua_cal'; "
        "(3) Bố trí toàn bộ bo mạch trong hộp kỹ thuật chống ẩm, tách đầu dò khỏi luồng sục khí tối thiểu 15 cm để giảm bọt khí bám điện cực.",
    )
    add_body(
        doc,
        "[CHÈN ẢNH CHỤP THỰC TẾ MÔ HÌNH PHẦN CỨNG VÀ GIAO DIỆN BLYNK TẠI ĐÂY TRƯỚC KHI IN BÁO CÁO]",
        bold_prefix="Ghi chú trình bày: ",
    )

    add_h2(doc, "2.6. Xây dựng 5 kịch bản thử nghiệm")
    add_bullet(doc, "Đối chiếu 4 cảm biến với thiết bị đo chuẩn tại nhiều điểm đo, tính MAE, RMSE, Sai số lớn nhất và %MRE.", bold_prefix="Kịch bản 1 (Sai số cảm biến): ")
    add_bullet(doc, "Tạo nước cạn (<30%), nước đục (>80 NTU), tăng nhiệt (>32°C) và đo thời gian phản hồi đóng Relay.", bold_prefix="Kịch bản 2 (Phản hồi tự động): ")
    add_bullet(doc, "Đo độ trễ cập nhật dữ liệu lên Blynk, độ trễ lệnh điều khiển từ App, độ trễ Notification và tỷ lệ gói tin thành công.", bold_prefix="Kịch bản 3 (Hiệu năng Blynk IoT): ")
    add_bullet(doc, "Tắt Wi-Fi chứng minh hệ thống tự điều khiển tại chỗ bình thường; ngắt/cấp nguồn kiểm tra khả năng lưu ngưỡng NVS.", bold_prefix="Kịch bản 4 (Mất Internet & mất điện): ")
    add_bullet(doc, "Thử ép bật Bơm xả khi mực nước < 15% và ép bật Bơm cấp khi mực nước ≥ 95% ở chế độ MANUAL.", bold_prefix="Kịch bản 5 (Khóa an toàn Interlock): ")

    add_h2(doc, "2.7. Thu thập số liệu, đánh giá sai số và hiệu quả hoạt động")
    add_body(
        doc,
        "Lưu ý: Bảng 2.3 và Hình 2.4 dưới đây được tính tự động bởi script tools/analyze_test_data.py từ bộ dữ liệu mẫu tools/sample_experiment_data.csv để kiểm chứng quy trình xử lý số liệu. "
        "Khi đo trực tiếp trên mô hình bể cá rô phi thực tế, nhóm chỉ cần cập nhật file CSV và chạy lại script build_report_docx.py để thay thế toàn bộ số liệu và biểu đồ tự động.",
    )

    metric_rows = []
    for m in metrics:
        mre_str = f"{m['mre_pct']:.2f}%" if m["mre_pct"] is not None else "N/A"
        metric_rows.append(
            [
                str(m["sensor"]),
                str(m["unit"]),
                str(m["n"]),
                f"{m['mae']:.3f}",
                f"{m['rmse']:.3f}",
                f"{m['max_err']:.3f}",
                mre_str,
            ]
        )

    add_styled_table(
        doc,
        ["Cảm biến", "Đơn vị", "Số mẫu (n)", "MAE", "RMSE", "Sai số tối đa", "% Sai số TB (MRE)"],
        metric_rows,
        col_widths_cm=[3.2, 1.8, 2.0, 2.2, 2.2, 2.4, 2.2],
        center_cols={1, 2, 3, 4, 5, 6},
        caption="Bảng 2.3: Kết quả tổng hợp sai số giữa thiết bị tham chiếu chuẩn và hệ thống ESP32-S3 (dữ liệu mẫu).",
    )
    add_figure(
        doc,
        fig_dir / "fig4_ket_qua_sai_so_mau.png",
        "Hình 2.4: Biểu đồ đối chiếu giữa giá trị tham chiếu chuẩn và kết quả đo của hệ thống ESP32-S3.",
        width_in=6.15,
    )

    # ==================== CHUONG 3 ====================
    add_chapter(doc, "CHƯƠNG 3: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", page_break=True)

    add_h2(doc, "3.1. Tổng kết các kết quả đạt được")
    add_bullet(doc, "Hoàn thiện thiết kế phần cứng an toàn điện áp 3.3V, cách ly quang Relay và chống nhiễu cho mô hình giám sát nước nuôi cá rô phi trên ESP32-S3.")
    add_bullet(doc, "Xây dựng firmware kiến trúc Dual-Core FreeRTOS có bộ lọc số Median-7 + EMA, bù nhiệt Nernst cho pH, điều khiển Hysteresis, khóa an toàn và Hardware Watchdog.")
    add_bullet(doc, "Triển khai đồng bộ hai chiều với Blynk IoT Cloud trong 10 Virtual Pins (V0–V9) và 4 Events cảnh báo, hỗ trợ cấu hình ngưỡng động lưu Flash NVS.")
    add_bullet(doc, "Chứng minh khả năng hoạt động độc lập tại chỗ khi mất kết nối Internet thông qua LCD I2C, 2 nút nhấn và còi/LED cảnh báo.")

    add_h2(doc, "3.2. Đánh giá ưu điểm và hạn chế còn tồn tại")
    add_body(
        doc,
        "Ưu điểm nổi bật của hệ thống là tính ổn định cao, dễ hiệu chuẩn mà không cần sửa mã nguồn chính, chi phí linh kiện phù hợp sinh viên và người nuôi quy mô nhỏ, "
        "cùng cơ chế khóa an toàn ngăn hư hỏng bơm chạy khô hoặc tràn bể.",
    )
    add_body(
        doc,
        "Hạn chế còn tồn tại gồm: chưa tích hợp cảm biến đo trực tiếp oxy hòa tan (DO) và độ mặn/EC do giá thành đầu dò công nghiệp cao; "
        "phạm vi kết nối còn phụ thuộc vùng phủ sóng Wi-Fi và đầu dò pH cần vệ sinh, hiệu chuẩn lại định kỳ khi ngâm nước lâu ngày.",
    )

    add_h2(doc, "3.3. Hướng cải tiến và phát triển trong tương lai")
    add_bullet(doc, "Bổ sung cảm biến Oxy hòa tan (DO) và tổng chất rắn hòa tan (EC/TDS) để điều khiển máy sục khí chính xác hơn theo nhu cầu hô hấp của cá rô phi.")
    add_bullet(doc, "Tích hợp truyền thông LoRaWAN kết hợp trạm Gateway 4G và nguồn năng lượng mặt trời để mở rộng cho các ao nuôi quy mô lớn ngoài đồng.")
    add_bullet(doc, "Ứng dụng học máy trên chuỗi dữ liệu lịch sử để dự báo sớm xu hướng suy giảm pH/oxy trước khi vượt ngưỡng nguy hiểm.")

    # ==================== TAI LIEU THAM KHAO ====================
    add_h2(doc, "TÀI LIỆU THAM KHẢO")
    refs = [
        "[1] Espressif Systems, ESP32-S3 Series Datasheet & Technical Reference Manual, 2024.",
        "[2] Blynk Inc., Blynk IoT Platform Documentation – Templates, Datastreams, Virtual Pins & Events, https://docs.blynk.io.",
        "[3] Maxim Integrated, DS18B20 Programmable Resolution 1-Wire Digital Thermometer Datasheet.",
        "[4] Texas Instruments, ADS1115 Ultra-Small, Low-Power, 16-Bit ADC Datasheet.",
        "[5] Tổng cục Thủy sản – Bộ NN&PTNT, Quy trình kỹ thuật nuôi cá rô phi thâm canh.",
        "[6] FreeRTOS Documentation, Task Management, Core Pinning and Mutex Synchronization on ESP32.",
    ]
    for ref in refs:
        add_body(doc, ref, space_after=4.0)

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))
    return out_docx


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    root_dir = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Xuat bao cao Do an 2 dang file Word (.docx).")
    parser.add_argument(
        "--csv",
        type=Path,
        default=root_dir / "tools" / "sample_experiment_data.csv",
        help="File CSV du lieu do kiem cho Bang 2.3",
    )
    parser.add_argument(
        "--fig-dir",
        type=Path,
        default=root_dir / "report" / "figures",
        help="Thu muc chua 4 anh PNG (fig1..fig4)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=root_dir / "report" / "Bao_cao_Do_an_2_Nhom_5.docx",
        help="Duong dan file .docx dau ra",
    )
    args = parser.parse_args()

    out_path = build_report(args.csv, args.fig_dir, args.out)
    print(f"Da tao thanh cong bao cao Word tai: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
