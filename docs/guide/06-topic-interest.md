# Chapter 6: Topic interest

## In this chapter

After this chapter you will be able to:

- say what topic interest adds to a subscriber's standing choice of
  topics, and where in the network it stops
- decode the 40-byte header and the four messages: ANNOUNCE, DIGEST, ACK
  and RESYNC
- follow a host through first contact, a subscription, a refresh and a
  lapse, and say which timer drives each step
- read a result and a status, and say whether a stream can be expected
- decode a delivery address and a delivered scope
- explain what a relay changes and what it hides
- read a signed message and say exactly what its signature covers
- name the code points left for admission by proof

All integers are big-endian. Topic interest travels as unicast UDP, one
message per datagram, over IPv4 or IPv6, on a port of its own (appendix
B). No message is longer than 1,232 bytes, so none is ever fragmented on
an IPv6 path.

> **Two wire versions.** Version 0 is published. Version 1 adds signed
> mode and reserves some code points; it is an open amendment to the
> published text and is not yet merged upstream. Everything in this
> chapter is version 0 unless a section says version 1. A version 1
> station that asks for no signature serves a version 0 sender unchanged.

## 6.1 Asking for a topic now

Chapter 5 ended at the delivery edge, which filters the object plane for
each subscriber according to its **election**: the topics the subscriber
has chosen. An election is account state. It changes when the account is
changed.

Software at the subscriber's site does not work that way. An overlay host
needs a topic while it is doing some piece of work and stops needing it
later. **Topic interest** is how that software asks for a topic when it
needs it and lets it go when it is done, inside limits the edge enforces,
without touching the account.

| Property | Value |
|---|---|
| What is named | a whole topic, by its TopicID: SHA-256 of the name (chapter 5). The name never travels |
| State | soft: an interest ends by itself unless it is refreshed |
| Direction | upward, from the host toward the edge. Every request is answered |
| Reach | ends at the delivery edge that serves the subscriber |
| Carried by | four small UDP messages, the same at every hop |

The last two rows are the design. Topics are unlimited in number; groups
are not. So a topic is turned into a filter, and where needed a group
join, at the edge and nowhere further in. No multicast group, proxy,
retry endpoint or frame carries interest, and nothing beyond the edge grows
with the number of topics. This is the same idea as a multicast listener
report at the edge of an IP network: the edge learns what is wanted and
the core carries only groups.

Interest does not pay for anything, does not repair or replay anything,
and does not say which hosts serve a topic. It only says "this consumer
wants this topic now".

## 6.2 Who talks to whom

![Roles in topic interest](figures/ch06-roles.svg)

*Figure 6-1. Hosts, an optional relay, and the delivery edge.*

| Role | What it is |
|---|---|
| Announcer | a program that wants topics. It sends interest to its upstreams |
| Relay | a hop with senders below it. It holds the union of what they want and announces that upward. Optional |
| Terminus | the delivery edge that serves the subscriber. Interest ends here |
| Upstream | the next hop toward the terminus: a configured address and port, like a default route |
| Sender, receiver | the two ends of one exchange. A relay is a receiver downward and a sender upward |
| Principal | whoever a limit belongs to: the subscriber at a terminus, the accepted senders at a relay |

The same four messages are used host to relay, relay to relay and relay
to edge. A host may talk to the edge directly. There is no discovery: a
sender is configured with one or more upstreams, and when there are
several it tells each of them everything, so a standby edge already holds
the interest when it takes over.

A receiver decides who a datagram is from by its source address: an edge
from the subscriber's own address prefixes, a relay from the prefixes it
is set to accept. A datagram from any other address gets no answer at
all.

> **Privacy and provenance.** Each hop in this chain learns which topics
> are wanted below it. A relay sees its senders' topics one by one; its
> upstream sees only their union. Section 6.8 says what a deployment
> that needs more can do.

## 6.3 The header

![The 40-byte interest header](figures/brc-223-header.svg)

*Figure 6-2. The header that starts every interest message.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 4 | Network magic | `0xE3E1F3E8` |
| 4 | 2 | Protocol version | `0x02BF` |
| 6 | 1 | Message type | `0x50` ANNOUNCE, `0x51` DIGEST, `0x52` ACK, `0x53` RESYNC |
| 7 | 1 | Flags | per message type, below |
| 8 | 1 | Version | the wire version: 0 or 1 |
| 9 | 1 | Hops | relays between the farthest announcer and this sender. 0 in ACK and RESYNC |
| 10 | 1 | Result | in an ACK only; 0 elsewhere |
| 11 | 1 | Reserved | zero |
| 12 | 2 | Count | records in an ANNOUNCE, statuses in an ACK; 0 elsewhere |
| 14 | 2 | Reserved | zero |
| 16 | 8 | SenderID | names one sender at its source address. Never 0. Echoed in an ACK |
| 24 | 8 | Token | issued by the receiver in an ACK, echoed by the sender. 0 means none yet |
| 32 | 8 | Seq | the sender's sequence number. Never 0. Echoed in an ACK |

