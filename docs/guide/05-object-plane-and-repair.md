# Chapter 5: The object plane, gaps and repair

## In this chapter

After this chapter you will be able to:

- say what a plane is, and work out the multicast group of an object from
  its topic name
- decode a BEEF object frame, a submission record and a delivery record
  by hand
- explain which station filters what, and why the network itself keeps no
  list of topics
- follow a large object through fragmentation on its topic's group
- explain how a receiver notices a missing frame, what it sends, who
  answers, and what each answer means
- decode the repair beacon, the repair request and its three answers
- say why loss on a multicast tree is local, and what happens when a
  repair cannot be made

All integers in the headers and records of this chapter are big-endian.

## 5.1 A second set of groups

Chapters 3 and 4 described a network that sorts transactions into groups
by transaction ID. That sorting is even, which is right for a receiver
that wants everything. It is wrong for a receiver that wants the traffic
of one application: with transaction IDs as the key, one application's
traffic is spread over every group, and the receiver has to take them
all.

The **object plane** is a second, independent set of groups on the same
network. It carries BEEF objects: a transaction packaged with the proof
data a receiver needs to check it against block headers (BRC-62). What
decides the group on this plane is the **topic**, the name of the
application community an object is published to.

![The group index split into a plane and a shard index](figures/ch05-planes.svg)

*Figure 5-1. The last 16 bits of a group address. The first hex digit
selects the plane.*

A **plane** is a range of group indexes with its own shard key and its
own width. The 16-bit index at the end of every group address (chapter 2)
is split: the top four bits are the **domain**, which names the plane,
and the rest is the shard index inside it.

| Domain | Index range | Plane | Shard key |
|---|---|---|---|
| `0x0` | `0x0000` to `0x0FFF` | transaction plane | transaction ID |
| `0x1` | from `0x1000` | BEEF object plane | TopicID |
| `0x2` to `0xE` | `0x2000` to `0xEFFF` | reserved for later planes | |
| `0xF` | | never a plane: `0xF800` to `0xFFFF` are the control groups of chapter 4, and `0xF000` to `0xF7FF` stays unused | |

The derivation is the one chapter 3 gave for transactions, with the
plane's base added:

```text
TopicID    = SHA-256(topic name, UTF-8)
shardIndex = top shard_bits bits of TopicID
index      = (domain << 12) + shardIndex
```

A plane has its own `shard_bits`. The transaction plane is limited to 12
bits so that it never reaches the top hex digit. An object plane may be
given up to 15 bits, in which case it occupies more than one `0x1000`
slot. A width of 0 is valid and useful: the whole plane is then one
group, `0x1000`, and all selection happens at the delivery edge
(section 5.5). An implementation must treat width 0 as a special case
and not compute a 32-bit shift by 32.

Widening a plane by one bit splits each group into exactly two, so a
topic moves to one known child group and never to an unrelated one. A
receiver that follows a topic joins the child before it leaves the
parent.

Three properties follow from keying on the topic:

- **One topic, one group.** A receiver that wants a topic joins one
  group, and gets that topic plus whichever other topics hash to the same
  group.
- **No list of topics in the network.** Any name hashes to a group. There
  is nothing to register and nothing for a router to learn. The only
  stations that remember topics are delivery edges, and each remembers
  only what its own subscribers chose.
- **One topic's traffic stays together.** A topic lives on one group at a
  time, so its rate is bounded by what one group can carry. Widening the
  plane separates topics from each other; it does not spread one busy
  topic.

The two planes do not exchange traffic. An object published to the object
plane is delivered only there. A publisher that also wants its
transaction mined submits it to the transaction plane as well, as before.
The object plane carries the live feed, not history: a receiver that
joins a topic late catches up by other means and then stays current here.

## 5.2 The BEEF object frame

![The 92-byte header of a BEEF object frame](figures/brc-149-object-frame.svg)

*Figure 5-2. The BEEF object frame. The layout is the transaction frame's
of chapter 3 with three fields given new meaning.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 4 | Network magic | `0xE3E1F3E8` |
| 4 | 2 | Protocol version | `0x02BF` (703). Informational |
| 6 | 1 | Frame version | `0x09` |
| 7 | 1 | DeliverCount | how many of the payload record's leading topics a delivery edge may match on. `0` is read as 1. Set by the ingress, never by the publisher |
| 8 | 32 | ContentID | SHA-256 applied twice to the payload bytes. The object's identity on the plane |
| 40 | 8 | HashKey | names the flow. Zero until the ingress proxy stamps it |
| 48 | 8 | SeqNum | the frame's number within its flow, from 1. Zero until stamped |
| 56 | 32 | TopicID | SHA-256 of the first topic name. Picks the group |
| 88 | 4 | Payload length | number of payload bytes that follow |
| 92 | varies | Payload | a submission record (section 5.3), or a bare BEEF object |

