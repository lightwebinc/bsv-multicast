# Chapter 2: Addressing scopes

**In this chapter** you will learn to:

- read any multicast group address in the network and say which scope,
  plane and shard it names
- compute the group for a transaction or a topic by hand
- explain why source-specific joins use the same addresses as any-source
  joins here
- read a port number as part of the addressing plan
- tell, for any address or identifier you meet, what it names and how
  far it travels

## 2.1 Two families of scope

![Addressing scopes](figures/fig-02-scopes.svg)

*Figure 2-1. Group scopes are enforced by routers. What sits above the
groups is decided by who asked.*

Every identifier in the network answers two questions: *what does it
name?* and *how far does it reach?* There are two families.

**Underlay scopes** are the IPv6 multicast scopes you know. A router
decides how far a group reaches by the scope nibble in the address and by
where its scope boundaries are configured.

**Above the groups** the unit is the topic. A topic reaches whoever
asked an edge for it, and a consumer's lane carries only the topics that
consumer asked for. No router configuration defines either, and none
can widen them.

The rest of the chapter takes the identifiers one at a time, underlay
first.

## 2.2 The multicast group address

![Anatomy of a multicast group address](figures/fig-02-group-address.svg)

*Figure 2-2. Sixteen bytes: scope in byte 1, the group ID in bytes 12 and
13, the index in bytes 14 and 15.*

Every group in the network has the form `FF0X::B:idx`.

| Bytes | Field | Value |
|---|---|---|
| 0 | multicast | `FF` |
| 1, high nibble | flags | `0`, always |
| 1, low nibble | scope | `2` link, `5` site, `8` organization, `E` global |
| 2 to 11 | | zero |
| 12 to 13 | group ID | `0x000B`, the group ID registered with IANA for Bitcoin |
| 14 to 15 | index | 16 bits: which group within the block |

The flags nibble is `0` because the group ID is an IANA assignment, and
RFC 3307 requires such addresses to be permanent (T = 0) and not
prefix-based (P = 0). This has one consequence that engineers do not
expect if they know the `FF3x::/32` source-specific range: **this
network does not use it.** Section 2.5 explains what it does instead.

### Scope

| Scope | Prefix | Reach | Use |
|---|---|---|---|
| Link | `FF02` | one segment; no router forwards it | bench and lab work |
| Site | `FF05` | one site, bounded where the operator sets the site boundary | the usual scope inside one deployment |
| Organization | `FF08` | the sites of one operator | discovery and announcement groups across an operator's sites |
| Global | `FF0E` | across domains | delivery between operators, with source-specific joins only |

Any-source multicast is not carried between domains (RFC 8815), so a
global-scope group is always joined for a named source.

A deployment may run a different group ID for a private or test fabric.
Two fabrics with different group IDs share no group address at all.

## 2.3 The index: planes, shards and services

![The 16-bit index space](figures/fig-02-index-space.svg)

*Figure 2-3. The first hex digit of the index names the plane.*

The 16-bit index is split by its high nibble.

| Index range | What lives there | Shard key |
|---|---|---|
| `0x0000` to `0x0FFF` | plane 0, **transactions** | the transaction ID |
| `0x1000` upward | plane 1, **BEEF objects**; may widen as far as `0x8FFF` | the TopicID |
| up to `0xEFFF` | reserved for later planes, allocated from `0xE000` downward | |
| `0xF000` to `0xF7FF` | reserved; never joined, never sent to | |
| `0xF800` to `0xFFFF` | **network service groups** | fixed indices |

### How an object picks its group

One rule serves every plane: take the first four bytes of the object's
32-byte shard key as a big-endian number, keep the top `shard_bits` bits,
and add the plane's base.

```text
shard index = uint32(key[0:4]) >> (32 - shard_bits)
index       = plane base + shard index        (plane base = plane << 12)
```

`shard_bits` is a setting of the plane. The transaction plane is limited
to 12 (up to 4,096 groups), so its index never leaves the low 12 bits. An
object plane may be given up to 15 (up to 32,768 groups), and then takes
more than one `0x1000` block (BRC-148, wide planes). With `shard_bits` 0 a
plane is a single group. Raising it by one splits every group in two, and
each object lands in a predictable half.

The reference daemons accept a narrower range than the specification
allows: 1 to 12 on the transaction plane and 0 to 12 on the BEEF plane.

**Worked example: a topic** named `tm_example_network`.

```text
TopicID      = SHA-256("tm_example_network")
             = a9f13453 3e6539e6 e34f24f4 f84dd4a5 1d1f9099 b7887884 f2f6c328 c2a9d577
first 4 bytes = 0xA9F13453
shard_bits 12: 0xA9F13453 >> 20 = 0xA9F
index        = 0x1000 + 0xA9F = 0x1A9F
site group   = FF05::B:1A9F
```

