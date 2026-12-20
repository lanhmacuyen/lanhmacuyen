"""Extract WordPress XML, 2026 Markdown stories, poetry, and local covers
into a clean static-site content repository under WEB_LanhMacUyen/.

Pure Python standard library (zero external dependencies).
Safe to re-run (idempotent) to refresh generated content from source archives.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(r"d:\MY ANTIGRAVITY\03_SANG_TAC_GIAI_TRI")
WP_XML = ROOT / "WordPress.2026-12-20.xml"
MD_VAULT = ROOT / "01_KHO_TAC_PHAM_MARKDOWN"
TRUYEN_DIR = ROOT / "KHO_TRUYEN" / "WEB TRUYỆN"

OUT = ROOT / "WEB_LanhMacUyen"
CONTENT_STORIES = OUT / "content" / "stories"
CONTENT_POEMS = OUT / "content" / "poems"
ASSETS_COVERS = OUT / "assets" / "covers"
ASSETS_IMG = OUT / "assets" / "img"
DATA_DIR = OUT / "data"

NS = {
    "wp": "http://wordpress.org/export/1.2/",
    "content": "http://purl.org/rss/1.0/modules/content/",
}

# Clean ASCII slug helper for Vietnamese titles
def slugify(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))
    ascii_text = ascii_text.lower()
    ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return ascii_text or "item"


def normalize_author(raw: str) -> str:
    s = (raw or "").strip()
    if re.search(r"l[ãa]nh\s*m[ặa]c\s*uy[êe]n+", s, re.I):
        return "Lãnh Mặc Uyên"
    return s or "Lãnh Mặc Uyên"


def html_to_markdown(raw_html: str) -> str:
    """Convert WordPress Gutenberg chapter HTML into clean readable Markdown."""
    if not raw_html:
        return ""
    s = raw_html

    # Strip Gutenberg comment markers and QUELL header/footer HTML blocks
    s = re.sub(r"<!--\s*wp:html\s*-->.*?<!--\s*/wp:html\s*-->", "\n", s, flags=re.S | re.I)
    s = re.sub(r"<!--QUELL.*?-->", "", s, flags=re.S | re.I)
    s = re.sub(r"<!--\s*/?wp:[^>]*-->", "", s, flags=re.S | re.I)

    # Remove stray WordPress nav buttons if not wrapped in wp:html
    s = re.sub(r"<a[^>]*>\s*(?:<div[^>]*>.*?</div>|.*?Chap\s*(?:trước|sau).*?)\s*</a>", "", s, flags=re.S | re.I)

    # Headings -> Markdown headings
    def repl_h(m: re.Match) -> str:
        lvl = int(m.group(1))
        inner = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        inner = html.unescape(inner)
        return f"\n\n{'#' * min(max(lvl, 2), 4)} {inner}\n\n" if inner else "\n\n"

    s = re.sub(r"<h([1-6])[^>]*>(.*?)</h\1>", repl_h, s, flags=re.S | re.I)

    # Horizontal rules / dividers
    s = re.sub(r"<hr[^>]*/?>", "\n\n---\n\n", s, flags=re.I)

    # Inline formatting
    s = re.sub(r"<(?:strong|b)[^>]*>(.*?)</(?:strong|b)>", r"**\1**", s, flags=re.S | re.I)
    s = re.sub(r"<(?:em|i)[^>]*>(.*?)</(?:em|i)>", r"*\1*", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)

    # Blockquotes
    def repl_bq(m: re.Match) -> str:
        inner = re.sub(r"</?p[^>]*>", "\n", m.group(1), flags=re.I)
        inner = re.sub(r"<[^>]+>", "", inner)
        inner = html.unescape(inner).strip()
        lines = [f"> {ln.strip()}" for ln in inner.splitlines() if ln.strip()]
        return "\n\n" + "\n".join(lines) + "\n\n"

    s = re.sub(r"<blockquote[^>]*>(.*?)</blockquote>", repl_bq, s, flags=re.S | re.I)

    # Paragraphs & list items
    s = re.sub(r"<li[^>]*>(.*?)</li>", r"\n- \1\n", s, flags=re.S | re.I)
    s = re.sub(r"</p\s*>", "\n\n", s, flags=re.I)
    s = re.sub(r"<p[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)

    # Clean non-breaking spaces, zero-width spaces, excessive blank lines
    s = s.replace("\u00a0", " ").replace("\u200b", "")
    lines = []
    for ln in s.splitlines():
        cleaned = ln.rstrip()
        # Drop stray leftover nav words
        if cleaned.strip() in {"← Chap trước", "Chap sau →", "Chap trước", "Chap sau"}:
            continue
        # Fix empty bold/italic markers
        cleaned = re.sub(r"\*\*\s*\*\*", "", cleaned)
        cleaned = re.sub(r"(?<!\*)\*\s*\*(?!\*)", "", cleaned)
        lines.append(cleaned)

    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def strip_frontmatter_and_obsidian(md_text: str) -> tuple[dict, str]:
    """Remove YAML frontmatter and Obsidian breadcrumb line from local vault MD."""
    meta: dict = {}
    body = md_text.replace("\r\n", "\n").replace("\ufeff", "")
    m = re.match(r"^---\n(.*?)\n---\n?", body, flags=re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.strip().startswith("-"):
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"').strip("'")
        body = body[m.end():]

    # Remove Obsidian backlink callouts
    lines = []
    for ln in body.splitlines():
        if re.match(r"^>\s*⬆️?\s*Thuộc mục:", ln.strip()):
            continue
        lines.append(ln)
    return meta, "\n".join(lines).strip()


def extract_wp_synopsis(raw_html: str) -> tuple[str, str, str]:
    """Return (alt_title, author, synopsis) from WP book intro HTML."""
    plain = re.sub(r"<!--.*?-->", "\n", raw_html or "", flags=re.S)
    plain = re.sub(r"<[^>]+>", "\n", plain)
    plain = html.unescape(plain).replace("\u00a0", " ")
    lines = [ln.strip() for ln in plain.splitlines() if ln.strip()]

    alt = ""
    if "Tên khác:" in lines:
        idx = lines.index("Tên khác:")
        if idx + 1 < len(lines) and lines[idx + 1] != "Tác giả:":
            alt = lines[idx + 1]

    auth = ""
    if "Tác giả:" in lines:
        idx = lines.index("Tác giả:")
        if idx + 1 < len(lines) and lines[idx + 1] != "Thể loại:":
            auth = lines[idx + 1]

    syn = ""
    if "Nội dung" in lines:
        idx = lines.index("Nội dung")
        stop = {
            "Đọc chap đầu", "Password", "Báo lỗi", "OneShot",
            "MỤC LỤC", "PHẦN 1", "PHẦN 2", "Danh sách chap",
        }
        buf = []
        for ln in lines[idx + 1:]:
            if ln in stop or re.match(r"^(Chapter|Chương)\s*\d+", ln, re.I):
                break
            if re.match(r"^\d{1,2}-\d{1,2}-\d{4}$", ln):
                break
            buf.append(ln)
        syn = " ".join(buf).replace("Danh sách chap", "").strip()
    return alt, normalize_author(auth), syn


def copy_cover(src_rel: str | None, dest_stem: str) -> str:
    """Copy a local cover image into assets/covers/<dest_stem>.<ext>, return web path."""
    if not src_rel:
        return ""
    src = TRUYEN_DIR / src_rel
    if not src.exists():
        print(f"  [WARN] Missing cover: {src}", flush=True)
        return ""
    ext = src.suffix.lower()
    dest = ASSETS_COVERS / f"{dest_stem}{ext}"
    shutil.copy2(src, dest)
    return f"assets/covers/{dest.name}"


def count_words(text: str) -> int:
    return len(re.findall(r"\S+", text))


def write_chapter_file(story_dir: Path, idx: int, title: str, content: str, date: str = "") -> dict:
    ch_dir = story_dir / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{idx:02d}.md"
    clean_content = content.strip()
    # Remove duplicate top heading if it repeats the chapter title identically
    lines = clean_content.splitlines()
    if lines and re.match(r"^#{1,4}\s+", lines[0].strip()):
        head_text = re.sub(r"^#{1,4}\s+", "", lines[0].strip()).strip("* ")
        if head_text.lower() == title.lower():
            clean_content = "\n".join(lines[1:]).strip()
        elif not title or re.match(r"^Chapter\s+\d+$", title, re.I):
            # Upgrade generic "Chapter 1" title to the real heading found inside the chapter!
            title = head_text
            clean_content = "\n".join(lines[1:]).strip()

    safe_title = title.replace('"', '\\"')
    front = [
        "---",
        f'number: {idx}',
        f'title: "{safe_title}"',
        f'date: "{date}"',
        "---",
        "",
    ]
    (ch_dir / fname).write_text("\n".join(front) + clean_content + "\n", encoding="utf-8")
    return {
        "number": idx,
        "title": title,
        "file": f"chapters/{fname}",
        "words": count_words(clean_content),
        "date": date,
    }


def split_markdown_by_chapters(body: str) -> list[tuple[str, str]]:
    """Split a single Markdown novel into [(chapter_title, chapter_body), ...]."""
    pattern = re.compile(r"(?m)^(?:##\s*)?(Chương\s+\d+\s*:[^\n]+)$")
    matches = list(pattern.finditer(body))
    if not matches:
        return [("Toàn văn", body.strip())]
    out = []
    for i, m in enumerate(matches):
        ch_title = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        ch_body = body[start:end].strip()
        out.append((ch_title, ch_body))
    return out


# Map exact local cover paths relative to KHO_TRUYEN/WEB TRUYỆN/
COVER_MAP = {
    "mua-ha-thu-71": r"Truyện Ngắn Trước 2025 (đầu tay)\MÙA HẠ THỨ 71\e62f95e39af3a418745ee5454413ebf7.webp",
    "fall-in-love": r"Truyện Ngắn Trước 2025 (đầu tay)\FALL IN LOVE\2a5236b91099501575f45c020e2439d1.jpg",
    "duoi-tan-cay-hoang-hon": r"Truyện Ngắn Trước 2025 (đầu tay)\DƯỚI TÁN CÂY HOÀNG HÔN\61eb8bb0b43df34bc11b39fc53cae7ad.jpg",
    "hau-truyen-duoi-tan-cay-hoang-hon": r"Truyện Ngắn Trước 2025 (đầu tay)\DƯỚI TÁN CÂY HOÀNG HÔN\61eb8bb0b43df34bc11b39fc53cae7ad.jpg",
    "bay-troi-sao": r"Truyện Ngắn Trước 2025 (đầu tay)\BẪY TRỜI SAO\4ace226404c36c7d4b1a59c3e8c7aebd.jpg",
    "hau-truyen-bay-troi-sao": r"Truyện Ngắn Trước 2025 (đầu tay)\BẪY TRỜI SAO\4ace226404c36c7d4b1a59c3e8c7aebd.jpg",
    "dieu-valse-cua-tro-tan": r"Tác Phẩm 2025\Truyện Ngắn 2025\ĐIỆU VALSE CỦA TRO TÀN\1dd759f33dd6eb60bf24676099dc1c91.jpg",
    "noi-gio-thu-dung-lai": r"Tác Phẩm 2025\Truyện Ngắn 2025\NƠI GIÓ THU DỪNG LẠI\9b05139194007fd274ce9a81019e9be7.jpg",
    "ngoai-truyen-noi-gio-thu-dung-lai": r"Tác Phẩm 2025\Truyện Ngắn 2025\NƠI GIÓ THU DỪNG LẠI\9b05139194007fd274ce9a81019e9be7.jpg",
    "vuc-tham-binh-yen": r"Tác Phẩm 2025\Truyện Ngắn 2025\VỰC THẲM BÌNH YÊN\21d71573f437dee28bda5a6086905ea4.jpg",
    "bach-kiem-nguyet-hoa": r"Tác Phẩm 2025\Truyện Dài 2025\BẠCH KIẾM NGUYỆT HOA\33e215c97fd8cf8696c9.jpg",
    "giao-thoa": r"UP TRUYỆN WATTPAD\Serie NƠI GIÓ DỪNG LẠI\GIAO THOA\96036d641e26d1e7997c7f2c69ab47de.jpg",
    "trang-tan-kiem-le": r"UP TRUYỆN WATTPAD\Serie KIẾM VŨ DƯỚI TRĂNG\TRĂNG TÀN KIẾM LỆ\pixai-1927721216735311299-0.webp",
    "bien-nien-phan-xet": r"Tác Phẩm 2025\Truyện Dài 2025\Series BIÊN NIÊN PHÁN XÉT\Bìa 1 BNPX.png",
    "bien-nien-phan-xet-2": r"Tác Phẩm 2025\Truyện Dài 2025\Series BIÊN NIÊN PHÁN XÉT\Bìa 2 BNPX.png",
    "bien-nien-phan-xet-3": r"Tác Phẩm 2025\Truyện Dài 2025\Series BIÊN NIÊN PHÁN XÉT\Bìa 3 BNPX.png",
    "bien-nien-phan-xet-4": r"Tác Phẩm 2025\Truyện Dài 2025\Series BIÊN NIÊN PHÁN XÉT\Bìa 4 BNPX.png",
    "bien-nien-phan-xet-5": r"Tác Phẩm 2025\Truyện Dài 2025\Series BIÊN NIÊN PHÁN XÉT\Bìa 5 BNPX.png",
    "series-bnpx": r"Tác Phẩm 2025\Truyện Dài 2025\Series BIÊN NIÊN PHÁN XÉT\BÌA SERIES.png",
    "phuc-am-im-lang-p1": r"Tác Phẩm 2026\Truyện Dài 2026\Series PHÚC ÂM IM LẶNG\P1.png",
    "phuc-am-im-lang-tien-truyen": r"Tác Phẩm 2026\Truyện Dài 2026\Series PHÚC ÂM IM LẶNG\Tiền.png",
    "series-phuc-am": r"Tác Phẩm 2026\Truyện Dài 2026\Series PHÚC ÂM IM LẶNG\FS.png",
    "noi-canh-thien-su-khep-lai": r"Tác Phẩm 2026\Truyện Ngắn 2026\NƠI CÁNH THIÊN SỨ KHÉP LẠI\Bìa NCTSKL.png",
}

ADULT_SLUGS = {
    "bien-nien-phan-xet",
    "bien-nien-phan-xet-2",
    "bien-nien-phan-xet-3",
    "bien-nien-phan-xet-4",
    "bien-nien-phan-xet-5",
    "trang-tan-kiem-le",
    "giao-thoa",
    "noi-gio-thu-dung-lai",
    "ngoai-truyen-noi-gio-thu-dung-lai",
    "vuc-tham-binh-yen",
    "dieu-valse-cua-tro-tan",
    "bach-kiem-nguyet-hoa",
    "nguy-bien-cua-ke-sa-nga",
    "noi-canh-thien-su-khep-lai",
}

WP_TITLE_TO_SLUG = {
    "MÙA HẠ THỨ 71": "mua-ha-thu-71",
    "BẠCH KIẾM NGUYỆT HOA": "bach-kiem-nguyet-hoa",
    "FALL IN LOVE": "fall-in-love",
    "DƯỚI TÁN CÂY HOÀNG HÔN": "duoi-tan-cay-hoang-hon",
    "BẪY TRỜI SAO": "bay-troi-sao",
    "ĐIỆU VALSE CỦA TRO TÀN": "dieu-valse-cua-tro-tan",
    "NƠI GIÓ THU DỪNG LẠI": "noi-gio-thu-dung-lai",
    "VỰC THẲM BÌNH YÊN": "vuc-tham-binh-yen",
    "GIAO THOA": "giao-thoa",
    "TRĂNG TÀN KIẾM LỆ": "trang-tan-kiem-le",
    "BIÊN NIÊN PHÁN XÉT": "bien-nien-phan-xet",
    "BIÊN NIÊN PHÁN XÉT 2": "bien-nien-phan-xet-2",
    "BIÊN NIÊN PHÁN XÉT 3": "bien-nien-phan-xet-3",
    "BIÊN NIÊN PHÁN XÉT 4": "bien-nien-phan-xet-4",
    "BIÊN NIÊN PHÁN XÉT 5": "bien-nien-phan-xet-5",
    "PHÚC ÂM IM LẶNG - KỶ NGUYÊN CỦA NHỮNG VẾT THƯƠNG": "phuc-am-im-lang-p1",
    "PHÚC ÂM IM LẶNG - Tiền Truyện - SỰ SA NGÃ CỦA VƯỜN ĐỊA ĐÀNG": "phuc-am-im-lang-tien-truyen",
}

SERIES_ASSIGN = {
    "phuc-am-im-lang-tien-truyen": ("phuc-am-im-lang", 0),
    "phuc-am-im-lang-p1": ("phuc-am-im-lang", 1),
    "bien-nien-phan-xet": ("bien-nien-phan-xet", 1),
    "bien-nien-phan-xet-2": ("bien-nien-phan-xet", 2),
    "bien-nien-phan-xet-3": ("bien-nien-phan-xet", 3),
    "bien-nien-phan-xet-4": ("bien-nien-phan-xet", 4),
    "bien-nien-phan-xet-5": ("bien-nien-phan-xet", 5),
    "bach-kiem-nguyet-hoa": ("kiem-vu-duoi-trang", 1),
    "trang-tan-kiem-le": ("kiem-vu-duoi-trang", 2),
    "bay-troi-sao": ("noi-gio-dung-lai", 1),
    "hau-truyen-bay-troi-sao": ("noi-gio-dung-lai", 2),
    "duoi-tan-cay-hoang-hon": ("noi-gio-dung-lai", 3),
    "hau-truyen-duoi-tan-cay-hoang-hon": ("noi-gio-dung-lai", 4),
    "noi-gio-thu-dung-lai": ("noi-gio-dung-lai", 5),
    "ngoai-truyen-noi-gio-thu-dung-lai": ("noi-gio-dung-lai", 6),
    "vuc-tham-binh-yen": ("vu-dieu-trong-vuc-tham", 1),
    "dieu-valse-cua-tro-tan": ("vu-dieu-trong-vuc-tham", 2),
}


def main() -> None:
    print("[1/5] Preparing output directories...", flush=True)
    for d in (CONTENT_STORIES, CONTENT_POEMS, ASSETS_COVERS, ASSETS_IMG, DATA_DIR):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    # Copy site logo/brand mark if present
    logo_src = TRUYEN_DIR / "MAIN PICTURE" / "Irr.png"
    logo_path = ""
    if logo_src.exists():
        shutil.copy2(logo_src, ASSETS_IMG / "logo.png")
        logo_path = "assets/img/logo.png"

    print("[2/5] Parsing WordPress XML export...", flush=True)
    tree = ET.parse(WP_XML)
    ch = tree.getroot().find("channel")

    wp_books: dict[str, dict] = {}
    wp_chapters: dict[str, list[tuple[int, str, str, str]]] = {}
    series_bnpx_syn = ""

    for item in ch.findall("item"):
        if item.findtext("wp:post_type", "", NS) != "post":
            continue
        title = html.unescape((item.findtext("title", "") or "").strip())
        date = (item.findtext("wp:post_date", "", NS) or "")[:10]
        raw_body = item.findtext("content:encoded", "", NS) or ""
        cats = [
            html.unescape(c.text.strip())
            for c in item.findall("category")
            if c.attrib.get("domain") == "category" and c.text
        ]

        if title == "SERIES BIÊN NIÊN PHÁN XÉT":
            _, _, series_bnpx_syn = extract_wp_synopsis(raw_body)
            continue

        # Book intro post
        if title in WP_TITLE_TO_SLUG:
            slug = WP_TITLE_TO_SLUG[title]
            alt, author, syn = extract_wp_synopsis(raw_body)
            status = "Hoàn thành"
            genres = []
            for c in cats:
                if c in ("chapter",):
                    continue
                if c == "Hoàn Thành":
                    status = "Hoàn thành"
                elif c == "Ngưng Cập Nhật":
                    status = "Tạm ngưng"
                elif c == "Đang Cập Nhật":
                    status = "Đang viết"
                else:
                    genres.append(c)
            wp_books[slug] = {
                "slug": slug,
                "title": title,
                "alt_title": alt if alt and alt != title else "",
                "author": author,
                "date": date,
                "year": date[:4] or "2025",
                "status": status,
                "genres": sorted(set(genres)),
                "synopsis": syn,
                "adult": slug in ADULT_SLUGS,
            }
            continue

        # Chapter or OneShot post
        m_ch = re.match(r"^(.*?)\s*\(\s*chapter\s*(\d+)(?:\s*-\s*END)?\s*\)\s*$", title, re.I)
        m_os = re.match(r"^(.*?)\s*\(\s*oneshot\s*\)\s*$", title, re.I)
        if m_ch:
            parent_title = m_ch.group(1).strip()
            ch_num = int(m_ch.group(2))
            slug = WP_TITLE_TO_SLUG.get(parent_title)
            if not slug:
                print(f"  [WARN] Unmatched chapter parent: {title}", flush=True)
                continue
            md_body = html_to_markdown(raw_body)
            wp_chapters.setdefault(slug, []).append((ch_num, f"Chapter {ch_num}", md_body, date))
        elif m_os:
            parent_title = m_os.group(1).strip()
            slug = WP_TITLE_TO_SLUG.get(parent_title)
            if not slug:
                print(f"  [WARN] Unmatched oneshot parent: {title}", flush=True)
                continue
            md_body = html_to_markdown(raw_body)
            wp_chapters.setdefault(slug, []).append((1, parent_title, md_body, date))
        else:
            print(f"  [INFO] Skipped post: {title}", flush=True)

    # Patch empty WP chapters for Phúc Âm Im Lặng - Tiền Truyện from local vault
    tien_md = MD_VAULT / r"Truyện\2026\Truyện Dài\PHÚC ÂM IM LẶNG\Tiền Truyện - SỰ SA NGÃ CỦA VƯỜN ĐỊA ĐÀNG.md"
    if tien_md.exists():
        _, body = strip_frontmatter_and_obsidian(tien_md.read_text(encoding="utf-8"))
        parts = split_markdown_by_chapters(body)
        wp_chapters["phuc-am-im-lang-tien-truyen"] = [
            (i, t, b, "2026-08-04") for i, (t, b) in enumerate(parts, 1)
        ]

    # Fix missing genres on Tiền Truyện (WP only had 'chapter')
    if "phuc-am-im-lang-tien-truyen" in wp_books:
        wp_books["phuc-am-im-lang-tien-truyen"]["genres"] = [
            "Fantasy", "Kinh Dị", "Diệt Thần", "Thần Thoại", "Sử Thi", "Tiểu Thuyết"
        ]
        wp_books["phuc-am-im-lang-tien-truyen"]["status"] = "Hoàn thành"

    print(f"[3/5] Writing {len(wp_books)} WordPress stories + 5 local 2026 stories...", flush=True)
    all_stories_meta = []

    def finalize_story(meta: dict, chapters: list[tuple[int, str, str, str]], featured: bool = False) -> None:
        slug = meta["slug"]
        sdir = CONTENT_STORIES / slug
        sdir.mkdir(parents=True, exist_ok=True)
        cover_web = copy_cover(COVER_MAP.get(slug), slug)
        chapters_sorted = sorted(chapters, key=lambda x: x[0])
        ch_records = []
        total_words = 0
        for num, ctitle, cbody, cdate in chapters_sorted:
            rec = write_chapter_file(sdir, num, ctitle, cbody, cdate)
            ch_records.append(rec)
            total_words += rec["words"]

        series_id, series_order = SERIES_ASSIGN.get(slug, ("", 0))
        format_type = "OneShot" if len(ch_records) == 1 else "Nhiều chương"
        full_meta = {
            **meta,
            "cover": cover_web,
            "format": format_type,
            "series": series_id,
            "series_order": series_order,
            "featured": featured,
            "chapter_count": len(ch_records),
            "word_count": total_words,
            "chapters": ch_records,
        }
        (sdir / "story.json").write_text(
            json.dumps(full_meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        all_stories_meta.append(full_meta)

    for slug, meta in sorted(wp_books.items(), key=lambda x: x[1]["date"], reverse=True):
        chs = wp_chapters.get(slug, [])
        is_featured = slug == "phuc-am-im-lang-p1"
        finalize_story(meta, chs, featured=is_featured)

    # Add 5 local 2026 works
    local_2026_specs = [
        {
            "slug": "nguy-bien-cua-ke-sa-nga",
            "path": r"Truyện\2026\Truyện Dài\NGỤY BIỆN CỦA KẺ SA NGÃ\NGỤY BIỆN CỦA KẺ SA NGÃ.md",
            "title": "NGỤY BIỆN CỦA KẺ SA NGÃ",
            "alt_title": "",
            "author": "Lãnh Mặc Uyên",
            "date": "2026-06-15",
            "status": "Hoàn thành Phần 1",
            "genres": ["Học Đường", "Tâm Lý", "Ngôn Tình", "Tiểu Thuyết"],
            "synopsis": "Cuộc đấu trí đầy toan tính và ranh giới mong manh giữa lý trí và dục vọng — nơi hai kẻ ngụy biện bước vào ván cờ học đường trước khi cánh cửa thế giới người lớn mở ra.",
            "split": True,
        },
        {
            "slug": "noi-canh-thien-su-khep-lai",
            "path": r"Truyện\2026\Truyện Ngắn\NƠI CÁNH THIÊN SỨ KHÉP LẠI\NƠI CÁNH THIÊN SỨ KHÉP LẠI.md",
            "title": "NƠI CÁNH THIÊN SỨ KHÉP LẠI",
            "alt_title": "",
            "author": "Lãnh Mặc Uyên",
            "date": "2026-05-20",
            "status": "Hoàn thành",
            "genres": ["Học Đường", "Tâm Lý", "Ngôn Tình", "Tiểu Thuyết"],
            "synopsis": "Kẻ đứng trong bóng tối và thiên thần ướt sũng bước vào một cuộc đua điểm số, thương tích và những bí mật không thể nói thành lời.",
            "split": True,
        },
        {
            "slug": "hau-truyen-bay-troi-sao",
            "path": r"Truyện\2026\Truyện Ngắn\HẬU TRUYỆN - BẪY TRỜI SAO\HẬU TRUYỆN - BẪY TRỜI SAO.md",
            "title": "Hậu Truyện Bẫy Trời Sao: Dạ Khúc Oải Hương",
            "alt_title": "",
            "author": "Lãnh Mặc Uyên",
            "date": "2026-03-10",
            "status": "Hoàn thành",
            "genres": ["Ngôn Tình", "Ngoại Truyện", "Truyện Ngắn"],
            "synopsis": "Chương hậu truyện khép lại dư âm của Bẫy Trời Sao dưới mùi hương oải hương và bầu trời đêm yên tĩnh.",
            "split": False,
        },
        {
            "slug": "hau-truyen-duoi-tan-cay-hoang-hon",
            "path": r"Truyện\2026\Truyện Ngắn\HẬU TRUYỆN - DƯỚI TÁN CÂY HOÀNG HÔN\HẬU TRUYỆN - DƯỚI TÁN CÂY HOÀNG HÔN.md",
            "title": "Hậu Truyện: Dưới Tán Cây Hoàng Hôn",
            "alt_title": "",
            "author": "Lãnh Mặc Uyên",
            "date": "2026-03-12",
            "status": "Hoàn thành",
            "genres": ["Ngôn Tình", "Ngoại Truyện", "Truyện Ngắn"],
            "synopsis": "Phần hậu truyện tiếp nối những gì còn dang dở dưới tán cây hoàng hôn năm ấy.",
            "split": False,
        },
        {
            "slug": "ngoai-truyen-noi-gio-thu-dung-lai",
            "path": r"Truyện\2026\Truyện Ngắn\NGOẠI TRUYỆN - NƠI GIÓ THU DỪNG LẠI\NGOẠI TRUYỆN - NƠI GIÓ THU DỪNG LẠI.md",
            "title": "Ngoại Truyện Nơi Gió Thu Dừng Lại: Suỵt, Bố Mẹ Đang Ngủ",
            "alt_title": "",
            "author": "Lãnh Mặc Uyên",
            "date": "2026-03-18",
            "status": "Hoàn thành",
            "genres": ["Ngôn Tình", "Ngoại Truyện", "Truyện Ngắn"],
            "synopsis": "Ngoại truyện đặc biệt của Nơi Gió Thu Dừng Lại.",
            "split": False,
        },
    ]

    for spec in local_2026_specs:
        fp = MD_VAULT / spec["path"]
        _, body = strip_frontmatter_and_obsidian(fp.read_text(encoding="utf-8"))
        # Strip leading redundant title lines
        body_lines = body.splitlines()
        while body_lines and (
            not body_lines[0].strip()
            or body_lines[0].strip().startswith("# ")
            or re.match(r"^!\[[^\]]*\]\([^)]*\)\s*$", body_lines[0].strip())
        ):
            body_lines.pop(0)
        clean_body = "\n".join(body_lines).strip()
        # Drop any remaining standalone local-image lines (broken vault-relative paths)
        clean_body = re.sub(r"(?m)^!\[[^\]]*\]\([^)]*\)\s*$\n?", "", clean_body)
        if spec["split"]:
            parts = split_markdown_by_chapters(clean_body)
            chs = [(i, t, b, spec["date"]) for i, (t, b) in enumerate(parts, 1)]
        else:
            chs = [(1, spec["title"], clean_body, spec["date"])]

        meta = {
            "slug": spec["slug"],
            "title": spec["title"],
            "alt_title": spec["alt_title"],
            "author": spec["author"],
            "date": spec["date"],
            "year": spec["date"][:4],
            "status": spec["status"],
            "genres": spec["genres"],
            "synopsis": spec["synopsis"],
            "adult": spec["slug"] in ADULT_SLUGS,
        }
        finalize_story(meta, chs, featured=False)

    # Extract poems
    print("[4/5] Extracting Poetry Vault (Uyên Mặc 2025 + Thơ 2026)...", flush=True)
    poems_count = 0

    def write_poem(title: str, collection: str, year: str, date_note: str, body: str, order: int) -> None:
        nonlocal poems_count
        slug = slugify(f"{year}-{title}")
        # Ensure unique filename if collision
        target = CONTENT_POEMS / f"{slug}.md"
        if target.exists():
            slug = f"{slug}-{order}"
            target = CONTENT_POEMS / f"{slug}.md"
        safe_title = title.replace('"', '\\"')
        safe_col = collection.replace('"', '\\"')
        safe_note = date_note.replace('"', '\\"')
        fm = "\n".join([
            "---",
            f'title: "{safe_title}"',
            f'slug: "{slug}"',
            f'author: "Lãnh Mặc Uyên"',
            f'collection: "{safe_col}"',
            f'year: "{year}"',
            f'date_note: "{safe_note}"',
            f'order: {order}',
            "---",
            "",
        ])
        target.write_text(fm + body.strip() + "\n", encoding="utf-8")
        poems_count += 1

    # 4a. Tập thơ UYÊN MẶC 2025 (deduplicate identical titles)
    um_path = MD_VAULT / r"Thơ\2025\Tập thơ UYÊN MẶC 2025.md"
    _, um_body = strip_frontmatter_and_obsidian(um_path.read_text(encoding="utf-8"))
    parts = re.split(r"(?m)^#\s+", um_body)
    seen_poem_hashes: set[str] = set()
    ngau_hung_idx = 0
    order = 1
    for p in parts[1:]:
        lines = p.splitlines()
        raw_title = lines[0].strip()
        pbody = "\n".join(lines[1:]).replace("\u00a0", " ").replace("\u200b", "").strip()
        if not pbody:
            continue
        norm_hash = re.sub(r"\s+", " ", pbody.lower())
        if norm_hash in seen_poem_hashes:
            continue
        seen_poem_hashes.add(norm_hash)
        if raw_title.lower() == "ngẫu hứng":
            ngau_hung_idx += 1
            raw_title = f"Ngẫu Hứng ({'I' if ngau_hung_idx == 1 else 'II'})"
        write_poem(raw_title, "Tập thơ Uyên Mặc 2025", "2025", "2025", pbody, order)
        order += 1

    # 4b. Thơ 2026 individual files
    tho26_dir = MD_VAULT / r"Thơ\2026"
    for f in sorted(os.listdir(tho26_dir)):
        if not f.endswith(".md") or f in ("Thơ 2026.md", "Tổng hợp mới 21.3.2025.md"):
            continue
        fp = tho26_dir / f
        fmeta, fbody = strip_frontmatter_and_obsidian(fp.read_text(encoding="utf-8"))
        title = fmeta.get("title") or fp.stem
        lines = fbody.replace("\u00a0", " ").replace("\u200b", "").splitlines()
        # Strip leading "# Title"
        if lines and lines[0].strip().startswith("# "):
            lines.pop(0)
        while lines and not lines[0].strip():
            lines.pop(0)
        # Check optional date line like "BẢN NGÃ 28.2.2026" or "CHỜ TRONG TRĂNG 3.3.2026"
        date_note = "2026"
        if lines:
            dm = re.search(r"(\d{1,2}\.\d{1,2}\.\d{4})", lines[0])
            if dm and len(lines[0].strip()) < 55:
                date_note = dm.group(1)
                lines.pop(0)
                while lines and not lines[0].strip():
                    lines.pop(0)
        pbody = "\n".join(lines).strip()
        if not pbody:
            continue
        write_poem(title, "Thơ 2026", "2026", date_note, pbody, order)
        order += 1

    print("[5/5] Writing site.json metadata & series definitions...", flush=True)
    site = {
        "title": "Lãnh Mặc Uyên",
        "subtitle": "Thư viện sáng tác cá nhân — Truyện dài, Truyện ngắn & Thơ",
        "author": "Lãnh Mặc Uyên",
        "brand_mark": "IRCHRM",
        "logo": logo_path,
        "description": "Không gian lưu trữ và đọc trọn bộ sáng tác cá nhân của Lãnh Mặc Uyên (tiền thân Irresistible Charisma / irchrm.wordpress.com). Không quảng cáo, giữ nguyên bản thảo gốc.",
        "legacy_url": "https://irchrm.wordpress.com",
        "copyright": "© Lãnh Mặc Uyên. Toàn bộ tác phẩm thuộc bản quyền tác giả — vui lòng không reup khi chưa được phép.",
        "series": [
            {
                "id": "bien-nien-phan-xet",
                "title": "Biên Niên Phán Xét",
                "alt_title": "The Nemesis Chronicles",
                "status": "Hoàn thành · 5 phần",
                "cover": copy_cover(COVER_MAP["series-bnpx"], "series-bien-nien-phan-xet"),
                "synopsis": series_bnpx_syn or "Vũ trụ trinh thám tâm lý đen tối của Lãnh Mặc Uyên.",
            },
            {
                "id": "phuc-am-im-lang",
                "title": "Phúc Âm Im Lặng",
                "alt_title": "The Silent Gospel",
                "status": "Hoàn thành · Tiền truyện & Phần 1",
                "cover": copy_cover(COVER_MAP["series-phuc-am"], "series-phuc-am-im-lang"),
                "synopsis": "Sử thi thần thoại đen tối về Neverland, nhân tộc sinh ra từ tro tàn Tế Đàn Tận Cùng và cuộc chiến diệt thần.",
            },
            {
                "id": "kiem-vu-duoi-trang",
                "title": "Kiếm Vũ Dưới Trăng",
                "alt_title": "Fantasy & Chiến Đấu",
                "status": "2 tác phẩm",
                "cover": copy_cover(COVER_MAP["trang-tan-kiem-le"], "series-kiem-vu-duoi-trang"),
                "synopsis": "Hai câu chuyện kỳ ảo nơi lưỡi kiếm, phép thuật và bi kịch tâm lý giao thoa dưới ánh trăng tàn.",
            },
            {
                "id": "noi-gio-dung-lai",
                "title": "Nơi Gió Dừng Lại",
                "alt_title": "Tuyển tập Ngôn Tình & Ngoại Truyện",
                "status": "Hoàn thành · 6 phần",
                "cover": copy_cover(COVER_MAP["noi-gio-thu-dung-lai"], "series-noi-gio-dung-lai"),
                "synopsis": "Chùm truyện ngắn, hậu truyện và ngoại truyện mang sắc thái lãng mạn, trầm buồn và hoài niệm.",
            },
            {
                "id": "vu-dieu-trong-vuc-tham",
                "title": "Vũ Điệu Trong Vực Thẳm",
                "alt_title": "Kinh Dị & Tâm Lý",
                "status": "Hoàn thành · 2 OneShot",
                "cover": copy_cover(COVER_MAP["dieu-valse-cua-tro-tan"], "series-vu-dieu-trong-vuc-tham"),
                "synopsis": "Hai bản OneShot pha trộn giữa tình yêu, bóng tối tâm lý và dư âm ám ảnh.",
            },
        ],
    }
    (DATA_DIR / "site.json").write_text(json.dumps(site, ensure_ascii=False, indent=2), encoding="utf-8")

    # Summary verification
    total_chapters = sum(s["chapter_count"] for s in all_stories_meta)
    total_words = sum(s["word_count"] for s in all_stories_meta)
    empty_chs = [
        (s["slug"], c["number"])
        for s in all_stories_meta
        for c in s["chapters"]
        if c["words"] < 50
    ]
    missing_covers = [s["slug"] for s in all_stories_meta if not s["cover"]]
    print("\n=== IMPORT SUMMARY ===", flush=True)
    print(f"  Stories imported : {len(all_stories_meta)}", flush=True)
    print(f"  Total chapters   : {total_chapters}", flush=True)
    print(f"  Total story words: {total_words:,}", flush=True)
    print(f"  Poems imported   : {poems_count}", flush=True)
    print(f"  Covers copied    : {len(list(ASSETS_COVERS.iterdir()))}", flush=True)
    print(f"  Empty chapters   : {len(empty_chs)} {empty_chs}", flush=True)
    print(f"  Missing covers   : {len(missing_covers)} {missing_covers}", flush=True)


if __name__ == "__main__":
    main()
