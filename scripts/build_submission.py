"""Build honest PDF/source drafts; gates never fabricate deployment, video or submission."""
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from pypdf import PdfReader
from evaluation.common import digest, read_json, write_json, timestamp

VERSION = "promotion-0.1.0-m6m7-prep.1"
OUT = ROOT/"output/submission"
NAVY = HexColor("#112235"); INK = HexColor("#182c40"); MUTED = HexColor("#516474"); PINK = HexColor("#a91364")


def fonts():
    candidates = [(os.getenv("PROMOTION_PDF_FONT"),os.getenv("PROMOTION_PDF_FONT_BOLD")),
                  ("C:/Windows/Fonts/arial.ttf","C:/Windows/Fonts/arialbd.ttf"),
                  ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]
    for regular,bold in candidates:
        if regular and bold and Path(regular).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont("Body",regular)); pdfmetrics.registerFont(TTFont("Strong",bold)); return
    raise RuntimeError("Set PROMOTION_PDF_FONT and PROMOTION_PDF_FONT_BOLD to Unicode TrueType fonts")


def paragraph(c, text, x, y, width, *, size=12, color=INK, bold=False, leading=None):
    p = Paragraph(text,ParagraphStyle("p",fontName="Strong" if bold else "Body",fontSize=size,
                  leading=leading or size*1.35,textColor=color,alignment=TA_LEFT))
    w,h = p.wrap(width,1000)
    if y-h < 30: raise ValueError("PDF text exceeds page; shorten content")
    p.drawOn(c,x,y-h); return y-h


def guide(path):
    width,height = (595.2756,841.8898)
    c = canvas.Canvas(str(path),pagesize=(width,height),invariant=1)
    c.setTitle("Hướng dẫn dùng bản chuẩn bị - Trợ lý kiểm chứng cấu hình ưu đãi")
    y = paragraph(c,"Trợ lý kiểm chứng<br/>cấu hình ưu đãi",40,794,510,size=25,bold=True,color=NAVY)
    y = paragraph(c,"BẢN CHUẨN BỊ - CHƯA ĐỦ ĐIỀU KIỆN NỘP",40,y-17,510,size=11,bold=True,color=PINK)
    y = paragraph(c,"URL công khai chưa có. Hiện chạy tại http://127.0.0.1:8000/ trên máy phát triển. Chưa có phiên người ngoài, model extraction thật hoặc video quay sản phẩm. Ngày 27/11/2026.",40,y-12,510,size=10.6)
    sections = [
        ("Mở workspace", "Cài dependencies theo README rồi chạy <font name='Strong'>python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log</font>. Mở địa chỉ local ở trên. Không có tài khoản chung; trình duyệt giữ token riêng cho project."),
        ("1. Nhập thể lệ và tạo project", "Chọn mẫu fixed, percentage hoặc thiếu làm tròn. Tạo dự án; chọn rõ Trích bằng AI khi server có provider, hoặc Dùng điều kiện mẫu. Mẫu được biên soạn sẵn, không phải đầu ra AI."),
        ("2. Kiểm tra điều kiện rồi duyệt reference", "Đọc nguồn bên cạnh từng field, sửa giá trị và quote/offset, ghi giả định. Xác nhận các trường; nhập tên reviewer thật và giới hạn trước khi duyệt. Thiếu dữ kiện giữ unknown; AI không tự approve."),
        ("3. Nhập candidate và chạy", "Candidate nằm riêng với reference. Xem hai decision/reward, witness và trace. Sửa candidate rồi chạy lại. No-mismatch chỉ áp dụng miền ca công bố; inconclusive/blocked không có nghĩa đạt."),
        ("4. Lưu, mở lại và export", "Reload khôi phục project/draft/version/report bằng token ở trình duyệt này. Export JSON rồi chạy python scripts/replay_bundle.py &lt;file.json&gt;. Nguồn/cấu hình thay đổi làm report cũ có nhãn phiên bản cũ."),
        ("Lỗi và phạm vi", "Provider lỗi/timeout/hết quota giữ draft để sửa hoặc thử lại. Chỉ hỗ trợ VND, fixed hoặc percentage có cap, một giao dịch và state mock. First-service-use không tự thành khách MoMo mới. Dữ liệu mẫu và tiền chênh lệch là synthetic, không dự báo tổn thất."),
    ]
    for title,text in sections:
        y = paragraph(c,title,40,y-18,510,size=11.2,bold=True)
        y = paragraph(c,text,40,y-5,510,size=10.2)
    paragraph(c,VERSION+" - README, HANDOFF và topic/evaluation.md chứa lệnh, bằng chứng và giới hạn.",40,48,510,size=8.2,color=MUTED)
    c.showPage(); c.save()


