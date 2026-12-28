# Chapter 3: Transaction frames and fragmentation

## In this chapter

After this chapter you will be able to:

- decode the 92-byte header of a transaction frame by hand, and say who
  wrote each field
- work out which multicast group a transaction is sent to from its
  transaction ID
- tell a raw transaction payload from one in Extended Format
- compute how much payload fits in one packet on a given path, and how
  many fragments a larger payload needs
- decode a fragment header and follow a payload through reassembly
- recognize the older 44-byte frame when you meet it

All integers in frame headers are big-endian. The integers inside a
transaction keep the transaction's own little-endian encoding.

## 3.1 What a frame is for

A sender has a transaction. Many receivers want it, each for a different
reason, and none of them should have to ask for it. The network's job is
to carry that transaction once to every receiver that joined the right
multicast group, and to let each receiver notice if one went missing.

The frame is the small fixed header that makes this possible. It is put
in front of the transaction and sent as one UDP datagram to an IPv6
multicast group. The header answers four questions without anyone having
to parse the transaction:

| Question | Field that answers it |
|---|---|
| Is this ours, and which layout is it? | network magic, protocol version, frame version |
| Which transaction is this, and so which group? | transaction ID |
| Which stream of frames does it belong to, and is one missing? | HashKey, SeqNum |
| Which batch does the sender put it in? | subtree ID |

## 3.2 The transaction frame

![The 92-byte header of a transaction frame](figures/brc-124-frame.svg)

*Figure 3-1. The transaction frame. One row is 16 bytes; offsets are on
the left.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 4 | Network magic | `0xE3E1F3E8`. Every frame and control message in this guide starts with it, so a filter or a capture tool can pick them out by four bytes |
| 4 | 2 | Protocol version | `0x02BF` (703). Informational |
| 6 | 1 | Frame version | `0x02`. This byte selects the layout of everything after it. Table 3-1 lists every value |
| 7 | 1 | Reserved | `0x00` |
| 8 | 32 | Transaction ID | the 256-bit ID, in the byte order it is hashed in (not the reversed order that block explorers print) |
| 40 | 8 | HashKey | names the flow this frame belongs to. Zero until the ingress proxy stamps it |
| 48 | 8 | SeqNum | the frame's number within its flow, starting at 1. Zero until stamped |
| 56 | 32 | Subtree ID | a 32-byte batch name chosen by the sender. All zeros when unset |
| 88 | 4 | Payload length | number of payload bytes that follow |
| 92 | varies | Payload | one serialized transaction, with no further wrapping |

The header was laid out so that the 32-byte and 8-byte fields start on
8-byte boundaries. Equipment that only needs the flow fields can read
them at fixed offsets 40 and 48 in every frame kind in this chapter and
the next.

*Table 3-1. Frame versions (byte 6). Message types `0x10` and above at
the same byte are control messages, not frames; chapter 4 covers `0x30`
and `0x40`, chapter 5 the repair messages `0x10` to `0x20`.*

| Byte 6 | Frame | Header | Chapter |
|---|---|---|---|
| `0x01` | legacy transaction frame | 44 bytes | 4 (section 3.9) |
| `0x02` | transaction frame, raw or Extended Format payload | 92 bytes | 4 |
| `0x03` | fragment of a larger frame | 104 bytes | 4 |
| `0x04` | block frame | 92 bytes | 5 |
| `0x05` | subtree data frame | 92 bytes | 5 |
| `0x06` | anchor transaction frame | 92 bytes | 5 |
| `0x07` | block header frame | 92 bytes | 5 |
| `0x08` | bundle of small transactions | 66 bytes | 5 |
| `0x09` | BEEF object frame | 92 bytes | 6 |

A receiver that meets a frame version it does not know drops the frame.

## 3.3 Who writes which field

![Who writes which field of a transaction frame](figures/ch03-stamping.svg)

*Figure 3-2. The sender builds the frame; the ingress proxy stamps two
fields; nothing after that changes a byte.*

Three roles touch a frame.

**The sender** (a miner, a wallet service, any producer of transactions)
fills in the transaction ID, the subtree ID if it uses one, the payload
length and the payload. It leaves HashKey and SeqNum at zero.

