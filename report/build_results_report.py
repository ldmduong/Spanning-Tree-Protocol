import argparse
import csv
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
PLOTS = ROOT / "plots"
OUTPUT = ROOT / "report" / "Giai_thich_ket_qua_ET4230_De05.pdf"
NAVY = colors.HexColor("#17324D")
TEAL = colors.HexColor("#187F79")
LIGHT = colors.HexColor("#EAF1F5")
PALE = colors.HexColor("#F5F8FA")
GRAY = colors.HexColor("#5C6B73")


def register_fonts():
    paths = [
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
         Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")),
    ]
    for regular, bold in paths:
        if regular.is_file() and bold.is_file():
            pdfmetrics.registerFont(TTFont("ReportSans", str(regular)))
            pdfmetrics.registerFont(TTFont("ReportSans-Bold", str(bold)))
            return
    raise FileNotFoundError("Cần font TrueType hỗ trợ tiếng Việt để tạo PDF")


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("T", parent=base["Title"], fontName="ReportSans-Bold", fontSize=22,
                                leading=28, textColor=NAVY, alignment=0, spaceAfter=8),
        "sub": ParagraphStyle("Sub", parent=base["Normal"], fontName="ReportSans", fontSize=10,
                              leading=15, textColor=GRAY, spaceAfter=12),
        "h1": ParagraphStyle("H1", parent=base["Heading1"], fontName="ReportSans-Bold", fontSize=14,
                             leading=18, textColor=NAVY, spaceBefore=3, spaceAfter=7, keepWithNext=True),
        "h2": ParagraphStyle("H2", parent=base["Heading2"], fontName="ReportSans-Bold", fontSize=10,
                             leading=13, textColor=TEAL, spaceBefore=5, spaceAfter=4, keepWithNext=True),
        "body": ParagraphStyle("Body", parent=base["BodyText"], fontName="ReportSans", fontSize=8.8,
                                leading=12.5, textColor=colors.HexColor("#26343A"), spaceAfter=6),
        "small": ParagraphStyle("Small", parent=base["BodyText"], fontName="ReportSans", fontSize=7.2,
                                 leading=9.5, textColor=GRAY, spaceAfter=4),
        "cell": ParagraphStyle("Cell", parent=base["BodyText"], fontName="ReportSans", fontSize=6.8,
                                leading=8.7, textColor=colors.HexColor("#26343A")),
        "head": ParagraphStyle("Head", parent=base["BodyText"], fontName="ReportSans-Bold", fontSize=6.8,
                                leading=8.5, textColor=colors.white, alignment=1),
        "callout": ParagraphStyle("Callout", parent=base["BodyText"], fontName="ReportSans-Bold", fontSize=9,
                                   leading=13, textColor=NAVY, backColor=LIGHT, borderPadding=7, spaceAfter=8),
        "card_label": ParagraphStyle("CardLabel", parent=base["BodyText"], fontName="ReportSans-Bold", fontSize=7.5,
                                      leading=10, textColor=GRAY, alignment=1),
        "card_value": ParagraphStyle("CardValue", parent=base["BodyText"], fontName="ReportSans-Bold", fontSize=10,
                                      leading=13, textColor=TEAL, alignment=1),
        "center": ParagraphStyle("Center", parent=base["BodyText"], fontName="ReportSans", fontSize=7.5,
                                 leading=10, textColor=GRAY, alignment=1, spaceAfter=5),
    }


def para(text, st):
    return Paragraph(text, st)


def table(data, widths, st):
    cells = [[para(str(cell), st["head"] if r == 0 else st["cell"]) for cell in row]
             for r, row in enumerate(data)]
    obj = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
    obj.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#D4DEE4")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return obj


def image(name, width=170 * mm):
    path = PLOTS / name
    if not path.is_file():
        raise FileNotFoundError(path)
    pic = Image(str(path))
    pic._restrictSize(width, 115 * mm)
    pic.hAlign = "CENTER"
    return pic


