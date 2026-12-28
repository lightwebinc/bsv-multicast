# Chapter 4: Block, subtree, header, manifest and bundle frames

## In this chapter

After this chapter you will be able to:

- tell every frame kind apart from bytes 6 and 7, and say which
  multicast group carries it and why
- decode a block frame and the block object inside it
- decode a subtree data frame in both of its payload forms, and relate
  it to the subtree object used on push links
- explain why anchor transactions and block headers get frames of their
  own
- read a subtree group announcement and a shard manifest, including the
  manifest's flags and optional sections
- decode a bundle and work out how many small transactions fit in one

Chapter 3, Transaction frames and fragmentation, is assumed: the 92-byte
header, HashKey, SeqNum, the group rule and the fragment frame are used
here without being explained again. All header integers are big-endian.

## 4.1 More than transactions

Transactions are the bulk of the traffic, and chapter 3 showed how they
are spread over shard groups so that a receiver can take a part of
them. A working network needs a few more things to travel, and they
cannot be sharded the same way:

- **Blocks.** Every receiver needs every block, whichever shards it
  follows.
- **Subtrees.** A block names its transactions through subtrees, each a
  Merkle tree over an ordered list of transaction IDs. A receiver that
  assembles or checks blocks needs those lists.
- **Anchor transactions.** The first transaction of a chain that others
  build on must reach everyone, wherever its ID would have sharded it.
- **Block headers alone**, for consumers that need nothing more.
- **Statements by the network about itself**: which subtrees belong to
  which group of interest, and how many shard bits are in use.
- **Bundles**, which pack many small transactions into one datagram.

Each has its own frame or control message and, where needed, its own
*network service group*: a group index taken from the top of the 16-bit
index space, far above the shard indexes.

![Which multicast group carries which frame](figures/ch04-groups.svg)

*Figure 4-1. Frames and the groups that carry them.*

The rule behind the figure: a frame goes to a shard group when a
receiver may choose not to have it, and to a service group when everyone
with that role needs it.

## 4.2 One header, several uses

Five frame kinds share the 92-byte header of the transaction frame.
Only three places change: the frame version at byte 6, the use of byte
7, and what the two 32-byte slots hold. The flow fields at offsets 40
and 48 never move.

*Table 4-1. The 92-byte header family.*

| Byte 6 | Frame | Byte 7 | Offset 8 (32 bytes) | Offset 56 (32 bytes) | Group index used for HashKey |
|---|---|---|---|---|---|
| `0x02` | transaction | reserved, `0x00` | transaction ID | subtree ID | the shard index |
| `0x04` | block | message type: `0x01` block | block hash | zeros | `0xFFFE` |
| `0x05` | subtree data | message type: `0x01` hashes only, `0x02` full nodes | subtree root | zeros | `0xFFFB`, with the subtree root as the subtree part |
| `0x06` | anchor transaction | reserved, `0x00` | transaction ID | zeros | `0xFFF9` (a flow name only) |
| `0x07` | block header | reserved, `0x00` | block hash | zeros | `0xFFFA` |

The zeros at offset 56 are deliberate padding. Keeping every header at
92 bytes means one read routine, one stamping routine and one repair
cache serve all of them.

The last column needs a word. HashKey is computed over the sender
address, a group index and a subtree ID (section 3.3). Block frames and
anchor frames are sent to the *same* group, `0xFFFE`, but must not share
one count of sequence numbers, or a receiver could not tell which kind
went missing. So the anchor flow uses `0xFFF9` in the hash while still
being sent to `0xFFFE`. `0xFFF9` is never a destination address. A
second such value, `0xFFF8`, belongs to a retired message (section 4.4).

## 4.3 Blocks

### The block frame

![The 92-byte header of a block frame](figures/brc-131-block-frame.svg)

*Figure 4-2. The block frame, frame version `0x04`.*

A block frame is sent to the block broadcast group, index `0xFFFE`. The
specification gives the global-scope address `FF0E::B:FFFE` as the
normal posture, so that blocks cross site boundaries; an implementation
builds the address from the deployment's configured scope, so a
site-scoped deployment sends to `FF05::B:FFFE`. Every listener joins
this group.

Byte 7 is the message type, `0x01` (section 4.4 covers the one other
value). The content ID at offset
8 is the block hash: the double SHA-256 of the 80-byte block header that
begins the payload. The payload is one *block object*, carried exactly
as the sender supplied it.

### The block object

![The block object](figures/brc-144-block-object.svg)

*Figure 4-3. The block object. Rows after a variable-length field are
labeled with the count of fixed bytes since it, because their offset
depends on the lengths before them.*

| Size | Field | Meaning |
|---|---|---|
| 80 | Block header | the standard header (Figure 4-4) |
| 8 | TransactionCount | transactions the block commits to |
| 8 | SizeInBytes | serialized size of the whole block |
| 8 | SubtreeCount (M) | number of subtree roots that follow |
| 32 x M | SubtreeHashes | the subtree roots, in the order used to build the block's Merkle root |
| varies | Coinbase | the full coinbase transaction. It has no length prefix: a reader parses it as a transaction and continues after it |
| 8 | Height | the block height |
| 8 | CoinbaseBUMPLen | length of the Merkle path that follows; may be 0 |
| varies | CoinbaseBUMP | the Merkle path of the coinbase |