Compare this with Figure 3-1 of Chapter 3. The byte at offset 7, reserved in a
transaction frame, is DeliverCount. The 32 bytes at offset 8 hold a hash
of the payload where a transaction frame holds the transaction ID. The 32
bytes at offset 56 hold the TopicID where a transaction frame holds the
subtree ID. Everything a station needs in order to forward, number,
repair and fragment a frame sits at the same offsets as before, so the
machinery of chapter 3 works on this plane unchanged.

Three details matter in practice.

**ContentID is not a transaction ID.** It covers the payload as carried,
so the same transaction republished with a newer proof is a different
object, and the same object under a different list of topic names is a
different submission. Duplicate suppression at the ingress, and
reassembly of fragments, key on the pair (ContentID, TopicID).

**The flow does not include the topic.** On the transaction plane the
subtree ID is part of the flow key. Here the 32-byte field is left out:

```text
HashKey = XXH64(sender IPv6 address, group index including the domain, 32 zero bytes)
```

A flow is therefore one sender on one group, whatever topics share that
group. The amount of sequencing and repair state in the network depends
on the number of groups and senders and not on the number of topics.
Because the group index includes the domain digit, an object flow on
index `0x1004` never collides with a transaction flow on index `0x0004`.

**The encoding is told by the object's own first bytes.** The header has
no field for the kind of BEEF. The first four bytes of the object say it:

| Object bytes 0 to 3 | Encoding |
|---|---|
| `01 00 BE EF` | BEEF (BRC-62) |
| `02 00 BE EF` | BEEF version 2, which may carry bare transaction IDs (BRC-96) |
| `01 01 01 01` | Atomic BEEF: a 32-byte subject transaction ID follows (BRC-95) |

These four bytes are an encoding marker and nothing else. They are never
used to tell applications apart; that is what topics are for.

## 5.3 The submission record and the delivery record

A BEEF object does not say how long it is without being parsed in full,
and the network never parses one. So wherever an object travels on a
stream it is wrapped in a small record that carries its length.

### Submission: publisher to ingress

![The submission record](figures/brc-149-submission-record.svg)

*Figure 5-3. The submission record. Rows after a variable-length field
are labeled +n.*

| Field | Size | Value and meaning |
|---|---|---|
| Tag | 2 | `0xBEEF`. Tells a record from a framed datagram (which starts with the network magic) and from a bare transaction |
| RecordVer | 1 | `0x01` |
| TopicCount | 1 | 1 to 15 |
| Topics | varies | TopicCount entries, each a 1-byte length (1 to 64) and that many bytes of UTF-8 name |
| ObjectLen | 4 | at least 1. An operator sets the largest it accepts |
| Object | ObjectLen | the BEEF object |

The ingress turns a record into **one** frame, whatever the topic count.
The payload is the record, unchanged. The header's TopicID is the hash of
the **first** name, so the frame goes to the first topic's group. A
record that is malformed, whose object does not start with one of the
three markers, or whose object is larger than the operator allows, is
refused; on a stream the connection is closed, because a bad length
leaves the reader lost.

### Deliverable topics and labels

A record may name up to 15 topics, but it is sent once, to one group. The
ingress decides how many of the leading names a delivery edge may match
on, and writes that number in DeliverCount. Names beyond it are
**labels**: every receiver of the object sees them inside the payload,
and no edge matches on them.

| Where the record came in | DeliverCount |
|---|---|
| an open door, with no identified sender | 1 |
| an identified sender | up to the operator's limit, at most 15 |

The reason is amplification. If an unknown sender could name 15 topics
and have each one matched, one small submission could reach 15 audiences.
With one deliverable topic per open submission, a record costs one frame
and reaches one topic's subscribers, however many names it lists. An
ingress that accepts a frame already built by the sender overwrites
DeliverCount with its own decision, and refuses the frame if the header's
TopicID is not the hash of the record's first name.

A subscriber that chose more than one of a frame's deliverable topics
receives the object once, under the first of them in record order.

### Delivery: edge to subscriber

![The delivery record](figures/brc-149-delivery-record.svg)

*Figure 5-4. The delivery record.*

A delivery edge that sends objects to a subscriber on a stream writes one
delivery record per object: the TopicID that matched the subscriber's
choice, a length, and the frame's payload unchanged. When the publisher
sent a submission record, the subscriber therefore receives every name
the publisher wrote, deliverable and label alike. A subscriber that takes
whole frames in UDP needs no record, because the frame already has the
identifiers and the length.

