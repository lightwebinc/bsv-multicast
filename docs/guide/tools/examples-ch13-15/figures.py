#!/usr/bin/env python3
"""Draws the table and map figures of chapters 13 to 15 and appendix D.

    python3 figures.py ../../figures

Each figure is rendered and looked at before it is kept:
rsvg-convert NAME.svg -o NAME.png
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from svg import Fig  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
STEP = 15.5


def table(name, title, desc, cols, rows, foot):
    """A table in picture form: cols is [(x, heading)], rows is
    [(box class, [heading lines], [(text class, [lines]), ...])]."""
    heights = [max(len(r[1]), *(len(c[1]) for c in r[2])) * STEP + 29 for r in rows]
    f = Fig(int(78 + sum(heights) + 5 * len(rows) + 30), title, desc)
    f.heading(title, y=36)
    for x, head in cols:
        f.text("lab", x + 10, 70, head)
    y = 78
    for (cls, head, cells), h in zip(rows, heights):
        f.rect(cls, 32, y, 896, h, 6)
        for i, line in enumerate(head):
            f.text("h", 42, y + 19 + i * 16, line)
        for (x, _), (tc, lines) in zip(cols[1:], cells):
            f.path("dash", f"M{x} {y + 4} L{x} {y + h - 4}", end=False)
            for i, line in enumerate(lines):
                f.text(tc, x + 10, y + 19 + i * STEP, line)
        y += h + 5
    f.text("lab", 32, y + 14, foot)
    f.save(os.path.join(OUT, name))


def three(name, title, desc, clear, provable, hidden):
    f = Fig(232, title, desc)
    f.heading(title, y=36)
    for i, (cls, head, lines) in enumerate((("box", "In the clear", clear), ("proof", "Provable", provable),
                                            ("seal", "Hidden", hidden))):
        x = 32 + i * 304
        f.rect(cls, x, 56, 290, 150)
        f.text("h", x + 12, 78, head)
        for j, line in enumerate(lines):
            f.text("s", x + 12, 96 + j * STEP, line)
    f.save(os.path.join(OUT, name))


def mark(f, x, y, n):
    f.raw(f'<circle class="bad" cx="{x}" cy="{y}" r="11"/>')
    f.text("rl", x, y + 4, str(n), "middle")


# --- chapter 13 ----------------------------------------------------------
table("fig-13-observer-matrix.svg", "Four observers: what each can see, prove, and not see",
      "A table of four observers of the multicast network: a fabric switch or router, a network under a clear "
      "tunnel, a network under an encrypted tunnel or a cloud provider, and an edge or relay hearing topic "
      "interest. For each: what it can see, what it can prove, and what is closed to it.",
      [(32, "Observer"), (222, "Can see"), (472, "Can prove (from block headers alone)"), (718, "Cannot see or prove")],
      [("box", ["Fabric switch or", "router"],
        [("s", ["which port joined which group and", "source; every frame header; every", "object"]),
         ("pl", ["an object hashes to the ID its", "frame names. Nothing about who sent", "it"]),
         ("gl", ["who put a frame on the wire"])]),
       ("box", ["Network under a clear", "tunnel (GRE, AMT)"],
        [("s", ["outer addresses; inside: groups,", "sources and every frame"]),
         ("pl", ["the same as the fabric: content", "proves itself, the relay does not"]),
         ("gl", ["who put a frame on the wire"])]),
       ("box", ["Network under an", "encrypted tunnel; a", "cloud provider"],
        [("s", ["outer addresses, sizes, timing"]),
         ("pl", ["nothing about the traffic"]),
         ("gl", ["groups, topics, frames, keys:", "everything inside"])]),
       ("node", ["Edge or relay hearing", "topic interest"],
        [("s", ["which topics each address or key", "below it wants"]),
         ("pl", ["in signed mode: that this key asked", "for this topic"]),
         ("gl", ["who holds the key; why it", "wants the topic"])])],
      "Amber: provable. Green: closed to this observer. A proof ends at an object or a key, never at a named person.")

three("fig-13-plane-object.svg", "The multicast object plane",
      "Three boxes for the object plane. In the clear: group and source addresses, frame headers, topic "
      "identifiers and names, the object. Provable: a transaction hashes to its ID, a BEEF object carries Merkle "
      "paths to block headers, a block header is proof of work. Hidden: nothing.",
      ["· group and source addresses", "· frame headers: IDs, flow key, sequence", "number",
       "· topic identifiers and names", "· the object itself"],
      ["· a transaction hashes to its ID", "· a BEEF object carries Merkle paths to", "block headers",
       "· a block header is proof of work"],
      ["· nothing", "· who published an object is not hidden", "either: it is simply not proven by the", "frame"])

three("fig-13-plane-interest.svg", "Topic interest",
      "Three boxes for topic interest. In the clear: which topics a sender wants, its address and in signed mode "
      "its key, the delivery address. Provable: in version 0 only that the sender can receive at its address; in "
      "signed mode that this key asked for these topics. Hidden: who holds the key.",
      ["· which topics a sender wants", "· its address; in signed mode its key", "· the delivery address it asks for"],
      ["· version 0: only that the sender can", "receive at its address",
       "· signed mode: this key asked for these", "topics"],
      ["· who holds the key", "· nothing else: interest is not", "encrypted. Carry it in an encrypted",
       "tunnel if the list of topics is sensitive"])

# --- chapter 14 ----------------------------------------------------------
f = Fig(392, "Where each attack lands",
        "A multicast site: senders submit to an ingress proxy, which sends to the fabric; a manifest sender and a "
        "repair cache also send to the fabric; a listener receives and an edge hears topic interest; a header "
        "source feeds the stations. Numbered marks show where the attack of each section lands.")
f.heading("Where each attack lands", y=36)
f.text("s", 32, 58, "Numbers are the sections of this chapter: mark 3 is Section 14.3.")
f.zone(24, 76, 912, 248, "A multicast site (Chapters 7 to 9)")
f.box("box", 40, 112, 112, 66, "Senders", ["submit once"])
f.box("node", 196, 112, 118, 66, "Ingress", ["stamps the flow"])
f.box("node", 356, 112, 118, 66, "Fabric", ["groups, (S,G)"])
f.box("node", 518, 112, 118, 66, "Listener", ["gaps"])
f.box("node", 680, 112, 118, 66, "Edge", ["interest"])
f.box("node", 196, 232, 118, 66, "Manifest", ["sender, unsigned"])
f.box("node", 356, 232, 118, 66, "Repair cache", ["unsigned"])
f.box("proof", 680, 228, 240, 74, "Block headers", ["each station follows several", "header sources"])
f.arrow("line", 152, 145, 196, 145)
f.arrow("plane", 314, 145, 356, 145)
f.arrow("plane", 474, 145, 518, 145)
f.arrow("line", 636, 145, 680, 145)
f.path("plane", "M314 265 L335 265 L335 160 L356 160")
f.arrow("plane", 415, 232, 415, 178)
mark(f, 174, 124, 7)
mark(f, 336, 112, 3)
mark(f, 415, 104, 4)
mark(f, 496, 112, 5)
mark(f, 255, 306, 2)
mark(f, 415, 306, 1)
mark(f, 577, 186, 6)
mark(f, 739, 186, 9)
mark(f, 800, 306, 8)
f.text("lab", 32, 348, "Blue: multicast. Amber: provable. Red marks: where an attacker stands.")
f.text("lab", 32, 368, "Marks 6 and 9 need no special place: a frame can be shown again, and interest read, anywhere on the path.")
f.save(os.path.join(OUT, "fig-14-attack-surface.svg"))


def columns(name, title, desc, cols, foot):
    """Three columns of boxes: cols is [(label class, heading, box class, [[lines], ...])]."""
    hs = []
    for _, _, _, items in cols:
        hs.append(sum(len(i) * 15.5 + 19 + 5 for i in items))
    f = Fig(int(78 + max(hs) + 34), title, desc)
    f.heading(title, y=36)
    for k, (lc, head, bc, items) in enumerate(cols):
        x = 32 + k * 303
        f.text(lc, x + 4, 66, head)
        y = 78
        for lines in items:
            h = len(lines) * 15.5 + 19
            f.rect(bc, x, y, 290, h, 6)
            for i, line in enumerate(lines):
                f.text("s", x + 12, y + 19 + i * 15.5, line)
            y += h + 5
    f.text("lab", 32, 78 + max(hs) + 16, foot)
    f.save(os.path.join(OUT, name))


columns("fig-14-refused-bounded-open.svg", "Each attack, sorted by what the network does about it",
        "Three columns. Refused by a check: a repair copy that does not hash to its ID, a frame from a source "
        "nobody joined for, a forged block header. Bounded: forged manifests and rogue sources by source lists, "
        "MLD and PIM attacks by switch and router protections, queue exhaustion by repair, floods at the submit "
        "side by rate limits, a lying header source by several sources. Open: unsigned repair messages, "
        "manifests and announcements, a host that sends from a listed source address, interest readable on the "
        "path.",
        [("gl", "REFUSED by a check", "seal",
          [["1 a repair copy that does not hash to the", "ID it names"],
           ["3 a frame from a source nobody joined", "for, with source-specific joins"],
           ["6 a second copy of a frame: dropped by", "ID, and nothing is gained"],
           ["8 a forged block header without the", "work"]]),
         ("pl", "BOUNDED, not prevented", "proof",
          [["1 forged repair requests: a cache's limits", "per source, flow, gap and group"],
           ["2, 3 a forged manifest or a rogue source:", "source lists, and a quorum of announcers"],
           ["4 MLD and PIM attacks: the switch and", "router protections you configure"],
           ["5 queue exhaustion: repair fills gaps", "while the cause is found"],
           ["7 a flood at the submit side: the proxy's", "and the firewall's limits"],
           ["8 a lying header source: several", "independent sources"]]),
         ("rl", "OPEN today", "bad",
          [["1, 2 repair messages, manifests and", "announcements are unsigned"],
           ["3 a host that can send from a listed", "source address is a proxy to the network"],
           ["8 a station whose every header source", "lags does not know it from headers"],
           ["9 interest is readable by every hop that", "carries it"]])],
        "Numbers are sections of this chapter. An attack can sit in two columns: one part of it is refused and another is open.")

# --- chapter 15 ----------------------------------------------------------
table("fig-15-signals.svg", "A few signals per plane, saturation and errors first",
      "A table of four rows: the object plane, repair, topic interest and block headers. For each: the signal "
      "that says it is working, the signals that say it is saturated or failing, and the counters to read.",
      [(32, "Plane"), (182, "Is it working"), (402, "Is it saturated or failing"), (652, "Where to read it")],
      [("box", ["Object plane"],
        [("s", ["received against forwarded; a", "group that fell silent"]),
         ("rl", ["gaps detected; reassemblies", "abandoned; frames dropped"]),
         ("s", ["bsl_frames_received_total,", "bsl_gaps_detected_total,", "bsl_reassembly_abandoned_total,",
                "bsp_packets_dropped_total"])]),
       ("box", ["Repair"],
        [("s", ["requests against answers"]),
         ("rl", ["gaps unrecovered; cache misses; rate", "limit drops; requests throttled"]),
         ("s", ["bsl_gaps_unrecovered_total,", "bre_cache_misses_total,", "bre_rate_limit_drops_total,",
                "bsl_nacks_throttled_total"])]),
       ("box", ["Topic interest"],
        [("s", ["topics wanted against held"]),
         ("rl", ["topics unserved; refused by reason;", "an upstream unreachable"]),
         ("s", ["bir_topics_wanted, bir_topics_unserved,", "bir_topics_refused_total,",
                "bir_upstream_reachable, bir_ready"])]),
       ("box", ["Block headers"],
        [("s", ["the tip advancing"]),
         ("rl", ["header tip age; header sources that", "disagree"]),
         ("s", ["the header service's tip height", "and its age"])])],
      "Counter names are those of the public daemons.")

# --- appendix D ----------------------------------------------------------
f = Fig(338, "The specifications, in reading order",
        "Six steps: group addressing, transaction frames, block and control frames, the object plane and repair, "
        "topic interest, the block header service, each with the BRCs and the chapters that teach it.")
f.heading("The specifications, in reading order", y=36)
steps = [("node", "1 Group addressing", ["BRC-129, 148", "chapter 2"]),
         ("node", "2 Transaction frames", ["BRC-124, 128, 130", "chapter 3"]),
         ("node", "3 Blocks and control", ["BRC-127, 131 to 135,", "139, 142 to 144; chapter 4"]),
         ("node", "4 Objects and repair", ["BRC-126, 148, 149", "chapter 5"]),
         ("node", "5 Topic interest", ["BRC-223", "chapter 6"]),
         ("proof", "6 Block header service", ["a draft", "chapter 10"])]
for i, (cls, head, lines) in enumerate(steps):
    x, y = 32 + (i % 3) * 306, 64 + (i // 3) * 112
    f.box(cls, x, y, 284, 80, head, lines)
    if i % 3:
        f.arrow("line", x - 22, y + 40, x, y + 40)
f.path("line", "M786 144 L786 160 L174 160 L174 176")
f.text("s", 32, 280, "Groups are addressed; frames carry transactions, blocks and objects to them; a receiver repairs what it")
f.text("s", 32, 297, "missed and says which topics it wants; block headers let a station check what it was sent.")
f.text("bl", 32, 322, "Blue: published (BRC-223 signed mode is an open amendment).")
f.text("pl", 420, 322, "Amber: a draft, no number assigned.")
f.save(os.path.join(OUT, "fig-d-reading-order.svg"))