def slides(path):
    c = canvas.Canvas(str(path),pagesize=(960,540),invariant=1)
    c.setTitle("Trợ lý kiểm chứng cấu hình ưu đãi - Bản chuẩn bị trước deploy")
    items = [
        ("Trợ lý kiểm chứng<br/>cấu hình ưu đãi", ["Đối chiếu reference đã xác nhận với candidate riêng biệt", "Bản chuẩn bị trước deploy - 27/11/2026", "Chưa có URL công khai hoặc model extraction thật"], "Nguồn: HANDOFF.md; gói chưa được nộp"),
        ("Công việc của operator và QA", ["Người vận hành cần kiểm tra ngưỡng, trần, thời gian và điều kiện đối tượng trước phát hành.", "Reference giữ điều kiện được xác nhận và dẫn nguồn. Candidate giữ cấu hình cần kiểm tra.", "Phản ví dụ cho biết giao dịch nào tạo decision hoặc reward khác nhau; người dùng sửa rồi chạy lại."], "Phạm vi MVP: VND, fixed hoặc percentage có cap; một giao dịch và state mock"),
        ("AI đề xuất, người dùng xác nhận", ["Adapter model trích field/value và quote/offset từ thể lệ. Backend kiểm tra schema/evidence, có timeout, retry và ngân sách.", "Người dùng sửa draft, ghi giả định và duyệt reference bất biến. AI không có quyền approve.", "M3 đã kiểm tra integration bằng test double. Accuracy/citation/token của model thật hiện chưa đo."], "Nguồn: app/extraction; evaluation/results/m3-checks.json; không dùng labels/expected trong extraction prompt"),
        ("Ca fixed ở đúng ngưỡng", ["Reference: giảm 10.000 VND, đơn từ 20.000 VND, gồm đúng ngưỡng.", "Candidate đổi phép so sánh thành lớn hơn 20.000 VND.", "Giao dịch 20.000 VND: reference cấp 10.000 VND, candidate cấp 0 VND. Sửa candidate rồi chạy lại."], "Nguồn: examples/fixed.json; CLI/engine đã kiểm tra. Tình huống synthetic, không phải lỗi MoMo"),
        ("Ca percentage và trần", ["Reference: 10%, cap 30.000 VND. Candidate đặt cap 100.000 VND.", "Giao dịch 400.000 VND: reference cấp 30.000 VND, candidate cấp 40.000 VND.", "Report giữ witness, trace, phiên bản và cấp thừa/cấp thiếu riêng. Thiếu rounding có thể làm run inconclusive."], "Nguồn: examples/percentage.json; evaluation/results/m6; snapshot tổng hợp, không suy tổn thất"),
        ("Kết quả regression đã đo", ["849/849 lỗi đã xác định được tìm thấy; thêm witness cho 1 candidate trước đây chưa có witness.", "Báo nhầm 0/200 control; scoped false pass 0/164; 36 run inconclusive. 8.066/8.066 witness đúng và replay khớp.", "N=1.050 run; verify p50 19,2293 ms, p95 36,1264 ms. Cả train/validation/test đã dùng regression, chưa có holdout mới."], "Nguồn: evaluation/results/m5/report.json. Số đo trên synthetic đã thấy; chưa có reviewed/model/human baseline"),
        ("Khôi phục và quyền truy cập", ["Ba luồng local HTTP giữ project/report qua kill và restart. Backup/restore giữ dữ liệu và ledger snapshot; token đúng mới đọc được report.", "Timeout trả 504 sau tối đa 2 attempt; quota hết trả 429 trước provider call. Các lỗi này dùng test double có nhãn, giữ draft.", "Docker/Caddy và volume đã chuẩn bị. Cloud restart, URL công khai và phiên người ngoài chưa được kiểm chứng."], "Nguồn: evaluation/results/m6-checks.json; các thao tác review trong acceptance là fixture tự động, không phải R1"),
        ("Phần còn thiếu trước nộp", ["M1 giữ WAITING_REVIEW; 12 nguồn pending. Chưa có bộ reviewed, baseline checklist/LLM hoặc số đo công sửa của người thật.", "Cần host/auth và provider cuối để hoàn tất M6; sau đó thử người ngoài, quay sản phẩm thật tối đa 3 phút và chốt URL trong hướng dẫn.", "Đóng băng bài trước 03/12/2026 23:59:59, duy trì đến hết 11/12. Gói này là bản chuẩn bị, chưa được nộp."], "Thể lệ: techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf; đề thi: techday.momo.vn/content/exam.json"),
    ]
    for index,(title,body,source) in enumerate(items):
        y = paragraph(c,title,54,483,852,size=42 if index==0 else 30,bold=True,color=NAVY,leading=49 if index==0 else 37)
        for line in body:
            y = paragraph(c,line,54,y-26,852,size=19 if index else 18.5,leading=26)
        paragraph(c,source,54,59,820,size=10,color=MUTED,leading=13)
        c.setFont("Body",10); c.setFillColor(MUTED); c.drawRightString(908,22,f"{index+1}/8")
        c.showPage()
    c.save()


