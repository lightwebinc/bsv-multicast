# The BSV multicast network: a network engineer's guide

> **Status:** draft.

This guide is for network engineers and cloud architects. It explains how
the multicast network is built, addressed, configured and run, from one
frame on a wire to islands joined across the Internet. It does not
replace the specifications in [docs/](../README.md): a specification says
exactly what is on the wire; this guide shows it, explains why, and says
how to deploy it.

![The 92-byte header of a transaction frame](figures/brc-124-frame.svg)

*A packet anatomy figure, as used throughout Part II.*

## Chapters

| Part | Chapter | You will be able to |
|---|---|---|
| I Foundations | [1 The network and its planes](01-the-network.md) | name each plane and each role, what it carries and what it depends on |
| | [2 Addressing scopes](02-addressing-scopes.md) | read any group address, port and topic identifier and say what it names and how far it reaches |
| II Packet formats | [3 Transaction frames and fragmentation](03-transaction-frames.md) | decode a frame and a fragment by hand |
| | [4 Block, subtree, header, manifest and bundle frames](04-block-and-control-frames.md) | tell the frame kinds apart and say which group carries each |
| | [5 The object plane, gaps and repair](05-object-plane-and-repair.md) | follow an object from sender to receiver, through a loss and its repair |
| | [6 Topic interest](06-topic-interest.md) | read a join, a leave and a signed request |
| III The LAN | [7 Physical design](07-physical-design.md) | choose switches, links, queues and MTU |
| | [8 Logical design](08-logical-design.md) | place edges, listeners, proxies and repair, and size failure domains |
| | [9 Configuration](09-configuration.md) | configure hosts, routing daemons and switches |
| | [10 Joining overlay services](10-overlay-services.md) | connect the services that publish and consume objects, on the network side |
| IV The WAN | [11 The Internet at large](11-internet-at-large.md) | carry multicast across a unicast Internet |
| | [12 Cloud](12-cloud.md) | deploy in virtual private clouds and on Kubernetes |
| V Assurance | [13 Privacy and provenance, end to end](13-privacy-and-provenance.md) | say what each hop can see and what it can prove |
| | [14 Threats](14-threats.md) | name each attack and what refuses it |
| | [15 Operating it](15-operating-it.md) | measure, alarm and diagnose |
| Appendices | [A Field reference](appendix-a-field-reference.md) | find any frame or message on one page |
| | [B Ports and protocols](appendix-b-ports-and-protocols.md) | look up a port, a magic value, a message type, a group or a status code |
| | [C Glossary](appendix-c-glossary.md) | look up a term and the chapter that defines it |
| | [D Map of BRCs](appendix-d-map-of-brcs.md) | find the specification behind a chapter and its status |

## How every chapter is written

File name: `NN-short-name.md` in this directory. Shape:

1. Title, then **In this chapter** (three to six things the reader will
   be able to do).
2. The body. A figure before the words that explain it. One idea per
   section. A worked example with real bytes or real commands wherever a
   format or a setting is introduced.
3. **Privacy and provenance** notes where the subject touches them, as a
   short marked paragraph, not a separate essay.
4. **Summary** as a table, then **Review questions** (five to ten, with
   answers at the end of the chapter).
5. **Specifications**: the documents the chapter draws on.

Rules:

| Rule | Detail |
|---|---|
| One subject | the multicast network: frames, groups, the object plane, repair, topic interest, and the networks that carry them. What is built on top of the network is out of scope |

