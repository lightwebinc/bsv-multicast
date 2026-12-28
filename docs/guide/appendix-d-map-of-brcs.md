# Appendix D: Map of BRCs

> **Status:** draft.

Every specification the guide draws on, what it specifies, where it
stands, and the chapters that teach it. "Published" means the document is
in the public BRC repository. A copy of each is in this repository's
[docs/](../README.md).

![Six steps: group addressing, transaction frames, block and control frames, the object plane and repair, topic interest, the block header service](figures/fig-d-reading-order.svg)

*Figure D-1. The specifications in reading order, with the chapters that
teach each.*

## D.1 The multicast network

| BRC | Title | Specifies | Status | Chapters | Official |
|---|---|---|---|---|---|
| [124](../brc-124-frame-format.md) | Data-Plane Frame Format | the 92-byte transaction frame, HashKey and SeqNum, and the legacy 44-byte frame | published | 1, 3 | [BRC-124](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0124.md) |
| [126](../brc-126-retransmission-protocol.md) | Retransmission Protocol | gaps, the repair request and its answers, the beacon of a retry endpoint | published | 1, 5, 8 | [BRC-126](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0126.md) |
| [127](../brc-127-subtree-announce.md) | Subtree Group Announcement | the control message that ties subtrees to groups of interest | published | 4 | [BRC-127](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0127.md) |
| [128](../brc-128-ef-frame-format.md) | Extended Format (EF) Payload for Multicast Frames | a transaction payload that carries the outputs it spends | published | 3 | [BRC-128](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0128.md) |
| [129](../brc-129-multicast-addressing.md) | Multicast Group Addressing | the `FF0X::B` group form, scopes, shard groups, service groups | published | 2, 8 | [BRC-129](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0129.md) |
| [130](../brc-130-fragmentation.md) | Multicast Transaction Frame Fragmentation | the 104-byte fragment header and reassembly | published | 3 | [BRC-130](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0130.md) |
| [131](../brc-131-block-announcements.md) | Block Announcement Frame Format | the block frame | published | 4 | [BRC-131](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0131.md) |
| [132](../brc-132-subtree-data.md) | Subtree Data Frame Format | a subtree's list of transaction IDs as a frame | published | 4 | [BRC-132](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0132.md) |
| [133](../brc-133-coinbase-delivery.md) | Coinbase Transaction Frame Format | how a block's coinbase travels | published | 4 | [BRC-133](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0133.md) |
| [134](../brc-134-anchor-transactions.md) | Chained Anchor Transaction Frame Format | the anchor transaction frame | published | 4 | [BRC-134](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0134.md) |
| [135](../brc-135-block-header-format.md) | Multicast Block Header Frame Format | the block header frame | published | 4, 10 | [BRC-135](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0135.md) |
| [139](../brc-139-shard-manifest.md) | Shard Manifest Announcement | the network's statement of its groups, sources and shard bits | published | 2, 4, 8 | [BRC-139](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0139.md) |
| [142](../brc-142-coalescing-frame.md) | Multicast Transaction Bundle Frame Format | many small transactions in one datagram | published | 4 | [BRC-142](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0142.md) |
| [143](../brc-143-subtree-data.md) | Subtree Data Frame Format (push) | the subtree object on push links | published | 4 | [BRC-143](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0143.md) |
| [144](../brc-144-block-frame.md) | Block Frame Format (push) | the block object on push links | published | 4 | [BRC-144](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0144.md) |
| [148](../brc-148-shard-domain-beef-plane.md) | Multicast Shard Domain Partitioning and the BEEF Object Plane | planes of the group index, the object plane | published | 2, 5 | [BRC-148](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0148.md) |
| [149](../brc-149-beef-object-frame.md) | Multicast BEEF Object Frame Format | the object frame, the submission and delivery records | published | 5 | [BRC-149](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0149.md) |

## D.2 Interest

| BRC | Title | Specifies | Status | Chapters | Official |
|---|---|---|---|---|---|
| [223](../brc-223-topic-interest.md) | Multicast Topic Interest Protocol | how a receiver says which topics it wants, and how an edge answers | published at wire version 0 | 6 | [BRC-223](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0223.md) |
| 223, wire version 1 | signed mode | signed requests; code points reserved for admission by proof and for evidence about who asked | an open amendment | 6 | [pull request 405](https://github.com/bsv-blockchain/BRCs/pull/405) |

## D.3 A draft of this repository

| Draft | Specifies | Status | Chapters |
|---|---|---|---|
| [Block header service](../brc-tbd-block-header-service.md) | the interface by which a station reads checked block headers and roots | draft, no number assigned | 10 |

## D.4 Standards the set builds on

| BRC | Title | Used for | Chapters |
|---|---|---|---|
| [62](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0062.md) | Background Evaluation Extended Format (BEEF) Transactions | a transaction with the proofs of its ancestors | 1, 5 |
| [74](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0074.md) | BSV Unified Merkle Path (BUMP) Format | the path from a transaction to a block header | 1, 4 |
| [77](https://github.com/bsv-blockchain/BRCs/blob/master/peer-to-peer/0077.md) | Message Signature Creation and Verification | the signature of a signed interest request | 6 |
| [95](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0095.md) | Atomic BEEF Transactions | one subject transaction with its proofs | 1, 5 |
| [96](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0096.md) | BEEF V2, Txid Only Extension | a BEEF that names a known transaction by ID | 1, 5 |
| [100](https://github.com/bsv-blockchain/BRCs/blob/master/wallet/0100.md) | Unified, Vendor-Neutral, Unchanging, and Open BSV Blockchain Standard Wallet-to-Application Interface | the wallet an application home uses | 10 |

## D.5 Internet standards

The RFCs each chapter draws on are listed at the end of that chapter. One
note applies to several: MLDv2 is cited as RFC 9777, which obsoleted
RFC 3810 in March 2025 with the same protocol. Older equipment manuals
still give the old number.