def disclosures():
    folder = ROOT/"third_party"; folder.mkdir(exist_ok=True)
    entries = []
    for line in (ROOT/"requirements.lock").read_text().splitlines():
        if not line or line.startswith("#"): continue
        name,version = line.split("=="); dist = metadata.distribution(name)
        license_files = []
        for item in dist.files or []:
            if ".dist-info" in str(item) and ("licenses/" in str(item).replace("\\","/") or Path(item).name.casefold() in {"license","license.txt","license.md","copying","notice"}):
                data = dist.locate_file(item).read_bytes()
                target = folder/"licenses"/(name+"-"+Path(item).name+".txt")
                target.parent.mkdir(exist_ok=True); target.write_bytes(data); license_files.append(target.relative_to(ROOT).as_posix())
        entries.append({"name":name,"version":version,"role":"Python runtime/test dependency pinned in requirements.lock",
            "license_expression":dist.metadata.get("License-Expression"),"declared_license":dist.metadata.get("License"),
            "license_files":license_files,"project_urls":dist.metadata.get_all("Project-URL") or []})
    lock = read_json(ROOT/"package-lock.json")
    npm_entries = [{"name":p.removeprefix("node_modules/"),"version":v.get("version"),"license":v.get("license"),"role":"DOM test only"}
                   for p,v in lock.get("packages",{}).items() if p]
    inventory = {"python":entries,"npm":npm_entries,"other_assets":[
        {"name":"CPython 3.11 / python:3.11-slim","role":"runtime/container base","source":"https://www.python.org/psf/license/"},
        {"name":"Caddy 2.10.2","role":"TLS reverse proxy prepared, not deployed","license":"Apache-2.0","source":"https://github.com/caddyserver/caddy/blob/v2.10.2/LICENSE"},
        {"name":"ReportLab / pypdf","role":"PDF authoring only; requirements-artifacts.lock"}]}
    write_json(folder/"inventory.json",inventory)
    lines = ["# Khai báo thư viện, AI và dữ liệu", "", "Bản chuẩn bị 27/11/2026. Không có xác nhận quyền phát hành MoMo hoặc review nghiệp vụ nguồn thật.", "",
        "## Mã nguồn và công cụ AI", "", "Code, fixture và tài liệu được soạn trong workspace với hỗ trợ Codex/ChatGPT. Không có fine-tune, không nhập dữ liệu nội bộ MoMo; chưa gọi model extraction thật. Backend giữ adapter thay model, không tự duyệt nhãn. Không có bản kê tên/version model hỗ trợ coding được cung cấp; không tự suy tên model.", "",
        "## Dữ liệu và tài sản có sẵn", "", "Corpus promotion-data-0.1 hoàn toàn tổng hợp do đội xây dựng bằng generator/oracle số nguyên và kiểm tra Decimal. 12 trang nguồn công khai MoMo chỉ có URL/metadata/tóm tắt cần review; 9 seed chưa duyệt, không phải gold hay cấu hình sản xuất. Xem data/README.md và data/source-manifest.json. Không phân phối lại toàn trang nguồn hoặc thông tin khách hàng. Không có ảnh minh họa do AI tạo trong gói.", "",
        "PDF dùng font Unicode có sẵn trên máy và subset khi nhúng. Không chép tệp font hệ điều hành vào source ZIP. Quyền nguồn/thư viện cần đội tự đối chiếu theo license/điều khoản trước nộp.", "",
        "## Dependencies", "", "requirements.lock và package-lock.json giữ phiên bản chính xác. third_party/inventory.json lưu metadata/license và các tệp license Python tìm thấy nguyên văn; npm chỉ phục vụ DOM test, không thuộc runtime frontend. Runtime không cần npm build.", "", "| Thư viện Python | Phiên bản | License khai báo |", "|---|---|---|"]
    for e in entries: lines.append(f"| {e['name']} | {e['version']} | {e['license_expression'] or (e['declared_license'] or 'Xem license trong inventory').splitlines()[0][:120]} |")
    lines += ["", "Các phụ thuộc npm cùng license nằm trong inventory và package-lock. CPython dùng PSF license; image Debian/Python có license thành phần riêng. Caddy dùng Apache-2.0; file cấu hình không phân phối image. ReportLab/pypdf chỉ dùng tạo tài liệu, không cài trên app production.", "", "## Tình trạng khai báo", "", "Đây là bản kê kỹ thuật từ tệp/metadata hiện có, chưa phải xác nhận pháp lý của đội hoặc BTC. Đội cần xác nhận thông tin thành viên, tài sản có sẵn và quyền sử dụng khi chốt bài. Chưa nộp bài, chưa chấp nhận điều khoản hoặc gửi biểu mẫu thay đội.", ""]
    (ROOT/"THIRD_PARTY_NOTICES.md").write_text("\n".join(lines),encoding="utf-8")