The first seven bytes follow the pattern of the control messages of
chapters 4 and 5: magic, protocol version, and a type at offset 6. The
interest types `0x50` to `0x53` are distinct from every frame version and
control type, and interest uses its own port. Note that the ACK of this
chapter is `0x52`; the repair ACK of chapter 5 is `0x12`.

| Flag | Bit | In | Meaning |
|---|---|---|---|
| ScopeWanted | `0x01` | ANNOUNCE, DIGEST | put the delivered scope in the answer (section 6.8) |
| Sync | `0x02` | ANNOUNCE | this is part of a full replay. Informational |
| Probe | `0x02` | DIGEST | answer only; compare, refresh and remove nothing |
| NoticesTruncated | `0x01` | ACK | there are more notices than fit |

The header is the same in every version. A receiver can therefore always
answer a version it does not speak: it replies with result 5 and the
highest version it does speak, and applies nothing.

## 6.4 The four messages

### ANNOUNCE (`0x50`): add, refresh or withdraw

An ANNOUNCE is the header, then Count records, then an optional run of
extensions that applies to the whole message.

![One record of an ANNOUNCE](figures/brc-223-record.svg)

*Figure 6-3. An ANNOUNCE record.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 32 | TopicID | the topic |
| 32 | 4 | Lifetime | seconds asked for. `0` withdraws the topic. `0xFFFFFFFF` asks for the receiver's default |
| 36 | 2 | ExtLen | bytes of extensions that follow, for this record only |
| 38 | ExtLen | Extensions | section 6.8 |

A record for a topic the receiver already holds refreshes it. Records are
changes, not a full list: an ANNOUNCE with one record leaves every other
held topic as it was. Without extensions a datagram has room for 31
records.

### DIGEST (`0x51`): "this is what I believe you hold"

![The body of a DIGEST](figures/brc-223-digest.svg)

*Figure 6-4. The 48 bytes after the header of a DIGEST.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 40 | 8 | Since | 0: the sender's whole set. Otherwise: only the topics set by messages numbered at or after this Seq |
| 48 | 4 | SetCount | how many topics |
| 52 | 4 | Reserved | zero |
| 56 | 32 | SetDigest | the XOR of their TopicIDs; all zero for the empty set |
| 88 | varies | Extensions | version 1 only: the signature |

The set digest is cheap by design. It does not depend on order, and
adding or removing a topic is one XOR. Compared together with the count,
it tells two cooperating ends whether they agree. It is not a defense
against someone who wants to deceive; it catches drift.

One message does five jobs, depending on its fields:

| Use | Since | Count and digest | Effect at the receiver |
|---|---|---|---|
| First contact | 0 | 0, zero; Token 0 | none: the answer hands out a token |
| Refresh | 0 | the set the sender believes held | on a match, every held topic's lifetime starts again |
| End of replay | the replay's first Seq | the topics the replay confirmed | on a match, topics set before Since are removed |
| Probe | 0 | 0, zero; flags Probe and ScopeWanted | none on the set; answered with result 0 |
| Farewell | its own Seq | 0, zero | everything held for the sender is removed |

### ACK (`0x52`): the answer

An ACK answers one ANNOUNCE or DIGEST and echoes its SenderID and Seq.

![The body of an ACK](figures/brc-223-ack.svg)

*Figure 6-5. The 60 bytes after the header of an ACK that has a body,
then the statuses and the answer's extensions.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 40 | 8 | LastSeq | the last Seq the receiver applied from this sender |
| 48 | 4 | SetCount | topics now held for this sender |
| 52 | 4 | ScopeGen | changes when the delivered scope changes. 0: no scope |
| 56 | 32 | SetDigest | digest of the topics now held for this sender |
| 88 | 4 | LifetimeMin | seconds |
| 92 | 4 | LifetimeDefault | seconds |
| 96 | 4 | LifetimeMax | seconds |
| 100 | 4 x Count | Statuses | one per record that was not simply accepted: a 2-byte record position counted from 0, a 1-byte status, a reserved byte |
| after | varies | Extensions | scope, notices, assignments |

Two results, token (1) and version (5), are answered with the header
alone, 40 bytes. An answer to an address that has not yet shown it can
receive is therefore never larger than the smallest request. Every other
ACK has the body, which describes the receiver's state for the sender
after the message.

### RESYNC (`0x53`): "check in now"

A RESYNC is the header alone, sent downward, with Token, Seq and Count 0.
SenderID names the sender it is meant for; 0 means every sender at that
address. It carries no authority. A sender that gets one sends a DIGEST
at once, and the answer to that DIGEST decides what happens next. Because
anyone could forge a RESYNC, a sender acts on at most one per upstream
per second, and only by sending to that upstream.

## 6.5 The life of an interest

![A topic interest exchange](figures/ch06-ladder.svg)

*Figure 6-6. First contact, a subscription, a refresh and a lapse.*