The fixed part up to SubtreeCount is 104 bytes. The smallest object is
120 bytes plus the coinbase. An object that ends after the subtree
roots, with no coinbase, is malformed.

![The 80-byte block header](figures/block-header-80.svg)

*Figure 4-4. The block header. Its integers are little-endian, as in the
chain itself.*

The same object is used in two places. On a push link, a byte stream
from a producer to an ingress proxy or from a listener to a consumer, it
travels bare: its own counts say where it ends. On the multicast
network it is the payload of a block frame. Nothing is added or dropped
in between, so the consumer at the far edge receives the same bytes the
producer sent.

### What the network does with a block frame

| Step | At | What happens |
|---|---|---|
| 1 | ingress proxy | a block object is accepted only on the proxy's block ingress, a privileged ingress kept apart from the transaction ingress; a ready-made block frame arriving on a transaction socket is refused |
| 2 | ingress proxy | the header's proof of work is checked (on by default) |
| 3 | ingress proxy | a block hash already seen is dropped as a duplicate |
| 4 | ingress proxy | HashKey and SeqNum are stamped for the flow (sender, `0xFFFE`, zeros) |
| 5 | ingress proxy | the frame is cut into fragments with original frame version `0x04` and byte 7 carried through. A block object holds the coinbase and often a Merkle path, so it is usually larger than one packet |
| 6 | listener | fragments are reassembled, the block frame is passed through the listener's block gate and delivered; gaps are tracked on the flow as for any frame |
| 7 | retry endpoint | block frames are kept longer than transaction frames (10 minutes by default, against 60 seconds) and a repair is sent back to the block group |

Block frames skip shard and subtree filtering: every listener delivers
every block.

> **Privacy and provenance.** A block frame carries the strongest proof
> in this chapter, and it is not a signature. The 80-byte header is
> proof of work: any station can hash it, compare the result with the
> target in the header, and know that real cost stands behind it,
> without knowing or trusting the sender. The content ID lets a station
> match the frame to that header, and the Merkle path ties the coinbase
> to the header's Merkle root. This is why the amber color for proof
> appears in Figures 4-3 and 4-4 and nowhere in chapter 3.

### Worked example

A block object with two subtree roots, an 89-byte coinbase, height
1,000,000 and no Merkle path. (The header here is made up for the
example and carries no real proof of work.)