This example uses 12 shard bits to show a full index. The site that the
later chapters build runs 4 shard bits, where the same topic lands on
`FF05::B:100A` (`0xA9F13453 >> 28 = 0xA`).

**Worked example: a transaction** whose ID begins `3C5A 91E0`, on a
transaction plane with `shard_bits` 8:

```text
0x3C5A91E0 >> 24 = 0x3C
index      = 0x0000 + 0x3C = 0x003C
site group = FF05::B:3C
```

A receiver that wants half of all transactions joins the groups whose
index has a given top bit; one that wants one topic joins one group.

> **Privacy and provenance.** Joining a group tells the network which
> shard a host wants, not which topic. Many topics hash into one group,
> and only the edge that serves a consumer learns the exact topics, from
> its interest messages (Chapter 6, *Topic interest*).

### Network service groups

| Index | Group (site scope) | Carries |
|---|---|---|
| `0xFFFA` | `FF05::<gid>:FFFA` | block headers re-sent by a listener for local consumers; off by default, and its scope and group ID may be set apart from the fabric's |
| `0xFFFB` | `FF05::B:FFFB` | subtree data |
| `0xFFFC` | `FF05::B:FFFC` | subtree group announcements |
| `0xFFFD` | `FF05::B:FFFD` | the beacon: retry endpoints announce themselves; shard manifests |
| `0xFFFE` | `FF0E::B:FFFE` when global | block broadcast: block announcements and other data every participant wants |
| `0xFFFF` | | reserved |

The same indices exist at organization (`FF08`) and global (`FF0E`)
scope. Chapter 4, *Block, subtree, header, manifest and bundle frames*,
describes what travels on each.

Two more index values, `0xFFF8` and `0xFFF9`, appear in code and traces
but **never in an address**. They are inputs to a flow key, so that frame
kinds that share the block broadcast group still get separate sequence
numbers.

## 2.4 Ports as a scope

A group address says which shard; a UDP or TCP port says which class of
object and which side of the fabric. Ports are part of the addressing
plan.

| Port | Transport | What |
|---|---|---|
| 9001 | UDP | multicast frames and manifests on every group (default); beacons use 9300 |
| 9300 | UDP | NACKs to a retry endpoint (default; each endpoint announces its own) |
| 8725 | UDP, TCP | submit transactions to a proxy; also a consumer's transaction lane |
| 8726 | TCP | submit subtrees (privileged) |
| 8727 | TCP | submit blocks (privileged) |
| 8728 | TCP | submit BEEF objects (optional lane of its own; 8725 also takes them) |
| 8729 | UDP | topic interest, the same at every hop |
| 9143, 9144 | TCP | a consumer's subtree and block lanes: the edge dials in |
| 9171, 9172 | TCP | a consumer's BEEF delivery lane and header lane |

A **lane** is one TCP stream that carries one class of object in one
grammar. The rule to remember: numbers in the 872x block face the fabric
(you submit to them); numbers in the 9xxx decades exist only at a
consumer (the edge dials them). Chapter 10, *Joining overlay services*,
lists the ports of the hosts that consume objects.

## 2.5 Source-specific groups on `FF0X::B`

Between domains, and by default in deployments, receivers join a group
for a **named source**: an `(S,G)` join with MLDv2, which builds a
source tree with no rendezvous point.

Most texts tie source-specific multicast to the range `FF3x::/32`. That
range cannot be used here: an IANA-assigned group ID must sit in an
address with flags `0`. RFC 4604 allows the other way round: routers may
apply source-specific semantics to any range they are configured to. So:

| Point | Rule |
|---|---|
| The address | the same `FF0X::B:idx` in both modes |
| The receiver | joins `(S,G)` with `MCAST_JOIN_SOURCE_GROUP` (RFC 3678), one join per source and group |
| The routers | add each `FF0X::B` range in use to their SSM range, for example `FF05::B:0/112` and `FF0E::B:0/112` |
| The sender | emits from one stable unicast source address; a shared or anycast source would fail the reverse-path check |

Receivers must learn the sources before they can join. For shard groups
the sources are listed in the **shard manifest**, announced on the beacon
group. For the service groups themselves, a short bootstrap list of
sources is configured, as addresses or as DNS names.

In a single site an operator may instead run any-source joins `(*,G)` on
the same addresses. Chapter 8, *Logical design*, compares the two.

> **Privacy and provenance.** A source-specific join is the underlay's
> own small piece of provenance: a router delivers a group only from the
> source the receiver named, and drops the same group from anyone else.
> It does not prove the sender's identity, only its address, and it is
> only as good as the routers on the path. The proofs in the frames and
> objects do not depend on it.

## 2.6 Topic identifiers and names

Above the groups, the unit of addressing is the **topic**.