> **Privacy and provenance.** The frame itself is not signed, and its
> HashKey is an unkeyed hash, so the header proves nothing about who
> published the object. Two things can be checked. Any station can
> confirm that the payload hashes to the ContentID, which catches damage
> and mismatched fragments. And the receiver can check the BEEF object
> itself: it carries the Merkle paths that tie its transactions to block
> headers, so its provenance travels inside it and does not depend on the
> path it took. Nothing here is sealed: topic names travel in the clear
> in the record, and a TopicID hides nothing from anyone who knows or can
> guess the name.

## 5.4 A worked example

A publisher submits a 92-byte BEEF object to two topics. The deployment
has 4 shard bits on the object plane. These bytes were produced by the
reference encoders; `tools/examples-ch05-06` builds every example in this
chapter and the next and decodes each one back.

**The topics.**

| Topic name | TopicID starts | Top 4 bits | Index | Group at site scope |
|---|---|---|---|---|
| `tm_guide_files` | `45c15fbb` | `0x4` | `0x1004` | `FF05::B:1004` |
| `tm_guide_index` | `f0c908ae` | `0xF` | `0x100F` | `FF05::B:100F` |
| `tm_guide_notes` | `67a1803a` | `0x6` | `0x1006` | `FF05::B:1006` |

**The object.** A BEEF with no proofs and one transaction:

```text
0000  0100beef 00010100 00000138 0918b946
0016  a526640a 40df5dce d6516794 f3d97bbd
0032  9e6bb553 d037c443 9f31c300 00000000
0048  ffffffff 01e80300 00000000 001976a9
0064  148a8950 f7623663 222542c9 469c73be
0080  3c4c81bb df88ac00 00000000
```

It starts `0100beef`, the BEEF marker. Then `00` (no Merkle paths), `01`
(one transaction), the 85-byte transaction, and `00` (this transaction
has no Merkle path). A real object for a mined transaction carries its
paths here; the network would treat it the same.

**The submission record.**

```text
0000  beef0102 0e746d5f 67756964 655f6669
0016  6c65730e 746d5f67 75696465 5f696e64
0032  65780000 005c0100 beef0001 01000000
0048  01380918 b946a526 640a40df 5dced651
0064  6794f3d9 7bbd9e6b b553d037 c4439f31
0080  c3000000 0000ffff ffff01e8 03000000
0096  00000019 76a9148a 8950f762 36632225
0112  42c9469c 73be3c4c 81bbdf88 ac000000
0128  0000
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 0 | `beef` | Tag | a submission record |
| 2 | `01` | RecordVer | 1 |
| 3 | `02` | TopicCount | two names |
| 4 | `0e` | name length | 14 |
| 5 | `746d5f67 ... 6c6573` | name | `tm_guide_files` |
| 19 | `0e` | name length | 14 |
| 20 | `746d5f67 ... 646578` | name | `tm_guide_index` |
| 34 | `0000005c` | ObjectLen | 92 |
| 38 | `0100beef ...` | Object | the BEEF above |

The record is 4 + 15 + 15 + 4 + 92 = 130 bytes.

**The frame.** The record came in at an open door, so the ingress sets
DeliverCount to 1. It hashes the record for the ContentID and the first
name for the TopicID, and stamps the flow. This is the 41st frame the
sender at `2001:db8:0:1::10` has sent to this group:

```text
0000  e3e1f3e8 02bf0901 804c301b 5b360508
0016  bf8039c8 6c22068a c13d265b 513a6767
0032  d8eef9c9 ad03e5a4 1da281bf e15ffa98
0048  00000000 00000029 45c15fbb 3f7779e3
0064  a936d56a e561be30 5bd702e3 2111e510
0080  a5b7bcb5 088f3a68 00000082 beef0102
0096  0e746d5f 67756964 655f6669 6c65730e
0112  746d5f67 75696465 5f696e64 65780000
0128  005c0100 beef0001 01000000 01380918
0144  b946a526 640a40df 5dced651 6794f3d9
0160  7bbd9e6b b553d037 c4439f31 c3000000
0176  0000ffff ffff01e8 03000000 00000019
0192  76a9148a 8950f762 36632225 42c9469c
0208  73be3c4c 81bbdf88 ac000000 0000
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 0 | `e3e1f3e8` | Network magic | ours |
| 4 | `02bf` | Protocol version | 703 |
| 6 | `09` | Frame version | a BEEF object frame |
| 7 | `01` | DeliverCount | one deliverable topic; `tm_guide_index` is a label |
| 8 | `804c301b ... ad03e5a4` | ContentID | SHA-256 twice over the 130-byte record |
| 40 | `1da281bf e15ffa98` | HashKey | the flow: this sender, index `0x1004` |
| 48 | `00000000 00000029` | SeqNum | 41 |
| 56 | `45c15fbb ... 088f3a68` | TopicID | SHA-256 of `tm_guide_files` |
| 88 | `00000082` | Payload length | 130 |
| 92 | `beef0102 ...` | Payload | the record, unchanged |