def header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(colors.HexColor("#D9E2E8"))
    canvas.line(18 * mm, 13 * mm, w - 18 * mm, 13 * mm)
    canvas.setFont("ReportSans", 7)
    canvas.setFillColor(GRAY)
    canvas.drawString(18 * mm, 8 * mm, "ET4230 | Đề 05 | Mô phỏng STP")
    canvas.drawRightString(w - 18 * mm, 8 * mm, f"Trang {doc.page}")
    if doc.page > 1:
        canvas.line(18 * mm, h - 13 * mm, w - 18 * mm, h - 13 * mm)
        canvas.drawString(18 * mm, h - 10 * mm, "Giải thích kết quả mô phỏng")
    canvas.restoreState()


def build(run_dir):
    register_fonts()
    st = styles()
    with (ROOT / "results" / "summary.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    by = {r["scenario"]: r for r in rows}
    need = [f"K{i}" for i in range(1, 7)] + ["K7_STP", "K7_RSTP", "K8_LIGHT", "K9_MEDIUM", "K10_HIGH"]
    missing = [name for name in need if name not in by]
    if missing:
        raise ValueError(f"CSV thiếu kịch bản: {missing}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUTPUT), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=19 * mm,
                            title="Giải thích kết quả mô phỏng ET4230 Đề 05", author="Nhóm mô phỏng STP")
    story = []

    k1, k3 = by["K1"], by["K3"]
    k7s, k7r, high = by["K7_STP"], by["K7_RSTP"], by["K10_HIGH"]
    story += [para("MÔ PHỎNG SPANNING TREE PROTOCOL", st["title"]),
              para("Giải thích bảng số liệu, công thức đo và các biểu đồ trong dự án ET4230, Đề 05", st["sub"]),
              para("Kết luận chính", st["h1"]),
              para("Mô hình đã kiểm tra được bầu root, chặn đường dự phòng và hội tụ lại sau sự cố. Bộ kết quả "
                   "gồm 22 lượt: K1-K7, thử nghiệm kết nối, ba mức tải K8-K10 và so sánh quy mô mạng 4-20 switch. "
                   "CSV và biểu đồ trong tài liệu được dựng lại từ cùng một thư mục chạy OMNeT++.", st["body"])]
    cards = [["K1 hội tụ", f"{float(k1['convergence_s']):.2f} s", "K3 tái hội tụ", f"{float(k3['convergence_s']):.2f} s"],
             ["K7 STP / RSTP", f"{float(k7s['convergence_s']):.2f} / {float(k7r['convergence_s']):.2f} s",
              "PDR tải cao", f"{float(high['pdr_percent']):.1f}%"]]
    card = Table([[para(x, st["card_label"] if i % 2 == 0 else st["card_value"]) for i, x in enumerate(row)]
                  for row in cards], colWidths=[31 * mm, 47 * mm, 31 * mm, 47 * mm])
    card.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("GRID", (0, 0), (-1, -1), .4, colors.white),
                              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                              ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story += [card, Spacer(1, 8),
              para("Đây là kết quả của mô hình OMNeT++, không phải phép đo switch vật lý. Mô hình RSTP giản lược "
                   "và chưa có bắt tay proposal/agreement của chuẩn.", st["callout"]),
              para("Thông số chung: hello 2 s; trễ mỗi liên kết 10 ms; tốc độ mỗi chiều 10 Mb/s; probe tải 1.000 byte; "
                   "hàng đợi tối đa 32 gói dữ liệu đang chờ, không tính gói đang truyền; BPDU có chiều dài mô hình 56 byte.", st["body"]),
              para(f"Dữ liệu nguồn: out/runs/{run_dir.name}; mỗi lượt chạy 25 s mô phỏng.", st["small"]), PageBreak()]

    story += [para("1. Công thức và cách đọc chỉ tiêu", st["h1"]),
              para("Các chỉ tiêu được tính từ log sự kiện và file kết quả .sca, sau đó tổng hợp trong "
                   "results/summary.csv.", st["body"])]
    formulas = [["Chỉ tiêu", "Công thức", "Diễn giải"],
                ["PDR", "ID đến đích / ID đã phát x 100%", "ID gồm nguồn và số thứ tự. PDR từng pha phân loại theo lúc phát."],
                ["Hội tụ đầu", "Lần STP_STATE đổi cuối - 0 s", "Tính root, cost, root port, vai trò và trạng thái cổng."],
                ["Tái hội tụ", "Lần STP_STATE đổi cuối - lúc link đổi", "K3 tính từ 10,5 s; K7 tính từ lúc khôi phục 12 s."],
                ["Số cổng", "Đếm từng đầu cổng theo trạng thái", "Một liên kết có hai đầu; designated có thể forward trong khi đầu kia block."],
                ["BPDU", "Tổng bpduSent trên mọi bridge", "Số bản tin BPDU trong lượt mô phỏng."],
                ["Tải chào vào", "pps x byte/gói x 8 / 1.000.000", "250/750/1.500 gói/s x 1.000 byte = 2/6/12 Mb/s."]]
    story += [table(formulas, [29 * mm, 57 * mm, 70 * mm], st), Spacer(1, 7),
              para("Cửa sổ K8-K10", st["h2"]),
              para("Luồng b0 đến b1 phát trong [8, 23) s. Trước lỗi: [8, 10,5); đang tái hội tụ: [10,5, lần đổi "
                   "trạng thái cuối); sau hội tụ: [lần đổi cuối, 23). Gói được tính theo lúc phát; gói đang truyền "
                   "khi link hỏng có thể được tính vào pha trước lỗi nhưng không đến đích.", st["body"]),
              para("PDR = số probe ID đến đích chia số ID phát. Hội tụ tính đến thay đổi cuối của bridge trong mô hình, "
                   "không chỉ thời điểm root được chọn. Cổng forwarding được đếm theo đầu cổng cục bộ; chỉ xem liên kết "
                   "chuyển tiếp hai chiều khi cả hai đầu đều forwarding.", st["body"]), PageBreak()]

    story += [para("2. Kịch bản STP và trạng thái cổng", st["h1"]),
              para("K1-K6 thay đổi priority, path cost, topology, sự cố và số switch để kiểm tra cách chọn cây.", st["body"])]
    desc = ["Mạng vòng 5 switch", "Ưu tiên b3 = 4096", "Ngắt b0-b1 ở 10,5 s",
            "Cost b0-b1 = 3", "Bỏ dây chéo b1-b4", "Mở rộng lên 8 switch"]
    core = [["Kịch bản", "Thay đổi", "Fwd / block / down", "Hội tụ (s)", "BPDU", "PDR"]]
    for i, name in enumerate([f"K{x}" for x in range(1, 7)]):
        r = by[name]
        core.append([name, desc[i], f"{r['forwarding_ports']} / {r['blocking_ports']} / {r['down_ports']}",
                     f"{float(r['convergence_s']):.2f}", r["bpdu_sent"], f"{float(r['pdr_percent']):.1f}%"])
    story += [table(core, [18 * mm, 55 * mm, 34 * mm, 20 * mm, 19 * mm, 18 * mm], st), Spacer(1, 6),
              para("K1 chọn b0 làm root, sau hội tụ có 10 đầu cổng forwarding và 2 blocking. K2 hạ priority của b3 "
                   "để đổi root. K3 giữ root b0 nhưng chuyển b1 qua b4 sau sự cố. K4 thay cost khiến tuyến ngắn theo cost "
                   "đi qua b4. K5 bỏ dây chéo nên chỉ một đầu cổng bị chặn. K6 tăng mạng lên 8 bridge và thêm vòng.", st["body"]),
              para("Cây được kiểm tra riêng bằng số liên kết có cả hai đầu forwarding: phải liên thông, không vòng và có N-1 cạnh. "
                   "Bởi vậy số cổng forwarding trong hình không đồng nghĩa với số cạnh cây.", st["callout"]),
              image("port_states_k1_k6.png", 164 * mm),
              para("Hình 1. Số đầu cổng forwarding và blocking sau hội tụ.", st["center"]), PageBreak()]

    story += [para("3. BPDU, sự cố và RSTP", st["h1"]), image("bpdu_by_scenario.png", 170 * mm),
              para("Hình 2. Tổng BPDU phát trong từng lượt. Chỉ so sánh trực tiếp khi thời lượng, số switch và chế độ gửi tương đương.", st["center"]),
              para("K3 ngắt b0-b1 tại 10,5 s. Lần đổi trạng thái cuối là 14,01 s, nên tái hội tụ mất 3,51 s. "
                   "Probe all-pairs đạt 500/500 trước lỗi, 538/720 trong pha đổi cây và 1.780/1.780 sau hội tụ; "
                   "PDR toàn lượt là 93,93%.", st["body"]),
              para("K7 khôi phục b0-b4 tại giây 12", st["h2"])]
    k7 = [["Chỉ tiêu", "STP", "RSTP giản lược"], ["Hội tụ ban đầu", "4,01 s", "0,03 s"],
          ["Tái hội tụ sau restore", f"{float(k7s['convergence_s']):.2f} s", f"{float(k7r['convergence_s']):.2f} s"],
          ["Probe nhận / phát", f"{k7s['probes_received']} / {k7s['probes_sent']}", f"{k7r['probes_received']} / {k7r['probes_sent']}"]]
    story += [table(k7, [58 * mm, 48 * mm, 58 * mm], st), Spacer(1, 5), image("k7_convergence.png", 130 * mm),
              para("Hình 3. Tái hội tụ K7 tính từ lúc liên kết khôi phục.", st["center"]),
              para("RSTP trigger BPDU ngay sau thay đổi nên lượt này hội tụ trong 0,02 s sau restore; STP mất 2,01 s. "
                   "Đây là kết quả trong mô hình. Không suy rộng thành kết quả của RSTP đầy đủ vì chưa mô phỏng proposal/agreement.", st["body"]),
              PageBreak()]

    story += [para("4. Kết nối trong các pha sự cố", st["h1"]), image("connectivity_phases.png", 164 * mm),
              para("Hình 4. PDR theo pha của lượt K8_CONN_TRANSITION.", st["center"]),
              para("Biểu đồ chia theo thời điểm sự cố: từ đầu lượt đến trước khi ngắt link tại 10,5 s; "
                   "từ lúc link down đến lần đổi trạng thái cuối; và từ khi cây ổn định đến hết cửa sổ probe. "
                   "Probe có thể mất khi đi qua link vừa hỏng hoặc cây đang đổi. Sau ổn định, PDR đạt 100% trong cửa sổ đo. "
                   "Các cửa sổ này khác cửa sổ theo dõi riêng trong K8-K10.", st["body"]),
              para("Cột blocked_drops, link_drops, duplicate_drops và queue_full_drops là số sự kiện loại ở một đầu cổng/hàng đợi. "
                   "Chúng không luôn bằng số ID duy nhất bị mất vì một ID có thể tạo bản sao trong giai đoạn chuyển cây. "
                   "K7 nhận 2.999/3.000 probe ở STP và 2.997/3.000 ở RSTP; các lần mất tập trung quanh sự kiện khôi phục.", st["body"]),
              PageBreak()]

    story += [para("5. Thử nghiệm tải K8-K10", st["h1"]),
              para("Một luồng 1.000 byte đi từ b0 đến b1 trong 15 giây. Thay đổi duy nhất giữa các mức là tốc độ phát.", st["body"])]
    traffic = [["Mức", "Gói/s", "Tải", "Đến / phát", "PDR", "PDR trước / trong / sau", "Queue full"]]
    for name in ["K8_LIGHT", "K9_MEDIUM", "K10_HIGH"]:
        r = by[name]
        traffic.append([r["load_level"], r["load_packets_per_s"], f"{r['offered_load_mbps']} Mb/s",
                        f"{r['probes_received']} / {r['probes_sent']}", f"{float(r['pdr_percent']):.1f}%",
                        f"{float(r['pdr_before_failure_percent']):.1f}% / {float(r['pdr_reconvergence_percent']):.1f}% / "
                        f"{float(r['pdr_recovered_percent']):.1f}%", r["queue_full_drops"]])
    story += [table(traffic, [14 * mm, 14 * mm, 20 * mm, 28 * mm, 15 * mm, 52 * mm, 18 * mm], st), Spacer(1, 7),
              image("traffic_load.png", 170 * mm),
              para("Hình 5. Tải chào vào, PDR toàn lượt và số lần loại do hàng đợi đầy.", st["center"]),
              para("Tải nhẹ 2 Mb/s và vừa 6 Mb/s thấp hơn tốc độ link 10 Mb/s; không ghi nhận queue full và sau hội tụ "
                   "PDR đạt 100%. Tải cao 12 Mb/s vượt năng lực danh nghĩa; có 4.312 lần loại do hàng đợi đầy và PDR toàn lượt 75,1%.", st["body"]),
              PageBreak(), para("PDR theo pha và mức tải", st["h1"]), image("traffic_phases.png", 166 * mm),
              para("Hình 6. PDR phân loại theo thời điểm phát probe.", st["center"]),
              para("Trong pha tái hội tụ, PDR xấp xỉ 57,3% ở tải nhẹ/vừa và 48,3% ở tải cao. Sau khi cây ổn định, "
                   "PDR nhẹ/vừa là 100%; tải cao còn 83,3% do hàng đợi tiếp tục chịu quá tải. Tách các pha giúp phân biệt "
                   "mất gói do đổi cây với mất gói do năng lực link.", st["body"]),
              para("PDR được nhóm theo thời điểm gửi. Probe đang truyền đúng lúc link down có thể được xếp vào cửa sổ trước lỗi "
                   "nhưng không tới đích.", st["callout"]), PageBreak()]

    story += [para("6. So sánh theo số switch", st["h1"]),
              para("Các lượt K9_SCALE dùng 4, 8, 12, 16 và 20 switch. Tắt probe dữ liệu để tải không làm nhiễu phép đo hội tụ. "
                   "Cùng topology vòng có các dây nối thêm, hello 2 s và trễ 10 ms được dùng cho STP và RSTP.", st["body"])]
    scale = [["Switch", "STP hội tụ", "RSTP hội tụ", "STP BPDU", "RSTP BPDU", "Cổng STP fwd/block"]]
    for n in [4, 8, 12, 16, 20]:
        a, b = by.get(f"K9_SCALE_STP_N{n}"), by.get(f"K9_SCALE_RSTP_N{n}")
        if not a or not b:
            raise ValueError(f"Thiếu lượt scale cho {n} switch")
        scale.append([str(n), f"{float(a['convergence_s']):.2f} s", f"{float(b['convergence_s']):.2f} s",
                      a["bpdu_sent"], b["bpdu_sent"], f"{a['forwarding_ports']}/{a['blocking_ports']}"])
    story += [table(scale, [22 * mm, 31 * mm, 31 * mm, 23 * mm, 23 * mm, 33 * mm], st), Spacer(1, 5),
              image("scalability_stp_vs_rstp.png", 170 * mm),
              para("Hình 7. Hội tụ và số BPDU theo số switch.", st["center"]),
              para("Trong topology đã chọn, STP tăng thời gian hội tụ theo các nấc hello khi mạng lớn hơn; RSTP trigger "
                   "hội tụ dưới 0,05 s trong các lượt này. BPDU tăng cùng quy mô. Đây là xu hướng của topology thử nghiệm, "
                   "không phải quy luật cho mọi sơ đồ mạng.", st["body"]), PageBreak()]

    dictionary = [["Cột CSV", "Ý nghĩa"],
                  ["scenario, protocol, num_switches", "Mã lượt, chế độ, số bridge."],
                  ["load_level, load_packets_per_s", "Mức và tốc độ phát; bằng 0 ở lượt không có tải."],
                  ["packet_bytes, link_rate_mbps, offered_load_mbps", "Kích thước gói, năng lực mỗi chiều và tải chào vào."],
                  ["forwarding_ports, blocking_ports, down_ports", "Số đầu cổng cuối lượt theo trạng thái."],
                  ["convergence_s", "Hội tụ ban đầu hoặc tái hội tụ tính từ thay đổi link."],
                  ["bpdu_sent", "Tổng BPDU mô hình phát trên các bridge."],
                  ["probes_sent, probes_received, pdr_percent", "ID gửi, ID tới đích, PDR toàn lượt."],
                  ["pdr_before_failure_percent", "PDR theo thời điểm phát trước sự cố."],
                  ["pdr_reconvergence_percent, pdr_recovered_percent", "PDR khi cây chuyển và sau khi cây ổn định."],
                  ["queue_full_drops", "Số lần gói bị từ chối vì 32 vị trí chờ đã đầy ở một cổng ra."],
                  ["blocked_drops, link_drops, duplicate_drops, hop_limit_drops", "Sự kiện loại probe do trạng thái cổng, link, ID lặp hoặc giới hạn hop."]]
    story += [para("7. Từ CSV và biểu đồ đến bản chạy lại", st["h1"]),
              table(dictionary, [66 * mm, 98 * mm], st), Spacer(1, 7),
              para("Chạy lại từ Bash có OMNeT++ trên PATH: bash scripts/run_suite.sh. Script build debug và ghi log/.sca "
                   "vào out/runs/<UTC timestamp>. Sau đó chạy scripts/extract_metrics.py với đường dẫn lượt chạy để tạo CSV, "
                   "scripts/plot_results.py để dựng 7 biểu đồ, và report/build_results_report.py --run-dir <run_dir> để tạo PDF.", st["body"]),
              para("Kiểm tra đã thực hiện: build OMNeT++ 6.0.1 thành công; K1-K7 qua simulations/check_stp.py; K8-K10 phát "
                   "đúng 3.750, 11.250 và 22.500 gói; CSV có 22 dòng lượt; các hình và PDF dựng từ cùng một bộ kết quả.", st["body"]),
              para("Giới hạn: không có bảng MAC Ethernet đầy đủ, lưu lượng nền nhiều luồng, jitter hay yếu tố ngẫu nhiên. "
                   "Mô hình RSTP chưa có proposal/agreement. Vì các lượt tất định nên không có trung bình nhiều seed; kết quả "
                   "không cho biết phân tán ngoài mô hình. BPDU dùng kích thước mô hình 56 byte, probe tải 1.000 byte.", st["body"]),
              para("Nguồn: simulations/omnetpp.ini, src/StpBridge.cc, src/StpNet.ned, simulations/check_stp.py, "
                   "results/summary.csv và plots/*.png. Yêu cầu tham chiếu: ET4230, Bài tập lớn Mô phỏng và Lập trình mạng, "
                   "bản cập nhật 10/2026, phần II-III và Đề 05.", st["small"])]

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(OUTPUT)


def main():
    parser = argparse.ArgumentParser(description="Tạo PDF giải thích kết quả STP bằng tiếng Việt")
    parser.add_argument("--run-dir", type=Path, required=True, help="Thư mục lượt chạy trong out/runs")
    args = parser.parse_args()
    if not args.run_dir.is_dir():
        raise SystemExit(f"Không tìm thấy thư mục lượt chạy: {args.run_dir}")
    build(args.run_dir.resolve())


if __name__ == "__main__":
    main()
