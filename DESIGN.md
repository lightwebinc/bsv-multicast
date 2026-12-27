# BSV Layered Multicast

## Overview

The BSV Layered Multicast project is a high-throughput, horizontally-scalable
transaction distribution system for BSV (Bitcoin SV) designed to pave the road
towards 1 billion+ transactions per second. It uses IPv6 multicast to
efficiently distribute transaction data across a fabric of subscribers (miners,
exchanges, service providers) with deterministic sharding and NACK-based
reliability.

This document provides a comprehensive design overview of the entire multicast
ecosystem, encompassing all repositories and their interactions.

**Conceptual Attribution:** The IPv6 multicast transaction broadcast
architecture from which this software draws inspiration was articulated by Dr.
Craig S. Wright in
[Multicast Within Multicast: Anycast, Sharded Resends, and Hierarchical Distribution for Transaction and Block Propagation](https://singulargrit.substack.com/p/multicast-within-multicast-anycast).

---

## Table of Contents

- [Terminology](#terminology)
- [High-Level Architecture](#high-level-architecture)

- [Repository Overview](#repository-overview)
- [Network Topology](#network-topology)
- [Data Flow](#data-flow)
- [Sharding Mechanism](#sharding-mechanism)
- [Frame Format](#frame-format)
- [Component Deep Dives](#component-deep-dives)
- [Ingress Authorization (Miner-tier Gate)](#ingress-authorization-miner-tier-gate)
- [Retransmission and Reliability](#retransmission-and-reliability)
- [Subtree Filtering](#subtree-filtering)
- [Fragmentation (BRC-130)](#fragmentation-brc-130)
- [Transaction Coalescing (BRC-142)](#transaction-coalescing-brc-142)
- [Subtree Group Announcement (BRC-127)](#subtree-group-announcement-brc-127)
- [Block Announcement Frame Format (BRC-131)](#block-announcement-frame-format-brc-131)
- [Subtree Data Frame Format (BRC-132)](#subtree-data-frame-format-brc-132)
- [Coinbase Transaction Frame Format (BRC-133, deprecated)](#coinbase-transaction-frame-format-brc-133-deprecated)
- [Anchor Transaction Frame Format (BRC-134)](#anchor-transaction-frame-format-brc-134)
- [Block Header Format (BRC-135)](#block-header-format-brc-135)
- [Shard Manifest Announcement (BRC-139)](#shard-manifest-announcement-brc-139)
- [Source-Specific Multicast (SSM)](#source-specific-multicast-ssm)
- [Automatic Shard Configuration](#automatic-shard-configuration)
- [Testing and Validation](#testing-and-validation)
- [Deployment Considerations](#deployment-considerations)
- [References and Further Reading](#references-and-further-reading)
- [Appendix: Quick Reference](#appendix-quick-reference)

---

## Terminology

| Term               | Definition                                                                                                                                                                                    |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Shard**          | A deterministic partition of the transaction space. Each shard maps to one IPv6 multicast group; group membership is derived from the TxID.                                                   |
| **Subtree**        | An ordered set of related transactions sharing a common 32-byte batch identifier (`SubtreeID`, or Subtree Merkle root hash). Used for transaction specialization and block template assembly. |
| **Gap**            | A detected break in the monotonic `SeqNum` counter for a flow, indicating one or more missing frames.                                                                                         |
| **Flow**           | The per-(sender IP, multicast group, subtree) sequence of frames sharing a common `HashKey`.                                                                                                  |
| **NACK**           | Negative acknowledgement: a 64-byte datagram requesting retransmission of a missing frame.                                                                                                    |
| **ACK**            | Positive acknowledgement: a 16-byte response confirming a retransmit was dispatched.                                                                                                          |
| **MISS**           | Cache-miss response: a 16-byte response indicating the requested frame is not cached; triggers immediate escalation.                                                                          |
| **ADVERT**         | A 56-byte beacon datagram advertising a retry endpoint's address, tier, and preference.                                                                                                       |
| **Fabric**         | The IPv6 multicast network interconnecting proxies, listeners, and retry endpoints.                                                                                                           |
| **Ingress**        | The initial stage where transactions are received and processed before being distributed to the multicast network.                                                                            |
| **Egress**         | The final stage where transactions are delivered to the final destination after being processed through the multicast network.                                                                |
| **Proxy**          | A node that receives transactions from senders and forwards them to the multicast network.                                                                                                    |
| **Listener**       | A node that receives transactions from the multicast network and forwards them to the egress stage.                                                                                           |
| **Retry Endpoint** | A node that caches frames, receives NACKs, and retransmits missing frames to the multicast network.                                                                                           |
| **Frame**          | A single transaction or subtree announcement packaged for multicast transmission.                                                                                                             |
| **TxID**           | The unique identifier for a transaction, used to determine shard membership and frame ordering.                                                                                               |

---

## High-Level Architecture

The multicast pipeline consists of three tiers. (Most diagrams in this
document show ASM site-local addressing, `FF05::B:<shard>`, for brevity;
[SSM](#source-specific-multicast-ssm), `(S,G)` joins on the same `FF0X::B`
groups, is the deployment default and is what the production topology below shows.)

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                        BSV Senders (Miners, Services)                       │
│                              (UDP/TCP Ingress)                              │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Ingress Tier (ingress-infra)                         │
│                    Deploys: shard-proxy nodes                               │
│                  Stateless, deterministic, horizontally scalable            │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │  IPv6 UDP Multicast (FF05::B:<shard>)
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       Multicast Fabric (Site-Scoped)                        │
│                    FF05::/16, UDP Port 9001                                 │
│         ┌──────────────┬──────────────┬──────────────┐                      │
│         │ Direct Subs  │ Listeners    │ Retry Nodes  │                      │
│         │ (Miners,     │ (Filtered    │ (Cache &     │                      │
│         │  Exchanges)  │  Forward)    │  Retransmit) │                      │
│         └──────────────┴──────────────┴──────────────┘                      │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
        ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
        │ Downstream   │ │ Downstream   │ │ Downstream   │
        │ Consumers    │ │ Consumers    │ │ Consumers    │
        └──────────────┘ └──────────────┘ └──────────────┘
```

**Key Design Principles:**

- **Stateless Ingress:** Proxy nodes carry no state; any number can be deployed
  without coordination
- **Deterministic Sharding:** Same transaction ID always maps to the same
  multicast group
- **Consistent Hashing:** Increasing shard bits splits groups without
  invalidating existing subscriptions
- **Horizontal Scale:** Add nodes to scale capacity; no reconfiguration of
  existing nodes required
- **NACK-based Recovery:** Listeners detect gaps and request retransmission from
  cached retry endpoints

---

## Repository Overview

The project is organized into multiple repositories, each with a specific
responsibility:

### Core Services (Binaries)

| Repository                                                      | Purpose                                                                                     |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| [shard-proxy](https://github.com/lightwebinc/shard-proxy)       | Stateless ingress proxy; receives frames, derives multicast group, forwards verbatim        |
| [shard-listener](https://github.com/lightwebinc/shard-listener) | Multicast subscriber; filters by shard/subtree, forwards to unicast and multicast consumers |
| [retry-endpoint](https://github.com/lightwebinc/retry-endpoint) | Caches frames, retransmits on NACK requests                                                 |
| [shard-manifest](https://github.com/lightwebinc/shard-manifest) | BRC-139 manifest announcer; emits `shard_bits` + joined-groups beacons                      |

### Integration

Consumer-side components that terminate the fabric's delivery lanes and hand the
objects to a node implementation. They are not part of the fabric itself: the
fabric's contract ends at the push frame formats, and an integration component
speaks whatever the receiving node already speaks.

| Repository                                                        | Purpose                                                                                        |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| [teranode-bridge](https://github.com/lightwebinc/teranode-bridge) | Landing-tier bridge for an **unmodified** Teranode cluster. Terminates the per-class push lanes (BRC-30 transactions, BRC-143 subtrees, BRC-144 blocks), submits transactions to propagation, and, because Teranode learns of subtrees and blocks by announcement plus pull, caches pushed objects, announces itself as their source, and serves the resulting pull. A transaction-only mode terminates just the transaction lane, for a cluster whose subtrees and blocks stay on libp2p. The reverse path subscribes to the cluster's blockchain notifications and publishes what that cluster produced back onto the object plane. |
| [arcade-bridge](https://github.com/lightwebinc/arcade-bridge)     | Landing-tier bridge for the broadcaster (application) tier: runs an **unmodified** Arcade v2 + merkle-service stack with the fabric as its transport. Terminates the BRC-143 subtree and BRC-144 block delivery lanes into merkle-service and forwards Arcade's transaction broadcasts into the fabric on the open class; it carries no miner entitlements. The shared lane/cache/retrieval machinery is imported from teranode-bridge's public packages. |
| [overlay-bridge](https://github.com/lightwebinc/overlay-bridge)   | Landing-tier bridge for an **unmodified** overlay services engine. Terminates the BRC-149 BEEF delivery-record lane (9171) and the BRC-135 stream-form header lane (9172), feeds objects to the engine's submit interface and headers to its chain tracker, and publishes accepted submissions back onto the BEEF plane through the open ingress (8725, `0xBEEF` tag-detected). |
| [overlay-blueprints](https://github.com/lightwebinc/overlay-blueprints) | Reference overlay services host on the BEEF object plane, fed by overlay-bridge; applications load as host-side modules. Experimental. |
| [interest-relay](https://github.com/lightwebinc/interest-relay) | [BRC-223](docs/brc-223-topic-interest.md) topic interest relay for a consumer's network: hosts tell it which overlay topics they want, and it announces the union, hop by hop, to the delivery edge (UDP 8729). It can also end the consumer's BEEF lane and distribute each object to the hosts that asked for its topic. |

### Shared Libraries

| Repository                                                  | Purpose                                    | Packages                                           |
| ----------------------------------------------------------- | ------------------------------------------ | -------------------------------------------------- |
| [shard-common](https://github.com/lightwebinc/shard-common) | Protocol primitives shared across services | `frame`, `shard`, `bundle`, `seqhash`, `sequence`, `txidset`, `cache`, `pow`, `manifest`, `netjoin`, … (full list in the repo README) |

### Infrastructure Automation

| Repository                                                                  | Purpose                                         | Deploys             |
| --------------------------------------------------------------------------- | ----------------------------------------------- | ------------------- |
| [ingress-infra](https://github.com/lightwebinc/ingress-infra)               | Ansible/Terraform for ingress proxy deployment  | shard-proxy         |
| [listener-infra](https://github.com/lightwebinc/listener-infra)             | Ansible/Terraform for listener deployment       | shard-listener      |
| [retransmission-infra](https://github.com/lightwebinc/retransmission-infra) | Ansible/Terraform for retry endpoint deployment | retry-endpoint      |
| [manifest-infra](https://github.com/lightwebinc/manifest-infra)             | Ansible/Terraform for manifest deployment       | shard-manifest      |
| [multicast-kube-infra](https://github.com/lightwebinc/multicast-kube-infra) | Kubernetes deployment (k0s reference) | full stack via Helm |

### Helm Charts

Charts are published from one repository, `lightwebinc/charts`, one chart per
service; `multicast-kube-infra` composes the proxy, listener, retry-endpoint
and subtx-generator charts, while the shard-manifest, teranode-bridge, and
arcade-bridge charts install standalone:

| Chart path                                                                  | Service         |
| --------------------------------------------------------------------------- | --------------- |
| [charts/shard-proxy](https://github.com/lightwebinc/charts/tree/main/charts/shard-proxy)         | shard-proxy     |
| [charts/shard-listener](https://github.com/lightwebinc/charts/tree/main/charts/shard-listener)   | shard-listener  |
| [charts/retry-endpoint](https://github.com/lightwebinc/charts/tree/main/charts/retry-endpoint)   | retry-endpoint  |
| [charts/subtx-generator](https://github.com/lightwebinc/charts/tree/main/charts/subtx-generator) | subtx-generator |
| [charts/shard-manifest](https://github.com/lightwebinc/charts/tree/main/charts/shard-manifest)   | shard-manifest  |
| [charts/teranode-bridge](https://github.com/lightwebinc/charts/tree/main/charts/teranode-bridge) | teranode-bridge |
| [charts/arcade-bridge](https://github.com/lightwebinc/charts/tree/main/charts/arcade-bridge)     | arcade-bridge   |

### Testing and Tools

| Repository                                                        | Purpose                                                                                        |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| [subtx-generator](https://github.com/lightwebinc/subtx-generator) | Traffic generator for load/functional testing                                                  |
| [beef-generator](https://github.com/lightwebinc/beef-generator)   | BRC-148/149 BEEF object-plane traffic generator (`beef-gen`)                                   |
| [multicast-test](https://github.com/lightwebinc/multicast-test)   | Integration test suite: Go + Docker scenarios (`harness/`) on an isolated IPv6 bridge          |

### Meta Repository

| Repository                                                    | Purpose                                                    |
| ------------------------------------------------------------- | ---------------------------------------------------------- |
| [bsv-multicast](https://github.com/lightwebinc/bsv-multicast) | This repository; project overview and design documentation |

---

## Network Topology

### Full Production Topology

```text
                 ┌────────────────────────────────────────────────────────────┐
                 │                         BSV Senders                        │
                 │   Transaction services · Miners (privileged) · Overlays    │
                 └──────┬─────────────────┬──────────────────┬────────────────┘
       tx (BRC-12/30/   │  subtree push   │  block push      │ BEEF records
       124/128) 8725    │  BRC-143 8726   │  BRC-144 8727    │ BRC-149 8728
       TCP (UDP legacy) │  TCP, privileged│  TCP, privileged │ TCP, open class
                 ┌──────▼─────────────────▼──────────────────▼────────────────┐
                 │        Ingress proxies (shard-proxy, one source/replica)   │
                 │   reframe to BRC-124/128 · BRC-132 · BRC-131 · BRC-149     │
                 └──────────────────────────────┬─────────────────────────────┘
                     IPv6 SSM multicast, port 9001
                     FF0E::B:<shard> (tx/subtree planes; BEEF plane = domain 0x1)
                     ...::B:FFFE control group (blocks, all subscribers)
                                                │
                                ┌───────────────┴───────────────┐
                                │     Multicast fabric          │
                                │     (MLDv2 / PIM-SSM)         │
                                └───────────────┬───────────────┘
                 ┌──────────────────────────────┼─────────────────────────────┐
           ┌─────▼─────┐                  ┌─────▼─────┐                 ┌─────▼─────┐
           │ Listener  │                  │ Listener  │                 │  Retry    │
           │ (edge A)  │                  │ (edge B)  │                 │ Endpoint  │
           └─────┬─────┘                  └─────┬─────┘                 └─────▲─────┘
                 │ TCP SDA (listener dials)     │ TCP SDA                     │
                 │ per-class delivery lanes     │                             │
                 │ 9143 subtrees · 9144 blocks  │                NACK (UDP 9300)
                 │ 9171 BEEF · 9172 headers     │                re-multicast to
                 ▼                              ▼                the same group
         ┌──────────────┐               ┌──────────────┐
         │ Consumer A   │               │ Consumer B   │   UDP delivery to
         │ (bridge/node)│               │ (bridge/node)│   consumers: legacy
         └──────────────┘               └──────────────┘
```

The diagram shows the production posture: SSM addressing (`-source-mode ssm`,
global scope `FF0E`, (S,G) joins), TCP submission on the per-class ingress lanes, and TCP
stream delivery (SDA) to consumers. SSM is the default posture in the charts
and infra repos. The bare binary flag still defaults to ASM site scope
(`FF05`) because SSM cannot start without per-deployment sources; set
`-source-mode ssm` and its sources for anything beyond a single-site lab.
UDP delivery to consumers is legacy. Ports 9143,
9144, 9171 and 9172 are consumer-side: the consumer listens and the edge dials
(see [lane numbering](docs/lane-numbering.md)).

---

## Data Flow

### Normal Flow (No Retransmission)

```text
1. BSV Sender → shard-proxy
   ┌─────────────────────────────────────────────────────────────────────────┐
   │ UDP/TCP: BRC-12/BRC-124 frame (TxID, payload, Sequence, Subtree)        │
   └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
2. shard-proxy
   ┌─────────────────────────────────────────────────────────────────────────┐
   │ • Decode frame (extract TxID)                                           │
   │ • Stamp HashKey/SeqNum in-place (all framed versions except legacy      │
   │   BRC-12; bytes 40–55)                                                  │
   │ • Derive multicast group: FF05::B:<groupIndex> from TxID top bits       │
   │ • Forward verbatim to all egress interfaces                             │
   └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
3. Multicast Fabric
   ┌─────────────────────────────────────────────────────────────────────────┐
   │ FF05::B:<groupIndex>:9001 delivered to all joined subscribers           │
   │ (MLD snooping / PIM distribution tree)                                  │
   └─────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
4a. Direct Subscriber              4b. shard-listener
   ┌─────────────────────────────┐         ┌──────────────────────────────────────────┐
   │ Miner / Exchange            │         │ • Join configured shard groups via MLD   │
   │ (consumes directly)         │         │ • Apply shard filter (defense-in-depth)  │
   └─────────────────────────────┘         │ • Apply subtree filter (include/exclude) │
                                           │ • Track sequence gaps per flow           │
                                           │   (HashKey/SeqNum monotonic counter)     │
                                           │ • Forward matching frames to egress_addr │
                                           │   (TCP, header stripped by default;      │
                                           │   UDP legacy)                            │
                                           └──────────────────────────────────────────┘
                                                            │
                                                            ▼
                                                5. Downstream Consumer
```

### Retransmission Flow (NACK-based)

```text
shard-listener detects gap:
┌─────────────────────────────────────────────────────────────────────────┐
│ • SeqNum > lastSeqNum + 1 (gap detected for this HashKey)               │
│ • Register missing frame(s) in pending map (key = HashKey + SeqNum)     │
│ • Background sweeper dispatches the NACK after a random hold-off        │
│   (up to nack-jitter-max; the gap lives at most nack-gap-ttl)           │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
NACK Dispatch (UDP to retry-endpoint:9300)
┌─────────────────────────────────────────────────────────────────────────┐
│ 64-byte BRC-126 NACK datagram (see BRC-126 wire format)                 │
│ Endpoints tried by (Tier ASC, Preference DESC); MISS triggers escalation│
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
retry-endpoint
┌─────────────────────────────────────────────────────────────────────────┐
│ • Receive NACK on port 9300                                             │
│ • Rate limit (IP, HashKey, SeqNum)                                      │
│ • Lookup frame in cache by HashKey + SeqNum (single 16-byte key)        │
│ • If found: re-multicast to FF05::B:<shard>:9001 (-beacon-flags-        │
│   multicast); unicast to NACK source (-beacon-flags-unicast); send ACK  │
│ • If not found: send 16-byte MISS (listener escalates to next endpoint) │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
shard-listener receives repair
┌─────────────────────────────────────────────────────────────────────────┐
│ • Frame arrives via normal multicast path                               │
│ • Gap tracker fills pending entry → bsl_gaps_suppressed_total           │
│ • Frame forwarded to downstream consumer                                │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Sharding Mechanism

### Deterministic Group Derivation

The multicast group for a transaction is derived purely from its transaction ID:

```text
groupIndex = (txid[0:4] as uint32 BE) >> (32 - shardBits)
IPv6 group = [FFsc::<group-id>:<groupIndex>]   (default group-id 0x000B)
```

**Example with shard_bits=2:**

| txid[0:4] (hex) | txid[0:4] (uint32) | >> 30 | groupIndex | Multicast Address |
| --------------- | ------------------ | ----- | ---------- | ----------------- |
| 0x12345678      | 305419896          | 0     | 0          | FF05::B:0         |
| 0x87654321      | 2271560481         | 3     | 3          | FF05::B:3         |
| 0xABCD1234      | 2882343444         | 2     | 2          | FF05::B:2         |
| 0x4567ABCD      | 1164413357         | 1     | 1          | FF05::B:1         |

### Consistent Hashing Property

Using top bits (right shift) instead of modulo provides consistent hashing:

```text
shard_bits = 2  →  4 groups (0, 1, 2, 3)
shard_bits = 3  →  8 groups (0a, 0b, 1a, 1b, 2a, 2b, 3a, 3b)

Group 0 splits into:  0a (txid[0] bit 31 = 0), 0b (txid[0] bit 31 = 1)
Group 1 splits into:  1a (txid[0] bit 31 = 0), 1b (txid[0] bit 31 = 1)
...
```

**Benefit:** When increasing shard_bits, subscribers only need to join
additional groups. Existing subscriptions remain valid.

### IPv6 Multicast Address Layout (IANA-aligned)

```text
Bits [127:112]   FF0X  Multicast prefix + scope (e.g., FF05 for site-local)
Bits [111: 32]   0x00  Zero (IANA 96-bit boundary, 80 bits)
Bits [ 31: 16]   GID   IANA group-id (default 0x000B = IANA Bitcoin SV Node Groups)
Bits [ 15:  0]   IDX   Shard index (up to 16 bits; top 2,048 indices 0xF800–0xFFFF reserved for control)
```

The IANA Bitcoin SV Node Groups allocation is `FF0X::B`. Operators MAY override
the group-id via `-mc-group-id` for testing or private deployments, but the
on-wire default is `0x000B` for IANA conformance.

**Scope Codes:**

| Scope        | Code | Example | Use Case                |
| ------------ | ---- | ------- | ----------------------- |
| link-local   | 1    | FF01::  | Single network segment  |
| site-local   | 5    | FF05::  | Entire site (default)   |
| organization | 8    | FF08::  | Multi-site organization |
| global       | E    | FF0E::  | Internet-wide           |

**Control-Plane Reserved Indices (BRC-129):**

| Index  | Purpose                         | Scope | Compressed Address |
| ------ | ------------------------------- | ----- | ------------------ |
| 0xFFFB | Subtree data (site)             | FF05  | FF05::B:FFFB       |
| 0xFFFB | Subtree data (org)              | FF08  | FF08::B:FFFB       |
| 0xFFFB | Subtree data (global)           | FF0E  | FF0E::B:FFFB       |
| 0xFFFC | Subtree Group announce (site)   | FF05  | FF05::B:FFFC       |
| 0xFFFC | Subtree Group announce (org)    | FF08  | FF08::B:FFFC       |
| 0xFFFC | Subtree Group announce (global) | FF0E  | FF0E::B:FFFC       |
| 0xFFFD | Beacon (site)                   | FF05  | FF05::B:FFFD       |
| 0xFFFD | Beacon (org)                    | FF08  | FF08::B:FFFD       |
| 0xFFFD | Beacon (global)                 | FF0E  | FF0E::B:FFFD       |
| 0xFFFA | Block header egress (BRC-135)   | FF0E  | FF0E::B:FFFA       |
| 0xFFFE | Block Control channel           | FF0E  | FF0E::B:FFFE       |
| 0xFFFF | _(reserved)_                    | n/a   | do not use         |

Two further indices are **virtual**: `0xFFF8`
(`GroupCoinbaseFlow`, BRC-133, deprecated and reserved) and `0xFFF9`
(`GroupAnchorFlow`, BRC-134) are HashKey flow-identity
ingredients only: frames stamped with them still egress on the Block Control
channel (`0xFFFE`), and no multicast group is ever joined at those indices.

See
[BRC-129 Multicast Group Address Assignments](docs/brc-129-multicast-addressing.md)
for full details.
[BRC-148 Shard Domain Partitioning and BEEF Object Plane](docs/brc-148-shard-domain-beef-plane.md)
partitions the shard-index space into object planes by high nibble and
allocates a topic-sharded BEEF object plane as domain `0x1`.

## Frame Format

The BRC-124 data-plane frame format (92-byte header, replacing the legacy
44-byte BRC-12 header) is defined in a dedicated design document:

**→ [BRC-124 Frame Format](docs/brc-124-frame-format.md)**

**Transaction ingress (framed, bare, EF-native).** A transaction enters on the
tx port (8725) either *framed* (a BRC-124/128/legacy-BRC-12 frame, identified by
the leading network magic) or *bare* (a header-stripped transaction, detected by
the absence of the magic and wrapped into an unstamped frame). A single ingress
path serves both on both transports; there is no separate raw-tx port: on UDP
the unit is one transaction per datagram; on TCP the connection grammar-detects
once, three ways (magic-led = framed stream, `0xBEEF`-tagged = BRC-149 BEEF
submission-record stream, else = bare stream, self-delimiting by transaction
structure).
Under **`-require-ef`** the ingress is *EF-native*: a submission must
be BRC-30 Extended Format, because Teranode requires EF and the stateless fabric
cannot extend a raw transaction (extension needs a per-input UTXO lookup, a
wallet operation, and a raw tx shares its extended form's TxID, so a fabric
re-transmit would collide with ingress dedup). Relayed (already-stamped)
BRC-124/128 frames are not exempt: SeqNum is sender-chosen, so an exemption
keyed on it would be a one-byte opt-out. A relay or spine lane declares itself
with `-allow-stamped-ingress` (default off), and on an EF-native fabric its
traffic is EF anyway; legacy BRC-12 (V1) frames are rejected under
`-require-ef` even when stamped. The flag defaults off in the binary and is
enabled by deployment profile. See the proxy's `docs/architecture.md`
§ Transaction ingress.

**Edge transport: TCP lanes.** The OSS proxy implements the TCP lanes: a
framed lane on the tx port (8725, transactions + anchors + BEEF records over
one reliable 5-tuple) plus single-class push lanes (BRC-143 subtree → 8726,
BRC-144 block → 8727, open-class BEEF → 8728; all default off:
`-subtree-listen-port` / `-block-listen-port` / `-beef-listen-port` = 0) so
each flow class has its own 5-tuple for load balancing and flow shaping. Both
models run simultaneously. Posture by role: an internet-facing collector is
typically **TCP-only**: its UDP submitter lane is disabled because the public
path is unreliable; a collapsed edge supports both TCP and UDP submissions
over a reliable underlay, and UDP remains the fabric relay path.

Key fields: Network magic, Protocol version, Frame version, Transaction ID,
HashKey (XXH64 per-flow identifier), SeqNum (monotonic per-flow counter),
Subtree ID, Payload length, and BSV tx payload. Both BRC-12 (legacy) and
BRC-124/BRC-128 frames are accepted by all components (subject to
`-require-ef` above).

**BRC-128 (Extended Format):** BRC-128 frames carry BRC-30 Extended Format (EF)
transaction payloads inside the standard 92-byte BRC-124 header. Frame Version
remains `0x02`; the payload is self-identifying via the 6-byte EF marker at
payload bytes 4–9 (`0x0000000000EF`). All infrastructure components are
payload-agnostic: no changes required to proxy, listener, or retry endpoint.

**→ [BRC-128 Extended Format](docs/brc-128-ef-frame-format.md)**

**BRC-130 (Fragmentation):** BRC-130 fragments large transactions that exceed
the path MTU into a sequence of fixed-size UDP datagrams (Frame Version `0x03`).
Bytes 0–91 are layout-identical to BRC-124, preserving firewall rule and
classifier compatibility. The proxy stamps an independent `HashKey`/`SeqNum` per
fragment so that individual lost fragments can be retransmitted via the standard
BRC-126 NACK mechanism without changes to the retry endpoint. Listeners
reassemble fragments keyed on `TxID`, verify the canonical TxID when
`-verify-payload-hash` is set (off by default; EF-aware), and deliver a
synthetic BRC-124 frame to the normal filter → egress → gap-tracking pipeline.

**→ [BRC-130 Fragmentation](docs/brc-130-fragmentation.md)**

**BRC-132 (Subtree Data Frame Format):** BRC-132 defines Frame Version `0x05`
for distributing complete subtree data payloads (transaction hashes and optional
fee/size metadata) over the multicast fabric. Frames are delivered to the
`GroupSubtreeDataAnnounce` group (`FF0X::B:FFFB`). Two message types are defined:
`HashesOnly` (32 bytes/node) and `FullNodes` (48 bytes/node, includes fee and
size). The 92-byte header is layout-identical to BRC-124. Payloads of 32–48 MB
(at 1M nodes) are always fragmented via BRC-130 (`OrigFrameVer=0x05`). Gap
tracking and NACK retransmission work identically to BRC-124; the retry endpoint
retransmits to `FF0X::B:FFFB` rather than a shard group.

**→ [BRC-132 Subtree Data Frame Format](docs/brc-132-subtree-data.md)**

**BRC-133 (Coinbase Transaction), deprecated and retained:** BRC-133
formalizes MsgType `0x02` within BRC-131 frames (FrameVer `0x04`) for
distributing raw coinbase transactions on `GroupBlockBroadcast`
(`FF0E::B:FFFE`). It is **deprecated**: a coinbase is invalid to a node unless
it is connected to its block, so current implementations do not produce a
standalone coinbase frame and the coinbase travels inline in the BRC-144 block
body, inheriting the announce's PoW. A standalone coinbase carries no proof of
work of its own, so the listener's block-control gate (default on) drops it as
`coinbase_legacy`. It is **retained deliberately**, not withdrawn: a future
design may carry blocks and their coinbase separately on the fabric and
recombine them at the edges, so the message type, the BRC-133 number, and the
`GroupCoinbaseFlow` index stay reserved and are never reused.

**→
[BRC-133 Coinbase Transaction Frame Format](docs/brc-133-coinbase-delivery.md)**

**BRC-134 (Anchor Transaction):** BRC-134 defines Frame Version `0x06` for
distributing chained anchor transactions (the root transaction of a dependent
chain) over the control plane. Because all subsequent chain transactions
reference the anchor as an input, every subscriber must receive it regardless of
shard assignment. The 92-byte header is layout-identical to BRC-124 with
`FrameVer=0x06`; the TxID field carries the SHA256d of the anchor transaction.
Frames are delivered on `GroupBlockBroadcast` (`FF0E::B:FFFE`). BRC-130
fragmentation is not defined for BRC-134. Gap tracking and NACK retransmission
are identical to BRC-131.

**→
[BRC-134 Anchor Transaction Frame Format](docs/brc-134-anchor-transactions.md)**

**BRC-135 (Block Header Format):** BRC-135 defines Frame Version `0x07` for
distributing standalone 80-byte BSV block headers. BRC-135 frames are produced
by an emitter (any node that receives a BRC-131 `BlockAnnounce`) by extracting
the raw 80-byte header and wrapping it in a minimal 172-byte frame. The emitter
stamps its own `HashKey`/`SeqNum` and sends the frame to its configured egress
(unicast or multicast). BRC-135 frames are not re-injected onto the primary
fabric. No fragmentation is required.

**→
[BRC-135 Multicast Block Header Format](docs/brc-135-block-header-format.md)**

**BRC-142 (Transaction Bundle / Coalescing):** BRC-142 packs many small
transactions destined for the same shard group and subtree into a single
datagram (Frame Version `0x08`, 66-byte bundle header), the inverse of BRC-130
fragmentation, to cut packets-per-second on the fabric. A bundle carries a
single `HashKey`/`SeqNum` and rides the BRC-126 NACK/retransmission machinery
as one "fat frame"; gap tracking and retry are at bundle granularity. Bundles
never exceed the path MTU (coalescing and fragmentation are mutually exclusive
per datagram). Coalescing is an opt-in origin-proxy stage (`-coalesce`, default
off); relays re-emit bundles verbatim; listeners decoalesce at the edge by
default (whole-bundle consumer delivery is opt-in), re-bucketing bundles built
at a different `ShardBits` generation before delivery.

**→
[BRC-142 Coalescing (Bundle) Frame Format](docs/brc-142-coalescing-frame.md)**

**BRC-149 (BEEF Object Frame):** BRC-149 defines Frame Version `0x09` for the
BRC-148 BEEF object plane: a 92-byte BRC-124-layout header carrying
`ContentID` (SHA256d of the BEEF object) at bytes 8–39 and `TopicID` (SHA-256
of the overlay topic name) in the SubtreeID slot at bytes 56–87, followed by
the BEEF payload. Submissions enter as `0xBEEF`-tagged records on the open tx
port (8725) or the optional dedicated lane (8728); the proxy shards by TopicID
into the BEEF object plane (domain `0x1`, indices `0x1000`–`0x1FFF`) and
fragments oversized objects via BRC-130 (`OrigFrameVer=0x09`; listener
reassembly keys on the `(ContentID, TopicID)` pair). Gap tracking and NACK
retransmission ride the standard BRC-126 machinery. Delivery is
election-scoped: with the plane at width 0 every edge joins one band group,
and the listener filters per consumer on the elected topic set and BEEF
version before fan-out, reporting each filtered object to an optional
`BEEFObserver` (beside the ingress observer) so an operator can meter what a
consumer did *not* receive without touching the delivery path.

**→ [BRC-149 Multicast BEEF Object Frame Format](docs/brc-149-beef-object-frame.md)**
(plane allocation:
[BRC-148 Shard Domain Partitioning and BEEF Object Plane](docs/brc-148-shard-domain-beef-plane.md))

---

## Component Deep Dives

### shard-proxy (Ingress)

**Purpose:** Stateless ingress proxy; receives BSV transaction frames, derives
multicast group, forwards verbatim.

**Key Characteristics:**

- Zero-copy forwarding: frame never modified after HashKey/SeqNum stamp
- Multi-CPU design: N UDP workers via SO_REUSEPORT (class: transaction) + up
  to four single-class TCP accept loops (tx ingress, subtree push 8726, block
  push 8727, BEEF lane 8728)
- Deterministic: same txid always maps to same group
- Stateless: no coordination between workers or nodes required

**Architecture:**

```text
UDP Workers (N goroutines, SO_REUSEPORT)
  ┌─────────┐
  │ Worker 0│──┐
  └─────────┘  │
  ┌─────────┐  ├──▶ shared Forwarder ──▶ egress sockets (per iface)
  │ Worker 1│──│
  └─────────┘  │
  ...          │
  ┌─────────┐  │
  │ Worker N│──┘
  └─────────┘

TCP Listeners (one accept loop per enabled lane: tx, subtree, block, BEEF)
  ┌──────────────┐
  │ Accept loop  │──▶ per-connection goroutines ──▶ shared Forwarder
  └──────────────┘
```

**Hot path:** Decode frame → stamp HashKey/SeqNum in-place (BRC-124 only) →
derive multicast group from TxID → `WriteTo` verbatim to all egress interfaces.
A framed TCP connection carries the same frame stream plus BRC-127
SubtreeGroupAnnounce control datagrams (forwarded verbatim to the announce
multicast group).

**→
[shard-proxy Architecture](https://github.com/lightwebinc/shard-proxy/blob/main/docs/architecture.md)**:
hot-path detail, configuration reference, metrics

---

### shard-listener (Subscriber)

**Purpose:** Multicast subscriber; filters by shard/subtree, forwards to unicast
and/or multicast consumers, performs NACK-based gap recovery.

**Key Characteristics:**

- Role modes: `-mode collapsed` (default: join + demux + gap/NACK + fan-out),
  `receiver` (multicast half only), `delivery` (consumer half: unicast ingest +
  fan-out; no multicast join, no gap/NACK)
- One multicast receive worker per process (multicast is not SO_REUSEPORT
  balanced; SO_REUSEPORT applies to unicast ingest only)
- Dual-level filtering: MLD group join + userspace shard/subtree filter
- NORM-inspired gap tracking per flow via HashKey/SeqNum monotonic counter
- NACK dispatch to configurable retry endpoints
- Egress via TCP (header stripped by default); UDP egress is legacy: lossy
  toward the consumer, retained for lab use
- Reference lane (`-lane-tx`, `-lane-subtree`, `-lane-block`, `-lane-header`,
  `-lane-beef`): each object class to one bridge on its own TCP connection, in
  the consumer-side lane forms of [lane numbering](docs/lane-numbering.md)
  (BRC-134 anchors have no lane); at most once, with no retransmission past
  the listener
- Multicast egress for domain bridging (re-emit filtered frames to a separate
  multicast address space)
- BRC-130 fragment reassembly (`reassembly` package) with optional
  canonical-TxID verification (`-verify-payload-hash`)

**Architecture:**

```text
Receive Workers (NUM_WORKERS goroutines, SO_REUSEPORT)
  ┌─────────┐
  │ Worker 0│──┐
  └─────────┘  │
  ┌─────────┐  ├──▶ per-worker components:
  │ Worker 1│──│     • frame.Decode
  └─────────┘  │     • shard.Engine.GroupIndex
  ...          │     • filter.Allow (shard + subtree + groupReg)
  ┌─────────┐  │     • egress.Send (unicast)
  │ Worker N│──│     • mcastEgr.Send (multicast, optional)
  └─────────┘  │     • nack.Tracker.Observe
               │     • reassembly.Buffer (BRC-130 fragments)
               │

SubtreeGroupAnnounceListener (1 goroutine, BRC-127)
  ┌──────────────────────────────────────────┐
  │ Join FF05::B:FFFC (SO_REUSEPORT socket)  │──▶ subtreegroup.Registry
  │ Evict loop (1 s tick)                    │       ▲
  └──────────────────────────────────────────┘       │
                                                filter.Allow (groupReg)

NACK Queue (background goroutines)
  ┌──────────────────┐
  │ NACK dispatcher  │──▶ UDP send to retry-endpoint:9300
  └──────────────────┘

Gap Tracker Sweeper (every 100 ms, up to 1 s while sweeps are slow)
  ┌──────────────────┐
  │ Evict expired    │
  │ Dispatch pending │
  └──────────────────┘
```

**Important:** Linux delivers multicast to ALL SO_REUSEPORT sockets (no load
balancing). For multicast deployments, `NUM_WORKERS` must be set to 1.

**Filtering:** Dual-level, by shard index (MLD group join + userspace filter) and
subtree ID (static include/exclude lists, plus dynamic BRC-127 group membership
via `subtreegroup.Registry`). See [Subtree Filtering](#subtree-filtering) and
[BRC-127](#subtree-group-announcement-brc-127) below.

**Gap tracking:** Per-flow `SeqNum` monotonic counter verification (keyed by
`HashKey`). A gap (`SeqNum` advances by >1) registers an entry for every
missing `SeqNum` when at most `-nack-max-forward-jump` frames are missing
(default 4096); a larger jump re-baselines the flow as an emitter change. A
background sweeper dispatches NACKs with exponential backoff. A gap closes only
when its frame arrives, on the multicast data plane or as a unicast copy on the
NACK socket; an ACK alone never closes it.

**→
[shard-listener Architecture](https://github.com/lightwebinc/shard-listener/blob/main/docs/architecture.md)**:
filter behavior table, gap tracker internals, configuration reference, metrics

---

### retry-endpoint (Retransmission)

**Purpose:** Caches frames, retransmits on NACK requests from listeners.

**Key Characteristics:**

- Multicast receive workers partition the joined groups: each worker joins
  every Nth group on its own socket (`-ingress-workers`, default 1), so no
  frame is cached twice; multicast is not SO_REUSEPORT balanced, so groups,
  not datagrams, are what gets split
- Pluggable cache backend (`shard-common/cache`): in-process striped map
  (default), Redis, or Aerospike; per-class TTLs (tx/BEEF 60 s, block 10 m,
  subtree 5 m, anchor 2 m), single 16-byte key: `HashKey ∥ SeqNum`
- Multi-tier rate limiting: per-IP, per-HashKey, per-SeqNum pre-lookup;
  per-group (groupIdx) post-lookup. The honest-congestion tiers (per-HashKey,
  per-SeqNum, per-group) optionally emit THROTTLED (`-rl-throttle-response`)
  so the listener holds rather than escalates; without it they stay silent
- Sharding-based multicast egress for retransmitted frames

**Architecture:**

```text
Multicast Receivers (INGRESS_WORKERS, groups partitioned)
  ┌──────────────────┐
  │ Join every Nth   │──▶ Cache (memory/redis/aerospike, per-class TTL)
  │ group            │
  └──────────────────┘

NACK Server (NACK_WORKERS goroutines)
  ┌──────────────────┐
  │ UDP listener     │──▶ Rate limit ──▶ Cache lookup ──▶ Retransmit
  └──────────────────┘

Retransmit Egress
  ┌──────────────────┐
  │ Multicast send   │──▶ FF05::B:<shard>:9001
  └──────────────────┘
```

**Cache:** Single 16-byte key (`HashKey ∥ SeqNum`) → raw frame. Pluggable
`shard-common/cache` backend (`-cache-backend`): in-process striped map
(default; a positive `-cache-arena-bytes` keeps the values in one block
allocated at start instead, for a cache that turns over fast), Redis, or
Aerospike for cross-instance shared cache (per-class
TTLs: tx/BEEF 60 s, block 10 m, subtree 5 m, anchor 2 m). See
[shard-common cache backend](https://github.com/lightwebinc/shard-common/blob/main/docs/cache-backend.md).

**→
[retry-endpoint Architecture](https://github.com/lightwebinc/retry-endpoint/blob/main/docs/architecture.md)**:
cache encoding, rate-limit configuration, configuration reference, metrics

---

### shard-common (Protocol Primitives)

**Purpose:** Shared protocol primitives imported by proxy, listener, and retry
endpoint.

**Packages:** `frame` (BRC-12/BRC-124/BRC-128/BRC-130/BRC-132/BRC-133/BRC-134
encode/decode, `EncodeFragment`/`DecodeFragment`/`IsFragment`,
`EncodeSubtreeData`/`DecodeSubtreeData`/`IsSubtreeDataFrame`,
`BlockMsgCoinbase`, `DecodeBlock`, `FrameVerV6`,
`DecodeAnchor`/`IsAnchorFrame`), `shard` (txid → multicast group derivation),
`bundle` (BRC-142 bundle encode/decode + re-bucketing), `seqhash` (XXH64 flow
hash for HashKey), `sequence` (per-shard monotonic counters), `txidset` (TxID
dedup), `cache` (pluggable memory/Redis/Aerospike backend), `pow` (stateless
block-header PoW check), `manifest` (BRC-139 registry + adoption gates), and
`netjoin` (SSM join/leave management). Full list in the repo README.

**→ [shard-common README](https://github.com/lightwebinc/shard-common)**:
package API,
[protocol spec](https://github.com/lightwebinc/shard-common/blob/main/docs/protocol.md)

---

## Ingress Authorization (Miner-tier Gate)

Most ingress is open by design: any sender submits a transaction (BRC-12 /
124 / 128) to the nearest proxy and it is sharded to the fabric. But three
frame classes are **privileged control-plane** messages that egress to a
broadcast group every subscriber receives, and must originate only from
miner-tier peers:

| Class | Frame | Egress group |
|-------|-------|--------------|
| Block announce | BRC-131 (`FrameVerV4`, `BlockMsgAnnounce`) | `GroupBlockBroadcast` |
| Coinbase (deprecated; not produced, carried inline in the BRC-144 block) | BRC-133 (`FrameVerV4`, `BlockMsgCoinbase`) | `GroupBlockBroadcast` |
| Subtree data | BRC-132 (`FrameVerV5`) | `GroupSubtreeDataAnnounce` |

End-user / service consumers (which both submit ordinary transactions) must
not be able to announce blocks, including indirectly, e.g. relaying a libp2p
block-gossip message up a consumer tunnel.

Two distinct mechanisms cover this, and the distinction is load-bearing:
conflating them is how a permissionless network accidentally becomes a
permissioned one:

1. **Permissionless protocol gate (validate the artifact).** A block
   announcement carries its own authorization in the form of proof of work:
   anyone may announce, but the announcement must hash under its claimed
   target. No identity, no allowlist, nothing to coordinate across domains.
   This is the BSV-native gate and the right default for an open network.
2. **Domain-local admission control (govern your own resources).** An operator
   may additionally restrict *which peers may use this domain's edges and
   metered bandwidth*: a business/operational policy (subscription, abuse
   attribution), not a network-wide permission. It is identity/network based
   and therefore only meaningful inside the issuing domain. A peer an operator
   declines can still announce through another domain or its own ingress; the
   network stays open.

The frame-class gate and source allowlist below are mechanism (2), admission
control. Proof-of-work validation is mechanism (1). They compose: a privileged
frame may be required to both arrive on an admitted path AND carry valid work.

### Per-socket frame-class gate (admission control)

The proxy enforces authorization as a property of the **ingress socket**
(every listen socket carries a fixed ingress class), so one edge serves miners
and ordinary consumers interleaved (best fit per device + bandwidth):

- **User / transaction ingress** (`-udp-listen-port`, default 8725;
  `-tcp-listen-port`) accepts transactions + BRC-134 anchor only. Privileged
  BRC-131/133/132 frames are dropped at `forwarder.DispatchClass` and counted
  (`bsp_privileged_frame_rejected_total{frame_type}`). Exposed to all
  consumers.
- **Push lanes (miner-tier ingress).** Blocks and subtrees enter only as
  whole-object push frames on dedicated single-class TCP lanes:
  `-subtree-listen-port` (standard 8726) accepts BRC-143 subtree pushes and
  `-block-listen-port` (standard 8727) accepts BRC-144 block pushes; the
  proxy reframes each onto the fabric internally (BRC-132 subtree data;
  BRC-131 announce with the coinbase carried inline in the block body). Both
  default `0` (disabled) ⇒ the proxy ingests transactions only. There is no
  miner multicast ingress: privileged classes are never submitted as
  multicast frames; multicast is fabric-internal transport.
- **BEEF lane** (`-beef-listen-port`, standard 8728) is a single-class TCP
  lane for BRC-148/149 BEEF object submissions, an **open** class like
  transactions (flow separation, not privilege); BEEF records are also
  accepted on the tx port itself.

### Network access = tier

The gate above is the application-layer enforcement point (it holds even if a
firewall is misconfigured). Operationally, *which* peers can reach the push
lanes is the network-access layer: an operator's control plane / subscription
system routes miner-tier peers to the edge's push lanes (8726/8727,
tunnel-bound) and maintains the firewall source set that admits them; consumer
paths reach only 8725. Miners that are not customers can be added to the
miner source set out of band; no subscription record required. The open data plane stays tier-agnostic (just
sockets + a frame-class gate); the operator's control plane supplies the
routing and source roster.

### Permissionless gate: proof of work

The permissionless mechanism validates the **artifact**, not the emitter. A
BRC-131 block announce carries the 80-byte header in-frame; the proxy gates it
(default on; `-require-block-pow=false` disables) on a cheap stateless check:
`hash(header) ≤
target(nBits)` and that target ≤ a configured difficulty floor
(`-min-pow-bits`; default `0` = no floor, header self-consistency only). Forging a passing header costs work proportional to the
floor; verifying costs one double-SHA256. That asymmetry is the spam gate, and
because proof of work is globally verifiable it needs **zero cross-domain
coordination**: every domain checks identically against the same chain rules,
with no shared key registry to replicate or reconcile.

This is deliberately not full consensus validation (the proxy has no chain
context to confirm `nBits` is the correct retarget for the height); it rejects
ingress spam cheaply, and the consuming node (Teranode) does full validation.
Rejections increment `bsp_block_pow_rejected_total`. Implemented in
`shard-common/pow` + `shard-proxy` (`forwarder.SetBlockPoW`).

**The check belongs at the listener too, not only the proxy.** A block
announcement that originates in another domain arrives over the multicast
fabric (inter-domain peering) and never passes our proxy, so the **listener**
independently re-validates before fan-out (default on;
`-require-block-pow=false` disables):

- **Block announce (BRC-131):** same stateless header-PoW check before
  forwarding downstream; a frame failing PoW is dropped (`bsl_frames_dropped_total{reason="block_pow"}`)
  and not gap-tracked, so a junk injection can't pollute recovery state.
- **Coinbase (BRC-133):** deprecated, and dropped while the gate is on: a
  standalone coinbase frame is counted as
  `bsl_frames_dropped_total{reason="coinbase_legacy"}`. The coinbase travels
  inline in the BRC-144 block body instead, where it inherits the announce's
  PoW; no current producer emits a separate coinbase lane to spoof. The
  message type is retained for a possible future split carriage (see BRC-133).
- **Subtree data (BRC-132):** no in-frame PoW and no block to correlate against
  pre-block; bounded only by admission control + the 5-minute subtree cache
  TTL (unanchored subtrees age out). This is the soft edge, called out
  honestly.

Implemented in `shard-common/pow` + `shard-listener`
(`listener.Worker.SetBlockPoW`), on both the direct and the
BRC-130-reassembled block paths.

> **Anchor transactions (BRC-134) are deliberately ungated, and stay that way.**
> Anchors are **user-submitted**: any participant may create and emit one, and
> wide dissemination to every subscriber is the intended behavior. They carry
> no PoW gate and no admission requirement: the permissionless baseline. This
> is a firm design decision: anchors are NOT folded into the miner-tier gate.

> **Cross-domain note on signing.** Cryptographic frame signing (a per-frame
> identity signature against a pubkey allowlist) is a *domain-local* attribution
> tool, useful inside one operator's domain for billing / abuse attribution,
> but it does NOT generalize across domains: a signature registry is shared
> mutable state with revocation/split-brain coordination costs, exactly what
> multicast set out to avoid. Inter-domain, frames are re-validated by proof of
> work, not by signature. Signing stays an optional per-domain add-on, never the
> network authorization.

---

## Retransmission and Reliability

### NACK Protocol (BRC-126)

Listeners detect sequence gaps and send 64-byte NACK datagrams to retry
endpoints. The full wire format, response protocol, and escalation state machine
are defined in:

**→
[BRC-126 (Retransmission Protocol)](docs/brc-126-retransmission-protocol.md)**

**Protocol elements beyond the bare NACK:**

- **ACK/MISS responses**: every NACK receives a unicast response (16 bytes).
  ACK confirms retransmit dispatched; MISS indicates cache miss and triggers
  immediate escalation to the next endpoint.
- **THROTTLED response (optional)**: an honest-congestion signal (16 bytes,
  `MsgType 0x13`) emitted by the per-flow/per-gap/per-group rate-limit tiers
  when enabled (`-rl-throttle-response`). The listener holds the gap for a
  hinted backoff and retries the same endpoint without escalating or consuming
  its retry budget. The flood (per-source-IP) tier stays silent to avoid
  reflection.
- **Beacon discovery**: retry endpoints periodically multicast ADVERT messages
  (56 bytes) to site/global beacon groups. Listeners maintain a dynamic endpoint
  registry, sorted by `(Tier ASC, Preference DESC)`.
- **Tier-based escalation**: on MISS, listeners advance through endpoints at
  the same tier, then escalate to the next tier. No backoff on MISS; immediate
  retry.
- **Configurable retransmit modes**: endpoints can retransmit via multicast,
  unicast, or both. Responses can be selectively suppressed.

### NACK Dispatch Flow

```text
1. Gap detected (seq > lastSeqNum + 1)
   → Register every missing SeqNum in the pending map with jitter hold-off
     (a jump beyond nack-max-forward-jump re-baselines the flow instead)

2. Background sweeper (every 100 ms, up to 1 s while sweeps are slow)
   → If past nextAttempt and failed rounds < nack-max-retries
     (tier hops and THROTTLED holds don't consume the budget):
     → Select endpoint from registry snapshot (Tier ASC, Preference DESC)
     → Open ephemeral UDP socket; send 64-byte NACK; wait ≤300ms
     → Data frame returned on the socket: re-injected into the pipeline,
       which closes the gap
     → ACK received: the gap stays pending until its frame arrives. A
       unicast-flagged ACK keeps draining 80 ms for the copy and escalates
       on timeout; a bare or multicast ACK counts a failed round (backoff),
       so a copy lost on the same path is asked for again
     → MISS received: advance endpoint; retry immediately (a MISS at the
       deepest endpoint books a failed round and backs off)
     → Timeout: exponential backoff; retry next sweep

3. If failed rounds exhausted or GapTTL exceeded
   → Evict as bsl_gaps_unrecovered_total

4. Multicast repair arrives independently
   → The tracker's auto-fill (Observe) closes the pending gap regardless
     of NACK state
```

### Endpoint Discovery

Retry endpoints advertise via periodic ADVERT beacons (see
[BRC-126](docs/brc-126-retransmission-protocol.md)) and can emit to several
scopes at once (`-beacon-scope both|all`). A listener joins the single beacon
group selected by its `-beacon-scope` (`link|site|org|global`; global to
discover Tier-0 endpoints across domains). Static `-retry-endpoints` seeds
the registry at lowest priority (`Tier=0xFF`; `Preference` descends with list
position so the configured order is kept).

Group address assignments for beacons and the control channel are defined in:

**→
[BRC-129 Multicast Group Address Assignments](docs/brc-129-multicast-addressing.md)**

Inter-AS extension via MP-BGP requires no protocol changes: network teams
extend the multicast fabric; endpoints and listeners operate identically.

### Retry Endpoint Processing

The retry endpoint applies four-tier rate limiting (per-IP, per-HashKey,
per-SeqNum pre-lookup; per-group post-lookup), performs a single-key cache
lookup (`HashKey ∥ SeqNum`), and retransmits via multicast and/or unicast on a
hit. On a miss, a 16-byte MISS response triggers immediate listener escalation.
When `-rl-throttle-response` is enabled, the honest-congestion tiers
(per-HashKey, per-SeqNum, per-group) return a 16-byte THROTTLED response so the
listener holds and retries the same endpoint; without it they stay silent and
the listener falls back to timeout + backoff.

See
**[BRC-126 (Retransmission Protocol)](docs/brc-126-retransmission-protocol.md)**
and
**[retry-endpoint Architecture](https://github.com/lightwebinc/retry-endpoint/blob/main/docs/architecture.md)**
for the full processing pipeline and rate-limit configuration.

### Reliability Characteristics

**Best-effort delivery with deterministic escalation:**

- Multicast delivery is inherently unreliable
- NACK + ACK/MISS provides deterministic gap recovery signaling
- MISS triggers immediate escalation (no wasted backoff time)
- A re-multicast answering another listener's NACK and this listener's own
  NACK are independent; either can fill a gap
- No guarantee of recovery (network partition, cache expiration, all endpoints
  MISS)

**Cache TTL considerations:**

- Default cache TTLs are per frame class: 60 s tx/BEEF, 10 m block,
  5 m subtree, 2 m anchor (`-cache-ttl-*` flags)
- Trade-off: Longer TTL = higher recovery probability, but more memory
- Adjust based on expected gap detection latency and network conditions

**Flood prevention:**

- Cache TTL bounds the retransmit window (60 s for tx; longer for
  control-plane classes); expired frames drop naturally
- The gap tracker's auto-fill suppresses pending NACKs when a multicast
  repair arrives
- Jitter hold-off and exponential backoff reduce NACK storm risk
- All drops are counted in metrics

---

## Subtree Filtering

### Subtree Model

A _subtree_ is an ordered set of related transactions sharing a common batch
context. The 32-byte `SubtreeID` field allows downstream subscribers to
associate frames with a named batch. Teranode uses subtrees to batch
transactions for processing and to link ordered sets of validated transactions
from block templates. Dynamic subtree-to-group binding is specified in
[BRC-127: Subtree Group Announcement](docs/brc-127-subtree-announce.md).

**Use Cases:**

- Shard by transaction type (payments, contracts, tokens)
- Shard by application or service
- Shard by geographic region
- Shard by time window

### Subtree Filter Behavior

**Include Mode:**

```text
subtree-include = "abc123...,def456..."  (hex, 32-byte each)
→ Only frames with SubtreeID in this set pass
```

**Exclude Mode:**

```text
subtree-exclude = "abc123...,def456..."  (hex, 32-byte each)
→ Frames with SubtreeID in this set are dropped (overrides include)
```

**Empty Sets:**

- `subtree-include` empty: all SubtreeIDs accepted
- `subtree-exclude` empty: no exclusion
- Both empty: no subtree filtering (all frames pass)

**BRC-12 Frames:**

- BRC-12 frames have zero SubtreeID
- Only pass subtree filter if zero is explicitly listed in `subtree-include`

---

## Fragmentation (BRC-130)

BRC-130 solves the path-MTU problem for large BSV transactions without relying
on IP-layer fragmentation (unreliable on multicast paths). The proxy slices the
payload into _k_ equal-sized chunks and emits _k_ independent UDP datagrams.
Each datagram carries a 104-byte header that is layout-compatible with BRC-124
at bytes 0–91 (`FrameVer=0x03`).

**Fragment data size** at standard Ethernet MTU (1500 B):
`1500 − 40 − 8 − 104 = 1348 bytes/fragment`.

**Sizing invariants.** Fragmentation is on by default at the 1500 baseline;
`-frag-mtu 0` disables it, which makes any payload larger than the
unfragmented ceiling (`MTU − 140`) undeliverable. The value MUST be sized to
the **smallest MTU on the egress path** (tunnel underlays commonly yield
~1448), never the local NIC: a frame that fits the NIC but not a downstream
tunnel is silently dropped in the underlay with no NACK signal, because the
frame never reaches a listener's gap tracker. Values below the IPv6 minimum
MTU (1280) are not meaningful; 1280 is the floor.

**Per-fragment gap tracking:** The proxy stamps an independent
`HashKey`/`SeqNum` per fragment so each fragment is treated as a separate frame.
Individual lost fragments are recovered via the standard BRC-126 NACK mechanism,
with no changes to the retry endpoint.

**Listener reassembly (`reassembly` package):**

```text
 Fragment arrives (FrameVer=0x03)
   → Allocate slot (TxID key, OrigPayloadLen buffer, FragTotal bitmask, TTL)
   → Copy fragment data at offset = FragIndex × fragDataSize
   → All bits set → canonical-TxID verify (if -verify-payload-hash) → deliver synthetic BRC-124 frame
   → filter → egress → gap-tracking (unchanged)

 TTL expiry (10 s): NACK the missing fragments; hold the slot while that
                    repair is pending (at most 2 m from its opening), else
                    drop it; bsl_reassembly_abandoned_total++
 Hash mismatch:     drop slot; bsl_reassembly_hash_mismatch_total++
```

Key metrics: `bsl_reassembly_started_total`, `bsl_reassembly_completed_total`,
`bsl_reassembly_abandoned_total`, `bsl_reassembly_hash_mismatch_total`.

**→ [BRC-130 Fragmentation](docs/brc-130-fragmentation.md)**: header layout,
fragDataSize derivation, error handling, constants reference

---

## Transaction Coalescing (BRC-142)

BRC-142 is the inverse of BRC-130: instead of splitting one oversized
transaction across many datagrams, it packs many small transactions destined
for the same shard group and subtree into a single bundle datagram (Frame
Version `0x08`). The motivation is packets-per-second, the dominant
data-plane forwarding cost on the replicated fabric and per-tunnel egress
hops; a payload that would cross the fabric as N small packets crosses it as
one.

A bundle cannot reuse the BRC-124 header layout (there is no single TxID for N
transactions), so it carries a dedicated 66-byte header: magic/version, a
shared `SubtreeID`, a single per-`(sender, group, subtree)` `HashKey`/`SeqNum`,
`GroupIdx` + `ShardBits` (pinning the shard generation), `TxCount`, and
`PayloadLen`. Members are length-prefixed transactions (`TxLen` + optional
32-byte TxID + raw tx bytes); standard and EF members self-identify and may be
mixed.

The reference proxy coalesces at the **origin** only (opt-in `-coalesce`,
default off), packing eligible frames within one receive batch and flushing at
batch end: no timer, near-zero added latency. A bundle never exceeds the path
MTU (a transaction that would need BRC-130 is never a member; the two are
mutually exclusive per datagram). Relays re-emit bundles verbatim. NACK
retransmission (BRC-126) operates at bundle granularity: the retry endpoint
caches a bundle as one opaque frame keyed `HashKey ∥ SeqNum`.

Listeners **edge-decoalesce** by default: they split the bundle back into
individual frames before per-consumer egress, so the consumer contract is
unchanged; whole-bundle (consumer-decoalesce) delivery is opt-in. A bundle
built at a different `ShardBits` generation is re-bucketed to the local
generation at the delivery edge before delivery. Malformed or truncated
bundles are dropped and counted, not silently discarded (relay
`bundle_short`/`bundle_malformed`; listener `bundle_decode_error`).

**→ [BRC-142 Coalescing (Bundle) Frame Format](docs/brc-142-coalescing-frame.md)**:
bundle header layout, member format, MTU sizing, bundle-unit NACK,
re-bucketing rules, deployment decisions

---

## Subtree Group Announcement (BRC-127)

BRC-127 defines the dynamic subtree group announcement protocol. Producers
advertise which SubtreeIDs belong to which logical group by sending 64-byte
`SubtreeGroupAnnounce` datagrams (`MsgType 0x30`) to the proxy TCP ingress. The proxy
forwards these verbatim to the control-plane multicast group
(`GroupSubtreeGroupAnnounce = 0xFFFC`). Listeners join this group and populate a
`subtreegroup.Registry`, automatically accepting frames from announced subtrees
without static configuration.

Announcements must be re-sent before their TTL expires (recommended: interval
10–30 s; TTL ≥ 3× interval). If announcements cease, entries expire and frames
are dropped.

**→ [BRC-127 Subtree Group Announcement](docs/brc-127-subtree-announce.md)**:
wire format, listener configuration flags, distribution path, refresh/expiry
rules

---

## Block Announcement Frame Format (BRC-131)

BRC-131 defines a dedicated frame version (`FrameVer 0x04`) for distributing
blocks to all fabric subscribers. Two message types are defined:

- **BlockAnnounce (`MsgType 0x01`)**: the payload is a complete BRC-144 block
  object carried verbatim (header, counts, subtree roots, full coinbase,
  height, coinbase BUMP); the block header is `payload[0:80]`. Subscribers
  use this to update block templates and validate received transactions
  against the new chain tip.
- **CoinbaseTx (`MsgType 0x02`)**: carries the raw coinbase transaction bytes.
  The ContentID in the frame header is the SHA256d of the coinbase transaction.
  Deprecated and retained (see BRC-133): current implementations do not
  produce it, the listener's default-on block-control gate drops it, and the
  coinbase travels inline in the BRC-144 block body.

Both types share the 92-byte BRC-124 header layout and are delivered on the
**GroupBlockBroadcast** group (`FF0E::B:FFFE`), ensuring global reach
independent of shard assignment. Every subscriber receives every block
announcement; there is no shard or subtree filtering for block frames.

Sequence tracking and NACK-based retransmission work identically to BRC-124: the
proxy stamps `HashKey` and `SeqNum` in-place, listeners track the control flow
for gaps, and retry endpoints cache and retransmit V4 frames back to the control
group (not to a shard group, a critical routing distinction).

For payloads exceeding the path MTU (uncommon for typical block announcements
but relevant for large coinbase transactions under the deprecated `CoinbaseTx`
type), the proxy uses BRC-130
fragmentation with `OrigFrameVer=0x04` in the fragment header.

**→
[BRC-131 Block Announcement Frame Format](docs/brc-131-block-announcements.md)**:
frame header layout, BlockAnnounce payload format, CoinbaseTx payload, gap
tracking on the control flow, fragmentation rules, proxy/listener/retry-endpoint
changes

---

## Subtree Data Frame Format (BRC-132)

BRC-132 defines Frame Version `0x05` for distributing complete subtree data
payloads, the transaction hashes (and optionally fee/size metadata) that make
up a Merkle subtree, over the multicast fabric. This fills the gap between
individual transaction distribution (BRC-124) and block-level metadata
(BRC-131), enabling subscribers to reconstruct subtree Merkle trees locally and
verify block inclusion without fetching individual transactions.

Two message types are defined:

- **HashesOnly (`MsgType 0x01`)**: 32-byte transaction hash per node, plus a
  24-byte metadata prefix (TotalFees, TotalSizeBytes, NodeCount) and a conflict
  set.
- **FullNodes (`MsgType 0x02`)**: 48-byte entry per node (TxHash + Fee + Size),
  same prefix and conflict set.

Both types are delivered on the **GroupSubtreeDataAnnounce** group (`FF0X::B:FFFB`).
BRC-127 subtree group announcements use a separate group
(`GroupSubtreeGroupAnnounce`, `FF0X::B:FFFC`).

The 92-byte header is layout-identical to BRC-124. `HashKey` is computed as
`XXH64(senderIPv6 ∥ 0xFFFB ∥ subtreeID)` so each (sender, subtreeID) pair owns
an independent sequence stream. Because payloads range from ~32 MB (HashesOnly,
1M nodes) to ~48 MB (FullNodes, 1M nodes), BRC-130 fragmentation is always
required in practice; the proxy sets `OrigFrameVer=0x05` in each fragment
header. Listener reassembly is keyed by SubtreeID; SHA256d hash verification is
skipped (SubtreeID is a Merkle root, not a payload double-hash). The listener
performs no post-reassembly Merkle-root recomputation; the proxy verifies the
root at ingress (`-verify-subtree-root`, default on).

Sequence tracking and NACK retransmission are identical to BRC-124 and BRC-131:
the retry endpoint joins `FF0X::B:FFFB`, caches BRC-132 frames and their BRC-130
fragments, and retransmits to `FF0X::B:FFFB` on NACK (not to a shard group).

**→ [BRC-132 Subtree Data Frame Format](docs/brc-132-subtree-data.md)**: frame
header layout, MsgType payload formats, fragmentation rules, Merkle
verification, proxy/listener/retry-endpoint changes, error handling, constants
reference

---

## Coinbase Transaction Frame Format (BRC-133, deprecated)

> **Deprecated, and retained deliberately.** Current implementations do not
> produce standalone coinbase frames: a coinbase is invalid to a node unless it
> is connected to its block, so it rides inline in the BRC-144 block body. The
> listener's block-control gate (`-require-block-pow`, default on) drops any
> standalone coinbase frame
> (`bsl_frames_dropped_total{reason="coinbase_legacy"}`). The format is kept,
> not withdrawn, so that a future design can carry blocks and their coinbase
> separately on the fabric and recombine them at the edges; `MsgType 0x02`,
> BRC-133, and `GroupCoinbaseFlow` (`0xFFF8`) stay reserved and are never
> reused. Until then the format below applies only where an operator has
> explicitly disabled the gate.

BRC-133 formalizes the wire mechanism for distributing coinbase transactions as
a dedicated message type (`BlockMsgCoinbase = 0x02`) within BRC-131 block
control frames (FrameVer `0x04`). Coinbase transactions are delivered to all
subscribers via the **GroupBlockBroadcast** group (`FF0E::B:FFFE`), independent
of shard assignment.

The 92-byte header is identical to the BRC-124 / BRC-131 layout. The ContentID
field (bytes 8–39) carries the CoinbaseTxID (SHA256d of the coinbase
transaction). The proxy stamps `HashKey` as `XXH64(senderIPv6 ∥ 0xFFF8 ∥ zeros)`
(the virtual `GroupCoinbaseFlow` index, giving the coinbase lane a flow
identity independent of other `0xFFFE` traffic while frames still egress on the
Block Control channel) and a monotonic `SeqNum` in-place. The raw BSV-serialized coinbase transaction
(no P2P envelope) is carried as the payload.

Sequence tracking and NACK retransmission are identical to BRC-131: the retry
endpoint joins `FF0E::B:FFFE`, caches FrameVerV4 frames with `MsgType=0x02`, and
retransmits to `FF0E::B:FFFE` on NACK.

**→
[BRC-133 Coinbase Transaction Frame Format](docs/brc-133-coinbase-delivery.md)**:
header layout, MsgType constants, proxy/listener/retry-endpoint changes,
sequencing rules

---

## Anchor Transaction Frame Format (BRC-134)

BRC-134 defines Frame Version `0x06` for distributing chained anchor
transactions over the multicast fabric. An _anchor transaction_ is the root
(first) transaction in a chain of dependent transactions; because all subsequent
transactions reference it as an input, every subscriber must receive it
regardless of which shard its TxID would otherwise hash to.

Anchor frames are delivered on the **GroupBlockBroadcast** group
(`FF0E::B:FFFE`), the same global control channel used for BRC-131 block
announcements and (deprecated, retained) BRC-133 coinbase transactions.

The 92-byte header is layout-identical to BRC-124 with Frame Version `0x06` at
offset 6. The TxID field (bytes 8–39) carries the SHA256d of the anchor
transaction. `HashKey` is stamped as `XXH64(senderIPv6 ∥ 0xFFF9 ∥ zeros)` by the
proxy (the virtual `GroupAnchorFlow` index, giving anchors a flow identity
independent of other `0xFFFE` traffic while frames still egress on the Block
Control channel); `SeqNum` is a monotonic per-sender counter. The raw BSV-serialized anchor
transaction is carried as the payload (no P2P envelope). BRC-130 fragmentation
is not defined for BRC-134.

Sequence tracking and NACK retransmission are identical to BRC-131 and BRC-133:
the retry endpoint joins `FF0E::B:FFFE`, caches FrameVerV6 frames, and
retransmits to `FF0E::B:FFFE` on NACK.

**→
[BRC-134 Anchor Transaction Frame Format](docs/brc-134-anchor-transactions.md)**:
header layout, FrameVerV6 constant, proxy/listener/retry-endpoint changes,
sequencing rules

---

## Block Header Format (BRC-135)

BRC-135 defines Frame Version `0x07` for distributing standalone 80-byte BSV
block headers as a lightweight derivative of BRC-131 `BlockAnnounce` frames. Any
node that receives a `BlockAnnounce` can act as an _emitter_: it extracts the
80-byte header from the announce payload, wraps it in a 172-byte BRC-135 frame
(92-byte header + 80-byte payload), stamps its own `HashKey`/`SeqNum`, and sends
it to downstream consumers via unicast or multicast egress.

BRC-135 frames are emitter-originated and are NOT re-injected onto the primary
fabric (`FF0E::B:FFFE`). They target downstream consumers that need only block
headers (SPV clients, header-chain validators, mining coordinators). At 172
bytes total, no fragmentation is required. BRC-135 frames are not covered by the
primary-fabric BRC-126 NACK path; recovery relies on redundant emitters,
upstream BRC-131 NACK retransmission, or application-level retry.

**→
[BRC-135 Multicast Block Header Format](docs/brc-135-block-header-format.md)**:
header layout, FrameVerV7 constant, payload format, sequencing, retransmission
strategy

---

## Shard Manifest Announcement (BRC-139)

BRC-139 defines a periodic announcement datagram (MsgType `0x40`, a 64-byte
header plus variable payload) that each participant emits to the beacon group
(`FF0X::B:FFFD`, `GroupBeacon`/`0xFFFD`). It carries the announcer's
`ShardBits`, joined-group set (list or bitmap form), `GenerationID`, and role
hint. BRC-139 datagrams do not carry a BRC-124 frame header, are not
proxy-stamped, are not retransmitted, and are never ACKed.

The `shard-manifest` daemon is the canonical announcer. (Protocol-wise any
participant MAY self-announce its own configuration, but no data-plane
component implements it: proxy, listener, and retry-endpoint are consumers
only.) Consumers detect cross-peer divergence and, when opted in via
[Automatic Shard Configuration](#automatic-shard-configuration), adopt
`Authoritative=1` values after a quorum + hysteresis gate.

**→ [BRC-139 Shard Manifest Announcement](docs/brc-139-shard-manifest.md)**:
wire format, flags, encoding-form rules, beacon-group routing, observer and
auto-config consumer profiles

---

## Source-Specific Multicast (SSM)

The fabric runs in either Source-Specific Multicast (SSM, **the default and
first-class mode**) or Any-Source Multicast (ASM, a **lab/dev fallback**,
`sourceMode: asm`). SSM is required for **inter-domain** operation (RFC 8815
forbids inter-domain ASM) and gives RP-less, loop-free source trees; it is the
default across the Helm charts and infra repos. ASM is retained only for
smcroute collapsed-unicast labs (and the bare
binary CLI default, since a bare invocation is a lab/dev scenario). SSM vs ASM is
a deployment/transport mode only: frame format, NACK protocol, HashKey
computation, and shard derivation are unchanged. Under SSM, receivers
`(S,G)`-join the publisher roster (`-ssm-publishers-static`, the
lab/bootstrap path; above 16 publishers production must use manifest
discovery) instead of `(*,G)`, each emitter binds a routable per-node source
(`-bind-source` / Helm `config.bindSource`), and the fabric
routers apply SSM semantics to every `FF0X` group range in use (RFC 4604 §2).

### Addressing

The address space is selected by `(sourceMode, scope)`. Inter-domain delivery
uses SSM (RFC 8815); ASM at global scope is limited to a single domain.

| Mode | Site scope (intra-domain) | Global scope (inter-domain) |
| ---- | ------------------------- | --------------------------- |
| ASM  | `FF05::B:idx`             | Single domain (RFC 8815)    |
| SSM  | `FF05::B:idx`, (S,G)      | `FF0E::B:idx`, (S,G)        |

Both modes use the registered `FF0X::B` block: RFC 3307 §4.1 requires
multicast addresses assigned by IANA (here `FF0X::B:0` to `FF0X::B:FFFF`) to
use P=0, T=0. A single
`engine.Addr(groupIdx, port)` helper centralizes derivation; mode and scope
are resolved once at engine construction via `shard.Prefix(mode, scope)`.

### Key properties

- **Distinct source IP per publisher** (`bindSource`, set on every emitter).
  Required by PIM-SSM RPF and preserves the per-publisher HashKey flow
  semantics. Anycast/shared-source deployments are not supported; for a single
  stable identity use VRRP active-standby (failover, not load distribution).
- **Source discovery.** Data-plane sources flow through shard-manifest
  (BRC-139 `Flags.SourcesValid`); receivers enable manifest consumption
  (`-manifest-consumer-enabled` / Helm `config.autoShardConfig`). Control
  groups (beacon, manifest, subtree-announce) are joined against per-group
  bootstrap source lists (`-ssm-bootstrap-*` / Helm `config.ssmBootstrap.*`,
  IPv6 literals or DNS names re-resolved on refresh).
- **Receiver joins** use `MCAST_JOIN_SOURCE_GROUP` (RFC 3678) via the shared
  `netjoin` helper (`(S,G)` syscall wrappers plus a `Limiter`); join-set
  diffing lives in the listener's manifest applier, and the join-rate limiter
  is not yet wired at the call sites.

### Deployment postures

Four self-consistent network + config states. **C is recommended for new
intra-domain deployments; D for inter-domain.** AutoShardConfig works across all
four.

| Posture | Data plane | Control plane | Fabric                         | Inter-domain  |
| ------- | ---------- | ------------- | ------------------------------ | ------------- |
| A       | ASM        | ASM           | PIM-SM + RP                    | No (RFC 8815) |
| B       | SSM        | ASM           | PIM-SM (RP) **and** PIM-SSM    | Data only     |
| C       | SSM        | SSM           | PIM-SSM only (no RP/MSDP)      | Intra only    |
| D       | SSM        | SSM, global   | PIM-SSM + inter-domain peering | Yes           |

At the target scale (hundreds of publishers/listeners), SSM requires raising
`net.ipv6.mld_max_msf`, deterministic per-pod IPv6 (Multus + Whereabouts),
fabric mfib sizing, and join-rate limiting in `netjoin`.

---

## Automatic Shard Configuration

shard-proxy and shard-listener can opt in to consuming BRC-139 manifests
(`-manifest-consumer-enabled` / Helm `config.autoShardConfig.enabled=true`)
and adopting the announced `ShardBits` /
`SourceModeSSM` after a quorum + hysteresis gate. Manual CLI/env pins always
win. It works identically under ASM and SSM and across all four deployment
postures (the beacon-socket join is ASM under A/B, SSM under C/D). When disabled
(the default), manual configuration is used and behavior is unchanged.

A shared `shard-common/manifest/` package holds the registry, adoption gates,
and source-set union; proxy and listener wrap it with their own apply semantics.
shard-manifest is the sole authority; data-plane components are consumers only.

### Adoption modes

- **Observe (default, `liveResharding=false`).** The proxy keeps its configured
  `ShardBits` and `SourceModeSSM` (manual values always win) and reports
  announcers that disagree as divergence (`multicast_manifest_divergence_total`
  per field, plus a warning when a field starts diverging). It never restarts
  itself: a restart re-reads the same flags, so it would come back unchanged.
  To move a proxy to a new value, change the flag and restart it. The listener
  behaves the same way: it keeps its configured `ShardBits` and source mode and
  reports divergence (one warning per field, and a line when it clears).
- **Live re-sharding (opt-in, `liveResharding=true`).** A re-shard is a
  generation transition signaled by a BRC-139 `Successor` block carrying the
  incoming `ShardBits` (constrained to ±1) and a `TransitionEpoch`. While the
  Successor block holds quorum, the proxy dual-emits each frame to both the
  current and successor layouts (`forwarder.BridgingEngine`); downstream TxID
  dedup absorbs the duplicates. Fragmented (BRC-130) transactions and relayed
  (BRC-142) bundles are emitted once, to the running layout, and every bridge
  destination uses the running prefix, so a successor that changes the source
  mode gets no dual emit under its own prefix. There is no automatic cutover:
  restart each proxy with the successor's `-shard-bits` (and, when the
  successor changes it, `-source-mode`, plus `-bind-source` for SSM) inside
  that window, and keep receivers joined to both layouts until every proxy
  runs the successor. Listener-side
  successor union-join is not yet implemented. Requires egress dedup sized to
  ≥ 2× the bridging window.

### Listener auto-join

With `-shard-include-from-manifest` (Helm
`config.autoShardConfig.shardIncludeFromManifest`), a listener's effective
subscription is `union(-shard-include, pilot_groups)`, where `pilot_groups` is
the union of `Flags.PilotOnly` announcers' `Flags.GroupsValid` payloads.
Static `-shard-include` entries are
never leaved; pilot-added groups are leaved only when no pilot still claims
them.

**→ [BRC-139 Shard Manifest Announcement](docs/brc-139-shard-manifest.md)**:
the normative wire format, adoption gates, and Successor-block layout this
behavior implements.

---

## Testing and Validation

### subtx-generator

**Purpose:** Random BSV-shaped frame generator for load and functional testing.

**Features:** random BSV-shaped payloads, deterministic subtree ID pool,
optional gap injection (`-seq-gap-every`, `-seq-gap-delay`) for NACK/retransmit
tests, multi-core token-bucket pacer.

**→ [subtx-generator README](https://github.com/lightwebinc/subtx-generator)**:
usage examples, flags

### shard-listener E2E Tests

**Purpose:** Self-contained end-to-end tests for listener functionality.

**Approach:** Inject frames as unicast UDP directly to listener's bound port
(`[::1]:listen-port`), bypassing proxy and multicast fabric. This avoids Linux
loopback multicast reliability issues on CI.

**Test Scenarios:**

1. Basic delivery (all frames, metric verification)
2. Shard filter (single shard acceptance)
3. Strip-header (payload-only forwarding)
4. BRC-130 fragmentation (reassembly and delivery)
5. Reference lane (per-class TCP lanes, `bsl_lane_*` metrics)

**Execution:**

```bash
cd shard-listener
make test-e2e
```

**Documentation:**
[shard-listener README](https://github.com/lightwebinc/shard-listener)

### Integration Test Scenarios (multicast-test)

**Purpose:** Full-stack integration testing across all components.

The [multicast-test](https://github.com/lightwebinc/multicast-test) repository
is the public integration suite: a **Go Docker harness** (`harness/`) of 60+
scenario tests driven by `go test`. Each scenario spawns ephemeral Docker
containers on an isolated IPv6 multicast bridge (`fd10::/64`) and covers
functional filters, NACK retransmission, fragmentation, BRC-127 group
announcements, BRC-131/132/134 control-plane delivery, BRC-142 coalescing,
the BRC-148/149 BEEF plane, SSM join and ASM-fallback checks, unified
logging, TxID dedup with Redis, and rate-limit defenses. See the repo's
[`SCENARIOS.md`](https://github.com/lightwebinc/multicast-test/blob/main/SCENARIOS.md)
for the full index.

Host-level deployment testing is outside this suite.

**Getting Started:**

```bash
cd multicast-test
make test          # all scenarios (over an hour, requires Docker + sudo)
make test-quick    # tier-1 filter scenarios
make help          # show all targets (tiered: test-retransmit, test-frag,
                   #   test-bgp, test-ssm, test-manifest, test-coalesce,
                   #   test-beef, test-one T=TestScenarioNN_Name, …)
```

---

## Deployment Considerations

### Platform Support

| OS                   | Service Manager | Network Config     | Proxy | Listener | Retry | Manifest |
| -------------------- | --------------- | ------------------ | ----- | -------- | ----- | -------- |
| Ubuntu 24.04         | systemd         | Netplan / ip       | ✓     | ✓        | ✓     | ✓        |
| Debian 13            | systemd         | ifupdown / ip      | ✓     | ✓        | ✓     | ✓        |
| FreeBSD 14           | rc.d            | rc.conf / ifconfig | ✓     | ✓        | ✓     | ✓        |
| AWS EC2              | systemd         | ENI + Terraform    | ✓     | ✓        | ✓     | ✓        |
| Kubernetes (k0s ref) | kubelet         | Multus macvlan     | ✓     | ✓        | ✓     | ✓        |

Kubernetes deployment is provided by
[multicast-kube-infra](https://github.com/lightwebinc/multicast-kube-infra),
which composes the per-service Helm charts (`charts/shard-proxy`,
`charts/shard-listener`, `charts/retry-endpoint`, `charts/subtx-generator`); the
`shard-manifest`, `teranode-bridge`, and `arcade-bridge` charts ship
standalone and are deployed separately.

For a single-host footprint, the three services deploy as a **collapsed
node**: `shard-proxy`, `shard-listener`, and `retry-endpoint` co-located on
one multi-homed host (uplink for sender ingress, multicast-fabric interface
for IPv6 multicast in/out), on Ubuntu 24.04, Debian 13, FreeBSD 14, AWS EC2,
or any SSH host.

### Networking Requirements

**Ingress (shard-proxy):**

- IPv6 enabled on egress interface(s)
- Multicast routing / MLD snooping configured for subscriber fabric
- Optional: GRE tunnel for cloud VMs
- Optional: eBGP for nearest-node routing

**Listener (shard-listener):**

- IPv6 enabled on ingress interface
- MLDv1/v2 support for multicast group join
- Optional: BGP for listener reachability into fabric
- Firewall: multicast-fabric perimeter (default-on in listener-infra)

**Retry Endpoint (retry-endpoint):**

- IPv6 enabled on multicast interface
- Optional: Redis or Aerospike for shared cache (multi-node deployments)

### Firewall Configuration

**Proxy (ingress-infra):**

- Allow UDP/TCP transaction ingress on the user listen port (default 8725)
  from all consumers
- If the push lanes are enabled (`-subtree-listen-port` 8726 /
  `-block-listen-port` 8727), bind them tunnel-side and allow them **only**
  from the miner-tier source set (tunnels / firewall allowlist); they accept
  privileged subtree/block push frames. See
  [§ Ingress Authorization](#ingress-authorization-miner-tier-gate).
- Allow IPv6 multicast egress on egress interface

**Listener (listener-infra):**

- **Multicast-fabric perimeter:** Built-in firewall enforces, on the fabric
  interface:
  - Ingress: only multicast data and beacons, plus unicast NACK replies from
    the configured retry endpoints
  - Egress: only NACK datagrams to those endpoints (and multicast egress when
    enabled)
  - All other traffic dropped; no forwarding to other interfaces
- See
  [listener-infra security docs](https://github.com/lightwebinc/listener-infra/blob/main/docs/security.md)

**Retry Endpoint (retransmission-infra):**

- Simplified UDP-only firewall
- Allow NACK ingress on port 9300
- Allow multicast egress on egress interface

### BGP Integration

**Ingress (ingress-infra):**

- Optional eBGP on ingress interface
- Announce shared prefixes from all proxy nodes
- Senders routed to nearest proxy via BGP best-path selection
- See
  [ingress-infra BGP docs](https://github.com/lightwebinc/ingress-infra/blob/main/docs/bgp.md)

**Listener (listener-infra):**

- Optional BGP for listener reachability into fabric
- Advertise listener's own unicast prefix
- Enables MLD/PIM distribution trees in L3 fabrics
- See
  [listener-infra BGP docs](https://github.com/lightwebinc/listener-infra/blob/main/docs/bgp.md)

**Retry Endpoint (retransmission-infra):**

- No BGP integration (pure cache-and-retransmit service)

### Scaling Guidelines

**Ingress Scaling:**

- Add more proxy nodes (stateless, no coordination)
- Increase `shard_bits` to split multicast groups
- Use eBGP for load distribution across nodes

**Listener Scaling:**

- Deploy multiple listeners with different `shard-include` configurations
- Use subtree filtering for application-level sharding
- Horizontal scale: add more listeners per shard/subtree

**Retry Endpoint Scaling:**

- Deploy multiple retry endpoints with a shared Redis or Aerospike cache
- Cross-instance deduplication prevents duplicate retransmissions
- Rate limiting protects against NACK storms

### Monitoring and Metrics

All services expose Prometheus metrics on dedicated ports:

| Service        | Metrics Port | Prefix |
| -------------- | ------------ | ------ |
| shard-proxy    | :9100        | bsp\_  |
| shard-listener | :9200        | bsl\_  |
| retry-endpoint | :9400        | bre\_  |
| shard-manifest | :9091        | bsm\_  |

Key signals: `bsp_packets_dropped_total`, `bsl_gaps_detected_total`,
`bsl_gaps_unrecovered_total`, `bre_cache_misses_total`,
`bre_rate_limit_drops_total`, `bsm_announcements_sent_total`. See each
component's docs for full metric reference.

### Graceful Shutdown

All services handle SIGINT/SIGTERM identically: set draining flag (`/readyz` →
503), optional drain timeout, close ingress sockets, wait for in-flight
processing, flush OTLP exporter.

---

## References and Further Reading

### Source Documentation

**Protocol:**

- [Wire Protocol Specification](https://github.com/lightwebinc/shard-common/blob/main/docs/protocol.md):
  Complete BRC-12/BRC-124/BRC-128 frame format
- [BRC-124 Frame Format](docs/brc-124-frame-format.md): 92-byte header,
  HashKey/SeqNum per-flow sequencing, backward compatibility
- [BRC-126 Retransmission Protocol](docs/brc-126-retransmission-protocol.md):
  NACK/ACK/MISS wire formats, ADVERT beacon, tier/preference model
- [BRC-127 Subtree Group Announcement](docs/brc-127-subtree-announce.md):
  SubtreeGroupAnnounce wire format, proxy forwarding, listener integration
- [BRC-128 Extended Format](docs/brc-128-ef-frame-format.md): EF payload
  format, detection, infrastructure impact
- [BRC-129 Multicast Group Address Assignments](docs/brc-129-multicast-addressing.md):
  IPv6 address scheme, control-plane indices, beacon groups
- [BRC-130 Fragmentation](docs/brc-130-fragmentation.md): fragment header
  layout, fragDataSize, per-fragment NACK, reassembly algorithm, metrics
- [BRC-131 Block Announcement Frame Format](docs/brc-131-block-announcements.md):
  block frame header, BlockAnnounce + CoinbaseTx payloads, control-group
  routing, proxy/listener/retry-endpoint changes
- [BRC-132 Subtree Data Frame Format](docs/brc-132-subtree-data.md): frame
  header layout, HashesOnly/FullNodes payload formats, fragmentation rules,
  Merkle verification, proxy/listener/retry-endpoint changes
- [BRC-133 Coinbase Transaction Frame Format](docs/brc-133-coinbase-delivery.md):
  coinbase frame wire format, MsgType constants, proxy/listener/retry-endpoint
  changes (deprecated and retained; reserved for a possible split carriage)
- [BRC-134 Anchor Transaction Frame Format](docs/brc-134-anchor-transactions.md):
  anchor frame wire format, FrameVerV6, proxy/listener/retry-endpoint changes
- [BRC-135 Multicast Block Header Format](docs/brc-135-block-header-format.md):
  standalone block header split, FrameVerV7, emitter-originated sequencing
- [BRC-139 Shard Manifest Announcement](docs/brc-139-shard-manifest.md):
  periodic participant configuration announcement (shard_bits, joined groups,
  GenerationID); beacon-group distribution
- [BRC-142 Coalescing (Bundle) Frame Format](docs/brc-142-coalescing-frame.md):
  bundle header layout, member format, MTU sizing, bundle-unit NACK,
  re-bucketing rules
- [BRC-143 Subtree Data Frame Format](docs/brc-143-subtree-data.md):
  push-lane subtree object format (in-band root, node count, ordered hashes)
- [BRC-144 Block Frame Format](docs/brc-144-block-frame.md): push-lane block
  object format (strict Teranode block-body parity, inline coinbase)
- [BRC-148 Shard Domain Partitioning and BEEF Object Plane](docs/brc-148-shard-domain-beef-plane.md):
  object planes by index high nibble; BEEF plane as domain `0x1`
- [BRC-149 Multicast BEEF Object Frame Format](docs/brc-149-beef-object-frame.md):
  FrameVer `0x09`, submission/delivery record grammars

**Services:**

- [shard-proxy Architecture](https://github.com/lightwebinc/shard-proxy/blob/main/docs/architecture.md)
- [shard-listener Architecture](https://github.com/lightwebinc/shard-listener/blob/main/docs/architecture.md)
- [retry-endpoint Architecture](https://github.com/lightwebinc/retry-endpoint/blob/main/docs/architecture.md)

**Infrastructure:**

- [Host deployment](docs/infra/README.md): the Ansible/Terraform conventions
  shared by the infra repositories (platforms, operations, Terraform layout,
  OS notes)
- [ingress-infra Architecture](https://github.com/lightwebinc/ingress-infra/blob/main/docs/architecture.md)
- [listener-infra Architecture](https://github.com/lightwebinc/listener-infra/blob/main/docs/architecture.md)
- [retransmission-infra Architecture](https://github.com/lightwebinc/retransmission-infra/blob/main/docs/architecture.md)

### Conceptual Attribution

The IPv6 multicast transaction broadcast architecture from which this software
draws inspiration was articulated by Dr. Craig S. Wright:

- [Multicast Within Multicast: Anycast, Sharded Resends, and Hierarchical Distribution for Transaction and Block Propagation](https://singulargrit.substack.com/p/multicast-within-multicast-anycast)
- [Multicast as the Only Viable Architecture](https://singulargrit.substack.com/p/multicast-as-the-only-viable-architecture)
- [Singulargrit Substack](https://singulargrit.substack.com/)

### Standards

#### BRC-12: Raw Transaction Format

- The BRC-12 wire-frame format transports transactions conforming to BRC-12
- [BSV Blockchain Standards Repository](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0012.md)

#### BRC-30: Extended Format (EF) Transaction

- The payload format for BRC-128 frames
- [BSV Blockchain Standards Repository](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0030.md)

---

## Appendix: Quick Reference

### Default Ports

| Service                     | Port         | Protocol | Purpose                                      |
| --------------------------- | ------------ | -------- | -------------------------------------------- |
| shard-proxy (UDP ingress)   | 8725         | UDP      | User/tx frame ingress                        |
| shard-proxy (TCP ingress)   | configurable | TCP      | Reliable frame ingress (disabled by default in the OSS binary; TCP is the recommended submission transport) |
| shard-proxy (subtree push)  | 8726 (default: disabled) | TCP | Privileged BRC-143 subtree push lane (`-subtree-listen-port`; reframed to BRC-132) |
| shard-proxy (block push)    | 8727 (default: disabled) | TCP | Privileged BRC-144 block push lane (`-block-listen-port`; reframed to BRC-131) |
| shard-proxy (BEEF lane)     | 8728 (default: disabled) | TCP | Open-class BRC-149 BEEF record lane (`-beef-listen-port`; flow separation) |
| shard-proxy (egress)        | 9001         | UDP      | Multicast egress                             |
| shard-listener (multicast)  | 9001         | UDP      | Multicast receive                            |
| shard-listener (NACK)       | 9300         | UDP      | NACK send                                    |
| retry-endpoint (multicast)  | 9001         | UDP      | Multicast receive                            |
| retry-endpoint (NACK)       | 9300         | UDP      | NACK receive                                 |
| retry-endpoint (retransmit) | 9001         | UDP      | Retransmission egress                        |
| consumer (subtree lane)     | 9143         | TCP      | Consumer-side: BRC-143 delivery lane the edge dials (teranode-bridge, arcade-bridge) |
| consumer (block lane)       | 9144         | TCP      | Consumer-side: BRC-144 delivery lane the edge dials (teranode-bridge, arcade-bridge) |
| overlay-bridge (BEEF lane)  | 9171         | TCP      | Consumer-side: BRC-149 delivery-record lane the edge dials |
| overlay-bridge (header lane)| 9172         | TCP      | Consumer-side: BRC-135 stream-form header lane the edge dials |

### Metrics Ports

| Service        | Port | Endpoint                          |
| -------------- | ---- | --------------------------------- |
| shard-proxy    | 9100 | `/metrics`, `/healthz`, `/readyz` |
| shard-listener | 9200 | `/metrics`, `/healthz`, `/readyz` |
| retry-endpoint | 9400 | `/metrics`, `/healthz`, `/readyz` |
| shard-manifest | 9091 | `/metrics`, `/healthz`, `/readyz` (`bsm_` prefix) |

### Default AS Numbers

| Service               | AS    |
| --------------------- | ----- |
| ingress-infra (proxy) | 65001 |
| listener-infra        | 65002 |

### Frame Version Summary

| Version | Header Size | Flow Sequencing      | Subtree Support          |
| ------- | ----------- | -------------------- | ------------------------ |
| BRC-12  | 44 bytes    | No                   | No                       |
| BRC-124 | 92 bytes    | Yes (HashKey/SeqNum) | Yes                      |
| BRC-128 | 92 bytes    | Yes (HashKey/SeqNum) | Yes (EF payload)         |
| BRC-130 | 104 bytes   | Yes (per-fragment)   | Yes (fragmented)         |
| BRC-131 | 92 bytes    | Yes (HashKey/SeqNum) | No (ctrl-plane)          |
| BRC-132 | 92 bytes    | Yes (per-subtree)    | No (ctrl-plane)          |
| BRC-133 | 92 bytes    | Yes (HashKey/SeqNum) | No (ctrl-plane coinbase; **deprecated**, retained: not produced, dropped by default, coinbase is inline in BRC-144) |
| BRC-134 | 92 bytes    | Yes (HashKey/SeqNum) | No (ctrl-plane anchor)   |
| BRC-135 | 92 bytes    | Yes (emitter-stamped HashKey/SeqNum) | No (ctrl-plane header egress) |
| BRC-142 | 66 bytes (bundle) | Yes (per-bundle HashKey/SeqNum) | Yes (members share one group + subtree) |
| BRC-149 | 92 bytes    | Yes (HashKey/SeqNum) | TopicID in SubtreeID slot (BEEF plane)  |