**First contact and the token.** A sender with no token sends a DIGEST
with Token 0 and an empty set. The receiver answers with result 1 and a
token, and applies nothing. The sender adopts the token and says what it
wants. The token is bound to the sender's address, port and SenderID and
cannot be guessed by someone who cannot receive at that address, so a
message is applied only if its sender really is at the address it claims.
A receiver can compute tokens from a secret key and keep no state at all
for a stranger. After a restart it issues different tokens, which tells
every sender, through result 1, that it now holds nothing.

**Sequence numbers.** Every datagram a sender sends to an upstream has
the next Seq. A receiver applies a message only if its Seq is newer than
the last one it applied, so a late or duplicated datagram can never undo
a newer one. Nothing is ever sent twice under one number: whatever went
unanswered is said again, as it stands now, under a new number.

**Lifetimes.** A receiver grants the lifetime asked for within its
bounds, and reports the bounds in every ACK. Unless configured otherwise
the minimum is 30 seconds, the default 300 and the maximum 3,600.

**Refresh.** Every third of the granted lifetime, and not more often than
once a second, the sender sends a DIGEST with Since 0 and the count and
digest of the set it believes held. A match restarts the lifetime of
every held topic in one small exchange, however many topics there are.
An interest lapses only if no DIGEST is answered for two thirds of its
lifetime.

**Drift and replay.** If an ACK shows a count or digest other than the
sender expects, or the result is 1 (token) or 3 (mismatch), the sender
replays: it announces every wanted topic again, with the Sync flag, and
closes with a DIGEST whose Since is the first Seq of the replay. On a
match the receiver removes anything set before that point. What the
sender no longer wants is therefore dropped only after everything it does
want has been confirmed.

**Lapse.** A held topic ends when its granted lifetime has passed since
the later of the ANNOUNCE that last set it and the last matching DIGEST.
Nothing is sent: the receiver simply stops holding it, and the edge stops
delivering it. This is what makes the state safe. A host that crashes, or
a link that fails, cleans up after itself.

**Leaving.** A host that is done with a topic sends a record with
lifetime 0. A host that is shutting down for good sends one farewell
DIGEST and does not wait for the answer, so delivery stops at once. A
host that is only restarting does not.

## 6.6 A worked example

A host with SenderID `0x00000000c0ffee01` asks a delivery edge for two
topics. The object plane has 4 shard bits, and this subscriber's path
delivers only group `0x1004`. The bytes were built with the reference
encoder by `tools/examples-ch05-06`.

**1. First contact.** A DIGEST with no token and an empty set:

```text
0000  e3e1f3e8 02bf5101 00000000 00000000
0016  00000000 c0ffee01 00000000 00000000
0032  00000000 000003e8 00000000 00000000
0048  00000000 00000000 00000000 00000000
0064  00000000 00000000 00000000 00000000
0080  00000000 00000000
```

Type `51`, flags `01` (ScopeWanted), version `00`, SenderID at offset 16,
Token zero, Seq `3e8` (1000). The 48-byte body is all zero.

**2. The token.** The edge answers with the header alone:

```text
0000  e3e1f3e8 02bf5200 00000100 00000000
0016  00000000 c0ffee01 8f3a51c2 7d09e4b6
0032  00000000 000003e8
```

Type `52`, result `01` at offset 10 (token), the token
`8f3a51c27d09e4b6` at offset 24, and the request's SenderID and Seq
echoed.

**3. The subscription.** An ANNOUNCE with two records:

```text
0000  e3e1f3e8 02bf5003 00000000 00020000
0016  00000000 c0ffee01 8f3a51c2 7d09e4b6
0032  00000000 000003e9 45c15fbb 3f7779e3
0048  a936d56a e561be30 5bd702e3 2111e510
0064  a5b7bcb5 088f3a68 ffffffff 000067a1
0080  803ac322 5449c183 e96e1faf 46850908
0096  9d79f70a 5b8ec579 986f3fef e3e30000
0112  02580000
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 6 | `50` | Message type | ANNOUNCE |
| 7 | `03` | Flags | ScopeWanted and Sync |
| 12 | `0002` | Count | two records |
| 24 | `8f3a51c2 7d09e4b6` | Token | the one just issued |
| 32 | `...03e9` | Seq | 1001 |
| 40 | `45c15fbb ... 088f3a68` | record 0, TopicID | `tm_guide_files` |
| 72 | `ffffffff` | record 0, Lifetime | the receiver's default |
| 76 | `0000` | record 0, ExtLen | no extensions |
| 78 | `67a1803a ... 3fefe3e3` | record 1, TopicID | `tm_guide_notes` |
| 110 | `00000258` | record 1, Lifetime | 600 seconds |
| 114 | `0000` | record 1, ExtLen | no extensions |

**4. The answer.** One topic is held; the other is outside what this path
delivers:

```text
0000  e3e1f3e8 02bf5200 00000000 00010000
0016  00000000 c0ffee01 8f3a51c2 7d09e4b6
0032  00000000 000003e9 00000000 000003e9
0048  00000001 6d31a100 45c15fbb 3f7779e3
0064  a936d56a e561be30 5bd702e3 2111e510
0080  a5b7bcb5 088f3a68 0000001e 0000012c
0096  00000e10 00010100 02001801 040000f6
0112  7ab10ad4 e4c53121 b6a5fe4d a9c10d00
0128  011004
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 10 | `00` | Result | ok: the message was applied |
| 12 | `0001` | Count | one status follows the body |
| 40 | `...03e9` | LastSeq | 1001 |
| 48 | `00000001` | SetCount | one topic held |
| 52 | `6d31a100` | ScopeGen | a scope exists |
| 56 | `45c15fbb ...` | SetDigest | one topic, so the digest is that TopicID |
| 88 | `0000001e` `0000012c` `00000e10` | Lifetimes | 30, 300 and 3,600 seconds |
| 100 | `0001 01 00` | Status | record 1: `0x01`, not served |
| 104 | `02 0018` | Extension | type 2 (scope), 24 bytes |
| 107 | `01 04 00 00` | Scope | domain 1, 4 shard bits, a list |
| 111 | `f67ab10a ... a9c10d` | Scope | the plane's generation ID |
| 127 | `0001` `1004` | Scope | one group: `0x1004` |