**The ingress proxy** is the first station of the network. It reads the
transaction ID to choose the group (section 3.4), then writes two fields
in place:

- **HashKey** is a 64-bit hash (XXH64) over 52 bytes: the sender's
  16-byte IPv6 address, the group index as a 4-byte big-endian integer,
  and the 32-byte subtree ID. Every frame from the same sender, to the
  same group, in the same subtree gets the same HashKey. That triple is
  a *flow*.
- **SeqNum** is the next number in that flow: 1, 2, 3 and so on.

The proxy then sends the frame to the group. It does not re-encode it.
A sender is expected to leave both fields at zero: by default the proxy
refuses a transaction frame that arrives with a sequence number already
set, and it computes HashKey itself from the source address it saw, so
a sender cannot claim another sender's flow.

**The listener** is the receiving station. It keeps the last SeqNum it
saw for each HashKey. If the next frame in a flow is not the last number
plus one, a frame is missing, and the listener asks for it by the pair
(HashKey, SeqNum). That pair is 16 bytes and is the whole lookup key a
retry endpoint needs. Chapter 5, The object plane, gaps and repair, covers
the repair exchange.

> **Privacy and provenance.** A transaction frame is not encrypted and
> not signed, and it does not need to be for what it carries. The
> transaction ID is the double SHA-256 of the transaction, so a receiver
> can check that the payload is the transaction the header names: the
> content proves itself. What the frame does not prove is who sent it.
> HashKey is a hash for grouping frames, not a signature; anyone can
> compute it. Knowing the sender comes from the network around the frame:
> source-specific groups tie a group to the addresses allowed to send to
> it (chapter 2, Addressing scopes).

## 3.4 From transaction ID to group

A deployment splits transactions over 2^n *shard groups*, where n is the
number of shard bits, from 0 to 12. The group index is the top n bits of
the transaction ID:

```text
group index = (first 4 bytes of the transaction ID, as a big-endian integer) >> (32 - shard bits)
```

The index goes in the last 16 bits of the group address, after the
group ID `B`:

```text
FF05::B:<index>      site scope
FF0E::B:<index>      global scope
```

The same address form is used whether receivers join any source or a
named source. Chapter 2, Addressing scopes, explains the scopes, the
group ID and source-specific joins. What matters here is that the choice
needs nothing but the frame: any station can recompute it, and a
receiver that wants one sixteenth of the traffic joins one of sixteen
groups.

The subtree ID plays no part in choosing the group. It divides the
frames within a group into separate flows, so that a receiver filtering
on subtrees still sees an unbroken sequence in each flow it keeps.

## 3.5 A worked example

A sender at `2001:db8:0:1::10` sends an 85-byte transaction into a
deployment with 4 shard bits (16 groups). These bytes were produced by
the reference encoder; `tools/examples-ch03-04` builds every example in
this chapter and the next.

As the sender hands it to the proxy:

```text
0000  e3e1f3e8 02bf0200 de751774 a6ce14e4
0016  678938b8 29b8b069 d9d150ba 1950a4dd
0032  26ce835f f8ab858f 00000000 00000000
0048  00000000 00000000 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000055 01000000
0096  014bf512 2f344554 c53bde2e bb8cd2b7
0112  e3d1600a d631c385 a5d7cce2 3c778545
0128  9a000000 0000ffff ffff01e8 03000000
0144  00000019 76a914db c1b4c900 ffe48d57
0160  5b5da5c6 38040125 f65db088 ac000000
0176  00
```

Decode the header a field at a time:

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 0 | `e3e1f3e8` | Network magic | ours |
| 4 | `02bf` | Protocol version | 703 |
| 6 | `02` | Frame version | a transaction frame, 92-byte header |
| 7 | `00` | Reserved | |
| 8 | `de751774 ... f8ab858f` | Transaction ID | 32 bytes |
| 40 | `00000000 00000000` | HashKey | not stamped yet |
| 48 | `00000000 00000000` | SeqNum | not stamped yet |
| 56 | 32 bytes of `00` | Subtree ID | unset |
| 88 | `00000055` | Payload length | 85 |
| 92 | `01000000 01 ...` | Payload | the transaction |