| Identifier | Form | Names |
|---|---|---|
| Topic name | UTF-8 text, for example `tm_example_network` | what people and configuration use |
| TopicID | SHA-256 of the name, 32 bytes | what object frames and interest messages carry |

A topic needs no registration: any name hashes to a TopicID and so to a
group. That also means a plain name proves nothing about who owns it.
What an object on a topic proves is in the object: its signatures and
its proofs to a block header (Chapter 5, *The object plane, gaps and
repair*).

An application that many independent people use takes one topic for
each of its units, never one topic for the whole application. Chapter
10 gives the reason and the names.

## 2.7 Documentation ranges used in this guide

Every example in this guide uses addresses reserved for documentation.

| Kind | Range |
|---|---|
| IPv6 unicast | `2001:db8::/32` |
| IPv4 unicast | `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` |
| AS numbers | 64496 to 64511 |
| Multicast | the real `FF0X::B` block, since the scheme is the subject |

## 2.8 "I see this address: what is it?"

| You see | It is | Who can prove it | How far it travels |
|---|---|---|---|
| `FF05::B:0` to `FF05::B:FFF` | a transaction shard group | no one: it is arithmetic on a transaction ID | one site |
| `FF05::B:1000` upward (to `8FFF` when widened) | a BEEF object shard group | no one: arithmetic on a TopicID | one site |
| `FF0E::B:idx` with a source | the same groups between domains, joined `(S,G)` | the routers enforce the source address, nothing more | across domains |
| `FF0X::B:FFFA` to `FFFE` | a network service group | as above | per its scope nibble |
| a UDP datagram to port 8729 | a topic interest message | in signed mode, the sender's key signs it | one hop, toward the edge |
| a 32-byte TopicID | a topic | no one: it is the hash of a name anyone may choose | everywhere the topic is carried |
| a TCP stream to port 9171 at a consumer | that consumer's object lane | the edge dialed it; the objects prove themselves | one consumer |

## Summary

| Identifier | Size | Names | Scope set by |
|---|---|---|---|
| Group address `FF0X::B:idx` | 16 bytes | one shard, or one service | routers, by the scope nibble |
| Index | 16 bits | plane (4 bits) and shard | `shard_bits` of the plane |
| `(S,G)` | two addresses | one group from one source | the receiver's join; routers' SSM range |
| Port | 16 bits | class of object and side of the fabric | convention; each retry endpoint announces its own NACK port |
| TopicID | 32 bytes | a topic | who asked for it |

## Review questions

1. Decode `FF0E::B:FFFD`.
2. A BEEF plane runs `shard_bits` 10. A TopicID begins `0x5C3F0A11`.
   What is the index, and the site-scope group?
3. Why are source-specific groups not in `FF3x::/32` here, and what must
   routers be configured to do instead?
4. A host joins `FF05::B:1A9F`. Which topics has it revealed to the
   network?
5. A plane's `shard_bits` is raised from 4 to 5. What happens to the
   groups, and to the objects of one topic?
6. You capture TCP traffic to port 9143 on a consumer's host. Which side
   opened the connection, and what does it carry?
7. Which index values appear in traces but never in an address, and what
   are they for?

### Answers

1. Multicast, flags 0, global scope, group ID `0x000B`, index `0xFFFD`:
   the beacon group at global scope.
2. `0x5C3F0A11 >> 22 = 0x170`. Index `0x1000 + 0x170 = 0x1170`; group
   `FF05::B:1170`.
3. The group ID is an IANA assignment, which RFC 3307 requires to use
   flags 0, so the address stays `FF0X::B`. Routers add each `FF0X::B`
   range in use to their SSM range (RFC 4604) and receivers join `(S,G)`.
4. None exactly: only that it wants shard `0xA9F` of the BEEF plane,
   which many topics share.
5. Every group splits in two, and each object lands in a predictable
   half: a topic's objects all move to one of the two groups its old
   group became.
6. The edge dialed in; the consumer listens. It is the consumer's subtree
   lane.
7. `0xFFF8` and `0xFFF9`. They are inputs to a flow key, so that frame
   kinds that share the block broadcast group still get separate
   sequence numbers.

## Specifications

- [BRC-129](../brc-129-multicast-addressing.md): group addressing
- [BRC-148](../brc-148-shard-domain-beef-plane.md): planes
- [BRC-149](../brc-149-beef-object-frame.md): the TopicID
- [BRC-223](../brc-223-topic-interest.md): topic interest
- [BRC-126](../brc-126-retransmission-protocol.md): the NACK port and
  the beacon
- [BRC-139](../brc-139-shard-manifest.md): the shard manifest
- [lane-numbering.md](../lane-numbering.md): ports and lanes
- RFC 3307, RFC 3678, RFC 4291, RFC 4604, RFC 4607, RFC 7346, RFC 8815