Record 0 has no status because it was accepted: `tm_guide_files` hashes
to `0x1004`, is inside the scope, and is now held for 300 seconds.
`tm_guide_notes` hashes to `0x1006`, which this path does not deliver, so
it is refused with `0x01` and nothing is kept for it. Having learned the
scope, the host will not ask for that topic again until the scope
changes.

**5. A refresh**, sent about 100 seconds later:

```text
0000  e3e1f3e8 02bf5100 00000000 00000000
0016  00000000 c0ffee01 8f3a51c2 7d09e4b6
0032  00000000 000003ea 00000000 00000000
0048  00000001 00000000 45c15fbb 3f7779e3
0064  a936d56a e561be30 5bd702e3 2111e510
0080  a5b7bcb5 088f3a68
```

Since 0, SetCount 1, and the digest of the one held topic. The edge
compares, finds a match and restarts the lifetime.

**6. Withdrawal.** When the host is done, one record with lifetime 0:

```text
0000  e3e1f3e8 02bf5000 00000000 00010000
0016  00000000 c0ffee01 8f3a51c2 7d09e4b6
0032  00000000 000003eb 45c15fbb 3f7779e3
0048  a936d56a e561be30 5bd702e3 2111e510
0064  a5b7bcb5 088f3a68 00000000 0000
```

**7. A poke.** If the edge restarts or takes the subscriber over from
another edge, it may send a RESYNC so that hosts replay at once and do
not wait for their next refresh:

```text
0000  e3e1f3e8 02bf5300 00000000 00000000
0016  00000000 c0ffee01 00000000 00000000
0032  00000000 00000000
```

## 6.7 Results and statuses

A **result** is the outcome of a whole message. A **status** is the
outcome of one record.

| Result | Name | Body | Means | The sender then |
|---|---|---|---|---|
| 0 | ok | yes | applied | settles what the message carried |
| 1 | token | no | not applied. The Token in this ACK is the one to use | adopts it and replays |
| 2 | stale | yes | not applied: Seq was not newer than LastSeq | moves its Seq past LastSeq and says it again |
| 3 | mismatch | yes | a DIGEST did not match; nothing was changed | replays |
| 4 | busy | yes | not applied: a limit on senders is reached | waits, then says it again |
| 5 | version | no | not applied. The Version in this ACK is what the receiver speaks | waits long, then tries again |
| 6 | hop limit | yes | not applied: too many relays, which usually means a loop | waits as for busy |
| 7 | signature | yes | version 1. Not applied: unsigned where a signature is required, or the signature or its key was not accepted | waits long: this is a configuration fault, not loss |

Only result 0 means the message was applied. An ANNOUNCE with result 0
may still have refused records; the statuses say which.

![The states of a topic at a receiver](figures/ch06-topic-states.svg)

*Figure 6-7. One topic, for one sender, at a receiver.*

| Status | Name | Class | Used when |
|---|---|---|---|
| `0x00` | ok | held | held and served. Never listed in an ACK |
| `0x01` | not served | refused | the topic's group is outside what this path delivers |
| `0x02` | outside bound | refused | the principal's limits do not allow this topic |
| `0x03` | over cap | refused | a limit on topics per sender, or the principal's quota, is reached |
| `0x04` | rate limited | refused | topics are being added too fast; refused for now |
| `0x05` | unsupported | refused | an extension that does not parse, or a critical one the hop does not implement |
| `0x06` | bad address | refused | the delivery address does not parse or may not be used by this sender |
| `0x80` | address not honored | held | the delivery address is ignored; delivery is as provisioned |
| `0x81` | unserved | held | at a relay: held, but no upstream delivers the topic's group |
| `0x82` | upstream refused | held | at a relay: held, but refused upstream |

