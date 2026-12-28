# Chapter 14: Threats

> **Status:** draft.

## In this chapter

After this chapter you will be able to:

- name each attack on the network, say who can mount it and where they
  must stand to do so
- say for each one whether it is refused by a check, bounded in cost or
  reach, or open today
- point to the chapter, the specification and, where there is one, the
  counter that shows it happening
- tell what the network protects from what your own switches, routers
  and hosts must protect
- list the open items without softening them

This chapter collects the security considerations of the multicast
specifications into one catalog. It invents no mitigation. Where a
defense is your equipment's and not this network's, it says so. Where a
question is open, it says "open".

## How to read the catalog

![Where each attack lands on a multicast site](figures/fig-14-attack-surface.svg)

*Figure 14-1. The numbered marks are the sections of this chapter.*

Every entry answers the same four questions.

| Question | Meaning |
|---|---|
| **Who** | where an attacker must stand: on the path, on the LAN, anyone who can reach an address |
| **Refused or bounded by** | the check that stops it, or the limit on what it gains |
| **Where** | the chapter; the specification; the counter, where a daemon has one |
| **Open** | what is not prevented today |

Three words are used exactly.

- **Refused**: a check fails and the traffic is dropped and counted.
- **Bounded**: the attack works up to a limit that the defender sets.
- **Open**: nothing built prevents it, or the specification lists the
  question as open.

![Every attack sorted into refused, bounded and open](figures/fig-14-refused-bounded-open.svg)

*Figure 14-2. The catalog at a glance. An attack can appear twice: one
part refused, another open.*

One fact shapes the whole catalog. An object proves what it is, and a
frame proves nothing about who sent it (Chapter 13, *Privacy and
provenance, end to end*). So no attack here makes a receiver accept
wrong content under a real ID, and most of what is left is an attack on
delivery: frames that do not arrive, or arrive from a sender who should
not be sending.

## 14.1 Forged repair

| | |
|---|---|
| Who | anyone who can send to a listener or to a cache on the repair path |
| Refused by | a repair copy is the original frame. Whatever a receiver could check about the first copy it checks about the repair: the payload must hash to the ID the frame names. A forged copy cannot change what a receiver accepts as that object |
| Bounded by | a cache limits request rates per source, per flow, per gap and per group; an operator limits which addresses may send requests at all |
| Where | Chapter 5, *The object plane, gaps and repair*; Chapter 9, *Configuration*, for the firewall. Counter `bre_rate_limit_drops_total` |
| Open | **repair messages are unsigned.** A forged answer can waste a listener's round or make it wait; forged requests can load a cache up to its limits. A forged beacon can advertise a cache that does not exist. Receivers accept beacons only from configured sources in source-specific mode (Chapter 8, *Logical design*) |

## 14.2 A forged manifest or announcement

The shard manifest tells receivers the layout: shard bits and sources.
A subtree group announcement steers what subtree filters let through.

| | |
|---|---|
| Who | anyone who can send to the control groups |
| Bounded by | source-specific joins: a receiver is configured with the source addresses it accepts on the beacon group, and the network delivers manifests only from those. Receivers that adopt settings automatically wait for more than one announcer to agree. A listener limits whose announcements it takes by source address |
| Where | Chapter 4, *Block, subtree, header, manifest and bundle frames*; Chapters 8 and 9. Counter `bsl_subtree_group_announces_rejected_total` |
| Open | **both are unsigned.** The checksum in a manifest detects damage, not forgery, and its Authoritative flag is a claim, not a proof. The defense is the underlay: who can send from a listed source address on your fabric |

A design consequence: do not let receivers learn their *data* sources
from a manifest unless the manifest group itself is joined for a
configured list of sources. Otherwise whoever can send a manifest can
add itself as a source.

## 14.3 A rogue source on a group

| | |
|---|---|
| Who | a host on the fabric VLAN, or beyond a router |
| Refused by | with source-specific joins, routers and snooping switches drop a frame from a source nobody joined for: it has no join |
| Bounded by | plane separation: only proxies can put frames on the fabric VLAN (Chapter 7, *Physical design*); an access list on host ports (Chapter 9) |
| Where | Chapters 7, 8 and 9 |
| Open | a host that can send **from a listed source address** on the fabric is a proxy as far as the network can tell. In any-source mode every member receives a stranger's frames. What the stranger cannot do is make a receiver accept wrong content under a real ID (14.1) |

