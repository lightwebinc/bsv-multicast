#!/usr/bin/env python3
"""Shared helper for the guide's hand-written figures.

A figure script imports this module, builds a Fig and saves it:

    from svg import Fig
    f = Fig(360, "A frame is lost and repaired",
            "A proxy sends three frames; one is lost and asked for again.")
    f.heading("A frame is lost and repaired")
    f.box("node", 40, 70, 180, 64, "Ingress proxy", ["stamps each frame"])
    f.box("proof", 300, 70, 180, 64, "Block header", ["proof of work"])
    f.arrow("line", 220, 102, 300, 102)
    f.save("figures/fig-NN-name.svg")

Every class of docs/guide/README.md is in STYLE, so that all figures share
one look. Text is styled through classes only. Run this file to draw a
sample of every class (python3 svg.py out.svg), then render it and look:
rsvg-convert out.svg -o out.png.
"""
import sys
from xml.sax.saxutils import escape

WIDTH = 960
FONT = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"

# class -> CSS. Boxes, then text, then lines.
STYLE = {
    "box":   "fill: #14171e; stroke: #4a5366; stroke-width: 1.5;",
    "node":  "fill: #0b1426; stroke: #5b93f5; stroke-width: 1.5;",
    "key":   "fill: #2f6fde;",
    "proof": "fill: #2a1f08; stroke: #e0a53a; stroke-width: 1.5;",
    "seal":  "fill: #0a2418; stroke: #3fbf7f; stroke-width: 1.5;",
    "bad":   "fill: #1f1414; stroke: #c26b6b; stroke-width: 1.5;",
    "zone":  "fill: none; stroke: #4a5366; stroke-width: 1.2; stroke-dasharray: 5 4;",
    "ring":  "fill: none; stroke: #5b93f5; stroke-width: 1.5;",
    "hd":    "font-size: 17px; font-weight: 650; fill: #eef1f7;",
    "h":     "font-size: 15px; font-weight: 650; fill: #eef1f7;",
    "w":     "font-size: 15px; font-weight: 650; fill: #ffffff;",
    "s":     "font-size: 12.5px; fill: #b4bccb;",
    "ws":    "font-size: 12.5px; fill: #ffffff;",
    "lab":   "font-size: 12px; fill: #b4bccb;",
    "mono":  "font-size: 12px; fill: #eef1f7; font-family: ui-monospace, Menlo, Consolas, monospace;",
    "pl":    "font-size: 12px; fill: #e0a53a;",
    "gl":    "font-size: 12px; fill: #3fbf7f;",
    "rl":    "font-size: 12px; fill: #c26b6b;",
    "bl":    "font-size: 12px; fill: #5b93f5;",
    "line":  "stroke: #9aa3b5; stroke-width: 1.6; fill: none;",
    "plane": "stroke: #5b93f5; stroke-width: 2.4; fill: none;",
    "pline": "stroke: #e0a53a; stroke-width: 1.6; fill: none;",
    "gline": "stroke: #3fbf7f; stroke-width: 1.6; fill: none;",
    "rline": "stroke: #c26b6b; stroke-width: 1.6; fill: none; stroke-dasharray: 5 4;",
    "dash":  "stroke: #4a5366; stroke-width: 1.2; fill: none; stroke-dasharray: 5 4;",
}
# A label that must stay readable where a line crosses it: the label class
# plus "k" (labk, plk, glk, rlk, blk) draws a black outline behind the text.
for _c in ("lab", "pl", "gl", "rl", "bl"):
    STYLE[_c + "k"] = STYLE[_c] + " paint-order: stroke; stroke: #000000; stroke-width: 5px;"

# line class -> arrowhead marker id and color
MARK = {"line": ("a", "#9aa3b5"), "plane": ("b", "#5b93f5"), "pline": ("p", "#e0a53a"),
        "gline": ("g", "#3fbf7f"), "rline": ("r", "#c26b6b"), "dash": ("d", "#4a5366")}
# Box text metrics: heading baseline, first line baseline, line pitch.
HEAD_Y, LINE_Y, PITCH, PAD = 24, 43, 17, 14


def box_height(lines):
    """The least height of a box with a heading and this many lines."""
    return 34 if lines == 0 else LINE_Y + (lines - 1) * PITCH + 13