The rule for values a station does not know is simple: below `0x80` is a
refusal, `0x80` and above is held with a note. Only `0x00` and `0x80`
mean a stream can be expected.

A receiver checks a datagram in a fixed order and stops at the first
failure. The order is chosen so that the cheapest checks, and the ones
that protect the receiver, come first.

| Step | Check | On failure |
|---|---|---|
| 1 | 40 to 1,232 bytes, the magic and protocol version, a known type | dropped, no answer |
| 2 | an ANNOUNCE or DIGEST with a nonzero SenderID | dropped, no answer |
| 3 | the source address belongs to a principal | dropped, no answer |
| 4 | the Version is one the receiver speaks | result 5, header only |
| 5 | the Token is the one issued for this address, port and SenderID | result 1, header only |
| 6 | the message decodes in full | dropped, no answer |
| 7 | version 1, where the hop has a signature policy: the signature | result 7 |
| 8 | a new sender fits the limits on senders | result 4 |
| 9 | Hops is within the limit (16 by default) | result 6 |
| 10 | Seq is newer than the last applied | result 2 |
| 11 | apply | result 0, or 3 for a DIGEST that does not match |

For each record, the receiver checks scope before limits and rates. A
topic the path cannot deliver is refused before it is counted against
anything.

## 6.8 Extensions

![An extension](figures/brc-223-extension.svg)

*Figure 6-8. An extension: type, length, value.*

Extensions are type, length, value. They appear in three places: inside a
record (for that record), after the last record of an ANNOUNCE (for every
record), and after the statuses of an ACK (for the answer). A run of
extensions must end exactly at the end of its area.

Bit 7 of the type is the **critical bit**. A receiver that meets a type
it does not implement skips it if the bit is clear, and refuses the
records it applies to with status `0x05` if the bit is set. Withdrawals
are always applied, even then.

| Type | Name | Carried in | Value |
|---|---|---|---|
| `0x01` | delivery | a record, or the message area as the default for all records | a delivery address |
| `0x02` | scope | ACK | the delivered scope |
| `0x03` | notice | ACK | 33-byte entries: a TopicID and a status, for held topics that carry a note |
| `0x04` | assign | ACK | a TopicID and a delivery address: where the topic will be found |
| `0x05` | reach | | reserved |
| `0x87` | signature | the end of the message area of an ANNOUNCE or DIGEST | version 1 (section 6.10) |
| `0x06`, `0x08`, `0x88` | | | reserved in version 1 (section 6.11) |

### The delivery address

![The value of a delivery extension for IPv6](figures/brc-223-delivery.svg)

*Figure 6-9. A delivery address. The Source field is present for kind 3
only.*

A delivery address says where the objects of a topic should arrive.

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 1 | Kind | 1 unicast; 2 multicast, any source; 3 multicast, source-specific |
| 1 | 1 | Encoding | 1 delivery records on a TCP stream; 2 BEEF object frames in UDP (both chapter 5) |
| 2 | 1 | Family | 4 or 6 |
| 3 | 1 | Reserved | zero |
| 4 | 2 | Port | |
| 6 | 4 or 16 | Address | the host for kind 1, the group for kinds 2 and 3 |
| after | 4 or 16 | Source | kind 3 only: the group's source |

The value is 10 or 22 bytes for kinds 1 and 2 and 14 or 38 bytes for
kind 3. A kind 1 address must be unicast; a kind 2 or 3 address must be a
multicast group; a kind 3 source must be a unicast address of the same
family. As an extension, a kind 1 IPv6 address looks like this:

```text
0000  01001601 01060023 2820010d b8000000
0016  02000000 00000000 25
```

Type `01`, length `0016` (22), kind `01`, encoding `01`, family `06`, a
port, and the address `2001:db8:0:2::25`.

Three rules govern this extension, and all three exist so that a stream
cannot be pointed at someone else.

- **The address means something only to the next hop.** A hop that
  distributes objects replaces the address with its own when it
  announces upward, exactly as a router sets "next hop self". A hop that
  does not distribute drops it. The edge never learns the hosts behind a
  relay.
- **A hop honors an address only if it is the sender's own,** or lies in
  an accepted prefix that also contains the sender's source address. Any
  other address, or port 0, is refused with `0x06`.
- **A hop that does not distribute holds the topic and answers `0x80`.**
  A delivery edge does not honor delivery addresses in this version: it
  delivers as provisioned for the subscriber.

The kinds and encodings are capabilities of the standard. Which of them
a given hop offers is that hop's decision; a kind or encoding it does not
offer is answered `0x80`. The **assign** extension is the same address
going the other way: the hop names a group and the host joins it.

### The delivered scope

![The value of a scope extension](figures/brc-223-scope.svg)

*Figure 6-10. A scope: which groups of a plane this path delivers.*

