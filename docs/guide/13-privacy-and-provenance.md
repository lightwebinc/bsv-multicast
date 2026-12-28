# Chapter 13: Privacy and provenance, end to end

> **Status:** draft.

## In this chapter

After this chapter you will be able to:

- say, for any party that touches the traffic, what it can see, what it
  can prove and to whom, and what is closed to it
- follow the proof an object carries, from its frame back to a block
  header
- say what a frame does not prove, and what gives a source address its
  meaning instead
- name what an operator does to keep one interest from being joined to
  another
- list what is not private on this network, without softening it
- point to the chapter and the specification that delivers each
  property

Earlier chapters each carried short notes marked *Privacy and
provenance*. This chapter puts them side by side. It adds no new format
and no new rule. Where it states a fact, the chapter that owns the fact
is named.

## 13.1 Three questions for every observer

Two words are used throughout. **Provenance** is what can be proven
about a thing: what it is and where it came from. **Privacy** is what a
party in between cannot read. To use them in a design, ask three
questions of every party that can observe the traffic.

| Question | What an answer looks like |
|---|---|
| What can it **see**? | addresses, keys, topics, sizes, timing, content |
| What can it **prove**, and to whom? | a statement a third party can check from block headers alone, with nothing but the bytes the observer kept |
| What is **closed** to it? | things it cannot read, and things it cannot show to be true |

Seeing and proving are different powers. A switch sees every frame on
its ports and can prove almost nothing about who sent them. On this
network the split is simple to state: the content of an object proves
itself, and nothing in a frame proves its sender.

![Four observers and what each can see, prove and not see](figures/fig-13-observer-matrix.svg)

*Figure 13-1. The whole chapter in one table. Each row is an observer;
the sections below take the rows in turn.*

## 13.2 On the LAN: switches, routers and captures

**Sees.** A snooping switch knows which port joined which group, and
with MLDv2 which sources (Chapter 7, *Physical design*). A router in
the tree knows the same per interface. Anything that can capture on the
fabric VLAN reads every frame header and every object: on the multicast
object plane all of them are sent in the clear, with their topic
identifiers and names (Chapter 5, *The object plane, gaps and repair*).

**Proves.** That an object is what its frame says. A transaction hashes
to its ID (Chapter 3, *Transaction frames and fragmentation*). A BEEF
object carries Merkle paths to block headers (Chapter 5). A block
header is proof of work (Chapter 4, *Block, subtree, header, manifest
and bundle frames*). None of this says who put the frame on the wire.
HashKey is an unkeyed hash, not a signature.

**Closed.** Nothing is hidden. Who published an object is not hidden
either: it is simply not proven by the frame.

A join is not a record of interest in a topic. Many topics share one
shard group, so the snooping table says which shards a host takes, not
which topics it cares about (Chapter 7). Topic interest is a separate
message to an edge (Section 13.4).

![The multicast object plane: clear, provable, hidden](figures/fig-13-plane-object.svg)

*Figure 13-2. The object plane hides nothing and does not need to: its
objects prove themselves.*

What makes a source address on the fabric mean something is the
underlay, not a proof: only proxies can put frames on the fabric VLAN,
and receivers join each group for named sources (Chapter 7 and Chapter
8, *Logical design*). That assurance is as strong as your VLAN
boundaries and no stronger.

## 13.3 Across a tunnel, a transit network, a cloud

Chapter 11, *The Internet at large*, gives the table this section
summarizes.

| Crossing | The carrier of the packets sees | It can prove |
|---|---|---|
| A clear tunnel (GRE, AMT) | outer addresses, and inside them everything a fabric switch sees | what a fabric switch can: content, not sender |
| An encrypted tunnel (ESP, WireGuard) | outer addresses, sizes, timing | nothing about the traffic |
| A cloud provider's network | what the tunnel type above lets it see; also which of its tenants runs the hosts | nothing more |
| Unicast delivery to a consumer inside its tunnel | outer addresses, sizes, timing | nothing about the traffic |

