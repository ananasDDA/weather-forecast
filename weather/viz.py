"""Показ HTML в ноутбуке. Подсветка значений, дерево тегов, карточка погоды."""
import copy
import html as htmllib
import re

from bs4 import BeautifulSoup, Tag
from IPython.display import HTML, display

BOX = ("font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;line-height:1.55;"
       "background:#f6f8fa;color:#1f2328;border:1px solid #d0d7de;border-radius:8px;"
       "padding:12px 14px;margin:6px 0;white-space:pre;overflow-x:auto")
VALUE = "background:#ffe58f;color:#1f2328;border-radius:3px;padding:0 2px"
TIP = "background:#c7f0d2;color:#1f2328;border-radius:3px;padding:0 2px"
UNIT = "color:#0969da"
CLS = "color:#8250df"
TAGC = "color:#cf222e"
NOTE = "color:#1a7f37;font-weight:600"


def clean(tag):
    """Копия тега без иконок и инлайн-стилей, чтобы было видно главное."""
    t = copy.copy(tag)
    for el in t.select(".weather-icon-group, .item-bar, .wind-direction, .tab-image"):
        el.replace_with("…")
    for svg in t.find_all("svg"):
        svg.replace_with(BeautifulSoup("<svg>…</svg>", "html.parser"))
    for el in [t, *t.find_all(True)]:
        el.attrs.pop("style", None)
        el.attrs.pop("reactive", None)
    return t


def _paint(text, texts=()):
    s = htmllib.escape(text, quote=False)
    s = re.sub(r'value="([^"]*)"', lambda m: f'value="<span style="{VALUE}">{m[1]}</span>"', s)
    s = re.sub(r'data-tooltip="([^"]*)"', lambda m: f'data-tooltip="<span style="{TIP}">{m[1]}</span>"', s)
    s = re.sub(r'from-unit="([^"]*)"', lambda m: f'from-unit="<span style="{UNIT}">{m[1]}</span>"', s)
    s = re.sub(r'class="([^"]*)"', lambda m: f'class="<span style="{CLS}">{m[1]}</span>"', s)
    s = re.sub(r"(&lt;/?)([\w-]+)", lambda m: f'{m[1]}<span style="{TAGC}">{m[2]}</span>', s)
    lines = []
    for line in s.split("\n"):
        if line.strip() and line.strip() in [htmllib.escape(t, quote=False) for t in texts]:
            line = line.replace(line.strip(), f'<span style="{VALUE}">{line.strip()}</span>')
        lines.append(line)
    return "\n".join(lines)


def markup(tag, texts=(), title=None):
    """Показать тег с подсветкой. Жёлтым числа и тексты, которые берём, зелёным описания."""
    body = _paint(clean(tag).prettify().strip(), texts)
    head = f'<div style="font-weight:600;margin-top:10px">{htmllib.escape(title)}</div>' if title else ""
    display(HTML(f'{head}<div style="{BOX}">{body}</div>'))


def markups(blocks, columns=2):
    """Несколько тегов сеткой. blocks это список (заголовок, тег, тексты для подсветки)."""
    cells = []
    for title, tag, texts in blocks:
        body = _paint(clean(tag).prettify().strip(), texts)
        cells.append(f'<div><div style="font-weight:600;margin-top:6px">{htmllib.escape(title)}</div>'
                     f'<div style="{BOX};white-space:pre-wrap;word-break:break-word">{body}</div></div>')
    display(HTML(f'<div style="display:grid;grid-template-columns:repeat({columns},minmax(0,1fr));gap:4px 14px">'
                 + "".join(cells) + "</div>"))


def raw(text, limit=700):
    """Сырой кусок страницы одной строкой, как он приходит с сервера."""
    s = htmllib.escape(re.sub(r"\s+", " ", text[:limit]).strip(), quote=False)
    display(HTML(f'<div style="{BOX};white-space:pre-wrap;word-break:break-all">{s} …</div>'))


def tree(tag, used=(), depth=3):
    """Дерево тегов. Строки, из которых берём данные, отмечены."""
    out = []

    def label(t):
        cls = " ".join(t.get("class", []))
        kids = [k for k in t.children if isinstance(k, Tag)]
        name = f'<span style="{TAGC}">{t.name}</span>'
        cl = f' .<span style="{CLS}">{htmllib.escape(cls)}</span>' if cls else ""
        n = f'  <span style="color:#57606a">{len(kids)} эл.</span>' if kids else ""
        mark = ""
        for key, note in used:
            if key in t.get("class", []):
                mark = f'  <span style="{NOTE}">← {htmllib.escape(note)}</span>'
        return name + cl + n + mark, kids

    def walk(t, prefix, d):
        _, kids = label(t)
        for i, k in enumerate(kids):
            last = i == len(kids) - 1
            text, sub = label(k)
            out.append(prefix + ("└── " if last else "├── ") + text)
            row = "widget-row" in k.get("class", [])
            if d < depth and sub and not row:
                walk(k, prefix + ("    " if last else "│   "), d + 1)

    top, _ = label(tag)
    out.append(top)
    walk(tag, "", 1)
    display(HTML(f'<div style="{BOX}">' + "\n".join(out) + "</div>"))


def now_card(now, when):
    """Карточка текущей погоды."""
    display(HTML(
        '<div style="display:inline-block;font-family:system-ui,sans-serif;background:#f6f8fa;color:#1f2328;'
        'border:1px solid #d0d7de;border-radius:12px;padding:14px 20px;margin:6px 0">'
        f'<div style="font-size:12px;color:#57606a">{htmllib.escape(when)}</div>'
        f'<div style="font-size:40px;font-weight:600;line-height:1.1">{now["temp_c"]:+.0f} °C</div>'
        f'<div style="font-size:14px">ощущается как {now["feels_like_c"]:+.0f} °C</div>'
        f'<div style="font-size:14px;color:#57606a">{htmllib.escape(now["description"] or "")}</div></div>'))
