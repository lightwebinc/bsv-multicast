# Appendix B: Ports and protocols

> **Status:** draft.

One register of every port, magic value, message type, group index
and extension the guide uses. Each table names the chapter
that teaches it and the document that defines it. Where a value here and
a specification differ, the specification is right and this page has a
fault.

Every port is a default. A site may move any of them, and the chapters
name the setting that does.

## B.1 Ports

### The multicast fabric

Taught in [Chapter 9](09-configuration.md).

| Port | Transport | What | Set by |
|---|---|---|---|
| 9001 | UDP, multicast | frames on every shard group and service group; shard manifests on the beacon group. Hop limit 1 by default at every sender (`-egress-hoplimit`) | ingress proxy `-egress-port`, listener `-listen-port`, retry endpoint `-listen-port` and `-egress-port`, manifest sender `-port` |
| 9300 | UDP, multicast | retry endpoint beacons, on the beacon group | the retry endpoint always sends beacons to 9300; the listener's `-beacon-port` (default 9300) must stay 9300 |
| 9300 | UDP, unicast | NACKs to a retry endpoint, and its answers | retry endpoint `-nack-port`; announced in each beacon |

### Submitting to an ingress proxy

| Port | Transport | What | Set by |
|---|---|---|---|
| 8725 | UDP | transactions | `-udp-listen-port` (on by default) |
| 8725 | TCP | transactions and BEEF objects, on a reliable lane | `-tcp-listen-port` (off unless set) |
| 8726 | TCP | subtrees, privileged | `-subtree-listen-port` (off unless set) |
| 8727 | TCP | blocks, privileged | `-block-listen-port` (off unless set) |
| 8728 | TCP | BEEF objects on a lane of their own | `-beef-listen-port` (off unless set) |

### Topic interest

| Port | Transport | What | Set by |
|---|---|---|---|
| 8729 | UDP | topic interest, the same number at every hop | interest relay `-listen` |

### Delivery from a listener

| Port | Transport | What |
|---|---|---|
| 8725 | TCP | the consumer's transaction lane |
| 9143 | TCP | subtree lane |
| 9144 | TCP | block lane |
| 9171 | TCP | BEEF delivery lane |
| 9172 | TCP | block header lane |
| 9100 | UDP, loopback | plain forwarding target when no lane is set (`-egress-addr`) |
| 9101 | UDP, loopback | block header stream when enabled (`-header-egress-addr`) |

### Metrics and health

Management segment only.

| Port | Transport | Daemon |
|---|---|---|
| 9100 | TCP | ingress proxy (`shard-proxy`) |
| 9200 | TCP | listener (`shard-listener`) |
| 9400 | TCP | retry endpoint (`retry-endpoint`) |
| 9091 | TCP | manifest sender (`shard-manifest`) |
| 9600 | TCP | interest relay (`interest-relay`) |
| 9179 | TCP | overlay bridge |

Port 9100 appears twice, as the proxy's metrics port (TCP) and as a
listener's plain forwarding target (UDP, loopback). The two do not
clash, but a host that runs both daemons should know which is which.

### Components that join the fabric

Taught in [Chapter 10](10-overlay-services.md).

| Port | Transport | Component | What | Reached by |
|---|---|---|---|---|
| 8280 | TCP | overlay engine | HTTP: submit, lookup, catch-up, health | the bridge, applications, peer hosts |
| 8294 | TCP | overlay engine | a module's priced lookup route. Off until set; this number is the convention for the storage module | askers of priced lookups |
| 9171 | TCP | overlay bridge | BEEF delivery lane, in | the listener |
| 9172 | TCP | overlay bridge | block header lane, in | the listener |
| 9175 | TCP | overlay bridge | HTTP: the submit facade | publishers |
| 9178 | TCP | overlay bridge | HTTP: block roots for the engine | the engine, local readers |
| 8090 | TCP, loopback | header daemon (`bheaderd`) | HTTP: block roots | the engine, commands, a wallet |
| 9000 | TCP, loopback | storage gateway | S3 over HTTP, behind a TLS front | the TLS front |
| 8095 | TCP, loopback | storage provider | blobs, challenges, upload sessions, behind its public URL | its front |
| 8480 | TCP, loopback | web node (`bweb`) | HTTP | the front server |
| 8250 | TCP, loopback | secret reader (`bsecret serve`) | verified values | programs on the same machine |
| 53 | UDP and TCP | an ordinary DNS server | the zones the renderer wrote | resolvers |
| 443, 80 | TCP | TLS fronts | storage, providers, web sites; 80 for redirects and certificate challenges | clients |