A cloud provider is an observer of a particular kind. It carries your
packets like any transit network, and it also runs the machines. What
an object proves about itself holds whoever carries it; nothing here
protects a station from the party that hosts it. Keys held in a cloud
instance are as private as that instance.

## 13.4 At an edge: topic interest

**Sees.** Each hop that hears interest learns which topics are wanted
below it. That is the purpose of the protocol (Chapter 6, *Topic
interest*). In wire version 0 the sender is known by its address. In
signed mode it is known by a key.

**Proves.** In version 0, only that the sender can receive at its
address: the token shows that and nothing else. In signed mode, that
this key asked for these topics. A hop that keeps a signed message
keeps evidence of who asked.

**Closed.** Who holds the key.

Interest is not encrypted in either version. A station on the path can
read which key asks for which topic. A deployment that needs the list
of topics kept from the path carries interest inside an encrypted
tunnel. A sender that does not want to be linked across hops uses a
different key at each hop (Chapter 6).

![Topic interest: clear, provable, hidden](figures/fig-13-plane-interest.svg)

*Figure 13-3. Signed mode adds integrity and a pseudonym. It hides
nothing.*

## 13.5 From a frame to a block header

Provenance on this network is a short chain of checks, each one done by
the checking station itself.

| What is checked | How | Chapter |
|---|---|---|
| A transaction is the one its frame names | hash the payload; compare with the ID in the header | 3 |
| A large payload was put back together correctly | hash the reassembled bytes; compare with the ID every fragment named | 3 |
| A block header is real | its hash meets its own difficulty: proof of work | 4 |
| An object's transactions were mined | the Merkle paths in the BEEF object lead to block headers the station already holds | 5 |
| A frame is number *n* of its flow | the flow key and sequence number the ingress proxy stamped | 3, 5 |

The last row is a statement by the proxy, not a proof to a third party:
it lets a receiver find a gap, and it is as good as the fabric's
boundaries (Section 13.2).

What no check proves:

- **Who published an object, or who relayed a frame.** A frame carries
  no signature.
- **The person behind a key.** In signed mode a key answers for a
  request. Nothing names a person or an organization.
- **That content is true, wanted or harmless.** A proof says a
  transaction is the one named and that it was mined.

## 13.6 A key per hop, a topic per unit

In signed mode a key answers, not a named person. Tying a key to an
organization is done elsewhere, by the parties that need it: a
contract, a customer record. This guide specifies none of that.

A pseudonym is not anonymity. Uses of one key can be joined to each
other: every hop that sees the same key on two requests knows one party
made both. Two habits keep things apart.

- **A key per relationship.** In signed interest, a different key at
  each hop, so that two hops comparing notes cannot join what they
  heard (Chapter 6).
- **A topic per unit.** One topic per zone, bucket, site or log, so
  that interest in one says nothing about another (Chapter 10,
  *Joining overlay services*).

Separation has a limit: traffic analysis (Section 13.7).

## 13.7 What is not private

Stated once, plainly.

| Not private | Detail |
|---|---|
| Objects on the object plane | sent in the clear to every member of the group |
| Topic names and identifiers on the object plane | in the clear; a TopicID hides nothing from anyone who knows or can guess the name (Chapter 5) |
| Who wants which topic | readable by every hop that carries interest (Chapter 6) |
| Which shard groups a host takes | known to every snooping switch and router on the path (Section 13.2) |
| The fact, size and timing of traffic | an encrypted tunnel hides frames, not that a site is receiving, how much or when |
| A capture file | it holds the objects themselves (Chapter 15, *Operating it*) |

**Traffic analysis** deserves its own sentence. An observer who sees
sizes and timing at two places can join flows that keys and tunnels
keep apart. Nothing built here prevents that. A design that needs it
must add cover traffic or padding of its own and should not claim the
property until it has measured it.