| Bytes are normative in one place | the specification. A chapter cites the section it draws a format from. If the two disagree the specification wins and the chapter is wrong |
| Addresses | documentation ranges only: `2001:db8::/32`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`; AS 64496 to 64511; multicast examples in the scopes the specifications name |
| Names | generic host and site names (`edge-1`, `site-a`); no real system, person or organization |
| Words | everyday language, US English, short sentences. Define a term the first time it appears and add it to the glossary |
| One name for a thing | the specification's word, with a daemon's name once in code type where a reader meets it on a command line: retry endpoint (`retry-endpoint`), ingress proxy (`shard-proxy`), listener (`shard-listener`), manifest sender (`shard-manifest`), interest relay (`interest-relay`), TopicID, transaction ID. The glossary (appendix C) is the list |
| Claims | no performance figures. Say what bounds a thing, not how fast one deployment ran |
| Code and commands | run them before they are printed |

## Figures

Every figure is an SVG file in `figures/`, black background, with a
`<title>` and a `<desc>`, shown in the chapter as
`![what it shows](figures/name.svg)` with a one-line caption in italics
below it.

**Packet anatomy figures are generated, not drawn**, so that offsets are
computed and every figure looks alike:

```sh
python3 tools/anatomy.py figures/src/NAME.json > figures/NAME.svg
```

The source lists the fields in order with their sizes in bytes; see
`figures/src/brc-124-frame.json`. One row is 16 bytes. The field kinds
carry the book's color code, the same in every figure:

| Kind | Color | Means |
|---|---|---|
| `fixed` | gray | a fixed value or reserved |
| `route` | blue, dark | read by the network to forward or order, including message type and flag bytes that select a layout |
| `id` | blue | names an object or a party |
| `len` | violet | a length or a count |
| `check` | red, dull | an integrity check such as a CRC: catches damage, proves nothing about who sent it |
| `proof` | amber | a signature, a Merkle path, proof of work: provenance |
| `sealed` | green | encrypted: privacy |
| `data` | dashed gray | payload |

Amber and green mean the same thing in topology figures: an amber line or
box is something a station can prove; a green one is something a station
in the middle cannot read.

**Key-map figures** are for records that have numbered or named keys and
no fixed offsets (CBOR and JSON records): one row per key with its name,
type and rule, in the same colors. They are generated too:

```sh
python3 tools/keymap.py figures/src/keymap/NAME.json > figures/NAME.svg
```

Their sources live in `figures/src/keymap/`, apart from the anatomy
sources, so that every `figures/src/*.json` is an anatomy source. Never
draw byte offsets for a record that has none.

Other keys of an anatomy source: `"unit": "bits"` for a flag byte (the
ruler counts down from the most significant bit), `"per"` (units per
row), `"base"` (first offset), and `"short"` on a field for a cell
narrower than three bytes. Rows after a variable-length field are labeled
`+n`.

**Worked-example bytes are built, never typed.** Each group of chapters keeps a
small generator under `tools/examples-chNN-MM/` that builds every hex dump
with a public encoder or from the specification's layout, and decodes it
back. Examples share one cast, at site `2001:db8::/48` with 4 shard bits:

| Who | Address |
|---|---|
| ingress proxies (senders to the groups) | `2001:db8:0:1::10`, `::11` |
| listeners | `2001:db8:0:2::20`, `::21` |
| retry endpoints | `2001:db8:0:2::30`, `::31` |
| manifest sender | `2001:db8:0:2::40` |
| router `r1` | `::1` on each segment |
| delivery, submit, management segments | `2001:db8:0:3::/64`, `:4::/64`, `:f::/64` |
| interest relay | `2001:db8:0:3::2` |
| overlay hosts (engine, bridge, header daemon) | `2001:db8:0:3::50`, `::51` |
| storage node, web node, name server | `2001:db8:0:3::60`, `::70`, `::80` |

| topics | `tm_guide_files`, `tm_guide_index`, `tm_guide_notes` |
| the regional provider | AS 64496, `2001:db8::/32`; shared submit address `2001:db8:ff::100` in `2001:db8:ff::/48`; customers a /48 each from `2001:db8:1000::/36` |
| a second provider | AS 64497, shown with `2001:db8:2001::/48` to `2001:db8:2003::/48` (the one documentation /32 has to serve both) |
| other networks; transit | AS 64498, 64499; AS 64500, 64501 |


Examples built from a specification's vector files keep the vectors' own
keys and addresses.

A generator directory may also hold configurations and scripts that a
chapter prints; what could not be run on the writing host is said so in
the chapter. A generator may be written in Go or in Python. One that reads
vector files takes their path as an argument. A test that must run inside
another repository's checkout says so in a README beside it.

A transcript may replace long keys and identifiers with names in angle
brackets (`<listener-a>`) and shorten hex with `...`; the chapter says so
once, and the whole transcript is kept in the generator directory. 

Code blocks carry a language tag (`console`, `text`, `nft`,
`pf`, `frr`, `ini`, `json`, `yaml`). Port numbers belong to chapters 9 and 10 and
appendix B; other chapters name the service, not the port (a hex dump
or a locator in a transcript may show one). Link to a specification as its file in this repository
(`../brc-124-frame-format.md`).

**Topology and flow figures** are written by hand as SVG, 960 wide, in one style:

| Class | Use | Style |
|---|---|---|
| `.box` | a thing outside the subject | fill `#14171e`, stroke `#4a5366` |
| `.node` | a station or host in the subject | fill `#0b1426`, stroke `#5b93f5` |
| `.key` | the part the figure is about | fill `#2f6fde` |
| `.h` / `.s` / `.lab` | heading, small text, label | 15px 650 `#eef1f7`; 12.5px `#b4bccb`; 12px `#b4bccb` |
| `.line` / `.plane` | a link; the multicast plane | `#9aa3b5` 1.6; `#5b93f5` 2.4 |
| `.proof` / `.seal` | provable; sealed | fill `#2a1f08` stroke `#e0a53a`; fill `#0a2418` stroke `#3fbf7f` |
| `.bad` / `.rline` | a fault; a dropped copy | fill `#1f1414` stroke `#c26b6b`; dashed `#c26b6b` |
| `.zone` | a dashed container (a site, a VLAN, a failure domain) | stroke `#4a5366`, dashed, no fill |
| `.hd` / `.mono` | figure heading; an address or a value | 17px 650 `#eef1f7`; monospace 12px |
| `.pl` / `.gl` / `.rl` / `.bl` | an amber, green, red or blue label | 12px `#e0a53a`; `#3fbf7f`; `#c26b6b`; `#5b93f5` |
| `.labk` and `.plk`, `.glk`, `.rlk`, `.blk` | the same labels with a black outline, for a label a line crosses | `paint-order: stroke`, black, 5px |
| `.pline` / `.gline` | a provable flow; a sealed flow | `#e0a53a` 1.6; `#3fbf7f` 1.6 |
| `.dash` | a lifeline or a boundary | `#4a5366` 1.2, dashed |
| `.ring` | a scope drawn as a ring | stroke `#5b93f5`, no fill |
| `.w` / `.ws` | heading and small text on a `.key` box | white |

`tools/svg.py` holds this style block and helpers for boxes, zones,
arrows and ladders (`from svg import Fig`). New hand-written figures are
made with it, so that the classes stay one set; it refuses a class that
is not in the table and a box too short for its lines. Running it draws a
sample of every class. Figures drawn before it existed carry the same
classes, with a few local ones of the same colors.

Figures are 960 wide; height is free. File names: `fig-NN-name.svg` or
`chNN-name.svg` for hand-written figures, the specification's name for
anatomy and key-map figures. Captions and tables are numbered by chapter
with a hyphen ("Figure 4-1.", "Table 4-1"), in order of appearance, and
referred to the same way.
Style text through classes only. A dozen boxes at most in one figure;
split a figure before it crowds. A figure that is a table in picture
form (a matrix, a decision tree) is exempt: it may have as many cells
or branches as its subject has, as long as every label stays readable. Render each figure to an image and look
at it before it is committed (`rsvg-convert name.svg -o name.png`).