Block and subtree frames have one more guard. A proxy takes them only
on its privileged ingress and refuses a block frame whose header does
not carry its proof of work (Chapter 4). Counters
`bsp_privileged_frame_rejected_total` and
`bsp_block_pow_rejected_total`.

## 14.4 MLD and PIM attacks on the LAN

These are attacks on your multicast underlay, and the defenses are your
equipment's. This network adds none and needs none of its own.

| Attack | Effect | Standard defense |
|---|---|---|
| A rogue querier | a host wins the querier election and stops querying: membership ages out and groups fall silent or flood | set which ports may be queriers; alarm on querier change or absence (Chapter 8) |
| A join flood | a host joins many groups or names many sources: the switch's multicast table fills, and groups flood or new joins are ignored (Chapter 7) | limit groups and sources per port |
| Forged leaves | a host sends reports that drop another host's membership on a shared port | MLDv2, one host per access port |
| A rogue PIM neighbor | a host forms an adjacency and attracts or blackholes trees | run PIM only on router links; accept neighbors only from known addresses |
| Blocking ICMPv6 | MLD stops working and the symptom appears minutes later (Chapter 9) | keep neighbor discovery and MLD first in every access list |

None of these lets an attacker forge an object. They are attacks on
delivery.

## 14.5 Queue exhaustion

| | |
|---|---|
| Who | a sender of bursts, hostile or not; any heavy flow sharing an egress port with the fabric |
| Effect | a full egress queue drops the same frames for every listener behind that port (Chapter 7) |
| Bounded by | repair fills the gaps while the cause is found (Chapter 5). Design limits it: queue room for multicast, pacing, link speed, retry endpoints upstream of anything that can drop (Chapter 7) |
| Where | Chapters 7 and 8. Counters: the port's egress queue drops; `bsl_gaps_detected_total` on several listeners at once |
| Open | repair itself has a capacity. If every cache sits behind the queue that drops, there is nothing to repair from |

## 14.6 A frame shown again

An attacker copies a valid frame and sends it again.

| | |
|---|---|
| Who | anyone who can send to a group or to a listener |
| Refused by | identity: a second copy of the same object is the same object, and receivers drop duplicates by ID |
| Open | nothing |
| Where | Chapter 3, *Transaction frames and fragmentation*; Chapter 5. Counters `bsl_frames_deduped_total`, `bsp_ingress_deduped_total` |

## 14.7 Flooding the submit side

| | |
|---|---|
| Who | anyone who can reach an ingress proxy's submit address |
| Bounded by | on the submit side strangers arrive by unicast. That is where rate limits and admission live. They are the proxy's and the firewall's |
| Where | Chapter 7 (separating the planes); Chapter 9 |

## 14.8 A header source that lies

A station that checks an object's Merkle paths, or a block header's
work, is exactly as sound as the block headers it holds.

| | |
|---|---|
| Who | whoever feeds a station its headers |
| What a lie does | a header source is trusted for one thing: which roots are on the best chain. A source that withholds or forges that can make good proofs fail, or hold a station on a stale chain |
| Refused by | proof of work: a header without the work fails a check done by hashing |
| Bounded by | a forged header must carry real work. Each station uses its own local header source and should follow several independent sources, never one |
| Where | Chapter 10, *Joining overlay services*; the [block header service](../brc-tbd-block-header-service.md) draft |
| Open | a station whose every source lags does not know it from headers alone. Watch the age of the tip (Chapter 15, *Operating it*) |

## 14.9 Reading interest and joins

| | |
|---|---|
| Who | a station on the path of topic interest; a switch, a router or a capture on the fabric |
| What it gives | which address, or in signed mode which key, wants which topic; which shard groups a host takes; with sizes and timing at two places, which flows belong together |
| Bounded by | a different key at each hop in signed mode, so two hops cannot join what they heard; an encrypted tunnel around interest where the list of topics is sensitive; one topic per unit |
| Where | Chapter 6, *Topic interest*; Chapter 13 |
| Open | interest is not encrypted, and objects on the plane are in the clear. Nothing built hides sizes or timing |

## 14.10 What is yours to protect

The network's checks begin where a proof begins: at the content of an
object. Around them is ordinary plant, and its security is ordinary
work.