class Fig:
    def __init__(self, height, title, desc):
        self.h, self.title, self.desc, self.out = height, title, desc, []

    # --- primitives -----------------------------------------------------
    def rect(self, cls, x, y, w, h, rx=10):
        self._cls(cls)
        self.out.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')

    def text(self, cls, x, y, s, anchor=None):
        self._cls(cls)
        a = f' text-anchor="{anchor}"' if anchor else ""
        self.out.append(f'<text class="{cls}" x="{x}" y="{y}"{a}>{escape(s)}</text>')

    def path(self, cls, d, end=True, start=False):
        self._cls(cls)
        m = MARK[cls][0]
        ends = (f' marker-end="url(#{m})"' if end else "") + (f' marker-start="url(#{m})"' if start else "")
        self.out.append(f'<path class="{cls}" d="{d}"{ends}/>')

    def raw(self, svg):
        self.out.append(svg)

    # --- helpers --------------------------------------------------------
    def heading(self, s, x=32, y=34):
        self.text("hd", x, y, s)

    def box(self, cls, x, y, w, h, head, lines=(), center=False):
        """A box with a heading and small lines. On .key the text is white."""
        if h < box_height(len(lines)):
            raise ValueError(f"box {head!r}: {len(lines)} lines need height {box_height(len(lines))}, got {h}")
        self.rect(cls, x, y, w, h)
        hc, sc = ("w", "ws") if cls == "key" else ("h", "s")
        tx, anchor = (x + w / 2, "middle") if center else (x + PAD, None)
        self.text(hc, tx, y + HEAD_Y, head, anchor)
        for i, line in enumerate(lines):
            self.text("mono" if line.startswith("`") else sc, tx, y + LINE_Y + i * PITCH, line.strip("`"), anchor)

    def zone(self, x, y, w, h, label):
        self.rect("zone", x, y, w, h, 12)
        self.text("lab", x + 12, y + 18, label)

    def arrow(self, cls, x1, y1, x2, y2, label=None, both=False, label_cls="labk"):
        self.path(cls, f"M{x1} {y1} L{x2} {y2}", end=True, start=both)
        if label:
            self.text(label_cls, (x1 + x2) / 2, (y1 + y2) / 2 - 7, label, "middle")

    def elbow(self, cls, x1, y1, x2, y2, both=False):
        """A right-angled arrow: across at y1, then down or up to y2."""
        self.path(cls, f"M{x1} {y1} L{x2} {y1} L{x2} {y2}", end=True, start=both)

    def link(self, cls, x1, y1, x2, y2):
        self.path(cls, f"M{x1} {y1} L{x2} {y2}", end=False)

    def ladder(self, actors, top=56, bottom=None, cls="node", width=180, height=34):
        """Draw the heads and lifelines of a sequence figure.

        actors is a list of (name, center x). Returns {name: x} for message().
        """
        bottom = bottom or self.h - 70
        xs = {}
        for name, cx in actors:
            self.rect(cls, cx - width / 2, top, width, height, 12)
            self.text("h", cx, top + 23, name, "middle")
            self.path("dash", f"M{cx} {top + height} L{cx} {bottom}", end=False)
            xs[name] = cx
        return xs

    def message(self, cls, x1, x2, y, label, label_cls="labk"):
        """One message of a ladder, from lifeline x1 to lifeline x2 at height y."""
        self.path(cls, f"M{x1} {y} L{x2} {y}")
        self.text(label_cls, (x1 + x2) / 2, y - 7, label, "middle")

    def note(self, x, y, w, lines, cls="box"):
        self.rect(cls, x, y, w, 12 + PITCH * len(lines), 8)
        for i, line in enumerate(lines):
            self.text("s", x + 10, y + 20 + i * PITCH, line)

    # --- output ---------------------------------------------------------
    def _cls(self, cls):
        if cls not in STYLE:
            raise ValueError(f"class {cls!r} is not in the guide's style; add it to STYLE and to README.md")

    def svg(self):
        marks = "\n    ".join(
            f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
            for i, c in MARK.values())
        style = "\n      ".join(f".{k} {{ {v} }}" for k, v in STYLE.items())
        body = "\n  ".join(self.out)
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {self.h}" width="{WIDTH}" height="{self.h}" role="img" aria-labelledby="t d" font-family="{FONT}">
  <title id="t">{escape(self.title)}</title>
  <desc id="d">{escape(self.desc)}</desc>
  <defs>
    {marks}
    <style>
      {style}
    </style>
  </defs>
  <rect width="{WIDTH}" height="{self.h}" fill="#000000"/>
  {body}
</svg>
'''

    def save(self, path):
        with open(path, "w") as fh:
            fh.write(self.svg())


def sample():
    f = Fig(430, "Sample of the guide's figure classes", "One of every box, label and line class, and a small ladder.")
    f.heading("Every class of the guide's hand-written figures")
    kinds = [("box", "outside the subject"), ("node", "a station or host"), ("key", "the subject"),
             ("proof", "provable"), ("seal", "sealed"), ("bad", "a fault")]
    for i, (c, words) in enumerate(kinds):
        f.box(c, 32 + i * 150, 54, 138, 62, "." + c, [words])
    f.zone(32, 134, 430, 120, ".zone: a site, a VLAN, a failure domain")
    f.box("node", 48, 166, 150, 74, "Host", ["`2001:db8:0:1::10`", "a mono line"])
    f.box("node", 296, 166, 150, 74, "Router", ["`r1`"])
    f.arrow("plane", 198, 202, 296, 202, ".plane")
    lines = [("line", "lab"), ("pline", "pl"), ("gline", "gl"), ("rline", "rl"), ("dash", "lab")]
    for i, (c, lc) in enumerate(lines):
        y = 150 + i * 24
        f.arrow(c, 500, y, 640, y)
        f.text(lc, 654, y + 4, f".{c} with a .{lc} label")
    f.text("bl", 654, 150 + 5 * 24 + 4, ".bl, a blue label")
    xs = f.ladder([("Sender", 140), ("Edge", 480), ("Receiver", 820)], top=280, bottom=410)
    f.message("line", xs["Sender"], xs["Edge"], 340, "a message, labeled over the line (.labk)")
    f.message("pline", xs["Edge"], xs["Receiver"], 372, "a provable one", "plk")
    f.message("gline", xs["Receiver"], xs["Sender"], 400, "a sealed answer", "glk")
    return f


if __name__ == "__main__":
    sample().save(sys.argv[1] if len(sys.argv) > 1 else "svg-sample.svg")