```text
0000  00000020 01ba4719 c80b6fe9 11b091a7
0016  c05124b6 4eeece96 4e09c058 ef8f9805
0032  daca546b e7cf46a0 78fed4fa fd0b5e3a
0048  ff144802 b853f8ae 459a4f0c 14add331
0064  4b7cc3a6 00b95569 ffff001d 2a000000
0080  00000000 00000003 00000000 000002bc
0096  00000000 00000002 9d1e0e2d 9459d065
0112  23ad13e2 8a4093c2 316baafe 7aec5b25
0128  f30eba2e 113599c4 4d7b3ef7 300acf70
0144  c892d832 7db8272f 54434adb c61a4e13
0160  0a563cb5 9a0d0f47 01000000 01000000
0176  00000000 00000000 00000000 00000000
0192  00000000 00000000 00000000 00ffffff
0208  ff040340 420fffff ffff0120 5fa01200
0224  00000019 76a914ef 6cbd2161 eaea7943
0240  ce8693b9 824d23d1 793ffb88 ac000000
0256  00000000 00000f42 40000000 00000000
0272  00
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 0 | `00000020 ... 2a000000` | Block header | 80 bytes; version `0x20000000`, then previous hash, Merkle root, time `0x6955B900`, bits `0x1D00FFFF`, nonce 42, each little-endian |
| 80 | `00000000 00000003` | TransactionCount | 3 |
| 88 | `00000000 000002bc` | SizeInBytes | 700 |
| 96 | `00000000 00000002` | SubtreeCount | 2 |
| 104 | `9d1e0e2d ... 113599c4` | SubtreeHashes[0] | first subtree root |
| 136 | `4d7b3ef7 ... 9a0d0f47` | SubtreeHashes[1] | second subtree root |
| 168 | `01000000 01 ... 00000000` | Coinbase | 89 bytes, found by parsing: version, one input with an all-zero previous output, one output of 312,500,000 satoshis, lock time |
| 257 | `00000000 000f4240` | Height | 1,000,000 |
| 265 | `00000000 00000000` | CoinbaseBUMPLen | 0, so nothing follows |

Wrapped in a block frame and stamped by the proxy as the third frame of
its flow:

```text
0000  e3e1f3e8 02bf0401 b43c960d da39233e
0016  22a266ee d550ee2a 99cca740 0458915a
0032  30101fd8 9e3daa19 aae0377f e8978a24
0048  00000000 00000003 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000111 00000020
0096  01ba4719 c80b6fe9 11b091a7 c05124b6
0112  4eeece96 4e09c058 ef8f9805 daca546b
0128  e7cf46a0 78fed4fa fd0b5e3a ff144802
0144  b853f8ae 459a4f0c 14add331 4b7cc3a6
0160  00b95569 ffff001d 2a000000 00000000
0176  00000003 00000000 000002bc 00000000
0192  00000002 9d1e0e2d 9459d065 23ad13e2
0208  8a4093c2 316baafe 7aec5b25 f30eba2e
0224  113599c4 4d7b3ef7 300acf70 c892d832
0240  7db8272f 54434adb c61a4e13 0a563cb5
0256  9a0d0f47 01000000 01000000 00000000
0272  00000000 00000000 00000000 00000000
0288  00000000 00000000 00ffffff ff040340
0304  420fffff ffff0120 5fa01200 00000019
0320  76a914ef 6cbd2161 eaea7943 ce8693b9
0336  824d23d1 793ffb88 ac000000 00000000
0352  00000f42 40000000 00000000 00
```

Byte 6 is `04`, byte 7 is `01`, the content ID `b43c960d ... 9e3daa19`
is the double SHA-256 of the 80 header bytes at offset 92, offset 56
holds 32 zero bytes, and the payload length `00000111` is 273. This
small example fits one packet. A real block object would be sent as
fragment frames with `04` at byte 100.

## 4.4 The retired coinbase message

Message type `0x02` at byte 7 of a block frame once carried a coinbase
transaction on its own, with `0xFFF8` as its flow name. It is no longer
produced: a coinbase is only valid together with its block, so it now
travels inside the block object. A listener drops such a frame by
default. The value is kept reserved and is never reused, so that blocks
and coinbases could be carried apart again one day. If you see `04 02`
at bytes 6 and 7 in a capture, you are looking at old software.

## 4.5 Subtrees

### The subtree data frame

![The 92-byte header of a subtree data frame](figures/brc-132-subtree-frame.svg)

*Figure 4-5. The subtree data frame, frame version `0x05`.*

Subtree data frames go to group index `0xFFFB`, at site, organization or
global scope as the deployment chooses. The 32-byte ID at offset 8 is
the subtree's Merkle root. It is used three ways at once: it names the
content, it keys reassembly, and it is the subtree part of the flow, so
each subtree from a sender has its own run of sequence numbers. Loss in
one subtree can never look like a gap in another.

Byte 7 selects the payload form:

![The subtree data payload](figures/brc-132-payload.svg)

*Figure 4-6. The subtree data payload.*

| Byte 7 | Form | Each node | Use |
|---|---|---|---|
| `0x01` | hashes only | 32 bytes: the transaction ID | the form used to move subtrees between stations |
| `0x02` | full nodes | 48 bytes: transaction ID, fee (8), size (8) | when the receiver wants fees and sizes without looking them up |

Both forms start with a 24-byte prefix (total fees, total size, node
count) and end with a conflict count and that many 32-byte hashes.

A subtree is large. At about a million nodes the hashes-only form is
about 32 MB and the full form about 48 MB, so a subtree data frame is
always fragmented, with original frame version `0x05` at byte 100 and
the payload form carried at byte 7 of each fragment. One difference from
transactions matters at reassembly: the ID is a Merkle root, not the
hash of the payload, so the hash check of section 3.8 does not apply.
The root is checked against the node list where the subtree enters the
network.

### The subtree object

![The subtree object](figures/brc-143-subtree-object.svg)

*Figure 4-7. The subtree object used on push links.*

On a push link a subtree travels as a smaller object: the root, a node
count and the node hashes. Fees, sizes and the conflict set are left
out; a receiver that needs them has them from the transactions
themselves. The root is inside the object because a pushed object
arrives unasked, with no request to say which subtree it is.

One value is special. The first subtree of a block begins with a
placeholder for the coinbase: 32 bytes of `0xFF`. It is recognized by
its value; there is no flag. The receiver puts the coinbase from the
block object into that position when it rebuilds the tree.

When an ingress proxy is handed a subtree object it wraps it as a
hashes-only subtree data frame: the root moves to the header's ID slot,
and the totals in the payload prefix are zero.

### Worked example

The first subtree of the block in section 4.3: the placeholder, then the
two transactions of chapter 3.

```text
0000  9d1e0e2d 9459d065 23ad13e2 8a4093c2
0016  316baafe 7aec5b25 f30eba2e 113599c4
0032  00000000 00000003 ffffffff ffffffff
0048  ffffffff ffffffff ffffffff ffffffff
0064  ffffffff ffffffff de751774 a6ce14e4
0080  678938b8 29b8b069 d9d150ba 1950a4dd
0096  26ce835f f8ab858f a1de991e b4385ee5
0112  eb778897 b49d35d0 665f9356 4610f0cd
0128  e2b5a73d 3596d717
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 0 | `9d1e0e2d ... 113599c4` | SubtreeMerkleRoot | matches SubtreeHashes[0] of the block object |
| 32 | `00000000 00000003` | NodeCount | 3 |
| 40 | 32 bytes of `ff` | NodeHashes[0] | the coinbase placeholder |
| 72 | `de751774 ... f8ab858f` | NodeHashes[1] | the 85-byte transaction of section 3.5 |
| 104 | `a1de991e ... 3596d717` | NodeHashes[2] | the 3111-byte transaction of section 3.8 |

The same subtree as a subtree data frame, stamped as the first frame of
its flow:

```text
0000  e3e1f3e8 02bf0501 9d1e0e2d 9459d065
0016  23ad13e2 8a4093c2 316baafe 7aec5b25
0032  f30eba2e 113599c4 395be669 82003e4c
0048  00000000 00000001 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000080 00000000
0096  00000000 00000000 00000000 00000000
0112  00000003 ffffffff ffffffff ffffffff
0128  ffffffff ffffffff ffffffff ffffffff
0144  ffffffff de751774 a6ce14e4 678938b8
0160  29b8b069 d9d150ba 1950a4dd 26ce835f
0176  f8ab858f a1de991e b4385ee5 eb778897
0192  b49d35d0 665f9356 4610f0cd e2b5a73d
0208  3596d717 00000000 00000000
```

Bytes 6 and 7 are `05 01`: subtree data, hashes only. The root is at
offset 8. The payload length `00000080` is 128: a 24-byte prefix with
zero totals and a node count of 3, three 32-byte nodes, and an 8-byte
conflict count of zero.

For comparison, a full-nodes payload for the two transactions, with
fees and sizes:

```text
0000  00000000 000001c2 00000000 00000c7c
0016  00000000 00000002 de751774 a6ce14e4
0032  678938b8 29b8b069 d9d150ba 1950a4dd
0048  26ce835f f8ab858f 00000000 000000c8
0064  00000000 00000055 a1de991e b4385ee5
0080  eb778897 b49d35d0 665f9356 4610f0cd
0096  e2b5a73d 3596d717 00000000 000000fa
0112  00000000 00000c27 00000000 00000000
```

Total fees `0x1C2` = 450, total size `0xC7C` = 3196, node count 2. The
first node is the transaction ID, fee `0xC8` = 200 and size `0x55` = 85;
the second has fee 250 and size `0xC27` = 3111. The conflict count is 0.

## 4.6 How a block arrives

![How a block arrives as three kinds of frame](figures/ch04-block-assembly.svg)

*Figure 4-8. Three kinds of frame, each naming the next by hash.*

Put sections 4.3 and 4.5 together with chapter 3. Transactions travel as
they are made, on shard groups. As a producer fills a subtree it sends
the subtree's list of IDs on `0xFFFB`. When a block is found, one block
frame on `0xFFFE` names the subtrees in order and carries the coinbase.

Nothing in this sequence has to be taken on trust between the levels.
The block header's Merkle root is rebuilt from the subtree roots (with
the coinbase put in its place), each subtree root is rebuilt from its
node list, and each node is the ID of a transaction whose payload hashes
to it. A receiver that follows only some shards holds only some of the
transactions, and can still check the block and every subtree.

## 4.7 Anchor transactions

![The 92-byte header of an anchor transaction frame](figures/brc-134-anchor-frame.svg)

*Figure 4-9. The anchor transaction frame, frame version `0x06`.*

An anchor is the first transaction of a chain: later transactions spend
its outputs, and they may land in any shard. A receiver that follows
shard 3 and gets a transaction spending an anchor whose ID falls in
shard 9 cannot check what it received. So an anchor is not sharded. It
is sent to the block broadcast group, which everyone joins.

The frame is a transaction frame with two differences: byte 6 is `0x06`,
and offset 56 is zeros. The payload is the raw transaction. The proxy
stamps the anchor flow (sender, `0xFFF9`, zeros), so anchors count
separately from blocks on the same group, and they are repaired like any
other frame. Fragmentation is not defined for anchor frames: an anchor
must fit one packet, which an ordinary transaction does.

In the example the anchor's ID begins `40d77dfb`. With 4 shard bits it
would have gone to group 4; as an anchor it goes to `FF0E::B:FFFE`:

```text
0000  e3e1f3e8 02bf0600 40d77dfb f3b188cb
0016  15a9f04a 56a64663 79a1a370 02259e24
0032  ba0a0d87 c38b702c 98390908 4220e0aa
0048  00000000 00000001 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000077 01000000
....  (115 more bytes)
```

The only byte that tells it from a transaction frame is the `06` at
offset 6.

## 4.8 Block headers on their own

![The block header frame](figures/brc-135-header-frame.svg)

*Figure 4-10. The block header frame, frame version `0x07`: always 172
bytes.*

Some consumers want only the chain of headers: a wallet checking
payments by header, a header archive, a mining coordinator that needs
the previous hash. For them a listener can cut the first 80 bytes out of
each block object it receives and send them on as a block header frame.

This frame differs from the others in who makes it and where it goes:

| | Block frame | Block header frame |
|---|---|---|
| Made by | a producer, through an ingress proxy | a listener, from a block frame it received |
| Sent to | the block broadcast group, `0xFFFE` | the listener's own consumers: a unicast address, or group index `0xFFFA` under a scope or group ID of its own |
| HashKey | stamped by the proxy | stamped by the listener that emits it: (its address, `0xFFFA`, zeros) |
| Size | varies, usually fragmented | 92 + 80 = 172 bytes, never fragmented |
| Repair | from the network's retry endpoints | none on the main network |

A header frame is never sent back to the block broadcast group; that
would loop. A consumer that misses one can take headers from a second
emitter, or fetch the header by hash from any node, and can always check
what it gets: the block hash at offset 8 must be the double SHA-256 of
the 80 payload bytes, and the 80 bytes carry their own proof of work.

```text
0000  e3e1f3e8 02bf0700 b43c960d da39233e
0016  22a266ee d550ee2a 99cca740 0458915a
0032  30101fd8 9e3daa19 940814c1 6f81e501
0048  00000000 00000003 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000 00000050 00000020
0096  01ba4719 c80b6fe9 11b091a7 c05124b6
0112  4eeece96 4e09c058 ef8f9805 daca546b
0128  e7cf46a0 78fed4fa fd0b5e3a ff144802
0144  b853f8ae 459a4f0c 14add331 4b7cc3a6
0160  00b95569 ffff001d 2a000000
```