The frame is 222 bytes and goes to `FF05::B:1004`. With the UDP and IPv6
headers the packet is 270 bytes. A subscriber of `tm_guide_index` does
not receive it: that name is a label on this frame, and the frame is not
on that topic's group.

**The delivery record.** An edge with a subscriber that chose
`tm_guide_files` writes 36 bytes and then the same 130-byte payload:

```text
0000  45c15fbb 3f7779e3 a936d56a e561be30
0016  5bd702e3 2111e510 a5b7bcb5 088f3a68
0032  00000082 beef0102 0e746d5f 67756964
....  (118 more bytes)
```

## 5.5 Who filters what

![The path of one BEEF object](figures/ch05-object-path.svg)

*Figure 5-5. One object, sent once, delivered to the subscribers that
chose its topic.*

Selection happens in three steps, each at the station best placed for it.

| Step | Where | Reads | Effect |
|---|---|---|---|
| Group membership | the network | the group address | a station receives only the groups it joined |
| Topic filter | the delivery edge | TopicID at offset 56, DeliverCount, and the record's next DeliverCount - 1 names | an object is delivered to a subscriber only if one of its deliverable topics is one the subscriber chose |
| Version filter | the delivery edge | bytes 0 to 3 of the object | a subscriber that cannot process one of the three encodings does not receive it |

A subscriber's choice of topics and encodings is its **election**. The
edge looks a topic up by its hash, so the cost of filtering one frame
depends on the frame's few deliverable names and not on how many topics
subscribers have chosen. A subscriber with no topic filter takes every
topic on the groups it elected; this is how an aggregator takes a whole
plane.

Filtering only narrows what a joined station passes on. It never changes
which group an object is sent to.

A **delivery edge** here means a listener that joins the plane's groups
on behalf of subscribers and applies their elections. It must join the
plane's groups, track flows by sender and group, detect gaps and repair
them as section 5.7 describes, drop duplicates of a repaired frame, and
apply the topic filter before the version filter. A subscriber can change
its topics from moment to moment by topic interest, the subject of
chapter 6.

### One crossing per site

The link from a delivery edge to a subscriber's site is usually the
scarce one. The rule there is that an object crosses that link once, no
matter how many programs at the site want it. A site takes each stream
once and copies it locally to the programs that need it, where copying is
nearly free. Two programs at one site that each ask the edge for the same
stream would make every object cross twice.

## 5.6 Large objects

A BEEF object with long proofs or many transactions does not fit one
packet. On a 1500-byte path a whole frame carries at most
1500 - 40 - 8 - 92 = 1360 payload bytes (section 3.7). A larger payload
is cut into fragments exactly as chapter 3 described, with the original
frame version recorded as `0x09`.

![Objects sorted to groups by topic, and one object fragmented](figures/ch05-fragments.svg)

*Figure 5-6. Three topics on three groups. Object B is cut into three
fragments that stay on its topic's group.*

Bytes 0 to 91 of a fragment have the layout of Figure 5-2, so every
fragment of an object carries its ContentID, its TopicID and its
DeliverCount. The record's topic names and the object's first bytes are
in the first fragment only. That is why the record lists the names
before the object: an edge can read the names from fragment 0 and discard
an object nobody chose before spending memory on reassembling it.

Reassembly keys on (ContentID, TopicID). When all fragments are in, the
listener checks that the reassembled payload hashes to the ContentID and
hands it on as one frame, so both filters always see a whole object.

**Worked example.** The same sender publishes a 3,458-byte object to
`tm_guide_files`. The record is 3,481 bytes. The grid on a 1500-byte path
is 1500 - 152 = 1348 bytes, so there are three fragments:

| Fragment | Datagram | IPv6 packet | Data bytes | SeqNum |
|---|---|---|---|---|
| 0 of 3 | 1452 | 1500 | 1348 | 42 |
| 1 of 3 | 1452 | 1500 | 1348 | 43 |
| 2 of 3 | 889 | 937 | 785 | 44 |

The start of fragment 0:

```text
0000  e3e1f3e8 02bf0301 e73399aa d43aa641
0016  9fa5a03d 93704351 123ef41f 7a333491
0032  df3c307b b0b86628 1da281bf e15ffa98
0048  00000000 0000002a 45c15fbb 3f7779e3
0064  a936d56a e561be30 5bd702e3 2111e510
0080  a5b7bcb5 088f3a68 00000544 00000d99
0096  00000003 09000000 beef0101 0e746d5f
0112  67756964 655f6669 6c657300 000d8201
0128  00beef00 01010000 000162b6 7e1f685b
....  (1308 more bytes)
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 6 | `03` | Frame version | a fragment |
| 7 | `01` | DeliverCount | carried through from the object frame |
| 8 | `e73399aa ...` | ContentID | of the whole 3,481-byte record |
| 40 | `1da281bf e15ffa98` | HashKey | the same flow as the frame of section 5.4 |
| 48 | `...2a` | SeqNum | 42: the next number of that flow |
| 56 | `45c15fbb ...` | TopicID | `tm_guide_files` |
| 88 | `00000544` | Payload length | 1348 bytes in this fragment |
| 92 | `00000d99` | Original length | 3481 |
| 96 | `0000` `0003` | Index, total | fragment 0 of 3 |
| 100 | `09` | Original frame version | a BEEF object frame |
| 104 | `beef0101 0e746d5f ...` | Data | the record: one name, then the object |

The fragments take the next three numbers of the same flow as the small
object before them. To the repair machinery a fragment is one more frame.

## 5.7 Gaps and repair

Multicast over UDP does not retransmit. A frame dropped by a full queue
or a failing link is simply gone for every receiver below that point.
The network repairs this with three roles and five small messages. The
sender is not involved.

| Role | What it does |
|---|---|
| Ingress proxy | numbers every frame of every flow (HashKey, SeqNum), as chapter 3 described |
| Retry endpoint (`retry-endpoint`), "the cache" for short | joins the groups like any receiver, keeps each frame for a limited time, announces itself with a beacon, and answers requests |
| Listener | watches the numbers of each flow, notices a missing one, and asks a cache for it |

Every receiver on these planes takes part in repair. A frame is counted
as delivered only when it has arrived or has been repaired, and a frame
that could not be repaired is counted and reported as such.

### Noticing a gap

A listener keeps, for each flow, the highest SeqNum it has seen. When a
frame arrives with a number more than one above that, the numbers between
are missing. Each missing number is a **gap**. This is the whole
detection rule, and it has two consequences.

First, a gap is visible only when a later frame of the same flow arrives.
The last frame before a sender goes quiet can be lost without any later
number to reveal it. The reference listener covers this by asking for
the next expected number of a flow that has gone quiet for unusually
long; a cache that never saw such a frame answers MISS, which settles the
question cheaply.

Second, a very large jump is not treated as loss. When another proxy
takes over a flow its counter may be far away from the old one. The
listener then starts the flow afresh and does not ask for millions of
frames that never existed.

### The beacon: finding a cache

![The 56-byte ADVERT beacon](figures/brc-126-advert.svg)

*Figure 5-7. ADVERT, the beacon a retry endpoint sends.*

A cache announces itself with an **ADVERT** sent to the beacon group,
control index `0xFFFD` (chapter 4), at one or more scopes.

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 4 | Network magic | `0xE3E1F3E8` |
| 4 | 2 | Protocol version | `0x02BF` |
| 6 | 1 | Message type | `0x20` |
| 7 | 1 | Scope | `0x05` site, `0x08` organization, `0x0E` global, `0xFF` all three |
| 8 | 16 | NACKAddr | the IPv6 unicast address that takes requests |
| 24 | 2 | NACKPort | the UDP port that takes requests |
| 26 | 1 | Tier | how far the cache is from the source, set by the operator. 0 is nearest. 255 is not sent: a listener uses it for a cache it was told about by configuration |
| 27 | 1 | Preference | order within a tier; higher is tried first. 128 by default |
| 28 | 2 | BeaconInterval | seconds between beacons. A listener forgets a cache after three intervals of silence |
| 30 | 2 | Flags | Figure 5-8 |
| 32 | 4 | InstanceID | names this cache; stays the same when it restarts |
| 36 | 20 | Reserved | zero |

![The flag bits of an ADVERT](figures/brc-126-advert-flags.svg)

*Figure 5-8. ADVERT flags.*

| Bit | Name | Meaning |
|---|---|---|
| `0x0010` | MulticastRetransmit | repairs are sent again to the group |
| `0x0008` | UnicastRetransmit | repairs can be sent straight to the requester |
| `0x0004` | Draining | shutting down: do not start using this cache |
| `0x0002` | HasParent | on a miss, this cache asks a cache upstream of it |

A listener sorts the caches it has heard by tier, lowest first, then by
preference, highest first. The operator must set tiers on purpose. A set
of caches left at the default all claim to be nearest the source, and the
order in which they are tried is then arbitrary.

A worked beacon, from a cache at `2001:db8:0:1::20`:

```text
0000  e3e1f3e8 02bf2005 20010db8 00000001
0016  00000000 00000020 24540080 003c0010
0032  6a1b2c3d 00000000 00000000 00000000
0048  00000000 00000000
```

Message type `20`, scope `05` (site: the beacon was sent to
`FF05::B:FFFD`), the address at offset 8, the port at offset 24, tier
`00`, preference `80` (128), interval `003c` (60 seconds), flags `0010`
(repairs go to the group), instance `6a1b2c3d`.

A listener refuses a beacon or a repair message whose protocol version
is not `0x02BF` (`shard-listener` from v1.40.0). Beacons and repair
messages are unsigned; Chapter 14, *Threats*, says in one
place what that leaves open and what bounds it.

### The request

![The 64-byte NACK](figures/brc-126-nack.svg)

*Figure 5-9. NACK, the repair request.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 4 | Network magic | `0xE3E1F3E8` |
| 4 | 2 | Protocol version | `0x02BF` |
| 6 | 1 | Message type | `0x10` |
| 7 | 1 | Flags | bit `0x01` Proxied: sent by a cache on behalf of receivers below it. Other bits zero |
| 8 | 8 | HashKey | the flow |
| 16 | 8 | StartSeq | the first missing number |
| 24 | 8 | EndSeq | the last missing number. Equal to StartSeq today: one request names one frame |
| 32 | 32 | SubtreeID | informational on the transaction plane. Zero on the object plane, where a flow mixes topics and the requester cannot know which topic the missing frame had |

The request is a unicast UDP datagram to the address and port from the
beacon. The cache looks the frame up by the 16 bytes HashKey and SeqNum.
A listener does not ask at the instant it sees a gap. It waits a short
random time first, because on a busy branch many listeners see the same
gap at the same moment, and one repair sent to the group fills it for all
of them.

### The three answers

![The 16-byte answer to a NACK](figures/brc-126-response.svg)

*Figure 5-10. MISS, ACK and THROTTLED share one 16-byte layout.*

| Type | Name | Flags | SeqNum | Means | The listener then |
|---|---|---|---|---|---|
| `0x11` | MISS | zero | 0 | the frame is not in this cache | asks the next cache at once |
| `0x12` | ACK | `0x01` a copy was sent to the group; `0x02` a copy was sent to you | the frame's number | the frame was found and sent | keeps the gap open until the frame itself arrives |
| `0x13` | THROTTLED | low four bits: a wait, as a power of two | the number asked for | too many requests of this kind just now; a repair for this gap may already be on its way | waits and asks the same cache again |

An ACK reports that a copy was sent, not that it arrived. The reference
listener never closes a gap on an ACK alone: it keeps the gap until the
frame is in hand, and if the frame does not come it counts a failed round
and asks again. A repair lost on the same bad link is therefore asked for
again and not silently forgotten.

THROTTLED is a flow-control signal from a healthy cache. The suggested
wait is 125 ms shifted left by the number in the flags: 2 gives about
half a second, 3 about one second, 4 about two. A listener holds the gap
for that time and asks the same cache; it does not move to another cache
and does not count a failure. A cache is not required to send THROTTLED.
It never answers a source it is shedding as abusive, so that it cannot be
used to bounce traffic at a third party; and since every answer is 16
bytes to a 64-byte request, the exchange can never amplify.

The request for frame 43 of the flow of section 5.4, and its answers:

```text
NACK
0000  e3e1f3e8 02bf1000 1da281bf e15ffa98
0016  00000000 0000002b 00000000 0000002b
0032  00000000 00000000 00000000 00000000
0048  00000000 00000000 00000000 00000000

