# Appendix A: Field reference

> **Status:** draft.

Every frame, message and record of Part II, one entry each: its figure, a
compact field table, the chapter of the guide that teaches it and the
specification that defines it. Nothing here is new. The tables are
written from the same sources as the figures in chapters 3 to 6, and the
specification is the authority for every byte.

How to read an entry: for a format with fixed offsets the table gives each
field's offset and size in bytes (bits where the entry says so); a field
of size "varies" has no fixed length, and offsets after it are counted
from it (`+n`).

## Contents

| Chapter | Entries |
|---|---|
| [3 Transaction frames and fragmentation](03-transaction-frames.md) | Transaction frame; Extended Format payload: how it is told apart; Fragment frame; Legacy transaction frame |
| [4 Block, subtree, header, manifest and bundle frames](04-block-and-control-frames.md) | Block frame; Block object; Block header; Subtree data frame; Subtree data payload; Subtree object; Anchor transaction frame; Block header frame; Subtree group announcement; Shard manifest; Shard manifest flags, byte 7; Shard manifest successor block; Bundle frame; Bundle member |
| [5 The object plane, gaps and repair](05-object-plane-and-repair.md) | BEEF object frame; Submission record; Delivery record; ADVERT, the repair beacon; ADVERT flags, bytes 30 and 31; NACK, the repair request; MISS, ACK and THROTTLED, the repair answers |
| [6 Topic interest](06-topic-interest.md) | Interest message header; ANNOUNCE record; DIGEST body; ACK body; Extension; Delivery address value, IPv6; Scope value; Signature value |

## Transaction frame

![The 92-byte header of a multicast transaction frame: network magic, versions, the transaction ID, the per-flow hash key and sequence number, the subtree ID and the payload length, followed by the raw transaction](figures/brc-124-frame.svg)