Compare it with the block frame of section 4.3: the same block hash at
offset 8, `07 00` at bytes 6 and 7, payload length `00000050` = 80, and
the same 80 bytes at offset 92. The HashKey differs because the flow is
the emitter's.

## 4.9 Subtree group announcements

The two messages that follow are control messages, not frames. They put
a message type at byte 6 where a frame has its version, they have no
HashKey or SeqNum, and they are neither cached nor repaired. They are
sent again every so often instead.

![The 64-byte subtree group announcement](figures/brc-127-subtree-group-announce.svg)

*Figure 4-11. The subtree group announcement, message type `0x30`.*

A listener can filter transaction frames by subtree ID. Listing subtree
IDs by hand does not scale, because producers open new subtrees all the
time. A subtree group announcement lets a producer say "this subtree
belongs to this group of interest", where the group is a 128-bit ID that
stays the same while subtrees come and go. A listener is configured with
the group IDs it wants and learns the subtree IDs from the
announcements.

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 0 | 4 | Network magic | `0xE3E1F3E8` |
| 4 | 2 | Protocol version | `0x02BF` |
| 6 | 1 | Message type | `0x30` |
| 7 | 1 | Flags | reserved, `0x00` |
| 8 | 32 | SubtreeID | the subtree |
| 40 | 16 | GroupID | the group it belongs to |
| 56 | 4 | Epoch | when the announcement was made, Unix seconds |
| 60 | 2 | TTL | how long it holds, in seconds; 0 means the listener's default (15 minutes) |
| 62 | 2 | Reserved | zeros |

One message binds one subtree to one group. The producer hands it to an
ingress proxy, which sends it unchanged to group index `0xFFFC` at its
configured scope. A listener that has joined drops a binding when its
time to live runs out.

```text
0000  e3e1f3e8 02bf3000 9d1e0e2d 9459d065
0016  23ad13e2 8a4093c2 316baafe 7aec5b25
0032  f30eba2e 113599c4 83891d7f e85c33e5
0048  2c8b4e58 14c92fb6 6955b900 03840000
```

Message type `30`, the subtree root of section 4.5, a 16-byte group ID,
epoch `0x6955B900`, and a time to live of `0x0384` = 900 seconds.

> **Privacy and provenance.** An announcement is unsigned. Whoever can
> send to `0xFFFC` can steer what subtree filters let through, so a
> listener limits whose announcements it takes by source address, and
> with source-specific joins the group itself admits only named sources
> (chapter 2, Addressing scopes). Chapter 14, *Threats*,
> says in one place what an unsigned announcement or manifest leaves
> open.

## 4.10 The shard manifest

Every station must use the same number of shard bits, or the group rule
of section 3.4 gives different answers at the sender and the receiver.
The shard manifest is how stations say what they use, see that they
agree, learn the sender addresses they need for source-specific joins,
and change the number of shard bits without stopping.

![The 64-byte header of a shard manifest](figures/brc-139-manifest.svg)

*Figure 4-12. The shard manifest, message type `0x40`.*

Each participant sends its manifest every so often to the beacon group,
index `0xFFFD`.

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 6 | 1 | Message type | `0x40` |
| 7 | 1 | Flags | Figure 4-13 |
| 8 | 16 | SrcIPv6 | the announcer's address (for information) |
| 24 | 4 | InstanceID | a checksum of the host name; the same across restarts |
| 28 | 4 | Epoch | when this manifest was made, Unix seconds |
| 32 | 2 | TTL | how long it holds; 0 means the receiver's default |
| 34 | 2 | AnnounceInterval | seconds between sends; a receiver may keep a manifest for three intervals |
| 36 | 1 | ShardBits | 0 to 12 |
| 37 | 1 | RoleHint | 0 generic, 1 proxy, 2 listener, 3 retry endpoint, 4 producer, 5 manifest only, 6 and 7 object-plane producer and listener |
| 38 | 2 | GroupCount (N) | entries in the group list |
| 40 | 2 | BitmapBytes (M) | bytes of group bitmap |
| 42 | 2 | SourceCount (K) | source addresses listed |
| 44 | 4 | ManifestCRC | CRC32c of the whole message with this field taken as zero |
| 48 | 16 | GenerationID | set by the operator; changes whenever ShardBits changes |

### Flags

![The flag bits of a shard manifest](figures/brc-139-flags.svg)

*Figure 4-13. Byte 7, most significant bit first.*

| Bit | Flag | When set |
|---|---|---|
| 0 | GroupsValid | a group list or bitmap follows the header |
| 1 | Authoritative | the announcer speaks for the operator |
| 2 | Shutdown | last message before a clean stop; receivers may forget the announcer at once |
| 3 | SourceModeSSM | receivers join groups with a named source |
| 4 | SourcesValid | a source list follows the groups |
| 5 | PilotOnly | the announcer describes what the fleet should use and has not joined the groups itself; only valid with Authoritative |
| 6 | SuccessorValid | a successor block follows; only valid with Authoritative |
| 7 | DomainsValid | a section describing object planes follows (chapter 5, The object plane, gaps and repair) |