ACK, a copy was sent to the group
0000  e3e1f3e8 02bf1201 00000000 0000002b

MISS
0000  e3e1f3e8 02bf1100 00000000 00000000

THROTTLED, wait about half a second
0000  e3e1f3e8 02bf1302 00000000 0000002b
```

In the NACK: type `10`, flags `00`, the HashKey `1da281bfe15ffa98`, start
and end both `2b` (43), and a zero SubtreeID because this is an object
flow.

### The exchange, end to end

![Loss and repair of one frame](figures/ch05-repair-ladder.svg)

*Figure 5-11. Frame 43 is lost on the way to one listener and repaired
from a cache.*

The repair copy is the original frame, byte for byte, with its original
HashKey and SeqNum. Sent to the group, it fills the gap at every listener
that had it, including those that had not asked yet. Listeners that
already had the frame recognize the flow and number and drop the
duplicate.

![The states of a gap](figures/ch05-gap-states.svg)

*Figure 5-12. The life of one gap.*

| Event | What the listener does |
|---|---|
| The frame arrives on the group | closes the gap, whatever state it is in |
| The frame arrives unicast from the cache | takes it into the normal receive path; the gap closes |
| MISS | asks the next cache of the same tier, then the next tier, without waiting. A MISS from the last cache counts as a failed round |
| ACK, but no frame within the wait | counts a failed round and backs off |
| THROTTLED | holds the gap for the hinted wait and asks the same cache. No failed round |
| No answer | counts a failed round and backs off; the wait doubles each round up to a limit |
| Failed rounds reach the limit, or the gap is too old | drops the gap and records it as unrecovered |

The limits are settings. In the reference listener the first request
waits a random time of up to 200 ms, the backoff starts at 500 ms and
doubles to at most 5 seconds, a gap is given up after 5 failed rounds or
10 minutes, and a cache keeps a transaction or object frame for 60
seconds.

### Why loss is local

![Loss on one branch of a multicast tree](figures/ch05-loss-local.svg)

*Figure 5-13. A frame lost on one link is missing only below that link.*

A multicast frame is copied at each router toward the receivers that
joined. A frame dropped on one link is missing for the receivers below
that link and for nobody else. Receivers elsewhere see every number and
send nothing. The sender is never asked: it has no part in repair and
needs no state about its receivers.

Repair is local for the same reason. A listener asks the nearest cache
that announced itself to it. That cache joined the same groups from a
slightly different place in the tree, and usually has the frame. Tiers
order the search outward: same site first, then one step toward the
source, and so on.

There is one case this cannot cover by itself. A cache that sits below
the same lossy link missed the same frames as its listeners, and every
cache they can hear answers MISS. Two tools extend the reach:

- **Asking upward.** A cache configured with an upstream cache, and
  advertising HasParent, answers MISS to its listener at once and then
  asks the upstream cache itself, with the Proxied flag set. The upstream
  cache answers a proxied request with a unicast copy, because the asking
  cache may not be on its groups. The asking cache stores the frame and
  sends it to its own groups, and the listeners' gaps fill. A cache never
  passes a proxied request on, so the chain is one step long. This is off
  unless configured.
- **Wider beacons.** A cache may beacon at organization or global scope
  as well as site scope, so that listeners in other sites can find it.

### When repair fails

If no cache that a listener can reach has the frame, the gap ends as
unrecovered. The listener counts it, with the reason, and moves on.
Nothing is invented and nothing blocks: later frames of the flow are
delivered as they come.

What that means depends on what was lost. A lost transaction frame or
small object is one missing item. A lost fragment leaves its object
incomplete: the reassembly slot asks for the fragments it lacks, and if
they cannot be had it is discarded, so the whole object is missing. In both cases the application above
can tell, because the loss was counted, and can fetch the item some
other way if it needs it. The network's promise is narrower than
"nothing is ever lost": every frame is numbered, every gap is noticed,
repair is attempted, and a loss that could not be repaired is reported
and never hidden.

> **Privacy and provenance.** A repair request tells the cache which
> flow and number a listener lacks, and nothing else; it is unicast and
> goes only to that cache. A repair copy is the original frame, so
> whatever a receiver could check about the first copy it can check
> about the repair. None of the repair messages is signed. A cache
> protects itself by limiting request rates per source, per flow, per gap
> and per group, and an operator limits which addresses may send requests
> at all (chapter 9).

## Summary

| Subject | What to remember |
|---|---|
| Plane | a range of group indexes with its own shard key; the top hex digit of the index names it. `0x0` transactions, `0x1` BEEF objects |
| Object group | `0x1000` + top bits of SHA-256(topic name) |
| BEEF object frame | frame version `0x09`; the transaction frame's layout with DeliverCount at 7, ContentID at 8, TopicID at 56 |
| ContentID | SHA-256 twice over the payload; never a transaction ID |
| Flow on the object plane | sender and group; the topic is not part of it |
| Submission record | `0xBEEF`, version, 1 to 15 names, object length, object. One record, one frame, one group |
| DeliverCount | how many leading names an edge may match; 1 from an open door. The rest are labels |
| Delivery record | matched TopicID, length, the payload unchanged |
| Filtering | network: group. Edge: topic, then encoding |
| Large objects | fragments as in chapter 3, original version `0x09`, names in fragment 0 |
| Gap | a missing SeqNum in a flow, seen when a later frame arrives |
| ADVERT `0x20` | 56 bytes; where to ask, tier, preference, interval, flags |
| NACK `0x10` | 64 bytes; HashKey and one SeqNum |
| MISS `0x11`, ACK `0x12`, THROTTLED `0x13` | 16 bytes; not here, sent, wait |
| Local loss | only receivers below the lossy link have a gap; the sender is not involved |
| Failed repair | counted and reported as unrecovered |

## Review questions

1. A group address ends in `2A07`. Which plane is it on? What about
   `FFFD`?
2. The object plane runs with 6 shard bits. A topic's ID starts
   `B3 5C`. What is the group index?
3. A record names four topics and arrives at an open door. How many
   frames are sent, to which group, and who receives the object?
4. Why is the ContentID computed over the record and not over the
   transaction inside it?
5. Two topics hash to the same group. A listener sees SeqNum 10, then
   12, on that group's flow from one sender. Does it know which topic
   frame 11 belonged to? Does it need to?
6. Why does the record list the topic names before the object?
7. A listener sends a NACK and receives an ACK with flags `0x01`. Is the
   gap closed?
8. What does a listener do differently after a MISS and after a
   THROTTLED?
9. A link between two routers drops a frame. Which receivers send a
   NACK? What does the sender do?
10. Every cache a listener can hear answers MISS for a frame. Name two
    ways the frame can still be recovered, and say what happens if
    neither is in place.
11. What in a BEEF object frame can a receiver verify, and what does that
    tell it about who published the object?

### Answers

1. `0x2A07` has domain `0x2`: a reserved plane, on which nothing is sent
   yet. `0xFFFD` is the beacon control group; domain `0xF` is never a
   plane.
2. The top 6 bits of `0xB3` (`1011 0011`) are `101100` = 44 = `0x2C`. The
   index is `0x1000 + 0x2C = 0x102C`.
3. One frame, to the first topic's group. DeliverCount is 1, so only
   subscribers that chose the first topic receive it. They see all four
   names in the payload; the other three are labels.
4. The ContentID is the identity of what was submitted. The same
   transaction with a newer proof, or the same object under other names,
   is a different submission and must not be dropped as a duplicate or
   mixed into another object's reassembly.
5. No, and it does not need to. The flow is the sender and the group.
   The NACK names HashKey and SeqNum 11 and carries a zero SubtreeID; the
   cache finds the frame by those two values.
6. So that fragment 0 carries every name. An edge can decide from the
   first fragment that nobody chose the object and drop the rest without
   reassembling.
7. No. The ACK says a copy was sent to the group. The gap closes when
   the frame arrives. If it does not, the listener counts a failed round
   and asks again.
8. After a MISS it asks the next cache immediately. After a THROTTLED it
   waits the hinted time and asks the same cache, and the wait does not
   count against the retry budget.
9. Only the receivers below that link, and only once a later frame of
   the flow shows them the gap. The sender does nothing; it is not told.
10. A cache with an upstream configured asks it with a proxied NACK and
    then sends the frame to its own groups; or a cache farther out
    beacons at a wider scope so the listener can find it. With neither,
    the gap ends as unrecovered and is counted.
11. That the payload hashes to the ContentID, and that the BEEF object's
    own proofs tie its transactions to block headers. Neither says who
    published it: the header is unsigned and the HashKey is an unkeyed
    hash.

## Specifications

| Document | Used for |
|---|---|
| [BRC-148](../brc-148-shard-domain-beef-plane.md), Multicast Shard Domain Partitioning and the BEEF Object Plane | sections 5.1, 5.5 and the flow rule of 5.2 |
| [BRC-149](../brc-149-beef-object-frame.md), Multicast BEEF Object Frame Format | sections 5.2 to 5.4 and 5.6 |
| BRC-62, BRC-95, BRC-96 | the BEEF encodings and their markers |
| [BRC-130](../brc-130-fragmentation.md), Multicast Transaction Frame Fragmentation | section 5.6 (chapter 3 covers it in full) |
| [BRC-126](../brc-126-retransmission-protocol.md), Multicast Transaction NACK Retransmission Protocol | section 5.7 |
| [BRC-129](../brc-129-multicast-addressing.md), IPv6 Multicast Group Address Assignments | the beacon group (chapter 2 covers addressing in full) |

The design companions of these BRCs are in
[docs/](../README.md),
with the note on one crossing per site ([deliver-once.md](../deliver-once.md)). The reference
encoders are in
[shard-common](https://github.com/lightwebinc/shard-common) (`frame`,
`objfmt`, `seqhash`, `shard`) and
[shard-listener](https://github.com/lightwebinc/shard-listener) (`nack`,
`discovery`).
