#!/usr/bin/env python3
"""Draw a packet anatomy figure (SVG) from a field list.

Usage: anatomy.py figures/src/NAME.json > figures/NAME.svg

The source file is JSON:
  {"title": "...", "desc": "...", "spec": "BRC-124",
   "fields": [{"name": "Network magic", "size": 4, "kind": "fixed",
               "note": "0xE3E1F3E8"}, ...]}

size is in bytes; "size": 0 marks a variable-length field, drawn as a
ragged block on a row of its own, with "span" naming its length.
Optional top-level keys: "unit": "bits" draws a bit-level figure (sizes
are then in bits, for a flags byte); "per" sets the units per row
(default 16, or 8 for bits); "base" is the offset of the first field
(default 0), for a figure that shows the tail of a longer header.
A row that follows a variable-length field has no fixed offset; its label
is "+n", the count of fixed bytes since the first variable field. In a
bit-level figure the ruler counts down from the most significant bit.
kind is one of: fixed, route, id, len, check, proof, sealed, data.
Offsets are computed, never typed, so a figure cannot disagree with its
own sizes. "total" (optional) is checked against the sum of fixed sizes.
"""
import json, sys
from xml.sax.saxutils import escape

W, GUT, ROWH = 960, 64, 46
KIND = {
    "fixed":  ("#14171e", "#4a5366", "fixed value or reserved"),
    "route":  ("#0b1426", "#5b93f5", "read to forward"),
    "id":     ("#10233f", "#5b93f5", "names an object or a party"),
    "len":    ("#1b1b24", "#8f7fd6", "length or count"),
    "check":  ("#1f1414", "#c26b6b", "integrity check (not a proof)"),
    "proof":  ("#2a1f08", "#e0a53a", "proof: provenance"),
    "sealed": ("#0a2418", "#3fbf7f", "sealed: privacy"),
    "data":   ("#101216", "#6b7280", "payload"),
}

def main(path):
    src = json.load(open(path))
    fields = src["fields"]
    bits = src.get("unit", "bytes") == "bits"
    PER = src.get("per", 8 if bits else 16)
    if 864 % PER: sys.exit(f"{path}: per must divide 864")
    BYTE = 864 // PER
    U = "b" if bits else "B"
    fixed = sum(f["size"] for f in fields)
    if "total" in src and src["total"] != fixed:
        sys.exit(f"{path}: sizes sum to {fixed}, total says {src['total']}")
    out, y, off, col, used = [], 78, src.get("base", 0), 0, []
    def kind(f):
        k = f.get("kind", "fixed")
        if k not in KIND: sys.exit(f"{path}: unknown kind {k}")
        if k not in used: used.append(k)
        return k
    var_at = [None]
    def rowlabel(yy, o):
        if bits: return
        if var_at[0] is not None: o = f"+{o - var_at[0]}"
        out.append(f'<text class="off" x="{GUT-10}" y="{yy+ROWH/2+4}" text-anchor="end">{o}</text>')
    for f in fields:
        k = kind(f); fill, stroke, _ = KIND[k]
        if f["size"] == 0:
            if col: y += ROWH; col = 0
            x0, x1 = GUT, GUT + PER*BYTE
            d = (f'M{x0} {y} H{x1} V{y+ROWH-6} l-18 6 l-18 -6 ' +
                 ' '.join('l-18 6 l-18 -6' for _ in range(864//36 - 1)) + ' Z')
            out.append(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-dasharray="5 4"/>')
            rowlabel(y, off)
            if var_at[0] is None: var_at[0] = off
            out.append(f'<text class="h" x="{x0+14}" y="{y+20}">{escape(f["name"])}</text>')
            out.append(f'<text class="s" x="{x0+14}" y="{y+36}">{escape(f.get("span","variable"))}'
                       + (f' · {escape(f["note"])}' if f.get("note") else '') + '</text>')
            y += ROWH; continue
        left, first, segs = f["size"], True, []
        while left:
            n = min(left, PER - col)
            segs.append((col, y, n)); left -= n; col += n
            if col == PER: col = 0; y += ROWH
        big = max(segs, key=lambda s: s[2])
        for (c, yy, n) in segs:
            if c == 0: rowlabel(yy, off + sum(s[2] for s in segs[:segs.index((c, yy, n))]))
            out.append(f'<rect x="{GUT+c*BYTE}" y="{yy}" width="{n*BYTE}" height="{ROWH}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        c, yy, n = big
        cx = GUT + c*BYTE + n*BYTE/2
        name, note = f["name"], f.get("note", "")
        size = f'{f["size"]} {U}'
        if n*BYTE >= 150:
            out.append(f'<text class="h" x="{cx}" y="{yy+20}" text-anchor="middle">{escape(name)}</text>')
            out.append(f'<text class="s" x="{cx}" y="{yy+36}" text-anchor="middle">{escape(size + (" · " + note if note and n*BYTE >= 320 else ""))}</text>')
        else:
            out.append(f'<text class="t" x="{cx}" y="{yy+20}" text-anchor="middle">{escape(f.get("short", name))}</text>')
            out.append(f'<text class="s" x="{cx}" y="{yy+36}" text-anchor="middle">{f["size"]}</text>')
        off += f["size"]
    if col: y += ROWH
    # ruler
    ruler = [f'<text class="off" x="{GUT+i*BYTE+BYTE/2}" y="68" text-anchor="middle">{PER-1-i if bits else i}</text>' for i in range(PER)]
    # legend
    ly, lx, leg = y + 30, GUT, []
    for k in used:
        fill, stroke, words = KIND[k]
        leg.append(f'<rect x="{lx}" y="{ly-12}" width="16" height="16" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        leg.append(f'<text class="lab" x="{lx+24}" y="{ly+1}">{words}</text>')
        lx += 44 + 7*len(words)
    H = ly + 28
    head = f'{src["title"]}' + (f' ({src["spec"]})' if src.get("spec") else '')
    print(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d" font-family="Inter, 'Segoe UI', system-ui, -apple-system, sans-serif">
  <title id="t">{escape(head)}</title>
  <desc id="d">{escape(src["desc"])}</desc>
  <style>
    .hd {{ font-size: 17px; font-weight: 650; fill: #eef1f7; }}
    .h {{ font-size: 13.5px; font-weight: 650; fill: #eef1f7; }}
    .t {{ font-size: 11px; font-weight: 650; fill: #eef1f7; }}
    .s {{ font-size: 11.5px; fill: #b4bccb; }}
    .lab {{ font-size: 12px; fill: #b4bccb; }}
    .off {{ font-size: 11px; fill: #7d8799; font-family: ui-monospace, Menlo, Consolas, monospace; }}
  </style>
  <rect width="{W}" height="{H}" fill="#000000"/>
  <text class="hd" x="{GUT}" y="34">{escape(head)}</text>
  <text class="lab" x="{W-32}" y="34" text-anchor="end">one row = {PER} {"bits" if bits else "bytes"} · offsets in {"bits" if bits else "bytes"} · {fixed} {U} fixed</text>
  {''.join(ruler)}
  {chr(10).join("  " + o for o in out)}
  {''.join(leg)}
</svg>''')

if __name__ == "__main__":
    main(sys.argv[1])
