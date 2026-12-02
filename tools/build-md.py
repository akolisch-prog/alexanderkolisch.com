#!/usr/bin/env python3
"""Generate Markdown twins of the HTML pages for AI agents.

Run from the repo root after any content change:
    python3 tools/build-md.py

Writes index.md next to each index.html. The edge function
netlify/edge-functions/markdown.ts serves these files when a request
prefers `Accept: text/markdown`; they are also reachable directly.
Requires: beautifulsoup4, markdownify (pip install beautifulsoup4 markdownify).
"""
import datetime
import pathlib
import re

from bs4 import BeautifulSoup
from markdownify import markdownify as to_md

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://alexanderkolisch.com"
PAGES = {
    "index.html": "/",
    "about/index.html": "/about/",
    "impressum/index.html": "/impressum/",
    "datenschutz/index.html": "/datenschutz/",
}
LANG_LABEL = {"de": "Deutsch", "en": "English"}
DROP = ["script", "style", "svg", "picture", "img", "form", "button", "noscript", "iframe"]
DROP_CLASSES = ["hero-ctas", "hs", "gnb-photos", "chev", "ti-logo", "ec-logo", "sl", "hp",
                "cf-success", "ff-note", "pa", "tags-l", "hero-eyebrow", "hero-cta"]


def text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def lang_view(html, lang):
    soup = BeautifulSoup(html, "lxml")
    main = soup.find("main")
    for el in main.select("[data-lang]"):
        if el.get("data-lang") != lang:
            el.decompose()
    for tag in DROP:
        for el in main.find_all(tag):
            el.decompose()
    for cls in DROP_CLASSES:
        for el in main.select("." + cls):
            el.decompose()

    # Timeline stations -> heading, meta line, text
    for d in main.select("details.ti"):
        tc = d.select_one(".tc")
        badges = [text(b) for b in tc.select(".vb")] if tc else []
        for b in (tc.select(".vb") if tc else []):
            b.decompose()
        new = soup.new_tag("div")
        h = soup.new_tag("h3"); h.string = text(tc); new.append(h)
        meta = soup.new_tag("p")
        bits = [text(d.select_one(".tr")), text(d.select_one(".tp"))]
        meta.string = " · ".join(b for b in bits if b)
        new.append(meta)
        if badges:
            p = soup.new_tag("p")
            p.string = ("Form: " if lang == "de" else "Type: ") + ", ".join(badges)
            new.append(p)
        td = d.select_one(".td")
        if td:
            new.append(td)
        d.replace_with(new)

    # FAQ -> question heading + answer
    for d in main.select("details.fq"):
        new = soup.new_tag("div")
        h = soup.new_tag("h3"); h.string = text(d.find("summary")); new.append(h)
        p = d.find("p")
        if p:
            new.append(p)
        d.replace_with(new)

    # Topic tags -> one line
    for t in main.select(".tags"):
        p = soup.new_tag("p")
        p.string = ("Themen: " if lang == "de" else "Topics: ") + ", ".join(text(s) for s in t.select(".tag"))
        t.replace_with(p)

    # Press items -> "Source: [Headline](url)"
    for a in main.select("a.pi"):
        li = soup.new_tag("p")
        src = text(a.select_one(".ps"))
        link = soup.new_tag("a", href=a["href"]); link.string = text(a.select_one(".ph"))
        li.append(f"{src}: "); li.append(link)
        q = a.select_one(".pq")
        if q:
            li.append(f" — {text(q)}")
        a.replace_with(li)

    # Contact form wrapper -> plain contact line
    for w in main.select("#contact-form-wrap"):
        p = soup.new_tag("p")
        p.string = ("Kontaktformular: " if lang == "de" else "Contact form: ") + SITE + "/#kontakt · E-Mail: info@alexanderkolisch.com"
        w.replace_with(p)

    # Absolute links, drop link arrows
    for a in main.find_all("a", href=True):
        href = a["href"]
        if href.startswith("/") or href.startswith("#"):
            a["href"] = SITE + (href if href.startswith("/") else "/" + href)
        if a.string:
            a.string = a.string.replace(" ↗", "")

    md = to_md(str(main), heading_style="ATX", bullets="-", strip=["main", "section", "div", "span"])
    md = md.replace(" ", " ")
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    return md


def build():
    today = datetime.date.today().isoformat()
    for src, path in PAGES.items():
        html = (ROOT / src).read_text(encoding="utf-8")
        title = BeautifulSoup(html, "lxml").title.get_text(strip=True)
        parts = []
        for lang in ["de", "en"]:
            body = lang_view(html, lang)
            if not body.startswith("# "):
                body = f"# {title}\n\n{body}" if lang == "de" else body
            parts.append(f"<!-- {LANG_LABEL[lang]} -->\n\n{body}")
        front = (f"---\ntitle: \"{title}\"\nurl: {SITE}{path}\nlanguage: de, en\n"
                 f"updated: {today}\n---\n\n"
                 "> Markdown version of this page for AI agents. German first, English below. "
                 f"Site index: {SITE}/llms.txt · Full profile: {SITE}/llms-full.txt\n\n")
        out = front + "\n\n---\n\n".join(parts) + "\n"
        dest = ROOT / (src[:-len("index.html")] + "index.md")
        dest.write_text(out, encoding="utf-8")
        print(f"{dest.relative_to(ROOT)}: {len(out)} chars")


if __name__ == "__main__":
    build()
