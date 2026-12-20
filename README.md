# Lãnh Mặc Uyên — Thư Viện Sáng Tác Cá Nhân

Kho lưu trữ và đọc trực tuyến trọn bộ sáng tác cá nhân của **Lãnh Mặc Uyên** (18 tác phẩm truyện dài/truyện ngắn thuộc 4 series & truyện lẻ, cùng 34 bài thơ).

- **Không quảng cáo · Không framework nặng · Đọc mượt trên máy tính & điện thoại.**
- **Giao diện Vintage Giấy cũ** kèm chế độ **Đêm** và **Sáng**, tìm kiếm nhanh tức thì và tùy chỉnh cỡ chữ / font đọc.
- **Tự động build & xuất bản:** GitHub Actions chạy `python scripts/build_site.py` (Python thuần + Pillow) và phát hành tự động lên GitHub Pages mỗi khi có chương/bài thơ mới.

## Cấu trúc thư mục
- `content/stories/` — 18 tác phẩm truyện (`story.json` + các file chương `.md`)
- `content/poems/` — 34 bài thơ (`.md`)
- `content/about.md` — Trang Giới thiệu
- `assets/covers/` — Trọn bộ 22 bìa sách (18 truyện + 4 Series)
- `static/` — CSS, JS và chất liệu đồ họa Vintage
- `scripts/build_site.py` — Trình tạo web tĩnh
- `.github/workflows/deploy.yml` — Tự động deploy GitHub Pages
- `.pages.yml` — Cấu hình đăng bài từ trình duyệt/điện thoại qua Pages CMS
