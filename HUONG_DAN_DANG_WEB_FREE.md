# Hướng dẫn đưa web Lãnh Mặc Uyên lên GitHub Pages (Miễn phí trọn đời)

Toàn bộ web nằm trong thư mục `WEB_LanhMacUyen/` (**219 file nguồn, ~19 MB**), tự động build bằng Python thuần trên GitHub Actions mỗi khi bạn thêm chương hoặc bài thơ mới.

> **Lưu ý quan trọng:** Không nên kéo thả trực tiếp trên trang web GitHub vì web GitHub giới hạn tối đa 100 file/lượt và dễ bỏ sót thư mục ẩn `.github`. Dùng **GitHub Desktop** (miễn phí, bấm chuột, không cần gõ lệnh) là nhanh và chuẩn nhất.

---

## Phần 1 — Đưa web lên mạng lần đầu (~5 phút)

### Bước 1: Tạo tài khoản GitHub & cài GitHub Desktop
1. Tạo/đăng nhập tài khoản tại [github.com](https://github.com).
2. Tải và cài **GitHub Desktop** tại [desktop.github.com](https://desktop.github.com) → mở lên và bấm **Sign in to GitHub.com** để đăng nhập.

### Bước 2: Đẩy thư mục `WEB_LanhMacUyen` lên GitHub (1 click)
1. Trong GitHub Desktop, chọn menu **File → Add Local Repository...**
2. Bấm **Choose...** và chọn đúng thư mục:
   `d:\MY ANTIGRAVITY\03_SANG_TAC_GIAI_TRI\WEB_LanhMacUyen`
3. GitHub Desktop sẽ báo *"This directory does not appear to be a Git repository"* → bấm chữ xanh **create a repository** ngay trong hộp thoại đó:
   * **Name:** `lanh-mac-uyen` *(hoặc đặt đúng `<tên-tài-khoản-github>.github.io` nếu muốn link web gọn không có tên thư mục phía sau)*
   * **Local Path:** giữ nguyên (đảm bảo trỏ vào `WEB_LanhMacUyen`)
   * Bấm **Create Repository**.
4. Bấm nút xanh **Publish repository** ở góc trên bên phải:
   * **Bỏ tích** ô *Keep this code private* (để chế độ **Public** thì GitHub Pages mới miễn phí).
   * Bấm **Publish Repository** → chờ ~15 giây là toàn bộ 219 file (gồm cả `.github/workflows/deploy.yml` và `.pages.yml`, tự động bỏ qua `dist/` và `PROGRESS.md`) lên GitHub gọn gàng.

### Bước 3: Bật GitHub Pages (lấy link web miễn phí)
1. Vào repo vừa tạo trên [github.com](https://github.com).
2. Chọn tab **Settings** → menu bên trái chọn **Pages**.
3. Ở mục **Build and deployment → Source**, đổi từ *Deploy from a branch* sang **GitHub Actions**.
4. Chuyển sang tab **Actions** ở thanh menu trên cùng:
   * Nếu chưa thấy workflow tự chạy, bấm **Deploy to GitHub Pages** ở cột trái → bấm **Run workflow** → **Run workflow**.
   * Chờ ~45–60 giây đến khi hiện dấu tích xanh ✅.
5. Mở link web của bạn:
   * `https://<tên-tài-khoản-github>.github.io/lanh-mac-uyen/`
   *(Hoặc `https://<tên-tài-khoản-github>.github.io/` nếu bạn đặt tên repo theo tên tài khoản).*

---

## Phần 2 — Đăng chương mới & thơ từ điện thoại (Pages CMS — miễn phí)
1. Mở [pagescms.org](https://pagescms.org) → đăng nhập bằng tài khoản GitHub.
2. Chọn repo `lanh-mac-uyen` → Pages CMS tự nhận file `.pages.yml` có sẵn.
3. Bạn có thể thêm/sửa trực tiếp bằng form:
   * **Thơ** (`content/poems/*.md`)
   * **Chương truyện** (`content/stories/<slug>/chapters/*.md`)
   * **Trang Giới thiệu** (`content/about.md`)
4. Bấm **Save** → GitHub Actions tự build lại web sau ~45 giây.

---

## Phần 3 — Cập nhật từ máy tính (khi sửa nhiều hoặc đổi bìa)
1. Sửa/thêm file trong `WEB_LanhMacUyen/` (chương mới, thơ mới, bìa mới trong `assets/covers/`).
2. Bấm đúp **`BUILD_VA_XEM_WEB.bat`** để xem thử trên máy (`http://127.0.0.1:8000/`).
3. Ưng rồi thì mở **GitHub Desktop** → gõ vài chữ mô tả ở góc dưới trái (VD: `Them chuong moi`) → bấm **Commit to main** → bấm **Push origin** → sau ~45 giây web trên mạng tự cập nhật.