The payload is an ordinary serialized transaction: version 1
(`01000000`, little-endian), one input (`01`) that spends output 0 of a
previous transaction with an empty unlocking script and sequence
`ffffffff`, one output (`01`) of 1000 satoshis (`e803000000000000`) with
a 25-byte locking script (`19`, then `76a914 ... 88ac`), and lock time 0.

**The group.** The first four bytes of the transaction ID are
`de751774`. With 4 shard bits the index is the top 4 bits: `0xD`, 13.
At site scope the frame goes to `FF05::B:D`.

**The stamp.** The proxy hashes the sender address, the index 13 and the
zero subtree ID, and this is the seventh frame of that flow:

```text
0000  e3e1f3e8 02bf0200 de751774 a6ce14e4
0016  678938b8 29b8b069 d9d150ba 1950a4dd
0032  26ce835f f8ab858f 0574bddd 22b6fe67
0048  00000000 00000007 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000055 01000000
0096  014bf512 2f344554 c53bde2e bb8cd2b7
0112  e3d1600a d631c385 a5d7cce2 3c778545
0128  9a000000 0000ffff ffff01e8 03000000
0144  00000019 76a914db c1b4c900 ffe48d57
0160  5b5da5c6 38040125 f65db088 ac000000
0176  00
```

Only bytes 40 to 55 changed: HashKey is now `0574bddd22b6fe67` and
SeqNum is 7. The frame is 177 bytes; with the UDP and IPv6 headers the
packet is 225 bytes.

## 3.6 Extended Format payloads

A transaction can be serialized in two ways. The raw form names each
input's previous output but does not carry it. Extended Format adds, to
each input, the value and locking script of the output it spends, so a
station can check the input's script and fee without looking anything
up.

The frame does not change. Extended Format is carried in the same
92-byte header with the same frame version `0x02`. The payload says
which form it is:

![The first ten bytes of an Extended Format payload](figures/brc-128-ef-payload.svg)

*Figure 3-3. The marker that tells the two payload forms apart.*

Look at payload bytes 4 to 9, which are frame bytes 96 to 101. If they
are `00 00 00 00 00 EF`, the payload is in Extended Format. Anything
else is a raw transaction. The marker cannot be mistaken for a raw
transaction, because in a raw transaction byte 4 begins the input count
and a count of zero inputs is not a valid transaction.

Here is the same transaction as section 3.5, in Extended Format, as the
eighth frame of the flow:

```text
0000  e3e1f3e8 02bf0200 de751774 a6ce14e4
0016  678938b8 29b8b069 d9d150ba 1950a4dd
0032  26ce835f f8ab858f 0574bddd 22b6fe67
0048  00000000 00000008 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 0000007d 01000000
0096  00000000 00ef014b f5122f34 4554c53b
0112  de2ebb8c d2b7e3d1 600ad631 c385a5d7
0128  cce23c77 85459a00 00000000 ffffffff
0144  88130000 00000000 1976a914 3f79bb7b
0160  435b0532 1651daef d374cdc6 81dc06fa
0176  88ac01e8 03000000 00000019 76a914db
0192  c1b4c900 ffe48d57 5b5da5c6 38040125
0208  f65db088 ac000000 00
```

Three things to notice:

| What | Value |
|---|---|
| Marker at frame offset 96 | `00000000 00ef` |
| Payload length | `0000007d`, 125 bytes: 40 more than the raw form, the spent output's 8-byte value (`8813000000000000`, 5000 satoshis), a 1-byte script length and its 25-byte script, plus the 6-byte marker |
| Transaction ID | unchanged. The ID is always the hash of the raw form, so both forms of one transaction go to the same group |

Because nothing in the header differs, proxies, listeners and repair
caches handle both forms without knowing which they hold. Only the final
consumer has to pick a parser. Both forms can be mixed on one group.

## 3.7 How much fits in a packet

![A frame inside UDP, IPv6 and Ethernet](figures/ch03-encapsulation.svg)

*Figure 3-4. Encapsulation, and the arithmetic for a 1500-byte path.*