A path may deliver only some groups of a plane. An interest in a topic
whose group is not among them has no stream behind it, so it is refused
before anything is counted. The scope tells a sender which groups are
delivered, so it can stop asking for topics that hash elsewhere.

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 1 | Domain | the plane (chapter 5). `0x1` is the BEEF object plane |
| 1 | 1 | ShardBits | the plane's width, 0 to 15 |
| 2 | 1 | Flags | `0x01` All: every group of the plane. `0x02` Bitmap |
| 3 | 1 | Reserved | zero |
| 4 | 16 | GenerationID | the plane's generation (chapter 4), so a re-shard can be told from a change of membership |
| 20 | 2 | N | groups in the list, or bytes in the bitmap; 0 with All |
| 22 | varies | Groups | a list of N 16-bit group indexes in rising order, or a bitmap with one bit per group |

A sender works out a topic's group with the derivation of chapter 5 and
looks it up in the scope. The receiver sends whichever of list and bitmap
is shorter. Every ACK with a body also carries **ScopeGen**, a 32-bit
check value over the scope; when it changes, the sender asks for the
scope again. A sender asks for the scope (ScopeWanted) until it has one.

In the worked example the scope was a list with one entry, `0x1004`.

> **Privacy and provenance.** Each hop learns which topics are wanted
> below it; that is the purpose of the protocol. A TopicID hides nothing
> from anyone who knows or can guess the topic's name. In version 0 the
> sender is known only by its source address, and the token shows only
> that the sender can receive at that address. A station on the path can
> read tokens and forge messages, so a deployment that needs more than
> that carries interest inside an encrypted tunnel, or uses signed mode
> (section 6.10), or both.

## 6.9 Relays

![A relay between hosts and a delivery edge](figures/ch06-relay.svg)

*Figure 6-11. What a relay changes, and what it keeps to itself.*

A relay is a receiver whose held set feeds a sender. It does to interest
what an aggregating router does to routes.

| Rule | Detail |
|---|---|
| Who may announce | only sources inside the prefixes the relay is set to accept, and never the address of one of its own upstreams |
| Union | a topic is announced upward when it first becomes wanted below, and withdrawn when the last sender lets it go. No other change below causes a message upward |
| Hops | one more than the largest Hops below, and at least 1. Relays wired in a loop count upward until a receiver refuses them with result 6 |
| Scope | a relay tells its senders the union of its upstreams' scopes, and refuses a topic outside it with `0x01` |
| Routing by shard | each topic goes only to the upstreams whose scope contains its group |
| Notes | a held topic that no upstream delivers is noted `0x81`; one refused upstream is noted `0x82`. The relay keeps holding it and keeps asking |
| Restart | a relay starts empty and learns its set again from below |

A relay hides the site behind it. Its upstream sees one sender, one
address and a set of topics. It does not see how many hosts there are,
which host wants what, or where the objects finally go.

## 6.10 Signed mode (version 1)

> Version 1 is an open amendment to the published text. Code points and
> layout may change before it is merged upstream.

In version 0 a sender is its source address. Any host inside a
subscriber's prefixes can ask in the subscriber's name, and a station on
the path can forge. Version 1 binds each message to a key.

In signed mode every ANNOUNCE and DIGEST carries a **signature
extension**, type `0x87`, as the last extension of its message area. The
signature covers every byte of the datagram from offset 0 up to the type
byte of the signature extension itself.

![The value of a signature extension](figures/brc-223-signature.svg)

*Figure 6-12. The signature value. Amber marks what a hop can verify.*

| Offset | Size | Field | Value and meaning |
|---|---|---|---|
| 0 | 4 | Version | `0x42423301`: a BRC-77 signature |
| 4 | 33 | Signer | the sender's interest key, a compressed secp256k1 public key |
| 37 | 1 | Verifier | `0x00`: made to anyone, so a hop checks it with public keys alone |
| 38 | 32 | KeyID | chosen at random for each signature |
| 70 | 8 to 72 | DER signature | ECDSA over the SHA-256 of the signed bytes, by a key derived from the signer's key and the KeyID |

The value is 78 to 142 bytes. A sender lays a message out before it signs
it, and sets aside 177 bytes for the extension: 3 for its type and
length, and 174 for the longest signature the scheme can produce. With
that room set aside, a signed ANNOUNCE holds up to 26 records where an
unsigned one holds 31.

A signed ANNOUNCE for one topic:

```text
0000  e3e1f3e8 02bf5000 01000000 00010000
0016  00000000 c0ffee01 8f3a51c2 7d09e4b6
0032  00000000 000003ec 45c15fbb 3f7779e3
0048  a936d56a e561be30 5bd702e3 2111e510
0064  a5b7bcb5 088f3a68 0000012c 00008700
0080  8d424233 0102d38c 25485df8 e265c6a5
0096  dda62f59 147df55f a24c6e4d b050e153
0112  c0c8a9eb 127800ca 594d36d1 197939c6
0128  bf7851b7 1d55310f eb43b634 48506169
0144  7c85ee6e 30f6be30 45022100 b3d55e67
0160  b0571850 63602191 1f88d1f5 cbfc275b
0176  2fe800f3 986a87a8 147ac152 02204b76
0192  37c67f5d d6392d78 3227618e 7c1a0c88
0208  52734950 59fa8faf 863cae4c fa7e
```