## 13.8 Where each property comes from

| Property | Delivered by | Chapter | Specification |
|---|---|---|---|
| An object is what it claims | content IDs and Merkle paths | 3, 4, 5 | [BRC-124](../brc-124-frame-format.md), [BRC-131](../brc-131-block-announcements.md), [BRC-149](../brc-149-beef-object-frame.md) |
| An object is number *n* of its flow | flow key and sequence number stamped at ingress | 3, 5 | [BRC-124](../brc-124-frame-format.md), [BRC-126](../brc-126-retransmission-protocol.md) |
| A source address on the fabric means a proxy | plane separation and source-specific joins | 7, 8 | [BRC-129](../brc-129-multicast-addressing.md) |
| An asker of a topic can receive at its address | the token | 6 | [BRC-223](../brc-223-topic-interest.md) |
| An asker of a topic is a key, not just an address | signed mode | 6 | [BRC-223](../brc-223-topic-interest.md), wire version 1 (an open amendment) |

## Summary

| Point | In one line |
|---|---|
| Seeing and proving | separate powers; content proves itself, the sender is not proven |
| The object plane | clear, and self-proving |
| A source address | means what your VLAN boundaries and source lists make it mean |
| A join | says which shards a host takes, not which topics |
| A tunnel | clear: the carrier sees what a switch sees; encrypted: sizes and timing only |
| Topic interest | readable by every hop; signed mode adds a pseudonym, not secrecy |
| Separation | a key per hop, a topic per unit |
| Not offered | secrecy of objects or topics on the plane, anonymity, hiding sizes and timing |

## Review questions

1. Why can a fabric switch prove that a transaction frame holds the
   transaction it names, and not who sent it?
2. A snooping switch lists the groups a host has joined. What does that
   tell an observer about the topics the host wants?
3. A site reaches the fabric through an encrypted tunnel across a
   transit network. Name what the transit network sees and what is
   closed to it.
4. In signed mode, what does topic interest hide from a station on the
   path?
5. What does the token in a version 0 interest message prove?
6. A station signs interest with one key at two different hops. What do
   the two hops learn if they compare notes, and what should the
   station have done?
7. Which check ends at a block header: that a transaction is the one a
   frame names, or that an object's transactions were mined?
8. Give two things an observer learns from sizes and timing alone.

### Answers

1. The transaction ID is a hash of the transaction, so the content
   checks itself. The frame carries no signature; HashKey is an unkeyed
   hash anyone can compute (Section 13.2).
2. Only which shards it takes. Many topics share one shard group, and
   interest in a topic is a separate message to an edge (Section 13.2).
3. It sees the outer addresses, the sizes and the timing. Groups,
   topics, frames and keys are closed to it (Section 13.3).
4. Nothing. It adds integrity and a key; a station on the path still
   reads which key asks for which TopicID (Section 13.4).
5. Only that the sender can receive at its address (Section 13.4).
6. That one party asked at both. It should have used a different key at
   each hop (Section 13.6).
7. The second. The first is a hash of the payload compared with the ID
   in the frame; the Merkle paths of a BEEF object lead to block
   headers (Section 13.5).
8. Any two of: that a site is receiving; how much it takes; when it is
   busy; that two flows seen at two places belong together (Section
   13.7).

## Specifications

- [BRC-124](../brc-124-frame-format.md): the frame header, HashKey and
  SeqNum
- [BRC-126](../brc-126-retransmission-protocol.md): gaps and repair
- [BRC-129](../brc-129-multicast-addressing.md): groups and
  source-specific joins
- [BRC-131](../brc-131-block-announcements.md): the block frame
- [BRC-149](../brc-149-beef-object-frame.md): the object frame and its
  records
- [BRC-223](../brc-223-topic-interest.md): topic interest; its security
  considerations
- RFC 9777 (MLDv2), RFC 4607 (source-specific multicast)