Taught in [Chapter 3, *Transaction frames and fragmentation*](03-transaction-frames.md). Defined by [BRC-124](../brc-124-frame-format.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver |  |
| 7 | 1 | Rsv |  |
| 8 | 32 | Transaction ID | picks the shard group |
| 40 | 8 | HashKey | flow |
| 48 | 8 | SeqNum | gap detection |
| 56 | 32 | Subtree ID | batch; zeros = unset |
| 88 | 4 | Payload length |  |
| 92 | varies | Transaction | payload length bytes; raw serialized transaction |

Fixed part: 92 bytes.

## Extended Format payload: how it is told apart

![The first ten bytes of a transaction payload in Extended Format: the 4-byte version, then the 6-byte marker 00 00 00 00 00 EF at payload bytes 4 to 9, then inputs, outputs and lock time](figures/brc-128-ef-payload.svg)

Taught in [Chapter 3, *Transaction frames and fragmentation*](03-transaction-frames.md). Defined by [BRC-128](../brc-128-ef-frame-format.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Tx version | little-endian |
| 4 | 6 | EF marker | 00 00 00 00 00 EF |
| 10 | varies | Inputs (each with the spent output's value and script), outputs, lock time | rest of the transaction |

Fixed part: 10 bytes.

## Fragment frame

![The 104-byte header of a fragment frame](figures/brc-130-fragment.svg)

Taught in [Chapter 3, *Transaction frames and fragmentation*](03-transaction-frames.md). Defined by [BRC-130](../brc-130-fragmentation.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x03 |  |
| 7 | 1 | Msg |  |
| 8 | 32 | Transaction ID | the same on every fragment |
| 40 | 8 | HashKey | flow |
| 48 | 8 | SeqNum | one per fragment |
| 56 | 32 | Subtree ID | from the original frame |
| 88 | 4 | Payload length | this fragment |
| 92 | 4 | Orig payload length | whole object |
| 96 | 2 | FragIndex |  |
| 98 | 2 | FragTotal |  |
| 100 | 1 | OVer |  |
| 101 | 3 | Reserved |  |
| 104 | varies | Fragment data | payload length bytes; a slice of the original payload |

Fixed part: 104 bytes.

## Legacy transaction frame

![The 44-byte header of the legacy transaction frame: network magic, versions, the transaction ID and the payload length, followed by the raw transaction](figures/brc-12-legacy-frame.svg)

Taught in [Chapter 3, *Transaction frames and fragmentation*](03-transaction-frames.md). Defined by BRC-12 framing, [BRC-124](../brc-124-frame-format.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x01 |  |
| 7 | 1 | Rsv |  |
| 8 | 32 | Transaction ID |  |
| 40 | 4 | Payload length |  |
| 44 | varies | Transaction | payload length bytes; raw serialized transaction |

Fixed part: 44 bytes.

## Block frame

![The 92-byte header of a block frame: the transaction frame layout with frame version 0x04, a message type at byte 7, the block hash in the content ID slot and 32 bytes of padding where the subtree ID would be](figures/brc-131-block-frame.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-131](../brc-131-block-announcements.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x04 |  |
| 7 | 1 | Msg |  |
| 8 | 32 | ContentID | the block hash |
| 40 | 8 | HashKey | flow |
| 48 | 8 | SeqNum | gap detection |
| 56 | 32 | LayoutPad32 | all zeros |
| 88 | 4 | Payload length |  |
| 92 | varies | Block object | payload length bytes; BRC-144, carried as it is |

Fixed part: 92 bytes.

## Block object

![The block object: the 80-byte block header, three 8-byte counts, the ordered subtree roots, the full coinbase transaction with no length prefix, the block height, and the length and bytes of the coinbase Merkle path](figures/brc-144-block-object.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-144](../brc-144-block-frame.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 80 | Block header | carries the proof of work |
| 80 | 8 | TransactionCount |  |
| 88 | 8 | SizeInBytes |  |
| 96 | 8 | SubtreeCount (M) |  |
| 104 | varies | SubtreeHashes | 32 x M bytes; subtree roots, in order |
| +0 | varies | Coinbase | variable, no length prefix; the full coinbase transaction, parsed by its own structure |
| +0 | 8 | Height |  |
| +8 | 8 | CoinbaseBUMPLen |  |
| +16 | varies | CoinbaseBUMP | CoinbaseBUMPLen bytes; Merkle path of the coinbase (BRC-74); absent when the length is 0 |

Fixed part: 120 bytes.

## Block header

![The 80-byte block header: version, previous block hash, Merkle root, time, difficulty bits and nonce](figures/block-header-80.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by BSV consensus layout.

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Version |  |
| 4 | 32 | Previous block hash | links the chain |
| 36 | 32 | Merkle root | commits to every transaction |
| 68 | 4 | Time |  |
| 72 | 4 | Bits | target |
| 76 | 4 | Nonce | work |

Fixed part: 80 bytes.

## Subtree data frame

![The 92-byte header of a subtree data frame: frame version 0x05, a message type at byte 7, the subtree's Merkle root in the ID slot, flow fields, 32 bytes of padding and the payload length](figures/brc-132-subtree-frame.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-132](../brc-132-subtree-data.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x05 |  |
| 7 | 1 | Msg |  |
| 8 | 32 | SubtreeID | the subtree's Merkle root |
| 40 | 8 | HashKey | one flow per subtree |
| 48 | 8 | SeqNum | gap detection |
| 56 | 32 | LayoutPad32 | all zeros |
| 88 | 4 | Payload length |  |
| 92 | varies | Subtree data payload | payload length bytes |

Fixed part: 92 bytes.

## Subtree data payload

![The subtree data payload: a 24-byte prefix of total fees, total size and node count, then the nodes (32 bytes each for hashes only, 48 bytes each for full nodes), an 8-byte conflict count and the conflict hashes](figures/brc-132-payload.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-132](../brc-132-subtree-data.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 8 | TotalFees | satoshis |
| 8 | 8 | TotalSizeBytes |  |
| 16 | 8 | NodeCount (N) |  |
| 24 | varies | Nodes | 32 x N bytes (hashes only) or 48 x N bytes (full nodes); full node = hash 32, fee 8, size 8 |
| +0 | 8 | ConflictCount (M) |  |
| +8 | varies | ConflictHashes | 32 x M bytes |

Fixed part: 32 bytes.

## Subtree object

![The subtree object used on push links: the subtree's Merkle root, an 8-byte node count and the ordered node hashes](figures/brc-143-subtree-object.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-143](../brc-143-subtree-data.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 32 | SubtreeMerkleRoot | identity, and what the receiver checks against |
| 32 | 8 | NodeCount (N) |  |
| 40 | varies | NodeHashes | 32 x N bytes; in order; 32 bytes of 0xFF stand for the coinbase |

Fixed part: 40 bytes.

## Anchor transaction frame

![The 92-byte header of an anchor transaction frame: the transaction frame layout with frame version 0x06 and 32 bytes of padding where the subtree ID would be, followed by the raw anchor transaction](figures/brc-134-anchor-frame.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-134](../brc-134-anchor-transactions.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x06 |  |
| 7 | 1 | Rsv |  |
| 8 | 32 | Transaction ID | not used to pick a group |
| 40 | 8 | HashKey | anchor flow |
| 48 | 8 | SeqNum | gap detection |
| 56 | 32 | LayoutPad32 | all zeros |
| 88 | 4 | Payload length |  |
| 92 | varies | Anchor transaction | payload length bytes; raw serialized transaction |

Fixed part: 92 bytes.

## Block header frame

![The block header frame, always 172 bytes: the 92-byte header with frame version 0x07, the block hash, flow fields stamped by the emitter, padding and a payload length of 80, then the 80-byte block header](figures/brc-135-header-frame.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-135](../brc-135-block-header-format.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x07 |  |
| 7 | 1 | Rsv |  |
| 8 | 32 | BlockHash | hash of the 80 bytes below |
| 40 | 8 | HashKey | emitter's flow |
| 48 | 8 | SeqNum |  |
| 56 | 32 | LayoutPad32 | all zeros |
| 88 | 4 | Payload length | always 80 |
| 92 | 80 | Block header | carries the proof of work |

Fixed part: 172 bytes.

## Subtree group announcement

![The 64-byte subtree group announcement: magic, protocol version, message type 0x30, flags, a subtree ID, a 128-bit group ID, an epoch, a time to live and two reserved bytes](figures/brc-127-subtree-group-announce.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-127](../brc-127-subtree-announce.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Msg 0x30 |  |
| 7 | 1 | Flg |  |
| 8 | 32 | SubtreeID | the subtree being placed in a group |
| 40 | 16 | GroupID | 128-bit group of subtrees |
| 56 | 4 | Epoch | Unix seconds |
| 60 | 2 | TTL |  |
| 62 | 2 | Rsv |  |

Fixed part: 64 bytes.

## Shard manifest

![The 64-byte header of a shard manifest: magic, protocol version, message type 0x40, flags, the announcer's address and instance, epoch, time to live, announce interval, shard bits, role, three counts, a checksum and a generation ID, followed by the groups, sources, successor and domains sections](figures/brc-139-manifest.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-139](../brc-139-shard-manifest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Msg 0x40 |  |
| 7 | 1 | Flags |  |
| 8 | 16 | SrcIPv6 | the announcer's address |
| 24 | 4 | InstanceID |  |
| 28 | 4 | Epoch | Unix seconds |
| 32 | 2 | TTL |  |
| 34 | 2 | Interval |  |
| 36 | 1 | Bits |  |
| 37 | 1 | Role |  |
| 38 | 2 | GroupCount |  |
| 40 | 2 | BitmapBytes |  |
| 42 | 2 | SourceCount |  |
| 44 | 4 | ManifestCRC | CRC32c |
| 48 | 16 | GenerationID | changes when the shard bits change |
| 64 | varies | Groups | 2 x N bytes (list) or M bytes (bitmap); the shard groups joined |
| +0 | varies | Sources | 16 x K bytes; publisher source addresses, for (S,G) joins |
| +0 | varies | Successor, then domains | 24 bytes when present; domains follow; a pending change of shard bits; object planes |

Fixed part: 64 bytes.

## Shard manifest flags, byte 7

![The eight flag bits of a shard manifest, most significant first: DomainsValid, SuccessorValid, PilotOnly, SourcesValid, SourceModeSSM, Shutdown, Authoritative, GroupsValid](figures/brc-139-flags.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-139](../brc-139-shard-manifest.md).

| Offset | Size (bits) | Field | Note |
|---|---|---|---|
| bit 7 | 1 | DomainsValid |  |
| bit 6 | 1 | SuccessorValid |  |
| bit 5 | 1 | PilotOnly |  |
| bit 4 | 1 | SourcesValid |  |
| bit 3 | 1 | SourceModeSSM |  |
| bit 2 | 1 | Shutdown |  |
| bit 1 | 1 | Authoritative |  |
| bit 0 | 1 | GroupsValid |  |

## Shard manifest successor block

![The 24-byte successor block of a shard manifest: the next generation ID, the next shard bits, flags, two reserved bytes and the epoch at which the change takes effect](figures/brc-139-successor.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-139](../brc-139-shard-manifest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 16 | SuccessorGenerationID | the generation that takes over |
| 16 | 1 | Bits |  |
| 17 | 1 | Flags |  |
| 18 | 2 | Rsv |  |
| 20 | 4 | TransitionEpoch | Unix seconds |

Fixed part: 24 bytes.

## Bundle frame

![The 66-byte header of a bundle frame: magic, protocol version, frame version 0x08, flags, the shared subtree ID, flow fields, the group index and shard bits the bundle was built for, a member count and the length of the member section](figures/brc-142-bundle.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-142](../brc-142-coalescing-frame.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Ver 0x08 |  |
| 7 | 1 | Flg |  |
| 8 | 32 | Subtree ID | shared by every member |
| 40 | 8 | HashKey | flow |
| 48 | 8 | SeqNum | one per bundle |
| 56 | 2 | GroupIdx |  |
| 58 | 1 | Bits |  |
| 59 | 1 | Rsv |  |
| 60 | 2 | TxCount |  |
| 62 | 4 | Payload length |  |
| 66 | varies | Member section | payload length bytes; TxCount members |

Fixed part: 66 bytes.

## Bundle member

![One member of a bundle: a 2-byte transaction length, a 32-byte transaction ID that is present only when the bundle's TxIDsPresent flag is set, and the transaction](figures/brc-142-member.svg)

Taught in [Chapter 4, *Block, subtree, header, manifest and bundle frames*](04-block-and-control-frames.md). Defined by [BRC-142](../brc-142-coalescing-frame.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 2 | TxLen |  |
| 2 | 32 | TxID (only when the TxIDsPresent flag is set) |  |
| 2 or 34 | varies | Transaction | TxLen bytes; raw or Extended Format. At 2 when no TxID is present |

Fixed part: 2 or 34 bytes.

## BEEF object frame

![The 92-byte header of a BEEF object frame: network magic, protocol version, frame version 0x09, the deliver count, the content ID, the per-flow hash key and sequence number, the topic ID and the payload length, followed by a submission record or a bare BEEF object](figures/brc-149-object-frame.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-149](../brc-149-beef-object-frame.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | 0x09 |  |
| 7 | 1 | DeliverCount |  |
| 8 | 32 | ContentID | SHA-256d of the payload |
| 40 | 8 | HashKey | flow |
| 48 | 8 | SeqNum | gap detection |
| 56 | 32 | TopicID | SHA-256 of the first topic name; picks the group |
| 88 | 4 | Payload length |  |
| 92 | varies | Payload | payload length bytes; a submission record, or a bare BEEF object |

Fixed part: 92 bytes.

## Submission record

![The submission record: a 2-byte tag 0xBEEF, a record version, a topic count, the topic names each with a 1-byte length, a 4-byte object length and the BEEF object](figures/brc-149-submission-record.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-149](../brc-149-beef-object-frame.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 2 | 0xBEEF |  |
| 2 | 1 | Ver |  |
| 3 | 1 | Topics |  |
| 4 | varies | Topic names | TopicCount entries; each: 1-byte length (1 to 64), then the name in UTF-8 |
| +0 | 4 | ObjectLen |  |
| +4 | varies | Object | ObjectLen bytes; the BEEF object, starting with its version word |

Fixed part: 8 bytes.

## Delivery record

![The delivery record an edge writes to a subscriber's stream: the 32-byte TopicID that matched, a 4-byte payload length and the frame payload unchanged](figures/brc-149-delivery-record.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-149](../brc-149-beef-object-frame.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 32 | TopicID | the elected topic that matched |
| 32 | 4 | PayloadLen |  |
| 36 | varies | Payload | PayloadLen bytes; the frame payload, unchanged |

Fixed part: 36 bytes.

## ADVERT, the repair beacon

![The 56-byte ADVERT beacon: magic, protocol version, message type 0x20, scope, the 16-byte address and 2-byte port that take NACKs, tier, preference, beacon interval, flags, instance ID and 20 reserved bytes](figures/brc-126-advert.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-126](../brc-126-retransmission-protocol.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Type |  |
| 7 | 1 | Scope |  |
| 8 | 16 | NACKAddr | where to send a NACK |
| 24 | 2 | Port |  |
| 26 | 1 | Tier |  |
| 27 | 1 | Pref |  |
| 28 | 2 | Interval |  |
| 30 | 2 | Flags |  |
| 32 | 4 | InstanceID |  |
| 36 | 4 | Reserved |  |
| 40 | 16 | Reserved |  |

Fixed part: 56 bytes.

## ADVERT flags, bytes 30 and 31

![The sixteen flag bits of an ADVERT, most significant first: eleven reserved bits, then MulticastRetransmit, UnicastRetransmit, Draining, HasParent and one reserved bit](figures/brc-126-advert-flags.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-126](../brc-126-retransmission-protocol.md).

| Offset | Size (bits) | Field | Note |
|---|---|---|---|
| bits 15 to 5 | 11 | Reserved |  |
| bit 4 | 1 | Multicast |  |
| bit 3 | 1 | Unicast |  |
| bit 2 | 1 | Draining |  |
| bit 1 | 1 | Parent |  |
| bit 0 | 1 | Rsv |  |

## NACK, the repair request

![The 64-byte NACK: magic, protocol version, message type 0x10, flags, the flow's hash key, the first and last missing sequence numbers and a 32-byte subtree ID that is zero on the object plane](figures/brc-126-nack.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-126](../brc-126-retransmission-protocol.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Type |  |
| 7 | 1 | Flags |  |
| 8 | 8 | HashKey | the flow |
| 16 | 8 | StartSeq | first missing |
| 24 | 8 | EndSeq | last missing |
| 32 | 32 | SubtreeID | informational; zeros on the object plane |

Fixed part: 64 bytes.

## MISS, ACK and THROTTLED, the repair answers

![The 16-byte answer to a NACK: magic, protocol version, a message type of 0x11 MISS, 0x12 ACK or 0x13 THROTTLED, a flags byte whose meaning depends on the type, and a sequence number](figures/brc-126-response.svg)

Taught in [Chapter 5, *The object plane, gaps and repair*](05-object-plane-and-repair.md). Defined by [BRC-126](../brc-126-retransmission-protocol.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Type |  |
| 7 | 1 | Flags |  |
| 8 | 8 | SeqNum | the frame answered for; 0 in a MISS |

Fixed part: 16 bytes.

## Interest message header

![The 40-byte header that starts every topic interest message: magic, protocol version, message type, flags, wire version, hops, result, a reserved byte, count, two reserved bytes, the sender ID, the token and the sequence number](figures/brc-223-header.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Network magic | 0xE3E1F3E8 |
| 4 | 2 | Proto |  |
| 6 | 1 | Type |  |
| 7 | 1 | Flags |  |
| 8 | 1 | Version |  |
| 9 | 1 | Hops |  |
| 10 | 1 | Result |  |
| 11 | 1 | Rsv |  |
| 12 | 2 | Count |  |
| 14 | 2 | Rsv |  |
| 16 | 8 | SenderID | one sender at its address |
| 24 | 8 | Token | issued by the receiver |
| 32 | 8 | Seq | never 0 |

Fixed part: 40 bytes.

## ANNOUNCE record

![One record of an ANNOUNCE: the 32-byte TopicID, a 4-byte lifetime in seconds, a 2-byte extension length and the record's extensions](figures/brc-223-record.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 32 | TopicID | SHA-256 of the topic name |
| 32 | 4 | Lifetime | seconds |
| 36 | 2 | ExtLen |  |
| 38 | varies | Extensions | ExtLen bytes; for this record only |

Fixed part: 38 bytes.

## DIGEST body

![The 48 bytes after the header of a DIGEST: an 8-byte Since sequence number, a 4-byte set count, 4 reserved bytes and the 32-byte set digest, followed in version 1 by the message extension area](figures/brc-223-digest.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 40 | 8 | Since | 0: the whole set |
| 48 | 4 | SetCount |  |
| 52 | 4 | Reserved |  |
| 56 | 32 | SetDigest | XOR of the TopicIDs |
| 88 | varies | Extensions | to the end of the datagram; version 1: the signature |

Fixed part: 48 bytes.

## ACK body

![The 60 bytes after the header of an ACK that carries a body: the last sequence number applied, the set count, the scope generation, the set digest and the minimum, default and maximum lifetimes, followed by 4-byte statuses and the answer's extensions](figures/brc-223-ack.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 40 | 8 | LastSeq | last applied |
| 48 | 4 | SetCount |  |
| 52 | 4 | ScopeGen |  |
| 56 | 32 | SetDigest | of the topics held for this sender |
| 88 | 4 | LifetimeMin |  |
| 92 | 4 | LifetimeDefault |  |
| 96 | 4 | LifetimeMax |  |
| 100 | varies | Statuses | Count x 4 bytes; each: record index (2), status (1), reserved (1) |
| +0 | varies | Extensions | to the end of the datagram; scope, notices, assignments |

Fixed part: 60 bytes.

## Extension

![An extension: a 1-byte type whose top bit is the critical bit, a 2-byte length and the value](figures/brc-223-extension.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 1 | Type |  |
| 1 | 2 | Length |  |
| 3 | varies | Value | Length bytes |

Fixed part: 3 bytes.

## Delivery address value, IPv6

![The value of a delivery extension for IPv6: kind, encoding, family, a reserved byte, a 2-byte port, the 16-byte address of the host or group, and for kind 3 only the 16-byte source of the group](figures/brc-223-delivery.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 1 | Kind |  |
| 1 | 1 | Enc |  |
| 2 | 1 | Fam |  |
| 3 | 1 | Rsv |  |
| 4 | 2 | Port |  |
| 6 | 16 | Address | the host, or the group |
| 22 | 16 | Source (kind 3 only) | the group's source |

Fixed part: 38 bytes.

## Scope value

![The value of a scope extension: domain, shard bits, flags, a reserved byte, the 16-byte generation ID, a 2-byte count and the groups as a list of 16-bit indexes or a bitmap](figures/brc-223-scope.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md).

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 1 | Domain |  |
| 1 | 1 | Bits |  |
| 2 | 1 | Flags |  |
| 3 | 1 | Rsv |  |
| 4 | 16 | GenerationID | the plane's generation |
| 20 | 2 | N |  |
| 22 | varies | Groups | 2N bytes as a list, or N bytes as a bitmap; nothing when the All flag is set |

Fixed part: 22 bytes.

## Signature value

![The value of the signature extension 0x87: a 4-byte version 0x42423301, the signer's 33-byte compressed public key, a verifier byte of zero meaning anyone, a 32-byte key ID chosen at random, and the DER-encoded ECDSA signature of 8 to 72 bytes](figures/brc-223-signature.svg)

Taught in [Chapter 6, *Topic interest*](06-topic-interest.md). Defined by [BRC-223](../brc-223-topic-interest.md), BRC-77.

| Offset | Size (bytes) | Field | Note |
|---|---|---|---|
| 0 | 4 | Version | 0x42423301 |
| 4 | 33 | Signer | the interest key, compressed |
| 37 | 1 | Verifier |  |
| 38 | 32 | KeyID | random, per signature |
| 70 | varies | DER signature | 8 to 72 bytes; ECDSA over SHA-256 of every byte before the extension |

Fixed part: 70 bytes.