### The sections after the header

They come in a fixed order, each present only if its flag says so.

**Groups.** Either a list or a bitmap, never both:

| GroupsValid | BitmapBytes | GroupCount | Form |
|---|---|---|---|
| 0 | 0 | 0 | none: the manifest only identifies its sender |
| 1 | more than 0 | 0 | bitmap of BitmapBytes bytes; bit *i*, counted from the least significant bit of the first byte, is group *i* |
| 1 | 0 | more than 0 | list of 2-byte group indexes, ascending, no repeats |

Any other combination is malformed. With 12 shard bits the bitmap is
512 bytes; a list costs 2 bytes per group, so the list is smaller only
for a station that has joined fewer than 256 of 4096 groups.

**Sources.** K addresses of 16 bytes each: the addresses this announcer
sends from. A receiver in source-specific mode takes the union of the
sources in all the manifests it currently holds and joins each shard
group once per source. A proxy normally lists just its own address.

**Successor.** 24 bytes that announce a change of shard bits ahead of
time:

![The 24-byte successor block](figures/brc-139-successor.svg)

*Figure 4-14. The successor block.*

It names the next generation ID, the next shard bits (which may differ
from the current by at most 1) and the time at which the change takes
effect. Receivers that support it prepare for both settings until that
time; the rest wait for the announcer to switch its generation ID.
Chapter 8, Logical design, covers how a change of shard bits is
planned.

**Domains.** One count byte and a 24-byte descriptor for each object
plane. Chapter 5 covers it.

A manifest should stay within 1232 bytes, the largest UDP payload that
fits the IPv6 minimum MTU, so that it is never fragmented by the IP
layer.

### Worked example

An ingress proxy at `2001:db8:0:1::10`, 4 shard bits, all 16 groups, in
source-specific mode, listing itself as the one source:

```text
0000  e3e1f3e8 02bf4019 20010db8 00000001
0016  00000000 00000010 1badb002 6955b900
0032  0000001e 04010010 00000001 bcc2ae3b
0048  9652595f 37edd08c 51dfa265 67e6cd76
0064  00000001 00020003 00040005 00060007
0080  00080009 000a000b 000c000d 000e000f
0096  20010db8 00000001 00000000 00000010
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 6 | `40` | Message type | shard manifest |
| 7 | `19` | Flags | `0001 1001`: SourcesValid, SourceModeSSM, GroupsValid |
| 8 | `20010db8 ... 00000010` | SrcIPv6 | `2001:db8:0:1::10` |
| 24 | `1badb002` | InstanceID | |
| 28 | `6955b900` | Epoch | |
| 32 | `0000` | TTL | receiver's default |
| 34 | `001e` | AnnounceInterval | 30 seconds |
| 36 | `04` | ShardBits | 4 |
| 37 | `01` | RoleHint | proxy |
| 38 | `0010` | GroupCount | 16 |
| 40 | `0000` | BitmapBytes | 0: list form |
| 42 | `0001` | SourceCount | 1 |
| 44 | `bcc2ae3b` | ManifestCRC | |
| 48 | `9652595f ... 67e6cd76` | GenerationID | |
| 64 | `0000 0001 ... 000f` | Groups | indexes 0 to 15 |
| 96 | `20010db8 ... 00000010` | Sources[0] | the proxy's own address |

The message is 64 + 32 + 16 = 112 bytes. A listener that holds it knows
to join `FF05::B:0` through `FF05::B:F`, each with source
`2001:db8:0:1::10`.

> **Privacy and provenance.** The checksum in a manifest detects damage,
> not forgery, and the Authoritative flag is a claim, not a proof. A
> manifest changes what receivers join, so its senders must be limited
> by other means. The control groups cannot learn their sources from
> themselves, so in source-specific mode a receiver is configured with
> the source addresses it accepts on the beacon group, and the network
> then delivers manifests only from those sources. Receivers that adopt
> settings automatically also wait for several announcers to agree.
> Chapter 14, Threats, returns to this.

## 4.11 Bundles

Fragmentation splits one large payload over several packets. A bundle
does the reverse: it packs several small transactions into one packet.
Much of the work of forwarding is done once per packet, whatever its
size, so eight transactions in one packet ask the network for one
packet's worth of that work instead of eight.

![The 66-byte header of a bundle frame](figures/brc-142-bundle.svg)

*Figure 4-15. The bundle frame, frame version `0x08`.*

A bundle cannot reuse the 92-byte layout, because there is no single
transaction ID to put at offset 8. Note that the flow fields are still
at offsets 40 and 48.

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 6 | 1 | Frame version | `0x08` |
| 7 | 1 | Flags | bit 0, TxIDsPresent: every member carries its transaction ID. All members or none |
| 8 | 32 | Subtree ID | shared by every member; zeros when unset |
| 40 | 8 | HashKey | the flow, as for a transaction frame |
| 48 | 8 | SeqNum | one number for the whole bundle, drawn from the same count as the flow's single frames |
| 56 | 2 | GroupIdx | the shard index the bundle was built for |
| 58 | 1 | ShardBits | the shard bits that index was computed with; 0 means unset |
| 59 | 1 | Reserved | `0x00` |
| 60 | 2 | TxCount | number of members |
| 62 | 4 | Payload length | bytes in the member section |
| 66 | varies | Members | |

![One member of a bundle](figures/brc-142-member.svg)

*Figure 4-16. A bundle member.*

Each member is a 2-byte length, the 32-byte transaction ID if the flag
says so, and the transaction, raw or in Extended Format. A reader walks
members until the payload length is used up; the count must agree.

The rules that keep a bundle safe to treat as one fat frame:

- **One flow.** Every member belongs to the same group and the same
  subtree. The bundle has one HashKey and one SeqNum, so loss detection
  and repair work unchanged, and what is repaired is the whole bundle.
- **Group index and shard bits are written down.** A transaction frame's
  group is derived from its ID, but the answer depends on the shard
  bits, and those may be changing (section 4.10). A bundle says which
  setting it was built for, so a station using a different setting can
  unpack it and sort the members again.
- **Never fragmented.** A bundle is built to fit the path, IP and UDP
  headers included. A transaction too large to be a member travels as
  fragments instead.
- **Unpacked at the edge.** By default the listener splits a bundle back
  into single transactions before delivery, so consumers see no
  difference. A member's sequence number on the last hop is the
  listener's own.

How many fit: on a path of MTU bytes the members share
`MTU - 48 - 66` bytes, and each costs its length plus 2, or plus 34 with
its ID. At 1500 that is 1386 bytes.

### Worked example

Three 85-byte transactions whose IDs all begin with `d` (group 13 with
4 shard bits), from the sender of chapter 3, with IDs carried:

```text
0000  e3e1f3e8 02bf0801 00000000 00000000
0016  00000000 00000000 00000000 00000000
0032  00000000 00000000 0574bddd 22b6fe67
0048  00000000 00000009 000d0400 00030000
0064  01650055 dbe01193 3e8a0410 04ab1a58
0080  ddbaecfd 8a4dba22 a2e370c2 b17fd4d5
0096  f6ed3e51 01000000 0132ebb1 abcc1c60
0112  1ceb9c4e 3c4faba0 caa5b85b b98c4f1e
0128  6612c40f aa528a91 c9000000 0000ffff
0144  ffff01e8 03000000 00000019 76a914ba
0160  5ec51d07 a4ac0e95 16087044 31d59a02
0176  b21a4e88 ac000000 000055dd 6bbe6008
0192  bd756be8 f6803eca d3a2cd51 690c1a94
0208  1078fd5d 55b62ca0 463e0401 00000001
0224  62b67e1f 685b7fef 51102005 dddd2777
0240  4be3fee3 8c42965c 53aab035 d0b6b221
0256  00000000 00ffffff ff01e803 00000000
0272  00001976 a9148a8d e823d5ed 3e12746a
0288  62ef169b cf372be0 ca4488ac 00000000
0304  0055d235 25c2d58b a64a95b2 50464ac2
0320  3d34fe00 7365448f 6d65a2aa 2bfbbcd8
0336  84900100 000001bb eebd879e 1dff6918
0352  546dc0c1 79fdde50 5f2a2159 1c9a9c96
0368  e36b054e c5af8300 00000000 ffffffff
0384  01e80300 00000000 001976a9 14245843
0400  abef9e72 e7efac30 138a994b f6301e7e
0416  1d88ac00 000000
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 6 | `08` | Frame version | bundle |
| 7 | `01` | Flags | TxIDsPresent |
| 8 | 32 bytes of `00` | Subtree ID | unset |
| 40 | `0574bddd 22b6fe67` | HashKey | the same flow as the frames of section 3.5 |
| 48 | `00000000 00000009` | SeqNum | 9: it follows frames 7 and 8 of that flow |
| 56 | `000d` | GroupIdx | 13 |
| 58 | `04` | ShardBits | 4 |
| 60 | `0003` | TxCount | 3 |
| 62 | `00000165` | Payload length | 357 = 3 x (2 + 32 + 85) |
| 66 | `0055` | Member 0 TxLen | 85 |
| 68 | `dbe01193 ... f6ed3e51` | Member 0 TxID | |
| 100 | `01000000 01 ...` | Member 0 transaction | |
| 185 | `0055` | Member 1 TxLen | 85, and so on |

The bundle is 423 bytes, one packet of 471. As three transaction frames
the same transactions are three packets of 225 bytes each. Eleven such
members would fit a 1500-byte path with IDs carried
(1386 / 119), fifteen without (1386 / 87).

## Summary

| Frame or message | Byte 6 | Header | Group index | Flow index in HashKey | Fragmented | Repaired |
|---|---|---|---|---|---|---|
| Block frame | `0x04` | 92 | `0xFFFE` | `0xFFFE` | usually | yes |
| Subtree data frame | `0x05` | 92 | `0xFFFB` | `0xFFFB` + subtree root | always | yes |
| Anchor transaction frame | `0x06` | 92 | `0xFFFE` | `0xFFF9` | no: it must fit one packet | yes |
| Block header frame | `0x07` | 92 + 80 | `0xFFFA`, or unicast | `0xFFFA`, by the emitter | never | not on the main network |
| Bundle | `0x08` | 66 | a shard group | the shard index | never | yes, whole |
| Subtree group announcement | `0x30` | 64, fixed | `0xFFFC` | none | never | no, sent again |
| Shard manifest | `0x40` | 64 + sections | `0xFFFD` | none | never | no, sent again |