def source_zip(path):
    roots = [ROOT/p for p in ("app","tests","scripts","examples","schemas","topic","data","data_tools","evaluation","deploy","third_party")]
    files = [p for root in roots for p in root.rglob("*") if p.is_file()]
    files += [ROOT/p for p in ("README.md","HANDOFF.md","THIRD_PARTY_NOTICES.md","requirements.lock","requirements-artifacts.lock","package.json","package-lock.json","Dockerfile",".dockerignore",".gitignore")]
    inventory = []
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for p in sorted(set(files)):
            rel = p.relative_to(ROOT)
            if any(part in {"__pycache__","node_modules",".git",".runtime"} for part in rel.parts): continue
            if p.suffix in {".pyc",".sqlite3",".db",".log",".zip",".mp4",".png"}: continue
            if p.name.startswith(".env") and p.name != ".env.production.example": continue
            if p.name in {"m7-checks.json","m6-m7-doc-checks.json"}: continue
            data = p.read_bytes()
            if re.search(rb"sk-(?:proj-)?[A-Za-z0-9_-]{35,}",data): raise ValueError("Potential provider key in source; review before packaging")
            entry = zipfile.ZipInfo(rel.as_posix(),date_time=(2026,11,27,0,0,0)); entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry,data)
            inventory.append({"path":rel.as_posix(),"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)})
        entry = zipfile.ZipInfo("SOURCE-MANIFEST.json",date_time=(2026,11,27,0,0,0)); entry.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(entry,json.dumps({"version":VERSION,"files":inventory},sort_keys=True,indent=2))
    return inventory


def main():
    from app import APP_VERSION
    if APP_VERSION != "0.1.0":
        print("Archived promotion-only package builder. The current Sales product needs a new package after its workflow is validated; no files changed.")
        return 2
    m6 = read_json(ROOT/"evaluation/results/m6-checks.json")
    if not m6["passed"]: raise ValueError("Fix operational checks before building the draft package")
    OUT.mkdir(parents=True,exist_ok=True); fonts(); disclosures()
    guide_path = OUT/"huong-dan-ban-chuan-bi.pdf"; slides_path = OUT/"slide-ban-chuan-bi.pdf"; archive_path = OUT/"source.zip"
    guide(guide_path); slides(slides_path); source = source_zip(archive_path)
    guide_pdf, slides_pdf = PdfReader(guide_path),PdfReader(slides_path)
    assert len(guide_pdf.pages) == 1 and len(slides_pdf.pages) <= 10
    media = guide_pdf.pages[0].mediabox
    assert abs(float(media.width)-595.2756)<1 and abs(float(media.height)-841.8898)<1
    manifest = {"package_version":VERSION,"prepared_at":timestamp(),"status":"PREPARED_INCOMPLETE_NOT_SUBMITTED","submitted":False,
        "public_url":None,"guide":{"pages":len(guide_pdf.pages),"paper":"A4","valid_public_url":False},
        "slides":{"pages":len(slides_pdf.pages)},"video":{"present":False,"actual_capture_verified":False,"reason":"Browser host unavailable; native app approval timed out; no substitute animation generated"},
        "local_operational_checks":m6["passed"],"cloud_persistence_verified":False,"real_external_user_sessions":0,"real_model_calls":0,
        "source_files":len(source),"files":{p.name:{"sha256":digest(p),"bytes":p.stat().st_size} for p in (guide_path,slides_path,archive_path)},
        "open_gates":["authenticated Python host/domain/public HTTPS URL","cloud restart/restore test","real provider and final model evaluation","real external-user session","actual product MP4 <=180s","reviewed R1/source cases","team registration/identity and final submission confirmation"],
        "official_requirements_sha256":digest(ROOT/"evaluation/results/m6-official-requirements.json")}
    write_json(OUT/"manifest.json",manifest)
    print(json.dumps(manifest,indent=2,ensure_ascii=True))
    return 0


if __name__ == "__main__": raise SystemExit(main())
