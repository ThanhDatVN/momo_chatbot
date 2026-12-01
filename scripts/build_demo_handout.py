"""Generate the one-page Vietnamese quickstart with embedded TrueType fonts."""
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from scripts.demo_kit import ROOT, OUTPUT, RUNTIME


def main():
    pdfmetrics.registerFont(TTFont('DemoArial','C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('DemoArialBold','C:/Windows/Fonts/arialbd.ttf'))
    pdfmetrics.registerFontFamily('DemoArial',normal='DemoArial',bold='DemoArialBold')
    target=OUTPUT/'HUONG-DAN-NHANH.pdf'
    style=ParagraphStyle('body',fontName='DemoArial',fontSize=10,leading=14,textColor=colors.HexColor('#153b44'),spaceAfter=7)
    title=ParagraphStyle('title',parent=style,fontName='DemoArialBold',fontSize=25,leading=30,spaceAfter=8)
    sub=ParagraphStyle('sub',parent=style,fontName='DemoArialBold',fontSize=11,leading=15,spaceBefore=10)
    story=[Paragraph('MOMO',title),Paragraph('Trợ lý bán hàng có căn cứ · Hướng dẫn demo 01/12/2026',sub),
        Paragraph('Hiểu nhu cầu có nguồn. Tính báo giá bằng dữ kiện. Bàn giao rõ trách nhiệm.',style)]
    def section(heading,text):
        story.append(Paragraph(heading,sub));story.append(Paragraph(text,style))
    section('01 · Mở bộ demo',
        'Tại thư mục dự án chạy <b>python scripts/demo_kit.py start</b>, rồi mở URL /demo mà lệnh in ra. '
        'Phiên bàn giao: <b>http://127.0.0.1:51001/demo</b>. Có 59 lối mở trên 52 workspace hư cấu. Tìm ca và bấm “Mở tình huống”.')
    section('02 · Giới thiệu trong khoảng 3 phút',
        '<b>AI local:</b> mở “tiền bằng chữ và sở thích”, xem câu khách và ngân sách 200.000đ mỗi món; bấm tạo nháp khi Qwen3:4b sẵn sàng.<br/>'
        '<b>Báo giá:</b> mở “đổi giá và đơn nháp”, xem bản 320.000 → 330.000đ, yêu cầu kiểm lại và một đơn nháp sau xác nhận.<br/>'
        '<b>Chính sách:</b> mở conditional, đọc nguyên điều kiện/ngoại lệ/hiệu lực; quyền lợi chưa được tự quyết.<br/>'
        '<b>Chăm sóc:</b> mở “bàn giao, mở lại và việc quá hạn”, xem người nhận, bước tiếp theo, nguồn và task.<br/>'
        '<b>Dữ liệu/quyền:</b> xem lịch sử giá 120.000 → 135.000đ, giá sửa cần duyệt lại; thử năm vai trò.')
    section('03 · Chạy lại và dữ liệu',
        'Launcher giữ phiên đã thử, không reset DB. DB riêng: <b>.runtime/demo-kit-2026-12-01/demo.sqlite3</b>. '
        'Ngày fixture được dịch tương đối sang lúc tạo bộ demo và ghi nguồn biến đổi. Hiệu lực tiếp tục trôi theo thời gian thực. '
        'Ollama cần chạy tại 127.0.0.1:11434 để dùng AI; seed dùng rules, chưa nhúng câu trả lời model.')
    section('04 · Cần nói đúng khi trình bày',
        'Người bán kiểm tra nháp trước khi sao chép. Chưa gửi tin, giữ tồn, vận chuyển, thanh toán hoặc hoàn tiền thật. '
        'Tóm tắt AI tự do vẫn cần đối chiếu packet nguồn. Chăm sóc/task trong bộ seed là thao tác thủ công qua service, chưa là F10 tự trích.')
    section('05 · Tài liệu và trạng thái',
        '<b>HUONG-DAN.md</b>: vận hành và xử lý lỗi. <b>KICH-BAN.md</b>: lời dẫn và shot list. '
        '<b>MA-TRAN-CA.md / case-matrix.json</b>: từng ca. <b>checks.json</b>: kiểm chạy. '
        '<b>Momo-demo.mp4</b>: video giao diện thực tế có chú thích, không có âm thanh.<br/>'
        'Coverage: <b>30 full kỹ thuật / 2 partial / 4 F10 chưa triển khai / 0 reviewed thật</b>. S6 external/S7 nghiệm thu và nộp ngoài vẫn mở.')
    def footer(canvas,doc):
        canvas.setStrokeColor(colors.HexColor('#cee0e3'));canvas.line(36,39,A4[0]-36,39)
        canvas.setFont('DemoArial',8);canvas.setFillColor(colors.HexColor('#54717a'))
        canvas.drawString(36,26,'Dữ liệu hoàn toàn hư cấu · Local demo kit v1 · Không phải biên bản nghiệm thu người bán')
        canvas.drawRightString(A4[0]-36,26,str(doc.page))
    SimpleDocTemplate(str(target),pagesize=A4,rightMargin=36,leftMargin=36,topMargin=30,bottomMargin=50,
        title='Momo - Hướng dẫn demo',author='Momo project').build(story,onFirstPage=footer,onLaterPages=footer)
    import fitz
    pdf=fitz.open(target)
    assert len(pdf)==1,'Quickstart must fit one A4 page'
    assert 'Trợ lý bán hàng' in pdf[0].get_text()
    pdf[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(RUNTIME/'quickstart-render.png')
    print(str(target))


if __name__=='__main__':main()
