"""Update repository entrypoints only after actual media and browser checks pass."""
from scripts.prepare_current_submission import ROOT,RUN,OUT,EXTRA,read


def add(path,heading,body):
    text=path.read_text(encoding='utf-8')
    if heading in text:return
    first,rest=text.split('\n',1);path.write_text(first+'\n\n'+heading+'\n\n'+body.strip()+'\n'+rest,encoding='utf-8')


def main():
    audit=read(EXTRA/'kiem-duyet-video.json')
    assert audit['complete'] and not audit['visual_review_pending'] and not audit['browser_playback_pending']
    add(ROOT/'README.md','## Bản chuẩn bị nộp mới nhất · 01/12/2026', '''
[Mở bộ hồ sơ](output/ban-nop-2026-12-01/INDEX.html). Mọi tệp nộp nằm riêng tại `output/ban-nop-2026-12-01/`, có hướng dẫn dọn đầu ra sau khi lưu bản cuối.

Đã quay giao diện sản phẩm sau khi bỏ các khối hướng dẫn/kịch bản khỏi luồng thường. Video giới thiệu **02:56**, phụ lục **16:00/59 lối mở/118 đoạn phụ đề**, hoàn toàn không có âm thanh. Có hướng dẫn PDF 1 A4, mô tả PDF 8 trang, source ZIP mới và manifest kiểm tra. Video trình diễn hồ sơ/kết quả đã chuẩn bị trên ứng dụng thật; chưa là chạy lại mọi thao tác ghi hoặc nghiệm thu người thật.

Gói nguồn được giải nén, kiểm hash và khởi động trên DB mới; 7 bộ DOM/HTTP liên quan qua. Bộ hồ sơ vẫn **PREPARED_INCOMPLETE** do chưa có URL HTTPS dùng được từ mạng ngoài và các xác nhận của đội. Chưa gửi bài lên nền tảng. Bản 02:45/9 cảnh ở phần lịch sử dưới đây được giữ để đối chiếu.
''')
    add(ROOT/'HANDOFF.md','## Bản nộp và media hiện hành · 01/12/2026', '''
Điểm vào mới là [bộ bản nộp](output/ban-nop-2026-12-01/INDEX.html). Video ngắn 176s, bản dài 960s đủ 59 lối mở, 118 pha phụ đề Việt ngoài UI; MP4 không có audio. Phim kết hợp các take đã kiểm, loại đoạn tải và giữ mỗi pha 8 giây. Các cảnh mở dữ liệu/kết quả đã chuẩn bị, không thực hiện lại toàn bộ mutation. Chưa tự nâng coverage/human review hoặc nộp bài.

UI dùng Momo, shell chung và tiêu đề công việc; góc thử chỉ hiện khi `?tools=1`. Policy hiển thị nội dung và thời hạn dễ đọc, JSON nằm trong chi tiết. 7 bộ DOM/HTTP qua trên DB tạm; source ZIP giải nén/hash/boot trên DB mới qua. 52 hồ sơ nghiệp vụ và 2.936 tệp cũ theo baseline giữ nguyên. Hướng dẫn A4 và 8 trang mô tả đã render/xem.

Factory quay là `scripts.demo_product_film:create_app`, chỉ loopback và dữ liệu hư cấu; metadata `.runtime/demo-kit-2026-12-01/product-film/server.json`. Bản factory này đã cấu hình Qwen3:4b/digest pin, preview mới không thay business. Bộ điều khiển trình diễn chờ đúng loại màn hình, không bắt Hôm nay có packet chăm sóc. Cửa sổ được quay qua PrintWindow/capture-only; input trình duyệt dùng computer-use.

Tái tạo tài liệu: `python -m scripts.prepare_current_submission`; nguồn: thêm `--source`, rồi `python -m scripts.check_submission_source`. Media: `python -m scripts.finalize_product_media`; đóng gói: `python -m scripts.package_current_submission` sau khi ghi nhận visual/browser checks thật. Quyền/DB/capability không đưa vào ZIP. Các take và frame chỉ nằm runtime riêng; xem DON-DEP.md trong bộ bản nộp.

Giữ PREPARED_INCOMPLETE cho URL public/kiểm ngoài máy, thông tin đăng ký/tư cách/quyền và owner vận hành. S6/S7 external, SF12/SF36 partial, F10 và nghiệm thu người bán vẫn mở. Không chạy lại builder S7 cũ để thay bộ mới.
''')
    add(ROOT/'topic/sales-development-plan-2026-11-28.md','## Bản nộp sau kiểm duyệt giao diện · 01/12/2026', '''
Đã hoàn thành phạm vi media/tài liệu local: video ngắn 02:56, phụ lục 16:00 đủ 59 lối mở và phụ đề, hướng dẫn 1 A4, mô tả 8 trang, source ZIP hiện hành. Luồng thường ẩn công cụ kịch bản và chính sách có phần đọc rõ ràng. 7 bộ DOM/HTTP liên quan qua, gói nguồn được kiểm hash và boot trên DB mới. [Bộ hồ sơ riêng có thể dọn](../output/ban-nop-2026-12-01/README.md).

Bước tiếp theo là URL HTTPS và AI hoạt động độc lập laptop, kiểm từ mạng ngoài/restart/restore, xác nhận đội và quyền, rồi nghiệm thu với người bán thật. Đóng gói local chưa đóng các gate bên ngoài hoặc tự tăng human reviewed. Giữ 30 full kỹ thuật / 2 partial / 4 F10 chưa làm / 0 reviewed thật.
''')
    print('Updated README, HANDOFF and development plan from verified media.')


if __name__=='__main__':main()
