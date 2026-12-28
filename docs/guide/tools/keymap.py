#!/usr/bin/env python3
"""Draw a key map figure (SVG) for a record that is a CBOR map or a JSON
object: its fields have keys, types and bounds, not byte offsets.

Usage: keymap.py figures/src/keymap/NAME.json > figures/NAME.svg

The source file is JSON:
  {"layout": "keymap", "title": "...", "desc": "...", "spec": "document E 3.2",
   "encoding": "deterministic CBOR map", "keywidth": 64,
   "fields": [{"key": 0, "name": "magic", "type": "bytes 4",
               "rule": "gwr 0x02", "kind": "fixed"}, ...]}

kind is one of the kinds of anatomy.py, with the same colors. A field with
"optional": true is drawn with a dashed edge. A field with "group": "text"
starts a labeled group of rows (a nested map).
"""
import json, sys, textwrap
from xml.sax.saxutils import escape

W, X0, ROW = 960, 32, 30
COLS = (("Key", 0, 64), ("Field", 64, 196), ("Type", 260, 170), ("Rule", 430, 466))
KIND = {
    "fixed":  ("#14171e", "#4a5366", "fixed value or reserved"),
    "route":  ("#0b1426", "#5b93f5", "read to forward"),
    "id":     ("#10233f", "#5b93f5", "names an object or a party"),
    "len":    ("#1b1b24", "#8f7fd6", "length, count or time"),
    "check":  ("#1f1414", "#c26b6b", "integrity check (not a proof)"),
    "proof":  ("#2a1f08", "#e0a53a", "proof: provenance"),
    "sealed": ("#0a2418", "#3fbf7f", "sealed: privacy"),
    "data":   ("#101216", "#6b7280", "payload"),
}


def main(path):
    src = json.load(open(path))
    out, y, used = [], 92, []
    kw = src.get("keywidth", 64)      # width of the key column
    d = kw - 64                       # shift of the other columns
    for f in src["fields"]:
        if f.get("group"):
            out.append(f'<text class="grp" x="{X0}" y="{y + 19}">{escape(f["group"])}</text>')
            y += 28
            continue
        k = f.get("kind", "fixed")
        if k not in KIND:
            sys.exit(f"{path}: unknown kind {k}")
        if k not in used:
            used.append(k)
        fill, stroke, _ = KIND[k]
        rule = textwrap.wrap(f.get("rule", ""), 74 - d // 6) or [""]
        h = ROW + 15 * (len(rule) - 1)
        dash = ' stroke-dasharray="5 4"' if f.get("optional") else ""
        out.append(f'<rect x="{X0}" y="{y}" width="{W - 2 * X0}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{dash}/>')
        out.append(f'<path d="M{X0 + kw} {y} v{h} M{X0 + 260 + d} {y} v{h} M{X0 + 430 + d} {y} v{h}" stroke="{stroke}" stroke-width="1" opacity="0.5"/>')
        if kw == 64:
            out.append(f'<text class="k" x="{X0 + 32}" y="{y + 20}" text-anchor="middle">{escape(str(f["key"]))}</text>')
        else:
            out.append(f'<text class="k" x="{X0 + 12}" y="{y + 20}">{escape(str(f["key"]))}</text>')
        out.append(f'<text class="h" x="{X0 + kw + 12}" y="{y + 20}">{escape(f["name"])}</text>')
        out.append(f'<text class="s" x="{X0 + 272 + d}" y="{y + 20}">{escape(f.get("type", ""))}</text>')
        for i, line in enumerate(rule):
            out.append(f'<text class="s" x="{X0 + 442 + d}" y="{y + 20 + 15 * i}">{escape(line)}</text>')
        y += h
    ly, lx, leg = y + 30, X0, []
    for k in used:
        fill, stroke, words = KIND[k]
        if lx + 44 + 7 * len(words) > W - X0:
            lx, ly = X0, ly + 26
        leg.append(f'<rect x="{lx}" y="{ly - 12}" width="16" height="16" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        leg.append(f'<text class="lab" x="{lx + 24}" y="{ly + 1}">{words}</text>')
        lx += 44 + 7 * len(words)
    if any(f.get("optional") for f in src["fields"]):
        leg.append(f'<rect x="{lx}" y="{ly - 12}" width="16" height="16" fill="#000" stroke="#9aa3b5" stroke-width="1.5" stroke-dasharray="4 3"/>')
        leg.append(f'<text class="lab" x="{lx + 24}" y="{ly + 1}">optional</text>')
    H = ly + 28
    head = src["title"] + (f' ({src["spec"]})' if src.get("spec") else "")
    cols = "".join(f'<text class="col" x="{X0 + 12 + (0 if n == "Key" else x + d)}" y="82">{n}</text>'
                   for n, x, _ in COLS)
    print(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d" font-family="Inter, 'Segoe UI', system-ui, -apple-system, sans-serif">
  <title id="t">{escape(head)}</title>
  <desc id="d">{escape(src["desc"])}</desc>
  <style>
    .hd {{ font-size: 17px; font-weight: 650; fill: #eef1f7; }}
    .h {{ font-size: 13.5px; font-weight: 650; fill: #eef1f7; }}
    .k {{ font-size: 13px; font-weight: 650; fill: #eef1f7; font-family: ui-monospace, Menlo, Consolas, monospace; }}
    .s {{ font-size: 11.5px; fill: #b4bccb; }}
    .lab {{ font-size: 12px; fill: #b4bccb; }}
    .col {{ font-size: 11px; fill: #7d8799; }}
    .grp {{ font-size: 12.5px; font-weight: 650; fill: #b4bccb; }}
  </style>
  <rect width="{W}" height="{H}" fill="#000000"/>
  <text class="hd" x="{X0}" y="34">{escape(head)}</text>
  <text class="lab" x="{X0}" y="56">{escape(src.get("encoding", ""))}</text>
  {cols}
  {chr(10).join("  " + o for o in out)}
  {"".join(leg)}
</svg>''')


if __name__ == "__main__":
    main(sys.argv[1])