| Yours | Why |
|---|---|
| The fabric VLAN's boundary | a source address on the fabric is only as good as who can send from it (14.3) |
| Switch and router control planes | MLD and PIM are not protected by anything here (14.4) |
| The submit side | admission and rate limits are the proxy's and the firewall's (14.7) |
| The header sources | every Merkle check rests on them (14.8) |
| The firewall around repair and metrics | repair is unsigned; counters describe your receivers (Chapter 9) |

## Privacy and provenance notes

- A refusal on this network is a counter at one station. Nothing in a
  frame identifies its sender to a third party (Chapter 13).
- A counter labeled by source address or topic is a record of that
  source's or that topic's behavior. Treat it as you treat a log.
- Chapter 13 says what each observer sees; 14.9 is the same matter
  viewed as an attack.

## Summary

| # | Attack | Outcome | Counter |
|---|---|---|---|
| 1 | Forged repair | content refused; messages unsigned | `bre_rate_limit_drops_total` |
| 2 | Forged manifest or announcement | bounded by source lists and a quorum; unsigned | `bsl_subtree_group_announces_rejected_total` |
| 3 | Rogue source | refused by source-specific joins | `bsp_privileged_frame_rejected_total`, `bsp_block_pow_rejected_total` |
| 4 | MLD and PIM attacks | your equipment's defenses | the querier's age |
| 5 | Queue exhaustion | bounded by repair and design | port queue drops |
| 6 | A frame shown again | dropped by ID | `bsl_frames_deduped_total` |
| 7 | Flooding the submit side | bounded by the proxy's and the firewall's limits | the proxy's own |
| 8 | Lying header source | bounded by work and several sources | tip age |
| 9 | Reading interest and joins | open; a key per hop, a tunnel | - |

## Review questions

1. A forged repair copy arrives for a frame a listener asked for. What
   does the listener check, and what can the forger still achieve?
2. A manifest carries a checksum and an Authoritative flag. What does
   each prove?
3. A rogue host on the fabric VLAN sends frames to a shard group from
   its own address. What happens in a source-specific fabric, and what
   happens if it can send from a proxy's address?
4. Why should a receiver not learn its data sources from a manifest
   group it joined for any source?
5. A host wins the querier election and then stays silent. What do
   receivers see, and where does the alarm belong?
6. Every retry endpoint of a site sits behind the same switch port as
   the listeners. Which attack does that leave open?
7. An attacker records frames and sends them again an hour later. What
   happens?
8. All of a station's header sources stop at the same height. What
   tells the station?
9. List three things this chapter marks as open.

### Answers

1. That the payload hashes to the ID the frame names, exactly as for
   the first copy. The forger cannot change what is accepted; it can
   waste a round or make the listener wait (14.1).
2. The checksum shows the manifest was not damaged. The flag is a
   claim. Neither proves who sent it (14.2).
3. Its frames have no join and are dropped by routers and snooping
   switches. If it can send from a listed source address, the network
   treats it as that proxy; it still cannot make a receiver accept
   wrong content under a real ID (14.3).
4. Because whoever can send a manifest could then add itself as a
   source (14.2).
5. Membership ages out and groups fall silent or flood, minutes later.
   The alarm belongs on the querier: its change or its absence (14.4).
6. Queue exhaustion with nothing to repair from: the queue that drops
   the frames drops them for the caches too (14.5).
7. Receivers drop the copies by ID: a second copy of the same object
   is the same object (14.6).
8. Nothing in the headers. Only the age of the tip shows it (14.8).
9. Any three of: unsigned repair messages; unsigned manifests and
   announcements; a host that can send from a listed source address;
   a station whose every header source lags; interest readable on the
   path.

## Specifications

- [BRC-126](../brc-126-retransmission-protocol.md): repair, its limits
  and its beacon
- [BRC-127](../brc-127-subtree-announce.md): subtree group
  announcements
- [BRC-129](../brc-129-multicast-addressing.md): groups and
  source-specific joins
- [BRC-131](../brc-131-block-announcements.md): the block frame and its
  proof of work
- [BRC-139](../brc-139-shard-manifest.md): the shard manifest
- [BRC-223](../brc-223-topic-interest.md): topic interest; its security
  considerations
- [Block header service](../brc-tbd-block-header-service.md) (draft)
- RFC 9777 (MLDv2), RFC 7761 (PIM sparse mode), RFC 4607
  (source-specific multicast)
