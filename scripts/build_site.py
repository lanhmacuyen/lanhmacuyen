#!/usr/bin/env python3
"""Static site generator for the Lãnh Mặc Uyên literary archive.

Pure Python standard library (Pillow is used only if present, to shrink covers).
Reads  content/ + data/site.json + assets/ + static/   ->   writes dist/

Adding content (no code changes needed):
  * New chapter : drop content/stories/<slug>/chapters/NN.md  (front-matter: number, title, date)
  * New story   : create content/stories/<slug>/story.json + chapters/
  * New poem    : drop content/poems/<slug>.md
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
STATIC = ROOT / "static"
DIST = ROOT / "dist"

FONTS_URL = (
    "https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600"
    "&family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500"
    "&family=Lora:ital,wght@0,400;0,500;1,400&display=swap"
)

ICON_SEARCH = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>'
ICON_BACK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>'
ICON_AA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 18l5-12 5 12M5 14h6"/><path d="M15 18l3.5-8 3.5 8M16.5 15h4"/></svg>'
ICON_THEME = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>'

CJK = re.compile(r"[\u3400-\u9fff]")


# ---------------------------------------------------------------- helpers
def esc(s: object) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def fmt_words(n: int) -> str:
    if n >= 1000:
        return f"{n / 1000:.1f}".replace(".", ",").replace(",0", "") + " nghìn từ"
    return f"{n} từ"


def read_time(words: int) -> str:
    m = max(1, round(words / 220))
    if m >= 60:
        h, mm = divmod(m, 60)
        return f"{h} giờ {mm} phút" if mm else f"{h} giờ"
    return f"{m} phút"


def trunc(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",.;:–-") + "…"


def parse_fm(text: str) -> tuple[dict, str]:
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    meta: dict = {}
    body = text
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.lstrip().startswith("-"):
                k, v = line.split(":", 1)
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]
                meta[k.strip()] = v.replace('\\"', '"')
        body = text[m.end():]
    return meta, body.strip()


BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
ITAL = re.compile(r"(?<![\*\w])\*(?!\s)(.+?)(?<!\s)\*(?![\*\w])")
HR = re.compile(r"^(?:-{3,}|\*{3,}|_{3,}|(?:\*\s+){2,}\*)$")


def inline(t: str) -> str:
    t = esc(t)
    t = BOLD.sub(r"<strong>\1</strong>", t)
    return ITAL.sub(r"<em>\1</em>", t)


def md_to_html(body: str, *, dropcap: bool = False) -> str:
    """Story/prose renderer: every non-blank line is its own paragraph."""
    out: list[str] = []
    quote: list[str] = []
    items: list[str] = []
    did_dropcap = not dropcap

    def flush() -> None:
        nonlocal quote, items
        if quote:
            out.append("<blockquote>" + "".join(f"<p>{inline(q)}</p>" for q in quote) + "</blockquote>")
            quote = []
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            items = []

    for raw in body.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line:
            flush()
            continue
        if HR.match(line):
            flush()
            out.append('<hr class="scene">')
            continue
        h = re.match(r"^(#{1,6})\s+(.+)$", line)
        if h:
            flush()
            lvl = min(max(len(h.group(1)) + 1, 2), 4)
            out.append(f"<h{lvl}>{inline(h.group(2))}</h{lvl}>")
            continue
        if line.startswith(">"):
            quote.append(line.lstrip("> ").strip())
            continue
        li = re.match(r"^[-*]\s+(.+)$", line)
        if li:
            items.append(li.group(1))
            continue
        flush()
        if not did_dropcap:
            did_dropcap = True
            if (
                len(line) >= 60
                and not line.startswith(("*", "_", '"', "“", "‘", "'", "—", "–", "-", "("))
                and re.match(r"^[A-Za-zÀ-ỹ]", line)
            ):
                out.append(f'<p class="has-dropcap">{inline(line)}</p>')
                continue
        out.append(f"<p>{inline(line)}</p>")
    flush()
    return "\n".join(out)


def poem_to_html(body: str) -> str:
    stanzas = re.split(r"\n\s*\n", body.replace("\r\n", "\n").strip())
    out = []
    for st in stanzas:
        lines = [ln.strip() for ln in st.split("\n") if ln.strip()]
        if not lines:
            continue
        cjk = " cjk" if all(CJK.search(ln) for ln in lines) else ""
        lang = ' lang="zh-Hans"' if cjk else ""
        out.append(f'<p class="stanza{cjk}"{lang}>' + "<br>\n".join(inline(ln) for ln in lines) + "</p>")
    return "\n".join(out)


CH_RE = re.compile(r"^(Chương\s+\d+(?:\.\d+)?|Chapter\s+\d+)\s*[:\-–—]\s*(.+)$", re.I)


def split_chapter_title(t: str) -> tuple[str, str]:
    m = CH_RE.match(t.strip())
    return (m.group(1), m.group(2).strip()) if m else ("", t.strip())


# ---------------------------------------------------------------- data
def load_covers() -> dict[str, str]:
    """Optimise covers into dist/assets/covers (WebP). Returns {src_rel: dist_rel}."""
    out_dir = DIST / "assets" / "covers"
    out_dir.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    try:
        from PIL import Image  # type: ignore
    except Exception:  # pragma: no cover
        Image = None
    for src in sorted((ASSETS / "covers").glob("*")):
        if not src.is_file():
            continue
        rel_src = f"assets/covers/{src.name}"
        if Image is not None:
            dst = out_dir / (src.stem + ".webp")
            try:
                with Image.open(src) as im:
                    im = im.convert("RGB")
                    im.thumbnail((640, 960))
                    im.save(dst, "WEBP", quality=82, method=5)
                mapping[rel_src] = f"assets/covers/{dst.name}"
                continue
            except Exception as e:
                print(f"  [WARN] cover optimise failed for {src.name}: {e}", flush=True)
        shutil.copy2(src, out_dir / src.name)
        mapping[rel_src] = rel_src
    return mapping


def load_stories() -> list[dict]:
    stories = []
    for sj in sorted((CONTENT / "stories").glob("*/story.json")):
        meta = json.loads(sj.read_text(encoding="utf-8"))
        chapters = []
        for f in sorted((sj.parent / "chapters").glob("*.md")):
            fm, body = parse_fm(f.read_text(encoding="utf-8"))
            try:
                num = int(fm.get("number") or re.sub(r"\D", "", f.stem) or 0)
            except ValueError:
                num = 0
            words = len(re.findall(r"\S+", body))
            chapters.append({"number": num, "title": fm.get("title") or f"Chương {num}", "date": fm.get("date", ""), "body": body, "words": words})
        chapters.sort(key=lambda c: c["number"])
        if not chapters:
            print(f"  [WARN] {meta.get('slug')} has no chapters, skipped", flush=True)
            continue
        meta["chapters"] = chapters
        meta["chapter_count"] = len(chapters)
        meta["word_count"] = sum(c["words"] for c in chapters)
        meta["format"] = "OneShot" if len(chapters) == 1 else "Nhiều chương"
        meta.setdefault("genres", [])
        meta.setdefault("series", "")
        meta.setdefault("series_order", 0)
        meta.setdefault("adult", False)
        meta.setdefault("cover", "")
        meta.setdefault("alt_title", "")
        meta.setdefault("synopsis", "")
        meta.setdefault("status", "Hoàn thành")
        stories.append(meta)
    return stories


def load_poems() -> list[dict]:
    poems = []
    for f in sorted((CONTENT / "poems").glob("*.md")):
        fm, body = parse_fm(f.read_text(encoding="utf-8"))
        if not body:
            continue
        try:
            order = int(fm.get("order") or 0)
        except ValueError:
            order = 0
        poems.append({
            "title": fm.get("title") or f.stem,
            "slug": fm.get("slug") or f.stem,
            "collection": fm.get("collection", "Thơ"),
            "year": fm.get("year", ""),
            "date_note": fm.get("date_note", ""),
            "order": order,
            "body": body,
        })
    poems.sort(key=lambda p: (-int(p["year"] or 0), p["order"]))
    return poems


# ---------------------------------------------------------------- shell
HEAD_SCRIPT = (
    "<script>(function(){try{var d=document.documentElement,t=localStorage.getItem('lmu:theme:v2');"
    "d.setAttribute('data-theme',['paper','night','light'].indexOf(t)>-1?t:'paper');"
    "if(localStorage.getItem('lmu:rf')==='sans')d.setAttribute('data-rfont','sans');"
    "var s=localStorage.getItem('lmu:rs');if(s)d.style.setProperty('--read-size',parseInt(s,10)+'px');"
    "if(d.getAttribute('data-adult')==='1'&&localStorage.getItem('lmu:18')!=='1')d.setAttribute('data-gate','1')}catch(e){}})()</script>"
)


class Site:
    def __init__(self) -> None:
        self.cfg = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
        self.stories = load_stories()
        self.poems = load_poems()
        self.series = self.cfg.get("series", [])
        self.covers: dict[str, str] = {}
        self.written = 0

    # ---- shared fragments
    def head(self, title: str, desc: str, root: str, adult: bool) -> str:
        t = f"{title} — {self.cfg['title']}" if title else self.cfg["title"]
        return (
            f'<!doctype html>\n<html lang="vi" data-theme="paper"{" data-adult=\"1\"" if adult else ""}>\n<head>\n'
            '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta name="theme-color" content="#DBC39E">\n'
            f"<title>{esc(t)}</title>\n<meta name=\"description\" content=\"{esc(trunc(desc, 160))}\">\n"
            f'<meta property="og:title" content="{esc(t)}">\n<meta property="og:description" content="{esc(trunc(desc, 160))}">\n'
            f'<link rel="icon" href="{root}assets/img/logo.png">\n'
            '<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" href="{FONTS_URL}">\n<link rel="stylesheet" href="{root}assets/css/style.css">\n'
            f"{HEAD_SCRIPT}\n</head>\n"
        )

    def site_header(self, root: str, active: str) -> str:
        nav = [("truyen/", "Truyện", "truyen"), ("series/", "Series", "series"), ("tho/", "Thơ", "tho"), ("gioi-thieu/", "Giới thiệu", "about")]
        links = "".join(
            f'<a href="{root}{h}"{" aria-current=\"page\"" if k == active else ""}>{n}</a>' for h, n, k in nav
        )
        return (
            '<a class="skip" href="#main">Bỏ qua điều hướng</a>\n'
            '<header class="site-head"><div class="wrap">'
            f'<a class="brand" href="{root}">{esc(self.cfg["title"])}</a>'
            f'<nav class="nav" aria-label="Chính">{links}</nav>'
            '<div class="tools">'
            f'<button class="icon-btn icon-only" type="button" data-open-search aria-label="Tìm kiếm">{ICON_SEARCH}</button>'
            f'<button class="icon-btn theme-toggle" id="theme-btn" type="button" aria-label="Đổi nền đọc">{ICON_THEME}<span>Nền: <span class="lbl">Giấy cũ</span></span></button>'
            "</div></div></header>\n"
        )

    def search_overlay(self) -> str:
        return (
            '<div class="search" id="search" hidden role="dialog" aria-modal="true" aria-label="Tìm kiếm">'
            '<div class="search-box"><input id="q" type="search" placeholder="Tìm truyện, thơ, series" autocomplete="off">'
            '<button class="icon-btn" type="button" data-close-search>Đóng</button></div>'
            '<ul class="search-results" id="results"></ul></div>\n'
        )

    def gate(self, root: str) -> str:
        return (
            '<div class="gate" role="dialog" aria-modal="true" aria-labelledby="gate-h"><div class="gate-box">'
            '<h2 id="gate-h">Nội dung dành cho người đủ 18 tuổi</h2>'
            "<p>Tác phẩm này có thể chứa bạo lực, tâm lý nặng hoặc cảnh nhạy cảm. Bạn cần đủ 18 tuổi để tiếp tục đọc.</p>"
            '<div class="btn-row"><button class="btn btn-primary" id="gate-ok" type="button">Tôi đủ 18 tuổi, tiếp tục</button>'
            f'<a class="btn" href="{root}truyen/">Quay lại</a></div></div></div>\n'
        )

    def footer(self) -> str:
        return (
            '<footer class="site-foot"><div class="wrap">'
            f'<p>{esc(self.cfg["copyright"])}</p>'
            f'<p>Bản lưu trữ không quảng cáo. Trang cũ: <a href="{esc(self.cfg["legacy_url"])}" rel="noopener">irchrm.wordpress.com</a></p>'
            "</div></footer>\n"
        )

    def page(self, rel: str, title: str, content: str, *, depth: int, active: str = "", desc: str = "",
             adult: bool = False, page_id: str = "", attrs: str = "", reader: bool = False,
             reader_bar: str = "") -> None:
        root = "../" * depth
        desc = desc or self.cfg["description"]
        parts = [self.head(title, desc, root, adult)]
        parts.append(f'<body data-page="{page_id}" data-root="{root or "./"}"{attrs}>\n')
        if adult:
            parts.append(self.gate(root))
        if reader:
            parts.append(reader_bar)
        else:
            parts.append(self.site_header(root, active))
        parts.append(f'<main id="main">\n{content}\n</main>\n')
        parts.append(self.footer())
        parts.append(self.search_overlay())
        parts.append(f'<script src="{root}assets/js/app.js" defer></script>\n</body>\n</html>\n')
        out = DIST / rel / "index.html" if rel else DIST / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(parts), encoding="utf-8")
        self.written += 1

    # ---- components
    def paper_card(
        self,
        inner: str,
        root: str,
        *,
        variant: str = "panel",
        tape: str = "corners",
        rose: bool = False,
        daisy: bool = False,
    ) -> str:
        """Render a Vintage torn deckle-edge cream paper card with optional kraft tape & botanical accents."""
        tapes = ""
        if tape == "corners":
            tapes = '<span class="tape tape-tl" aria-hidden="true"></span><span class="tape tape-tr" aria-hidden="true"></span>'
        elif tape == "top":
            tapes = '<span class="tape tape-top" aria-hidden="true"></span>'
        elif tape == "left":
            tapes = '<span class="tape tape-tl" aria-hidden="true"></span>'
        botanicals = ""
        if rose:
            botanicals += (
                f'<img class="botanical botanical-rose" src="{root}assets/img/botanical-rose.webp" '
                'alt="" aria-hidden="true" loading="eager" decoding="async">'
            )
        if daisy:
            botanicals += (
                f'<img class="botanical botanical-daisy" src="{root}assets/img/botanical-daisy.webp" '
                'alt="" aria-hidden="true" loading="eager" decoding="async">'
            )
        return (
            f'<div class="paper-card paper-card--{variant}">'
            '<div class="paper-bg" aria-hidden="true"><div class="paper-fill"></div></div>'
            f'{tapes}<div class="paper-inner">{inner}</div>{botanicals}</div>'
        )

    def cover(self, s: dict, root: str, eager: bool = False, vt: bool = False) -> str:
        badge = '<span class="tag-18">18+</span>' if s.get("adult") else ""
        vt_cls = " vt-active-cover" if vt else ""
        c = self.covers.get(s.get("cover") or "")
        if c:
            return (f'<div class="cover{vt_cls}" data-tilt><img src="{root}{c}" alt="Bìa {esc(s["title"])}" width="320" height="480" '
                    f'loading="{"eager" if eager else "lazy"}" decoding="async">{badge}</div>')
        return (f'<div class="cover cover-fallback{vt_cls}" data-tilt><span></span><span class="cf-title">{esc(s["title"])}</span>'
                f'<span class="cf-author">{esc(s.get("author", ""))}</span>{badge}</div>')

    def series_cover(self, sr: dict, root: str) -> str:
        c = self.covers.get(sr.get("cover") or "")
        if c:
            return f'<div class="cover"><img src="{root}{c}" alt="Bìa series {esc(sr["title"])}" width="160" height="240" loading="lazy" decoding="async"></div>'
        return f'<div class="cover cover-fallback"><span></span><span class="cf-title">{esc(sr["title"])}</span><span></span></div>'

    def meta_line(self, s: dict) -> str:
        n = s["chapter_count"]
        shape = "OneShot" if n == 1 else f"{n} chương"
        return f"{shape}, {fmt_words(s['word_count'])}"

    def book_card(self, s: dict, root: str, library: bool = False) -> str:
        attrs = ""
        if library:
            sr = next((x["title"] for x in self.series if x["id"] == s["series"]), "")
            attrs = (
                f' data-title="{esc(s["title"])}" data-search="{esc(s["title"] + " " + s["alt_title"] + " " + " ".join(s["genres"]) + " " + sr)}"'
                f' data-genres="{esc("|".join(s["genres"]))}" data-status="{esc(s["status"])}" data-format="{esc(s["format"])}"'
                f' data-series="{esc(s["series"])}" data-date="{esc(s["date"])}" data-words="{s["word_count"]}"'
            )
        return (
            f'<a class="book" data-reveal href="{root}truyen/{esc(s["slug"])}/"{attrs}>{self.cover(s, root)}'
            f'<h3 class="book-title">{esc(s["title"])}</h3><p class="book-meta">{esc(self.meta_line(s))}</p></a>'
        )

    # ---- pages
    def build_home(self) -> None:
        stories = sorted(self.stories, key=lambda s: s["date"], reverse=True)
        feat = next((s for s in stories if s.get("featured")), stories[0])
        first = feat["chapters"][0]["number"]
        quote = trunc(feat["synopsis"], 300)
        hero_inner = (
            '<div class="hero-grid"><div class="hero-copy">'
            '<p class="hero-note">Tác phẩm nổi bật</p>'
            f'<h1>{esc(feat["title"])}</h1>'
            + (f'<p class="hero-alt">{esc(feat["alt_title"])}</p>' if feat["alt_title"] else "")
            + '<div class="ornament-rule ornament-rule--left" aria-hidden="true"></div>'
            + f'<p class="hero-quote">{esc(quote)}</p>'
            f'<p class="hero-meta">{esc(feat["status"])}, {esc(self.meta_line(feat))}</p>'
            '<div class="btn-row">'
            f'<a class="btn btn-primary" href="truyen/{esc(feat["slug"])}/{first}/" data-resume-slug="{esc(feat["slug"])}">Đọc từ đầu</a>'
            f'<a class="btn" href="truyen/{esc(feat["slug"])}/">Xem mục lục</a></div>'
            f'</div><div class="hero-cover">{self.cover(feat, "", eager=True)}</div></div>'
        )
        hero = f'<section class="hero"><div class="wrap">{self.paper_card(hero_inner, "", variant="hero", tape="corners", rose=True, daisy=True)}</div></section>'
        series_rows = []
        for sr in self.series:
            works = [s for s in self.stories if s["series"] == sr["id"]]
            series_rows.append(
                f'<li data-reveal><a class="row row-series" href="series/{esc(sr["id"])}/">{self.series_cover(sr, "")}'
                f'<div><h3 class="row-title">{esc(sr["title"])}</h3><p class="row-sub">{esc(sr.get("alt_title", ""))}</p></div>'
                f'<div class="row-aside">{len(works)} tác phẩm<br>{esc(sr.get("status", ""))}</div></a></li>'
            )
        series_sec = (
            '<section class="section" data-reveal><div class="wrap">'
            + self.paper_card(
                '<div class="section-head"><h2>Series</h2><a href="series/">Xem tất cả</a></div>'
                f'<ul class="rows">{"".join(series_rows)}</ul>',
                "",
                variant="panel",
                tape="none",
            )
            + "</div></section>"
        )
        latest = "".join(self.book_card(s, "") for s in stories[:6])
        latest_sec = (
            '<section class="section" data-reveal><div class="wrap">'
            + self.paper_card(
                '<div class="section-head"><h2>Mới đăng</h2><a href="truyen/">Kho truyện</a></div>'
                f'<div class="shelf">{latest}</div>',
                "",
                variant="panel",
                tape="none",
            )
            + "</div></section>"
        )
        # poem teaser
        poem = None
        want = self.cfg.get("featured_poem")
        if want:
            poem = next((p for p in self.poems if p["slug"] == want), None)
        if not poem:
            for p in self.poems:
                st = re.split(r"\n\s*\n", p["body"].strip())[0].split("\n")
                if not CJK.search(p["body"]) and 4 <= len(st) <= 6:
                    poem = p
                    break
        poem = poem or (self.poems[0] if self.poems else None)
        poem_sec = ""
        if poem:
            first_st = re.split(r"\n\s*\n", poem["body"].strip())[0].strip().split("\n")
            teaser = "<br>\n".join(inline(ln.strip()) for ln in first_st if ln.strip())
            rows = "".join(
                f'<li data-reveal><a class="row row-poem" href="tho/{esc(p["slug"])}/"><h3 class="row-title">{esc(p["title"])}</h3>'
                f'<span class="row-aside">{esc(p["date_note"])}</span></a></li>'
                for p in self.poems[:7]
            )
            poem_inner = (
                '<div class="section-head"><h2>Thơ</h2><a href="tho/">Tất cả thơ</a></div>'
                '<div class="poem-split"><figure class="poem-teaser">'
                '<span class="tape tape-top" aria-hidden="true"></span>'
                f'<p>{teaser}</p><figcaption><cite><a href="tho/{esc(poem["slug"])}/">{esc(poem["title"])}</a></cite></figcaption></figure>'
                f'<ul class="rows">{rows}</ul></div>'
            )
            poem_sec = (
                '<section class="section" data-reveal><div class="wrap">'
                + self.paper_card(poem_inner, "", variant="panel", tape="none")
                + "</div></section>"
            )
        self.page("", "", hero + series_sec + latest_sec + poem_sec, depth=0, page_id="home",
                  desc=self.cfg["description"])

    def build_library(self) -> None:
        stories = sorted(self.stories, key=lambda s: s["date"], reverse=True)
        counts: dict[str, int] = {}
        for s in stories:
            for g in s["genres"]:
                counts[g] = counts.get(g, 0) + 1
        genres = [g for g, c in sorted(counts.items(), key=lambda x: (-x[1], x[0])) if c >= 2]
        chips = '<button class="chip" type="button" data-genre="" aria-pressed="true">Tất cả</button>' + "".join(
            f'<button class="chip" type="button" data-genre="{esc(g)}" aria-pressed="false">{esc(g)}</button>' for g in genres
        )

        def opts(values: list[str], label: str) -> str:
            return f'<option value="">{label}</option>' + "".join(f'<option value="{esc(v)}">{esc(v)}</option>' for v in values)

        statuses = sorted({s["status"] for s in stories})
        formats = sorted({s["format"] for s in stories})
        series_opts = '<option value="">Mọi series</option>' + "".join(
            f'<option value="{esc(x["id"])}">{esc(x["title"])}</option>' for x in self.series)
        head_card = self.paper_card(
            '<div class="page-head"><h1>Kho truyện</h1>'
            f'<p>{len(stories)} tác phẩm, từ truyện ngắn đến tiểu thuyết nhiều phần. Lọc theo thể loại hoặc tình trạng, hoặc tìm theo tên.</p></div>',
            "../",
            variant="head",
            tape="corners",
            rose=True,
        )
        body_panel = self.paper_card(
            '<div class="filters"><div class="filter-top">'
            '<label class="sr-only" for="f-q">Tìm theo tên</label><input class="field" id="f-q" type="search" placeholder="Tìm theo tên truyện" autocomplete="off">'
            f'<label class="sr-only" for="f-series">Series</label><select class="field" id="f-series">{series_opts}</select>'
            f'<label class="sr-only" for="f-status">Tình trạng</label><select class="field" id="f-status">{opts(statuses, "Mọi tình trạng")}</select>'
            f'<label class="sr-only" for="f-format">Hình thức</label><select class="field" id="f-format">{opts(formats, "Mọi hình thức")}</select>'
            '<label class="sr-only" for="f-sort">Sắp xếp</label><select class="field" id="f-sort">'
            '<option value="new">Mới nhất</option><option value="old">Cũ nhất</option><option value="az">Tên A đến Z</option><option value="long">Dài nhất</option></select>'
            f'</div><div class="chips" role="group" aria-label="Thể loại">{chips}</div></div>'
            '<p class="result-count num" id="count"></p>'
            f'<div class="shelf" id="shelf">{"".join(self.book_card(s, "../", library=True) for s in stories)}</div>'
            '<p class="empty" id="empty" hidden>Không có tác phẩm khớp bộ lọc.</p>',
            "../",
            variant="panel",
            tape="none",
        )
        content = f'<div class="wrap page-stack">{head_card}{body_panel}</div>'
        self.page("truyen", "Kho truyện", content, depth=1, active="truyen", page_id="library",
                  desc="Toàn bộ truyện dài, truyện ngắn và ngoại truyện của Lãnh Mặc Uyên.")

    def build_story(self, s: dict) -> None:
        root = "../../"
        slug = s["slug"]
        first = s["chapters"][0]["number"]
        sr = next((x for x in self.series if x["id"] == s["series"]), None)
        byline = f'Tác giả {esc(s["author"])}'
        if sr:
            byline += f', thuộc series <a href="{root}series/{esc(sr["id"])}/">{esc(sr["title"])}</a>'
        facts = (
            f'<div><dt>Tình trạng</dt><dd>{esc(s["status"])}</dd></div>'
            f'<div><dt>Hình thức</dt><dd>{"OneShot" if s["chapter_count"] == 1 else str(s["chapter_count"]) + " chương"}</dd></div>'
            f'<div><dt>Độ dài</dt><dd class="num">{esc(fmt_words(s["word_count"]))}</dd></div>'
            f'<div><dt>Thời gian đọc</dt><dd class="num">khoảng {esc(read_time(s["word_count"]))}</dd></div>'
            f'<div><dt>Năm</dt><dd class="num">{esc(s["year"])}</dd></div>'
        )
        genres = "".join(f"<li>{esc(g)}</li>" for g in s["genres"])
        rows = []
        for c in s["chapters"]:
            label, name = split_chapter_title(c["title"])
            lbl = f'<span class="lbl">{esc(label)}</span>' if label else ""
            rows.append(
                f'<li data-reveal><a class="row row-ch" data-ch="{c["number"]}" href="{c["number"]}/"><h3 class="row-title">{lbl}{esc(name)}</h3>'
                f'<span class="row-aside num">{esc(fmt_words(c["words"]))}</span></a></li>'
            )
        related = ""
        if sr:
            others = sorted([x for x in self.stories if x["series"] == sr["id"] and x["slug"] != slug], key=lambda x: x["series_order"])
            if others:
                related = (
                    '<section class="related" data-reveal>'
                    + self.paper_card(
                        f'<div class="section-head"><h2>Cùng series {esc(sr["title"])}</h2></div>'
                        f'<div class="shelf">{"".join(self.book_card(o, root) for o in others)}</div>',
                        root,
                        variant="panel",
                        tape="none",
                    )
                    + "</section>"
                )
        story_inner = (
            '<article class="story"><div class="story-cover">' + self.cover(s, root, eager=True, vt=True) + "</div><div>"
            f'<h1>{esc(s["title"])}</h1>'
            + (f'<p class="alt">{esc(s["alt_title"])}</p>' if s["alt_title"] else "")
            + f'<p class="byline">{byline}</p><dl class="facts">{facts}</dl>'
            + (f'<p class="synopsis">{esc(s["synopsis"])}</p>' if s["synopsis"] else "")
            + (f'<ul class="genres">{genres}</ul>' if genres else "")
            + '<div class="btn-row">'
            f'<a class="btn btn-primary" href="{first}/" data-resume-slug="{esc(slug)}">Đọc từ đầu</a></div>'
            + '<div class="ornament-rule" aria-hidden="true"></div>'
            + '<div class="toc-head section-head"><h2>Mục lục</h2></div>'
            f'<ul class="rows">{"".join(rows)}</ul></div></article>'
        )
        content = f'<div class="wrap page-stack">{self.paper_card(story_inner, root, variant="folio", tape="left")}{related}</div>'
        self.page(f"truyen/{slug}", s["title"], content, depth=2, active="truyen", page_id="story",
                  desc=s["synopsis"], adult=s["adult"], attrs=f' data-slug="{esc(slug)}"')

    def build_chapters(self, s: dict) -> None:
        root = "../../../"
        slug = s["slug"]
        chs = s["chapters"]
        for i, c in enumerate(chs):
            label, name = split_chapter_title(c["title"])
            if c["title"].strip().lower() == s["title"].strip().lower():
                label, name = "", s["title"]
            prev_c = chs[i - 1] if i > 0 else None
            next_c = chs[i + 1] if i + 1 < len(chs) else None
            prev_a = (f'<a class="btn prev" href="../{prev_c["number"]}/">Chương trước</a>' if prev_c
                      else '<a class="btn prev" aria-disabled="true" href="#">Chương trước</a>')
            next_a = (f'<a class="btn btn-primary next" href="../{next_c["number"]}/">Chương sau</a>' if next_c
                      else '<a class="btn next" aria-disabled="true" href="#">Chương sau</a>')
            bar = (
                '<div class="progress" id="progress"></div>'
                '<header class="rbar" id="rbar"><div class="wrap">'
                f'<a class="rbar-back" href="{root}truyen/{esc(slug)}/">{ICON_BACK}<span>{esc(s["title"])}</span></a>'
                f'<button class="icon-btn" id="rset" type="button" aria-expanded="false" aria-controls="rpanel">{ICON_AA}<span>Hiển thị</span></button>'
                "</div></header>"
                '<div class="rpanel" id="rpanel" hidden>'
                '<h2>Nền đọc</h2><div class="seg">'
                '<button type="button" data-theme-set="paper" aria-pressed="true">Giấy cũ</button>'
                '<button type="button" data-theme-set="night" aria-pressed="false">Đêm</button>'
                '<button type="button" data-theme-set="light" aria-pressed="false">Sáng</button></div>'
                '<h2>Cỡ chữ</h2><div class="seg">'
                '<button type="button" id="size-down" aria-label="Giảm cỡ chữ">A−</button>'
                '<button type="button" disabled aria-live="polite"><span id="size-out" class="num">19</span> px</button>'
                '<button type="button" id="size-up" aria-label="Tăng cỡ chữ">A+</button></div>'
                '<h2>Kiểu chữ</h2><div class="seg">'
                '<button type="button" data-font-set="serif" aria-pressed="true">Có chân</button>'
                '<button type="button" data-font-set="sans" aria-pressed="false">Không chân</button></div></div>\n'
            )
            head = (
                '<header class="ch-head">'
                + (f'<p class="ch-label">{esc(label)}</p>' if label else "")
                + f'<h1>{esc(name)}</h1>'
                f'<p class="ch-meta num">{esc(fmt_words(c["words"]))}, khoảng {esc(read_time(c["words"]))}</p>'
                '<div class="ornament-rule" aria-hidden="true"></div></header>'
            )
            end_note = ""
            if not next_c:
                end_note = f'<p class="end-note">Hết {"truyện" if len(chs) > 1 else "tác phẩm"}. <a href="{root}truyen/{esc(slug)}/">Về trang truyện</a></p>'
            content = (
                f'<article class="reader"><div class="reader-sheet">{head}<div class="prose">{md_to_html(c["body"], dropcap=True)}</div>'
                f'<nav class="ch-nav" aria-label="Chuyển chương">{prev_a}<a class="btn mid" href="{root}truyen/{esc(slug)}/">Mục lục</a>{next_a}</nav>'
                f"{end_note}</div></article>"
            )
            attrs = (f' data-slug="{esc(slug)}" data-n="{c["number"]}" data-story-title="{esc(s["title"])}"')
            self.page(f"truyen/{slug}/{c['number']}", f'{name} — {s["title"]}', content, depth=3, active="truyen",
                      page_id="chapter", desc=trunc(re.sub(r"[#*>_]", "", c["body"]), 160),
                      adult=s["adult"], attrs=attrs, reader=True, reader_bar=bar)

    def build_series(self) -> None:
        rows = []
        for sr in self.series:
            works = [s for s in self.stories if s["series"] == sr["id"]]
            rows.append(
                f'<li data-reveal><a class="row row-series" href="{esc(sr["id"])}/">{self.series_cover(sr, "../")}'
                f'<div><h3 class="row-title">{esc(sr["title"])}</h3><p class="row-sub">{esc(sr.get("alt_title", ""))}</p>'
                f'<p class="row-sub">{esc(trunc(sr.get("synopsis", ""), 140))}</p></div>'
                f'<div class="row-aside">{len(works)} tác phẩm<br>{esc(sr.get("status", ""))}</div></a></li>'
            )
        head_card = self.paper_card(
            '<div class="page-head"><h1>Series</h1>'
            '<p>Các bộ truyện cùng một thế giới, đọc theo thứ tự.</p></div>',
            "../",
            variant="head",
            tape="corners",
            daisy=True,
        )
        list_panel = self.paper_card(f'<ul class="rows">{"".join(rows)}</ul>', "../", variant="panel", tape="none")
        content = f'<div class="wrap page-stack">{head_card}{list_panel}</div>'
        self.page("series", "Series", content, depth=1, active="series", page_id="series")
        for sr in self.series:
            works = sorted([s for s in self.stories if s["series"] == sr["id"]], key=lambda x: x["series_order"])
            wrows = "".join(
                f'<li data-reveal><a class="row row-series" href="../../truyen/{esc(w["slug"])}/">{self.cover(w, "../../")}'
                f'<div><h3 class="row-title">{esc(w["title"])}</h3><p class="row-sub">{esc(w["status"])}, {esc(self.meta_line(w))}</p>'
                f'<p class="row-sub">{esc(trunc(w["synopsis"], 150))}</p></div>'
                f'<div class="row-aside num">{esc(w["year"])}</div></a></li>'
                for w in works
            )
            sr_head = self.paper_card(
                '<div class="page-head">'
                f'<h1>{esc(sr["title"])}</h1>'
                + (f'<p class="alt">{esc(sr["alt_title"])}</p>' if sr.get("alt_title") else "")
                + f'<p>{esc(sr.get("synopsis", ""))}</p></div>',
                "../../",
                variant="head",
                tape="corners",
                daisy=True,
            )
            sr_panel = self.paper_card(f'<ul class="rows">{wrows}</ul>', "../../", variant="panel", tape="none")
            c2 = f'<div class="wrap page-stack">{sr_head}{sr_panel}</div>'
            self.page(f"series/{sr['id']}", sr["title"], c2, depth=2, active="series", page_id="series",
                      desc=sr.get("synopsis", ""))

    def build_poems(self) -> None:
        groups: dict[str, list[dict]] = {}
        for p in self.poems:
            groups.setdefault(p["collection"], []).append(p)
        sec = []
        for col, items in groups.items():
            rows = "".join(
                f'<li data-reveal><a class="row row-poem" href="{esc(p["slug"])}/"><h3 class="row-title">{esc(p["title"])}</h3>'
                f'<span class="row-aside num">{esc(p["date_note"])}</span></a></li>' for p in items)
            sec.append(
                self.paper_card(
                    f'<h2 class="coll-title">{esc(col)}</h2><p class="coll-sub num">{len(items)} bài</p><ul class="rows">{rows}</ul>',
                    "../",
                    variant="panel",
                    tape="none",
                )
            )
        head_card = self.paper_card(
            '<div class="page-head"><h1>Thơ</h1>'
            f'<p>{len(self.poems)} bài thơ, giữ nguyên cách ngắt dòng của tác giả.</p></div>',
            "../",
            variant="head",
            tape="corners",
            daisy=True,
        )
        content = f'<div class="wrap page-stack">{head_card}{"".join(sec)}</div>'
        self.page("tho", "Thơ", content, depth=1, active="tho", page_id="poems")
        for i, p in enumerate(self.poems):
            prev_p = self.poems[i - 1] if i > 0 else None
            next_p = self.poems[i + 1] if i + 1 < len(self.poems) else None
            sub = p["collection"]
            if re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}$", p["date_note"]):
                sub += f", viết ngày {p['date_note']}"
            nav = ""
            if prev_p:
                nav += f'<a class="prev" href="../{esc(prev_p["slug"])}/"><span>Bài trước</span><span class="t">{esc(prev_p["title"])}</span></a>'
            if next_p:
                nav += f'<a class="next" href="../{esc(next_p["slug"])}/"><span>Bài sau</span><span class="t">{esc(next_p["title"])}</span></a>'
            poem_card = self.paper_card(
                f'<header class="poem-head"><h1>{esc(p["title"])}</h1><p>{esc(sub)}</p>'
                '<div class="ornament-rule" aria-hidden="true"></div></header>'
                f'<div class="poem">{poem_to_html(p["body"])}</div>',
                "../../",
                variant="poem",
                tape="corners",
                rose=True,
                daisy=True,
            )
            content = (
                f'<article class="poem-page">{poem_card}</article>'
                f'<nav class="poem-nav" aria-label="Chuyển bài">{nav}</nav>'
            )
            self.page(f"tho/{p['slug']}", p["title"], content, depth=2, active="tho", page_id="poem",
                      desc=trunc(p["body"].replace("\n", " "), 140))

    def build_about(self) -> None:
        f = CONTENT / "about.md"
        fm, body = parse_fm(f.read_text(encoding="utf-8")) if f.exists() else ({}, "")
        title = fm.get("title", "Giới thiệu")
        letter = self.paper_card(
            f'<div class="page-head"><h1>{esc(title)}</h1>'
            '<div class="ornament-rule ornament-rule--left" aria-hidden="true"></div></div>'
            f'<div class="plain"><div class="prose">{md_to_html(body)}</div></div>',
            "../",
            variant="letter",
            tape="corners",
            rose=True,
            daisy=True,
        )
        content = f'<div class="wrap page-stack">{letter}</div>'
        self.page("gioi-thieu", title, content, depth=1, active="about", page_id="about")

    def build_search(self) -> None:
        idx = []
        for s in self.stories:
            idx.append({"t": s["title"], "a": s["alt_title"], "u": f"truyen/{s['slug']}/", "k": "Truyện", "s": " ".join(s["genres"])})
        for sr in self.series:
            idx.append({"t": sr["title"], "a": sr.get("alt_title", ""), "u": f"series/{sr['id']}/", "k": "Series", "s": ""})
        for p in self.poems:
            idx.append({"t": p["title"], "a": "", "u": f"tho/{p['slug']}/", "k": "Thơ", "s": p["collection"]})
        (DIST / "assets" / "search.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def build(self) -> None:
        if DIST.exists():
            shutil.rmtree(DIST)
        DIST.mkdir(parents=True)
        print("[1/4] Copying static assets and optimising covers...", flush=True)
        shutil.copytree(STATIC / "css", DIST / "assets" / "css")
        shutil.copytree(STATIC / "js", DIST / "assets" / "js")
        (DIST / "assets" / "img").mkdir(parents=True, exist_ok=True)
        for img_dir in (STATIC / "img", ASSETS / "img"):
            if img_dir.exists():
                for src_img in sorted(img_dir.glob("*")):
                    if src_img.is_file():
                        shutil.copy2(src_img, DIST / "assets" / "img" / src_img.name)
        self.covers = load_covers()
        (DIST / ".nojekyll").write_text("", encoding="utf-8")
        print("[2/4] Rendering home, library, series, poems, about...", flush=True)
        self.build_home()
        self.build_library()
        self.build_series()
        self.build_poems()
        self.build_about()
        print(f"[3/4] Rendering {len(self.stories)} stories and their chapters...", flush=True)
        for n, s in enumerate(self.stories, 1):
            self.build_story(s)
            self.build_chapters(s)
            print(f"  [{n}/{len(self.stories)} - {n * 100 // len(self.stories)}%] {s['slug']} ({s['chapter_count']} ch)", flush=True)
        print("[4/4] Writing search index...", flush=True)
        self.build_search()
        cover_mb = sum(f.stat().st_size for f in (DIST / "assets" / "covers").glob("*")) / 1048576
        print(f"\nDONE: {self.written} pages | {len(self.stories)} stories | {len(self.poems)} poems | covers {cover_mb:.1f} MB -> {DIST}", flush=True)


if __name__ == "__main__":
    Site().build()