| Offset | Bytes | Field | Reading |
|---|---|---|---|
| 8 | `01` | Version | wire version 1 |
| 40 to 77 | | one record | `tm_guide_files`, 300 seconds, no record extensions |
| 78 | `87` | Extension type | signature; the top bit is the critical bit |
| 79 | `008d` | Length | 141 |
| 81 | `42423301` | Version | BRC-77 |
| 85 | `02d38c25 ... eb1278` | Signer | the 33-byte interest key |
| 118 | `00` | Verifier | anyone |
| 119 | `ca594d36 ... 30f6be` | KeyID | 32 random bytes |
| 151 | `3045 ... fa7e` | DER signature | 71 bytes |

The signed bytes are offsets 0 to 77: the header and the record. Run the
example generator again and the KeyID and signature differ, because the
KeyID is random.

**What the signature binds.** The signed bytes start with the header,
which holds the message type, the token this hop issued for this address
and port, the SenderID and the Seq. So a signature is good at one hop,
from one address, once. It cannot be replayed at another hop, from
another address, or as another kind of message. A hop that keeps a
signed datagram keeps evidence of who asked for what.

**Policy.** Which keys a hop accepts is its own decision.

| Mode | The hop |
|---|---|
| open | serves unsigned messages, as in version 0, and skips any signature it is sent |
| signed | requires a signature by a key it accepts, for example one on a list the subscriber registered |

A hop that requires a signature answers result 7, and applies nothing, to
a message that is unsigned, whose signature does not verify, or whose key
it does not accept. It checks the token and the Seq first, so a forged or
old datagram never costs it an elliptic curve operation. A sender that
signs never falls back to unsigned messages. A sender that starts signing
with a different key is a new sender: what was held for the old key is
dropped.

**Relays.** A relay never forwards a signature it received. It checks the
senders below it under its own policy and signs what it announces upward
with its own key (Figure 6-11).

> **Privacy and provenance.** Signed mode gives integrity and an identity
> beyond the address. It does not hide anything: a station on the path
> can still read which key asks for which TopicID. The key is a
> pseudonym; nothing in the protocol ties it to a person or a company. A
> sender that does not want to be linked across hops uses a different key
> at each hop.

## 6.11 Room for admission by proof

Version 1 also sets aside code points for two things that are specified
separately: **admission by proof**, in which a hop holds a topic beyond
the principal's limits because the record carries a proof, and
**evidence** about who asked for a topic, which admits and refuses
nothing. A sender must not send them. This chapter gives only the code
points, so that a capture can be read.

| Code point | Set aside for | A station that does not implement it |
|---|---|---|
| Message type `0x54` | a message that hands a hop what a proof rests on | drops it without an answer |
| Flag `0x04` in ANNOUNCE and DIGEST | a request for the hop's offer | ignores it |
| Extension `0x06` | the hop's offer, in an ACK | skips it |
| Extension `0x08` | evidence about who asked, in a record | skips it |
| Extension `0x88` | a proof, in a record or the message area | critical: refuses the records it applies to with `0x05` |
| Statuses `0x07`, `0x08`, `0x09` | a proof is needed, unknown, or refused | below `0x80`: a refusal |
| Status `0x83` | held, but the proof that admits it ends soon | from `0x80`: held |

The choice of critical and not critical follows from what a wrong guess
would cost. An offer or a piece of evidence that is skipped does no harm.
A proof that is skipped would let a hop hold a topic on terms it never
checked, so a hop that does not understand a proof refuses the record.

## Summary

| Subject | What to remember |
|---|---|
| Purpose | software asks for a topic now and lets it go later, within the edge's limits |
| Where it stops | at the delivery edge. The fabric never sees interest |
| State | soft: held for a granted lifetime, refreshed or lost |
| Transport | unicast UDP, one message per datagram, at most 1,232 bytes |
| Header | 40 bytes: type at 6, version at 8, hops, result, count, SenderID, Token, Seq |
| ANNOUNCE `0x50` | records of 38 bytes plus extensions: TopicID, lifetime (0 withdraws, `0xFFFFFFFF` default) |
| DIGEST `0x51` | Since, count and XOR digest: first contact, refresh, end of replay, probe, farewell |
| ACK `0x52` | result; state after the message; statuses for records not simply accepted; header only for results 1 and 5 |
| RESYNC `0x53` | a poke: "send a DIGEST now". No authority |
| Token | shows the sender can receive at its address; needs no state at the receiver |
| Refresh | every third of the lifetime, one DIGEST for the whole set |
| Result 0 | the only result that means "applied" |
| Statuses | below `0x80` refused; from `0x80` held with a note. Only `0x00` and `0x80` promise a stream |
| Delivery address | kind, encoding, family, port, address, and a source for kind 3. Hop-local, and honored only for the sender's own address |
| Scope | which groups of a plane this path delivers. Outside it: `0x01` |
| Relay | announces the union upward under its own identity; hides the hosts behind it |
| Signed mode (version 1, open amendment) | extension `0x87`, last in the message; covers every byte before it; good at one hop, once |