| Object on push links | Fixed part | Then |
|---|---|---|
| Block object | 80-byte header, three 8-byte counts | subtree roots, coinbase, height, Merkle path |
| Subtree object | 32-byte root, 8-byte count | node hashes; `0xFF` x 32 for the coinbase |

## Review questions

1. A capture on `FF0E::B:FFFE` shows frames with `04 01` and with
   `06 00` at bytes 6 and 7. What are they? Will they share a sequence
   of SeqNum values from one sender?
2. Why does the block frame keep 32 bytes of zeros at offset 56?
3. A block object has SubtreeCount 128, a 250-byte coinbase and a
   Merkle path of 420 bytes. How long is the object? How many fragments
   does its block frame need on a 1500-byte path?
4. The coinbase in a block object has no length field. How does a
   reader find the Height field?
5. Why is the payload hash check of chapter 3 not applied to a
   reassembled subtree data frame?
6. In a subtree object, the first node hash is 32 bytes of `0xFF`. What
   does that tell you about the subtree?
7. An anchor transaction's ID begins `9f`. The deployment has 4 shard
   bits. Which group is the frame sent to, and which index goes into its
   HashKey?
8. Who stamps HashKey and SeqNum on a block header frame? What can a
   consumer do if it misses one?
9. A manifest has flags `0x4B`. Which flags are set, and which sections
   follow the header?
10. A station has joined 300 of 4096 shard groups. Which group form
    makes the smaller manifest?
11. How many 200-byte transactions fit in one bundle on a path with an
    MTU of 1440 bytes, without member IDs? With them?
12. A bundle is lost. What does the receiver ask for, and why can it not
    ask for one member?
13. Which of the messages in this chapter carry something a receiver can
    verify without trusting the sender, and what is it?

### Answers

1. Block frames and anchor transaction frames. They do not share a
   sequence: the block flow uses `0xFFFE` and the anchor flow `0xFFF9`
   in HashKey, so they are two flows on one group.
2. So that every frame kind has the same 92-byte header: one reader, one
   stamping path and one retry endpoint for all, with the flow fields
   always at offsets 40 and 48.
3. 104 + 32 x 128 + 250 + 8 + 8 + 420 = 4886 bytes. On a 1500-byte path
   the grid is 1348, so ceil(4886 / 1348) = 4 fragments.
4. It parses the coinbase as a transaction (version, inputs, outputs,
   lock time); Height is the 8 bytes after it.
5. The ID at offset 8 is the subtree's Merkle root, not the hash of the
   payload bytes. The root is checked against the node list at ingress.
6. It is the first subtree of its block; the placeholder marks where the
   coinbase goes.
7. To the block broadcast group, `FF0E::B:FFFE` (or the deployment's
   scope). HashKey uses `0xFFF9`. The shard index 9 is not used.
8. The listener that emits it. A consumer can take headers from a second
   emitter or fetch the header by hash from any node; either way it can
   check the hash and the proof of work.
9. `0100 1011`: SuccessorValid, SourceModeSSM, Authoritative,
   GroupsValid. A groups section and a 24-byte successor block follow;
   there is no source list.
10. The bitmap: 512 bytes against 600 for the list.
11. The member budget is 1440 - 48 - 66 = 1326. Without IDs each member
    costs 202: 6 fit. With IDs each costs 234: 5 fit.
12. The whole bundle, by (HashKey, SeqNum). A lost datagram is never
    seen, so the receiver knows only that one number of the flow is
    missing, not what was in it.
13. Block frames and block header frames carry the block header, whose
    proof of work and hash anyone can check; the block object's Merkle
    path ties the coinbase to that header; subtree data can be checked
    against its root; transactions in anchors and bundles hash to their
    IDs. Subtree group announcements and shard manifests carry nothing a
    receiver can verify on its own.

## Specifications

| Document | Used for |
|---|---|
| [BRC-131](../brc-131-block-announcements.md), block announcement frame | section 4.3 |
| [BRC-144](../brc-144-block-frame.md), block frame format (push) | the block object, section 4.3 |
| [BRC-133](../brc-133-coinbase-delivery.md), coinbase delivery | section 4.4 |
| [BRC-132](../brc-132-subtree-data.md), subtree data frame | section 4.5 |
| [BRC-143](../brc-143-subtree-data.md), subtree data frame format (push) | the subtree object, section 4.5 |
| [BRC-134](../brc-134-anchor-transactions.md), chained anchor transaction frame | section 4.7 |
| [BRC-135](../brc-135-block-header-format.md), block header frame | section 4.8 |
| [BRC-127](../brc-127-subtree-announce.md), subtree group announcement | section 4.9 |
| [BRC-139](../brc-139-shard-manifest.md), shard manifest announcement | section 4.10 |
| [BRC-142](../brc-142-coalescing-frame.md), transaction bundle frame | section 4.11 |
| [BRC-129](../brc-129-multicast-addressing.md), group address assignments | the group indexes throughout |
| [BRC-130](../brc-130-fragmentation.md), fragmentation | how the larger frames are carried |
| BRC-74, Merkle path format | the coinbase Merkle path |

The design companions of these BRCs are in
[docs/](../README.md);
the reference encoders are in
[shard-common](https://github.com/lightwebinc/shard-common) (`frame`,
`bundle`, `objfmt`).