## B.2 Magic value

| Value | Where | Chapter | Defined by |
|---|---|---|---|
| `0xE3E1F3E8` | first four bytes of every frame and control message on the fabric | [3](03-transaction-frames.md) | [BRC-124](../brc-124-frame-format.md) |

## B.3 Frame versions

The version byte follows the magic. Taught in
[Chapter 3](03-transaction-frames.md).

| Version | Frame |
|---|---|
| `0x01` | legacy |
| `0x02` | transaction |
| `0x03` | fragment |
| `0x04` | block |
| `0x05` | subtree data |
| `0x06` | anchor |
| `0x07` | block header |
| `0x08` | bundle |
| `0x09` | BEEF object |

## B.4 Control message types

The type byte sits at offset 6.

| Type | Message | Chapter |
|---|---|---|
| `0x10` | NACK | [5](05-object-plane-and-repair.md) |
| `0x11` | MISS | [5](05-object-plane-and-repair.md) |
| `0x12` | ACK (repair) | [5](05-object-plane-and-repair.md) |
| `0x13` | THROTTLED | [5](05-object-plane-and-repair.md) |
| `0x20` | ADVERT, the retry endpoint's beacon | [5](05-object-plane-and-repair.md) |
| `0x30` | subtree group announcement | [4](04-block-and-control-frames.md) |
| `0x40` | shard manifest | [4](04-block-and-control-frames.md) |
| `0x50` | ANNOUNCE | [6](06-topic-interest.md) |
| `0x51` | DIGEST | [6](06-topic-interest.md) |
| `0x52` | ACK (interest) | [6](06-topic-interest.md) |
| `0x53` | RESYNC | [6](06-topic-interest.md) |
| `0x54` | reserved (wire version 1) | [6](06-topic-interest.md) |

## B.5 Group indexes

The index is the last 16 bits of a group address. Taught in
[Chapter 2](02-addressing-scopes.md).

| Index | Use |
|---|---|
| below `0x1000` | plane 0, transaction shards |
| `0x1000` upward | plane 1, BEEF objects; may widen as far as `0x8FFF` |
| `0xF800` to `0xFFFF` | reserved for network service groups |
| `0xFFFA` | block headers re-sent by a listener for local consumers; off by default |
| `0xFFFB` | subtree data |
| `0xFFFC` | subtree group announcements |
| `0xFFFD` | the beacon: retry endpoint ADVERTs and shard manifests |
| `0xFFFE` | block broadcast |
| `0xFFFF` | reserved |

`0xFFF8` and `0xFFF9` are flow names only. They feed a flow key so that
frame kinds sharing the block broadcast group keep separate sequence
numbers, and they never appear in an address.

## B.6 Topic interest: statuses and extensions

Taught in [Chapter 6](06-topic-interest.md). Defined by
[BRC-223](../brc-223-topic-interest.md). The rows marked reserved are
code points that wire version 1 sets aside for admission by proof and
for evidence about who asked for a topic; both are to be specified
separately, and a sender does not send them.

| Status | Name | Class |
|---|---|---|
| `0x00` | ok | held |
| `0x01` | not served | refused |
| `0x02` | outside bound | refused |
| `0x03` | over cap | refused |
| `0x04` | rate limited | refused |
| `0x05` | unsupported | refused |
| `0x06` | bad address | refused |
| `0x07` to `0x09` | reserved: a proof is needed, unknown, or refused | a sender treats it as a refusal |
| `0x80` | address not honored | held |
| `0x81` | unserved | held |
| `0x82` | upstream refused | held |
| `0x83` | reserved: held, but the proof that admits it ends soon | a sender treats it as held |

A status with the high bit set is a held topic with a note. One without
it, other than `0x00`, means the topic is not held.

| Extension | Name | Critical |
|---|---|---|
| `0x01` | delivery | no |
| `0x02` | scope | no |
| `0x03` | notice | no |
| `0x04` | assign | no |
| `0x05` | reach, reserved | no |
| `0x06` | reserved: an ACK extension carrying the hop's offer | no |
| `0x08` | reserved: evidence about who asked for the topic | no |
| `0x87` | signature (wire version 1) | yes |
| `0x88` | reserved: a proof | yes |

An extension code with the high bit set is critical: a hop that does not
implement it refuses the record with status `0x05`.