A frame is the payload of one UDP datagram in one IPv6 packet. IPv6
routers do not fragment packets in transit, and relying on IPv6
fragmentation at the source for multicast is fragile, so the network
never sends a packet larger than the path allows. The arithmetic is:

```text
largest whole payload = path MTU - 40 (IPv6) - 8 (UDP) - 92 (frame header) = path MTU - 140
```

| Path MTU | Largest payload in a whole frame | Fragment data per fragment |
|---|---|---|
| 1280 (IPv6 minimum) | 1140 | 1128 |
| 1500 (Ethernet) | 1360 | 1348 |
| 9000 (jumbo) | 8860 | 8848 |

The path MTU is the smallest MTU on the whole path, not the MTU of the
local interface. A tunnel takes its own headers out of the outer MTU, so
the MTU inside a tunnel is smaller than the link's. The proxy is
configured with one value for this, 1500 unless set otherwise; setting
it to the real path value is one of the first things to get right in a
deployment (chapter 7, Physical design, and chapter 11, The Internet at
large).

Most transactions are a few hundred bytes and fit. For the ones that do
not, the network has its own fragmentation, built so that a lost piece
can be repaired on its own.

## 3.8 Fragmentation

![Fragmentation and reassembly](figures/ch03-fragmentation.svg)

*Figure 3-5. The proxy cuts; the listener puts back together.*

When a payload is larger than the path allows, the ingress proxy cuts it
into fragments and sends each one as a *fragment frame*:

![The 104-byte header of a fragment frame](figures/brc-130-fragment.svg)

*Figure 3-6. The fragment frame.*

Bytes 0 to 91 keep the transaction frame's layout, so equipment that
reads the transaction ID, HashKey, SeqNum or subtree ID at their usual
offsets still reads the right values. Twelve bytes are added:

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 6 | 1 | Frame version | `0x03` |
| 7 | 1 | Message type | byte 7 of the original frame, carried through: `0x00` for a transaction frame; chapter 4 frames that use byte 7 keep their value here |
| 8 | 32 | Transaction ID | the ID of the whole object; the same on every fragment |
| 48 | 8 | SeqNum | each fragment gets its own number in the flow |
| 88 | 4 | Payload length | data bytes in *this* fragment |
| 92 | 4 | Original payload length | bytes in the whole payload |
| 96 | 2 | FragIndex | this fragment's position, from 0 |
| 98 | 2 | FragTotal | how many fragments there are |
| 100 | 1 | Original frame version | the frame version to rebuild: `0x02` (or `0x00`, read as `0x02`) transaction, `0x04` block, `0x05` subtree data, `0x09` BEEF object |
| 101 | 3 | Reserved | zeros |
| 104 | varies | Fragment data | a slice of the original payload |

### The grid

Fragments are cut on a fixed grid. With the fragment data size
`path MTU - 152` (40 + 8 + 104):

```text
FragTotal        = ceil(original payload length / fragment data size)
fragment i holds = bytes  i x size  to  (i + 1) x size - 1   of the payload
last fragment    = the remainder, at least 1 byte
```

Every fragment except the last is exactly the grid size. That lets a
receiver place a fragment from its index alone, in any order of
arrival, and lets it reject a fragment whose length does not fit the
grid.

### Each fragment is a frame in its own right

The proxy stamps each fragment with the flow's HashKey and its own
SeqNum. To the rest of the network a fragment is just another frame in
the flow: a listener detects a missing fragment by the gap in sequence
numbers, asks for that one number, and gets that one fragment back.
Nothing in the repair path knows about fragmentation.

### Worked example

A 3111-byte transaction from the same sender, on a 1500-byte path. Its
ID starts `a1de991e`, so with 4 shard bits it goes to group `0xA`,
`FF05::B:A`. The grid is 1348 bytes, so there are
ceil(3111 / 1348) = 3 fragments: 1348, 1348 and 415 bytes. The first
112 bytes of the first fragment:

```text
0000  e3e1f3e8 02bf0300 a1de991e b4385ee5
0016  eb778897 b49d35d0 665f9356 4610f0cd
0032  e2b5a73d 3596d717 1b66f094 4d334721
0048  00000000 00000014 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000544 00000c27
0096  00000003 02000000 01000000 01dbc1b4
....  (1340 more bytes)
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 6 | `03` | Frame version | a fragment |
| 7 | `00` | Message type | the original was a transaction frame |
| 8 | `a1de991e ... 3596d717` | Transaction ID | the whole transaction's ID |
| 40 | `1b66f094 4d334721` | HashKey | the flow |
| 48 | `00000000 00000014` | SeqNum | 20 |
| 88 | `00000544` | Payload length | 1348 bytes in this fragment |
| 92 | `00000c27` | Original payload length | 3111 |
| 96 | `0000` | FragIndex | 0 |
| 98 | `0003` | FragTotal | 3 |
| 100 | `02` | Original frame version | rebuild a transaction frame |
| 104 | `02000000 01 ...` | Fragment data | the start of the transaction |

The other two fragments differ only where they must:

| Fragment | SeqNum | Payload length | FragIndex | Datagram | IPv6 packet |
|---|---|---|---|---|---|
| 0 | 20 | 1348 | 0 | 1452 | 1500 |
| 1 | 21 | 1348 | 1 | 1452 | 1500 |
| 2 | 22 | 415 | 2 | 519 | 567 |

### Reassembly at the listener

1. **Open a slot.** The first fragment of an object opens a slot keyed
   by the ID at offset 8, with a buffer of the original payload length
   and one bit per fragment.
2. **Place.** Each fragment is copied to `FragIndex x grid size` and its
   bit is set. A repeat of a fragment already held is ignored. A
   fragment that does not fit the grid means the object cannot be
   rebuilt, and the whole object is dropped and counted.
3. **Complete.** When every bit is set the listener rebuilds a frame of
   the original version and passes it on as if it had arrived whole. For
   a transaction it can first check that the double SHA-256 of the
   payload equals the transaction ID.
4. **Give up, carefully.** A slot that is still incomplete after a short
   time (10 seconds by default) asks for its missing fragments by
   sequence number. It is kept while that repair is pending, up to a
   limit (2 minutes by default), and then discarded and counted.

Malformed fragments are dropped without a reply: an index not below the
total, a total of zero, an original length of zero or beyond the
receiver's object size limit, or a datagram shorter than its header.

> **Privacy and provenance.** Reassembly keeps the same check a whole
> frame has. Every fragment names the ID of the whole object, and the
> rebuilt payload can be hashed and compared with that ID before it is
> delivered, so a forged or damaged fragment cannot change what a
> receiver accepts as that transaction.

## 3.9 The legacy frame

An older frame layout is still accepted and forwarded as it is:

![The 44-byte header of the legacy transaction frame](figures/brc-12-legacy-frame.svg)

*Figure 3-7. The legacy frame, frame version `0x01`.*

It has the magic, the versions, the transaction ID and the payload
length, and nothing else:

```text
0000  e3e1f3e8 02bf0100 de751774 a6ce14e4
0016  678938b8 29b8b069 d9d150ba 1950a4dd
0032  26ce835f f8ab858f 00000055 01000000
....  (81 more bytes)
```

Without HashKey and SeqNum a legacy frame belongs to no flow, so a
receiver cannot detect that one was lost and cannot ask for it again.
Without a subtree ID it cannot be filtered by subtree. The proxy does
not upgrade it. Treat it as something to recognize in a capture, not
something to deploy.

## Summary

| Item | Value |
|---|---|
| Carried in | one UDP datagram, IPv6, to a multicast group |
| Network magic | `0xE3E1F3E8`, bytes 0 to 3 of every frame |
| Frame version | byte 6; `0x02` transaction, `0x03` fragment, `0x01` legacy |
| Transaction frame header | 92 bytes |
| Fragment frame header | 104 bytes (the 92, plus 12) |
| Legacy frame header | 44 bytes |
| Group choice | top *shard bits* bits of the transaction ID, as the last 16 bits of `FF0X::B:<index>` |
| Flow | sender address, group index, subtree ID; named by HashKey |
| Loss detection | SeqNum, counting from 1 in each flow |
| Stamped by | the ingress proxy; the sender leaves both at zero |
| Extended Format | same header and version; marker `00 00 00 00 00 EF` at payload bytes 4 to 9 |
| Largest whole payload | path MTU - 140 (1360 at 1500) |
| Fragment data size | path MTU - 152 (1348 at 1500) |
| Reassembly key | the ID at offset 8 |

## Review questions

1. A capture shows a UDP payload starting `e3 e1 f3 e8 02 bf 03 00`.
   What is it, and how long is its header?
2. A transaction ID begins `3c a0 91 5e`. The deployment uses 6 shard
   bits at site scope. Which group address is the frame sent to?
3. Which fields of a transaction frame does the ingress proxy write, and
   what does each one let a receiver do?
4. Two frames from the same sender go to the same group but have
   different subtree IDs. Do they share a sequence of SeqNum values?
   Why does that matter to a receiver that filters by subtree?
5. How does a consumer tell an Extended Format payload from a raw one?
   Why did Extended Format not need a new frame version?
6. A path has an MTU of 1440 bytes. What is the largest payload that
   travels as a whole frame? A 5000-byte payload is sent on that path:
   how many fragments, and how many data bytes in the last one?
7. The second of three fragments is lost. Describe how the receiver
   finds out and what it asks for.
8. Why can a listener place fragments that arrive out of order?
9. What can a receiver not do with a legacy frame that it can do with a
   transaction frame?
10. A frame's HashKey is correct for its sender, group and subtree. Does
    that prove who sent the frame? What in the frame can a receiver
    actually verify?

### Answers

1. A fragment frame (frame version `0x03`). Its header is 104 bytes.
2. `0x3CA0915E >> 26` = 15 = `0xF`, so `FF05::B:F`. (The top six bits of
   `0x3C` = `0011 1100` are `001111`.)
3. HashKey and SeqNum. HashKey lets a receiver group frames into flows;
   SeqNum lets it see that a frame of a flow is missing and name the one
   to ask for.
4. No. The subtree ID is part of the flow, so each subtree has its own
   HashKey and its own count. A receiver that keeps only some subtrees
   still sees every number in the flows it keeps, so filtering does not
   look like loss.
5. By the marker `00 00 00 00 00 EF` at payload bytes 4 to 9. The header
   layout is unchanged and the payload identifies itself, so stations
   that only read headers need no change.
6. 1440 - 140 = 1300 bytes. The grid is 1440 - 152 = 1288; ceil(5000 /
   1288) = 4 fragments; the last holds 5000 - 3 x 1288 = 1136 bytes.
7. Each fragment has its own SeqNum in the flow. The receiver sees the
   first and third numbers with one missing between them and asks for
   that (HashKey, SeqNum). If no later frame arrives to reveal the gap,
   the reassembly slot's timer asks for the missing fragment instead.
8. Fragments lie on a fixed grid, so the byte position is
   `FragIndex x grid size`, and the grid size follows from the original
   length and the total.
9. Detect loss and ask for repair (no HashKey or SeqNum), and filter by
   subtree (no subtree ID).
10. No. HashKey is an unkeyed hash of values anyone can know. A receiver
    can verify that the payload hashes to the transaction ID in the
    header. Who sent it is established outside the frame (chapter 2).

## Specifications

| Document | Used for |
|---|---|
| [BRC-124](../brc-124-frame-format.md), Multicast Transaction Frame Format | sections 3.2 to 3.5, 3.9 |
| [BRC-128](../brc-128-ef-frame-format.md), Multicast Extended Transaction Frame Format | section 3.6 |
| BRC-30, Transaction Extended Format | the payload of section 3.6 |
| [BRC-129](../brc-129-multicast-addressing.md), IPv6 Multicast Group Address Assignments | section 3.4 (chapter 2 covers it in full) |
| [BRC-130](../brc-130-fragmentation.md), Multicast Transaction Frame Fragmentation | sections 3.7 and 3.8 |
| [BRC-126](../brc-126-retransmission-protocol.md), retransmission | what HashKey and SeqNum are for (chapter 5 covers it in full) |

The design companions of these BRCs are in
[docs/](../README.md);
the reference encoders are in
[shard-common](https://github.com/lightwebinc/shard-common) (`frame`,
`seqhash`, `shard`).