## Review questions

1. A host wants 1,000 topics. How many of them does a router in the
   multicast fabric learn about?
2. Why is the first ACK a sender ever receives only 40 bytes long?
3. A host holds 200 topics at an edge with a granted lifetime of 300
   seconds. How often does it refresh, and with how many datagrams?
4. An ACK has result 0 and one status: index 2, status `0x03`. What
   happened to the ANNOUNCE and to its records?
5. A sender receives result 1 from an upstream it has been using for an
   hour. What does that tell it, and what does it do?
6. A record carries a delivery address that is not the sender's own
   address and is outside the hop's accepted prefixes. What is the
   answer, and why does the rule exist?
7. A topic hashes to group `0x1009`. The ACK's scope lists `0x1004` and
   `0x1009`. Then ScopeGen changes. What does the sender do?
8. Three hosts behind a relay want topic X. One withdraws it. What does
   the relay send upward?
9. In signed mode, an attacker captures a signed ANNOUNCE and sends it
   again to the same hop a minute later. What happens? What if it sends
   it to a different hop?
10. A version 0 edge receives an ANNOUNCE whose record carries extension
    `0x88`. What is the status, and why is that the safe outcome?
11. What does a delivery edge learn about a site that uses a relay? What
    does a station on the path between them learn?

### Answers

1. None. Interest ends at the delivery edge, where topics become filters
   and joins of at most a few groups. The fabric carries groups.
2. It is an ACK with result 1 (token), which is the header alone. The
   receiver has not yet seen proof that the sender can receive at its
   address, so it sends nothing larger than the smallest request and
   keeps no state.
3. Every 100 seconds (a third of the lifetime), with one DIGEST carrying
   the count 200 and the XOR of the 200 TopicIDs. One matching answer
   restarts all 200 lifetimes.
4. The message was applied. The record at position 2 (the third) was
   refused as over a cap and is not held. Every record without a status
   was accepted.
5. The upstream no longer accepts the token: it restarted, or the
   sender's address or port changed. It holds nothing it trusts for this
   sender. The sender adopts the new token and replays its whole set,
   closing with an end-of-replay DIGEST.
6. Status `0x06`, bad address, and the topic is not held. Without the
   rule a sender could direct a stream of objects at a third party.
7. It sets ScopeWanted on its next DIGEST and sends that DIGEST at once,
   to learn the new scope. Then it withdraws from that upstream what is
   no longer inside and announces what now is.
8. Nothing. The topic is still wanted by two hosts, so it is still in the
   union. Only the last withdrawal causes a record upward.
9. At the same hop the Seq is not newer than the last applied, so the
   answer is result 2 and nothing changes. At a different hop the token
   in the signed bytes is not the one that hop issued for the attacker's
   address, so the message fails at the token check before the signature
   is even looked at.
10. `0x05`, unsupported: the type has the critical bit set and the edge
    does not implement it. Skipping it would mean holding a topic on
    terms the edge never checked.
11. The edge learns the relay's address, its SenderID, in signed mode its
    key, and the union of topics wanted behind it. It does not learn how
    many hosts there are or which wants what. A station on the path sees
    the same, because interest is not encrypted: TopicIDs, tokens and, in
    signed mode, the key. To hide that, interest is carried in an
    encrypted tunnel.

## Specifications

| Document | Used for |
|---|---|
| [BRC-223](../brc-223-topic-interest.md), Multicast Topic Interest Protocol, wire version 0 (published) | sections 6.1 to 6.9 |
| [BRC-223](../brc-223-topic-interest.md), wire version 1, signed mode (an open amendment, not yet merged upstream) | sections 6.10 and 6.11 |
| [BRC-148](../brc-148-shard-domain-beef-plane.md), [BRC-149](../brc-149-beef-object-frame.md) | TopicID, planes, groups, delivery records (chapter 5) |
| [BRC-139](../brc-139-shard-manifest.md) | the plane's generation ID carried in a scope (chapter 4) |
| BRC-77, BRC-42, BRC-43 | the signature of section 6.10 and its key derivation |

The design companion of [BRC-223](../brc-223-topic-interest.md) is in
[docs/](../README.md).
The reference implementation of the wire is in
[shard-common](https://github.com/lightwebinc/shard-common) (`interest`);
the signature check is in
[bcommon](https://github.com/lightwebinc/bcommon) (`interestsig`); a
relay built on them is
[interest-relay](https://github.com/lightwebinc/interest-relay).
