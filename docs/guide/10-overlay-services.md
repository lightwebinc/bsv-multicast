# Chapter 10: Joining overlay services

**In this chapter** you will learn to:

- say, for each overlay service, which planes it touches and which it
  never does
- name the sockets each component opens, who dials whom, and what a
  firewall must let through
- follow a topic from an application's request to one multicast join,
  and an object from a publisher to every host that asked
- place overlay hosts, a storage node, a web node and a name server on
  the reference designs of Chapter 7
- predict how each component behaves when the network piece under it
  fails
- say what each component's traffic shows to the network, and what it
  proves

Chapters 7 to 9 built a fabric: proxies, listeners, repair and the
switches under them. This chapter attaches the things people use. It
stays on the network side. What a bucket, a zone or an organization
*means* is in each component's own documentation; here you learn what
each one needs from the network, and what the network sees of it.

This chapter prints port numbers. With Chapter 9, *Configuration*, and
Appendix B it is one of the three places that do. Every number below is a
default in public code, named with the setting that changes it.

## 10.1 The shape every component shares

![Applications reach overlay hosts over HTTP; the bridge joins each host to the planes](figures/fig-10-integration.svg)

*Figure 10-1. Overlay services around the planes. Amber is checked from
block headers.*

The overlay services of this chapter are the **b-stack**: a set of
applications that keep their state as signed records in BEEF objects
(Chapter 5, *The object plane, gaps and repair*). Three
facts hold for every one of them, and they are why the network side is
simpler than the list of names suggests.

1. **No application speaks multicast.** Applications speak HTTP to an
   *overlay host*. One program beside each host, the *overlay bridge*,
   is the only b-stack process that touches the planes, and even it
   speaks only TCP and UDP unicast, to an ingress proxy, to a listener or
   edge, and to an interest relay. Group joins stay where Chapter 8,
   *Logical design*, left them: at listeners and edges.
2. **An object is published once.** A publisher submits to one *submit
   facade*. The plane carries it to every host that asked for its topic.
   Hosts do not re-send to each other; they only repair what one of them
   missed.
3. **Nothing is believed because of where it came from.** Every answer a
   host gives is checked by the asker against block headers the asker
   obtained itself. That is what lets hosts, providers and servers be run
   by anyone, and it is why every component needs a *header source*.

### Which component touches which plane

| Component | Settlement (the chain) | Object plane | Topic interest | How it reaches the planes |
|---|---|---|---|---|
| overlay-engine | reads block roots | no | no | through the bridge beside it |
| overlay-bridge | reads block roots; may take the header lane | yes: TCP lanes in, one TCP publish out | yes: announces by UDP | itself |
| interest-relay | no | only when it distributes or publishes | yes: carries it | itself |
| bheaderd | yes: headers from several sources | may take the header lane | no | itself |
| bstore | funding, advertisements, settlement | yes: two topics per bucket | through the host's or provider's bridge | a facade, hosts, providers |
| bdns | zone tokens are mined | yes: one topic per zone chain | through its host's bridge | an overlay host |
| bweb | site records are mined | yes: one topic per site, plus its bucket's two | through its host's bridge | an overlay host |
| bfinger, borg, bbox, blogs, bsecret | tokens and anchors are mined | yes: their topics | through their host's bridge | an overlay host |

"Mined" in the first column means outbound HTTPS to a *settlement leg*
(a miner's transaction service) and to a *chain view* (a service or node
that answers "is this mined, and where"). Both are named by the operator.
They are ordinary Internet egress, and they are the only traffic in the
b-stack that leaves for a third party.

### One topic per unit

A topic is the unit of both delivery and interest. An application that
many independent people use takes **one topic for each unit**, never one
topic for the whole application: a bucket, a site, a zone chain, a log
stream each has its own. The reason is on the wire.
A host that asks for a topic receives everything published on it. With
one topic per unit, a host that serves one site receives that site and
nothing else, and a network operator can see, group by group, which
units a segment carries.

| Component | Topic name | One per | Lookup service |
|---|---|---|---|
| bstore | `tm_bstore_<bucket>` (records), `tm_bstoreblob_<bucket>` (bytes) | bucket | `ls_bstore` |
| bweb | `tm_bweb_<id>`: the first 56 hex digits of the site id | site | `ls_bweb` |
| bdns | `tm_bdns_<id>`: 28 letters from the zone chain's identifier | zone chain | `ls_bdns` |
| blogs | `tm_log_<name>_<suffix>` | log stream | `ls_log` |
| bbox | `tm_bbox_<name>_<suffix>` | office | `ls_bbox` |
| borg | `tm_borg_<name>_<suffix>` | hall (shared by many organizations) | `ls_borg` |
| bsecret | `tm_bsecret_<name>_<suffix>` | crypt (shared by many vaults) | `ls_bsecret` |
| bfinger | `tm_finger` | the whole directory | `ls_finger` |

A bucket's name already ends in ten letters chosen when it was created,
and `<suffix>` is ten such letters. The names come from the registry in
[bcommon](https://github.com/lightwebinc/bcommon/blob/main/docs/registry.md),
where each application claims its identifiers so that no two collide.
bfinger is the exception to the rule: it has one topic for the whole
directory.

A topic name becomes a TopicID by SHA-256, and the TopicID picks a group
(Chapter 2, *Addressing scopes*; Chapter 5). The worked site of Section
10.9 lists the group for one unit of each kind.

> **Privacy and provenance.** A topic name is not secret and a TopicID
> hides nothing from anyone who knows or can guess the name. With one
> topic per unit, a join for a group tells the segment "something here
> wants one of the units that hash to this group", and with few shard
> bits many units share a group. What the records *prove* does not
> depend on the network at all: each carries its signer's key and a
> proof that leads to a block header.

## 10.2 The overlay host: engine and bridge

An **overlay host** keeps and serves an application's records. It is two
programs and usually a third:

- **overlay-engine** admits objects, indexes them and answers lookups.
  Each application contributes a *module* (a topic manager and a lookup
  service) that the engine mounts by configuration. The engine never
  propagates: it has no peers to push to.
- **overlay-bridge** stands between the engine and the planes. It lands
  delivered objects and block headers, serves the submit facade, and
  announces the topics its engine carries.
- **bheaderd**, the header daemon of Section 10.4.

![The engine, the bridge and the header daemon with every socket they open](figures/fig-10-host.svg)

*Figure 10-2. One overlay host. The bridge listens for lanes and dials
out to publish.*

### Sockets

| Process | Listens on | Default | Who connects | Set by |
|---|---|---|---|---|
| overlay-engine | HTTP: submit, lookup, health, metrics | `0.0.0.0:8280` | the bridge, local applications, clients, peer hosts | `OVERLAY_LISTEN`, `OVERLAY_PORT` |
| overlay-engine | a module's priced lookup route | none: the route is off until set. The bstore module's port by convention on this host is 8294 | askers of priced lookup classes | `<MODULE>_LISTEN`, such as `BSTORE_LISTEN` |
| overlay-bridge | TCP: the object lane | `[::]:9171` | a listener or edge dials it | `-beef-lane` |
| overlay-bridge | TCP: the header lane | `[::]:9172` | a listener or edge dials it | `-header-lane` |
| overlay-bridge | HTTP: the submit facade | `[::]:9175` | publishers | `-facade-listen` |
| overlay-bridge | HTTP: block roots for the engine | `[::]:9178` | the engine, local readers | `-headers-listen` |
| overlay-bridge | HTTP: metrics and health | `[::]:9179` | a collector | `-metrics-addr` |

| Process | Dials | To | Why |
|---|---|---|---|
| overlay-bridge | TCP, port 8725 unless the address names one | an ingress proxy's reliable lane | to publish each accepted submission once (`-edge-ingress`, `-edge-beef-port`) |
| overlay-bridge | UDP, port 8729 | the edge, or an interest relay | to announce the topics it wants (`-interest-upstream`) |
| overlay-bridge | HTTP | its engine | to submit each delivered object (`-engine`) |
| overlay-engine | HTTP | a header source | block roots: `GET /v1/tip` and `GET /v1/root/<height>` (`OVERLAY_CHAIN_TRACKER_URL`) |
| overlay-engine | HTTP | peer hosts | catch-up only (`OVERLAY_GASP_PEERS`) |

Two directions in these tables surprise people who expect a client to
dial a server.

- **Delivery is dialed from the fabric side.** The bridge listens; the
  listener or edge that joined the groups dials the bridge
  (`-lane-beef` and `-lane-header` on a stock listener). A firewall on
  the host allows inbound TCP 9171 and 9172 from the listeners'
  addresses and from nowhere else.
- **Publishing is dialed from the host.** The bridge keeps one
  long-lived TCP connection to a proxy and writes each submission
  record to it. When the bridge is given two ingress addresses it uses
  the first and fails over to the second; it never writes to both.

The engine's port serves plain HTTP. For clients beyond the host, put a
TLS front before it, as for any HTTP service. Its `/admin` routes answer
loopback only.

### How a topic reaches the fabric

A host carries the topics its configuration lists, and it can add one
while it runs. A local application (a storage gateway, a web node) asks
the engine for a topic with a lifetime, and keeps the ask alive for as
long as it uses the topic.

![An application asks the engine; the bridge announces; the edge joins; objects arrive](figures/fig-10-topic-ladder.svg)

*Figure 10-3. From one request on loopback to one join on the fabric.*

Steps 4 to 6 are Chapter 6, *Topic interest*, unchanged. The point for a
network engineer is the chain of cause: **a join on the fabric exists
because an application on some host asked for a unit.** When the last
ask lapses, the interest lapses, and the edge leaves the group. Nobody
configures groups for applications.

With a stock listener and no edge that takes interest, steps 4 and 5 are
configuration instead: the listener is given the topic names
(`-beef-topics`) and joins their groups at start.

### What moves, in order

1. A publisher sends `POST /submit` to a facade, with the object as the
   body and the topic names in a header.
2. The facade hands the object to its own engine first, so the publisher
   gets a real answer: admitted or refused, with the reason.
3. The facade publishes the object once: a submission record on its TCP
   connection to a proxy.
4. The proxy sends it to the group its first topic picks. Listeners that
   joined receive it, repair any loss (Chapter 5), and write a delivery
   record on each subscriber's object lane.
5. Each bridge unwraps the record, finds which of its engine's topics
   the object names, and submits it to its engine.

The plane delivers an object once to each subscriber, however many of
its topics matched. The bridge then feeds every topic its engine
carries, so the engine sees the object under each name.

### Catch-up between hosts

A host can still miss an object: its engine was busy and the bridge shed
a delivery, or it lost power. Hosts repair this among themselves. Each
host pulls from the peers its operator named, on an interval, over the
peers' ordinary HTTP port. This is repair, never propagation: the plane
remains the only path a new object takes.

For the firewall: peer hosts need the engine's port from each other. The
engine admits callers to its peer routes by address
(`OVERLAY_GASP_ALLOW`), by default loopback and the configured peers.

### When the network under a host fails

| What fails | What the host does | What others see |
|---|---|---|
| The object lane drops | the bridge waits for the next dial; the listener redials | the host falls behind until catch-up pulls what it missed |
| The publish connection drops | records not yet confirmed are sent again on the next connection, a bounded number of times, then counted as failed; a full queue answers the publisher `503` | a publisher retries; duplicates are dropped by content |
| No edge answers interest | the bridge logs it and keeps asking at every refresh | topics lapse at the edge after their lifetime; delivery stops for them |
| The header source stops | proofs for new blocks cannot be checked; "not found" is treated as "not yet", never as "false" | new records wait; nothing unproven is admitted |
| Peer hosts unreachable | catch-up skips a silent peer for a while and tries the rest | nothing, unless this host also missed deliveries |

### What a capture shows

- **TCP 9171, toward the host**: a stream of delivery records. Each
  starts with a 32-byte TopicID and a length, then the submission record
  (Chapter 5). The payload is BEEF: signed, not encrypted,
  unless the application sealed it.
- **TCP 9172, toward the host**: bare 80-byte block headers.
- **TCP to a proxy's 8725, from the host**: submission records, one way.
- **UDP 8729, from the host**: BRC-223 interest, a few datagrams at each
  refresh, each answered (Chapter 6).
- **TCP 8280 or 9175**: HTTP. `POST /submit` with a binary body;
  `POST /lookup` with a JSON question.

> **Privacy and provenance.** The object lane shows which topics a host
> carries and every record on them; a stream of headers shows nothing
> private. A record's provenance is in the record: its signature and
> its proof to a block header. The bridge can check each object by SPV
> before the engine sees it (`-verify`), against headers that arrived
> from the same network on the header lane, with no service asked.

## 10.3 The interest relay

An **interest relay** carries topic interest from hosts inside a network
to the edge that serves that network. It is to interest what a DHCP
relay is to address requests: a small forwarder placed where a segment
cannot reach the server directly. It never joins a group and never sends
to one.

| Traffic | Transport | From | To | Opened by |
|---|---|---|---|---|
| Interest from below | UDP | a host, any port | the relay, port 8729 (`-listen`) | the host; answers return from the address it sent to |
| Interest to above | UDP | the relay (`-upstream-bind`, a port the kernel picks) | the next hop, port 8729 | the relay |
| A request to check in now | UDP | the hop above | the relay's announcing socket or its `-listen` port | the hop above |
| Metrics and health | HTTP | a collector | the relay, port 9600 (`-metrics-addr`) | the collector |

A relay can do two more things when asked. As a **distributing relay**
it ends the consumer's object lane itself (`-distribute-listen`) and
opens a TCP connection to each host that named a delivery address. As
the **publish point** it accepts hosts' submission records
(`-publish-listen`) and forwards them to the proxy. Both keep TCP lanes
off segments that should not reach the fabric side directly.

Place one relay where a site meets its edge, and tell every host its
address. Larger networks chain relays; each hop adds one to a hop count,
and a message past 16 hops is refused, which stops a ring. A relay
accepts interest only from the prefixes it is given (`-allow`).

If a relay fails, hosts below it get no answers; their topics lapse at
the edge after the granted lifetime, and delivery of those topics stops.
Nothing else on the fabric changes. A capture at a relay shows only UDP
8729 in both directions: topic identifiers, never objects.

## 10.4 The block header service

Every check a host makes ends at a block header. A host therefore needs
headers it can trust without trusting whoever handed them over.
**bheaderd** is the header daemon a host runs once. It takes headers
from the sources its operator names, checks every one, and keeps the
chain with the most work.

![Several sources propose headers; bheaderd checks each and serves roots on loopback](figures/fig-10-headers.svg)

*Figure 10-4. Sources propose; the daemon decides; local programs read.*

| Side | Transport | Default | Notes |
|---|---|---|---|
| Serves | HTTP | `127.0.0.1:8090` (`-listen`), and a Unix socket if asked (`-socket`) | no authentication: it holds no key, no account and nothing private |
| Reads | HTTPS | the sources named (`-source kind=URL`) | its only egress |
| Reads | TCP, loopback | a `lane` source: a listener the edge's header lane dials | new headers from the fabric itself (Chapter 4, the block header frame) |
| Reads | TCP | a `p2p` source: one node, over the node protocol | one source per peer |

**Give it several sources, of different kinds.** A source that lies is
caught: its header fails the work or the chain rules, and is refused and
counted. A source that goes silent can only delay the daemon. Two
sources run by the same party, or reached over the same path, fail
together, so mix kinds: bulk files from one place, a header service from
another, a node, the fabric's own header lane. One source is a single
point of failure for every proof on the host, and the daemon names none
by default so that the choice is yours.

What reads it: the engine, the bridge, every b-stack command and
renderer on the host, and a BRC-100 wallet. They read block roots by
height. If the daemon has not yet passed its last built-in checkpoint it
answers `503`, and readers wait.

The bridge can serve the same routes itself on port 9178, from headers
that arrived on the header lane. An operator chooses one of the two for
the engine. The daemon is the wider choice: it is not limited to what
one lane delivered.

> **Privacy and provenance.** A header source learns that someone at
> your address follows the chain. It does not learn which transactions
> you care about, because headers are fetched whole and proofs are
> checked locally. Asking a third-party service "is transaction X
> mined" does reveal X; that is the chain view's side, and a node of
> your own removes it.

## 10.5 bstore

**bstore** is object storage in which a writer publishes an object once
and storage providers compete to hold it. A reader checks every byte
against its hash and every key against the bucket owner's latest signed
token.

![A gateway publishes pieces and entries once; providers take the blob topic, hosts the records topic](figures/fig-10-bstore.svg)

*Figure 10-5. bstore. Two topics carry one bucket, and they go to
different places.*

### Two topics, on purpose

| Topic | Carries | Who asks for it | Size on the plane |
|---|---|---|---|
| `tm_bstore_<bucket>` | tokens, entries, advertisements: small signed records | overlay hosts with the bstore module | small |
| `tm_bstoreblob_<bucket>` | the object's bytes, as pieces | storage providers only | the data |

This split is the network design of bstore. A directory host never
receives an object's bytes, so it can sit on a modest segment. Providers
are where the volume lands; size their segment, their listener and their
object lane for it (Chapter 7, *Physical design*). The two topics hash
to different groups, so a capture or a counter can tell records from
bulk at the group level.

### Sockets

| Part | Listens | Default | Notes |
|---|---|---|---|
| Storage gateway (`bstore s3d`) | S3 over HTTP | `127.0.0.1:9000` (`listen`) | put a TLS front before it; current S3 clients send checksum trailers only over TLS. It can serve TLS itself (`tls_cert`, `tls_key`) |
| Provider (`bstore-provider`) | HTTPS for blobs, challenges, upload sessions and `POST /submit` | `127.0.0.1:8095` (`listen`), published as its `public_url` | readers and writers reach it by the URL it advertises on chain |
| Overlay host | the engine's port; the module's priced route | 8280; the priced route only where `BSTORE_LISTEN` is set (8294 by convention) | as Section 10.2 |

| Part | Dials | Why |
|---|---|---|
| Gateway | the facade (`facade`), or each provider and host when there is none | to publish pieces and entries |
| Gateway, reader | overlay hosts (`hosts`) | lookups: a key's entry and its proof |
| Gateway, reader | providers, HTTPS | blobs; settlement challenges |
| Provider | overlay hosts, and the chain | advertisements, mined and then submitted |
| All | a header source; a settlement leg and a chain view | proofs; mined transactions |

A provider receives the two topics in one of two ways: from the plane,
through a bridge whose facade routes them to the provider's submit
route, or by unicast upload sessions from a writer that has no plane.
The provider is the same behind both.

### Content addressing

An object is stored as a *closure*: its bytes split into blobs, each
named by its hash, under one root hash. A provider advertises a root
with a mined transaction, in the manner of the UHRP content-addressing
scheme, and serves the blobs at URLs under its public address that carry
the root. Because the name is the hash, **any** provider's answer can be
checked.

### When the network fails

| What fails | Effect |
|---|---|
| The facade is unreachable | a put is committed to the gateway's outbox first and published when the facade returns; the S3 client already has its answer |
| A provider misses pieces on the plane | it cannot check the closure, so it does not advertise it; a reader uses a provider that does |
| No host proves a key now, or no provider serves its bytes | the gateway answers `503`; nothing unproven is served |
| A provider serves wrong bytes | the hash fails; the reader tries the next advertiser |

A capture at a provider's object lane shows piece records on the blob
topic: BEEF objects with the piece as payload, signed by the writer. At
its HTTPS port it shows ordinary TLS.

> **Privacy and provenance.** bstore proves who wrote an entry, that
> the owner named that writer, and that the bytes are the ones written.
> It does not hide them: pieces cross the plane as the writer made
> them. A writer who needs secrecy encrypts before the put.

## 10.6 bdns

**bdns** is DNS whose zones are published by their owners as chains of
signed records. Every operator that takes a zone receives each change
once, proves it, and answers with an ordinary DNS server.

![A publisher signs a zone; operators' renderers verify it and write files for a DNS server](figures/fig-10-bdns.svg)

*Figure 10-6. bdns. The new part ends at a zone file; port 53 is
unchanged.*

### What attaches where

| Part | Network side |
|---|---|
| The publisher (`bdns`) | HTTP to a facade or a host to submit; lookups to hosts; a settlement leg and a chain view. No listener |
| Overlay host with the bdns module | one topic per zone chain, `tm_bdns_<id>`; lookups on the engine's port as `ls_bdns` |
| The renderer (`bdns render`) | reads the zone from overlay hosts (`hosts`, usually the local one on 8280) and roots from a header source; **opens no listener and answers nobody**; writes zone files and runs the server's reload command |
| The DNS server | UDP and TCP 53, as for any authoritative server. Knot DNS is the tested one; the files are RFC 1035 master files, with a catalog zone |

The renderer can also ask its local engine to carry a zone's topic
(Section 10.2), so adding a zone to a name server is a configuration
line on the renderer and nothing on the fabric.

### DNSSEC

The publisher signs. Zone signatures are made with ECDSA P-384 keys
(DNSSEC algorithm 14) and travel in the zone's records, so every
operator serves the same signed answers and a validating resolver checks
them as for any zone. An operator's server holds no signing key for a
zone published this way. A child zone the operator's own server signs is
the one case where the server signs.

So there are two independent proofs, for two audiences. The renderer
proves the zone to the **operator** from block headers before a byte is
served. DNSSEC proves the answer to the **resolver**, which knows
nothing of the b-stack.

### When the network fails

| What fails | Effect |
|---|---|
| The zone's topic stops arriving | the server keeps answering from the last files; the zone goes stale, never wrong |
| The header source stops | the renderer cannot prove new states and keeps the last proven one |
| The local overlay host is down | the same; give the renderer more than one host |
| Port 53 is unreachable | ordinary DNS failure; other operators of the zone still answer |

Because servers compete to answer a zone, the usual secondary transfer
between servers is not needed: each operator is fed by the plane, not by
a primary. A firewall for a bdns name server allows 53 inbound, and
outbound HTTP only to the hosts and header source it names.

A name can also answer only the web servers its owner's rule admits. For
that the renderer asks a small checker beside it whether an address
really serves the site (Section 10.7).

## 10.7 bweb

**bweb** turns a bstore bucket into a website that any operator can
serve. A web node proves every byte against the site owner's records
before it answers a browser.

![A browser reaches a TLS front; bweb reads through a verifying gateway that asks hosts and providers](figures/fig-10-bweb.svg)

*Figure 10-7. A web node. Only the front server faces the Internet.*

### Sockets

| Process | Listens | Default | Reached by |
|---|---|---|---|
| Front server (Caddy or NGINX) | TLS 443; 80 for a redirect and certificate challenges | the server's own | browsers |
| `bweb` | HTTP | `127.0.0.1:8480` (`listen`) | the front server only |
| bstore gateway, reading | S3 on loopback, or inside the `bweb` process | loopback | `bweb` only |
| `bweb check` | HTTP | loopback only (`check.listen`) | a name renderer on the same node |
| overlay-engine | 8280 | as Section 10.2 | the gateway and `bweb` |

A web node has **one** Internet-facing socket pair: 443 and 80 on the
front server. Everything behind it is loopback or a private segment.
Outbound, the node reaches overlay hosts for proofs, providers for
blobs it does not hold, and a header source.

### Topics

A site is one topic, `tm_bweb_<id>`, carrying the record that names the
site's bucket. A node asks its engine for that topic at start. Once the
record names the bucket, the node also asks for the bucket's two topics,
so the site's content arrives by the plane and is held locally. A site
moved to a new bucket changes the ask; the operator changes nothing.

Reads then come from the node's own store first. A blob it does not
hold is fetched from an advertising provider, checked against its hash,
and kept.

### What it needs from DNS

A site's name points at the nodes that serve it. The binding between a
name and a site is a record the zone owner publishes under the label
`_bweb` (a TXT record naming the site), so a node and a renderer both
learn which site a host name means from signed data. Certificates are
the front server's ordinary business: Caddy obtains one per name on
demand by ACME; with NGINX the operator's own ACME client does.

### When the network fails

| What fails | A browser gets |
|---|---|
| No host proves the key now; no provider serves its bytes; the header source does not answer | `503` with `Retry-After` |
| The gateway cannot be reached, or an entry or its content fails a check | `503`; the object is never served |
| The key is not in the site's latest version | `404`, the site's error page |
| The site or object is on the node's deny list | `451` |

The pattern to notice: a web node fails closed. A network fault under it
produces "try again", never an unproven page. The `ETag` of every answer
is the SHA-256 of the content, so it is identical on every node that
serves the site, which makes a cache or a load balancer in front of
several nodes behave.

> **Privacy and provenance.** A browser sees ordinary HTTPS. The
> operator can prove, for every byte served, which site owner published
> it and in which version. A site's topic and its bucket's are public,
> so which sites a node carries is visible on the fabric as joins.

## 10.8 The others: one row each

These five attach exactly as Section 10.2 describes: their records live
on overlay hosts, their commands speak HTTP to a facade and to hosts,
and each needs a header source, a settlement leg and a chain view. Only
what is particular to each is listed.

| Component | What it is | Network side, beyond the overlay host |
|---|---|---|
| **bfinger** | a directory: ask what an identity claims about itself and get an answer that proves itself | a reader first fetches `https://<domain>/manifest.json` from the subject's domain, which names the overlay host and the resolve address: so it needs ordinary DNS and HTTPS for that domain. One topic, `tm_finger` |
| **borg** | organizations: one chain of mined tokens per organization; membership, groups and removals as records | nothing of its own. Other components ask `ls_borg` to check a member or a group |
| **bbox** | a message box: an encrypted envelope addressed to a key, held by every host of the office | nothing of its own. Envelopes are encrypted to the recipient before they are published |
| **blogs** | logging with proof: signed, numbered batches and one mined anchor per interval | an ingest sidecar with inputs for syslog over TCP and TLS, OpenTelemetry logs over HTTP and Loki push, at the addresses given (`-syslog`, `-syslog-tls`, `-http`); a read gateway in front of a stock Loki, `127.0.0.1:3101` by default. A producer without a plane can submit to each host itself (unicast mode) |
| **bsecret** | secrets whose hosts hold only ciphertext | a reader that stays running serves verified values on `127.0.0.1:8250` (`bsecret serve`) to programs on the same machine |

A wallet is the other loopback neighbor. A component that uses an
external BRC-100 wallet reaches it over HTTP on the same machine;
bstore, for one, refuses a wallet address that is not loopback.

> **Privacy and provenance.** bbox and bsecret are the two whose
> payloads are sealed before they reach a host: the plane and the hosts
> carry ciphertext. For the rest, records are signed and public. In
> every case the signer is a key, not a named person: a key answers for
> the record, and who holds the key is not on the wire.

## 10.9 One site with overlay services deployed

![The medium reference design with overlay hosts, storage, web and names on the delivery segment](figures/fig-10-site.svg)

*Figure 10-8. The medium design of Chapter 7 with the b-stack attached.
Nothing new is on the fabric VLAN.*

The design rule is in the picture: **the fabric VLAN gains nothing.**
Proxies, listeners, retry endpoints and the manifest sender are as
Chapter 8 placed them. Every b-stack machine sits on the delivery
segment, speaks unicast only, and reaches the fabric through a listener
(inbound lanes) and a proxy (outbound publish).

| Host | Address | Runs |
|---|---|---|
| Overlay hosts | `2001:db8:0:3::50`, `::51` | engine, bridge, header daemon, every module the site serves |
| Storage node | `2001:db8:0:3::60` | storage gateway and a provider, with a bridge for the blob topics |
| Web node | `2001:db8:0:3::70` | front server, `bweb`, a reading gateway, an engine |
| Name server | `2001:db8:0:3::80` | renderer, DNS server, `bweb check` |
| Interest relay | `2001:db8:0:3::2` | relays interest from this segment toward the edge |

Two overlay hosts are the minimum for a site that others rely on: each
catches up from the other, and readers that ask two hosts cannot be
fooled by one that withholds.

### The site's topics and their groups

One unit of each kind, with the group its TopicID picks at site scope
with 4 shard bits. The table is the output of the chapter's generator
(`tools/examples-ch10/`), which calls each public repository's own
naming function.

| Unit | Topic | TopicID starts | Group |
|---|---|---|---|
| bstore bucket, records | `tm_bstore_guide_hmqzvtkwrx` | `f6c740c2` | `FF05::B:100F` |
| bstore bucket, bytes | `tm_bstoreblob_guide_hmqzvtkwrx` | `16698480` | `FF05::B:1001` |
| bweb site | `tm_bweb_415f102e…fadef124` | `a91d222b` | `FF05::B:100A` |
| bdns zone chain | `tm_bdns_abjoognnzilloqijkymliccsisgu` | `175cd8a8` | `FF05::B:1001` |
| blogs stream | `tm_log_app_qzxkvbmwtr` | `890ff0fc` | `FF05::B:1008` |
| bbox office | `tm_bbox_office_kqzjwmvxrt` | `b86388d3` | `FF05::B:100B` |
| borg hall | `tm_borg_hall_pxwqkzjmvr` | `f92f3f7a` | `FF05::B:100F` |
| bsecret crypt | `tm_bsecret_crypt_zvkqxwjmrp` | `e842de49` | `FF05::B:100E` |
| bfinger | `tm_finger` | `2952a303` | `FF05::B:1002` |

Read three things from it. The bucket's two topics landed on different
groups, so bulk and records separate at the switch. Two unrelated units
share `FF05::B:1001`, and two share `FF05::B:100F`: with 16 groups that
is expected, and a listener that joins a group for one topic receives
the other's frames and drops them by TopicID. And every name here can be
computed by anyone who knows the unit, so where a unit's records travel
is never a secret.

### Ports and flows

This is the matrix a firewall is written from. "Hosts" means overlay
hosts. Each row is unicast; no b-stack machine sends to or joins a
group.

| From | To | Transport, port | Why |
|---|---|---|---|
| a listener or edge | each bridge | TCP 9171 | the object lane: delivery records |
| a listener or edge | each bridge | TCP 9172 | the header lane |
| an edge on the same host | a header daemon's `lane` source | TCP, loopback, a port the operator names | the header lane, read by the daemon |
| each bridge | an ingress proxy | TCP 8725 (or 8728 where a proxy gives BEEF a lane of its own) | publish, one long-lived connection |
| each bridge | the interest relay or edge | UDP 8729 | topic interest; answers return on the same socket |
| the interest relay | the edge, or the next relay | UDP 8729 | interest upward |
| publishers, storage gateways, commands | a bridge's facade | TCP 9175 | `POST /submit` |
| readers, storage gateways, renderers, peer hosts | an engine | TCP 8280 | `POST /lookup`, direct submit, catch-up |
| askers of priced lookups | a module's route | TCP, as set; off by default; 8294 by convention for bstore | priced lookup classes |
| the engine, commands, renderers, a wallet | the header daemon | TCP 8090, loopback | block roots |
| the engine | the bridge | TCP 9178, loopback | block roots, when the bridge is the header source |
| the header daemon | its sources | HTTPS; a node's port | headers |
| S3 clients | the storage gateway's TLS front | TCP 443 | S3 |
| the TLS front | the storage gateway | TCP 9000, loopback | S3 |
| readers, writers, storage gateways | a provider's public URL | TCP 443 to its front; 8095 behind it | blobs, challenges, upload sessions |
| browsers | the web node's front | TCP 443, 80 | the site; redirect and certificate challenges |
| the front | `bweb` | TCP 8480, loopback | requests |
| the name renderer | `bweb check` | TCP, loopback | does this address serve the site |
| resolvers | the DNS server | UDP and TCP 53 | DNS |
| log shippers | the blogs sidecar | TCP, as set | syslog, OTLP, Loki push |
| any component that mines | a settlement leg, a chain view | HTTPS | transactions out; "is it mined" in |
| a collector | bridge 9179, relay 9600, and each component's metrics address | TCP | metrics; management segment only |

Three rules compress the table. Lanes are dialed **from** the fabric
side **to** the host. Everything a client does is HTTP to a host or a
facade. Everything else is loopback.

Written for the overlay hosts of this site, as an addition to the
listener rules of Chapter 9, *Configuration*:

```nft
# Overlay host 2001:db8:0:3::50. Listeners dial the lanes; clients use HTTP.
table inet bstack {
    set listeners { type ipv6_addr; elements = { 2001:db8:0:2::20, 2001:db8:0:2::21 } }
    set peers     { type ipv6_addr; elements = { 2001:db8:0:3::51 } }
    chain input {
        type filter hook input priority 0; policy drop;
        ct state established,related accept
        iifname "lo" accept
        meta l4proto ipv6-icmp accept
        ip6 saddr @listeners tcp dport { 9171, 9172 } accept
        ip6 saddr 2001:db8:0:3::/64 tcp dport { 8280, 9175 } accept
        ip6 saddr 2001:db8:0:4::/64 tcp dport 9175 accept
        ip6 saddr @peers tcp dport 8280 accept
        ip6 saddr 2001:db8:0:f::/64 tcp dport 9179 accept
    }
}
```

The rule set is `tools/examples-ch10/host.nft`. It was parsed with
`nft -c` on the writing host; it was not loaded on a host that carries
traffic. The engine's default listen address, `0.0.0.0`, is IPv4 only:
a site that is IPv6 inside, as this one is, sets `OVERLAY_LISTEN` to
`::` or to the host's address.

## 10.10 What breaks, and who notices

One table for the whole stack, by the network piece that fails.

| The piece that fails | Who notices first | What users see | What heals it |
|---|---|---|---|
| A listener that feeds the lanes | each bridge: its lane closes | hosts behind it fall behind | the listener redials; hosts catch up from peers |
| The proxy a bridge publishes to | the bridge: its connection ends | publishers may get `503` while the queue is full | failover to the second ingress address; unconfirmed records are sent again |
| The interest relay or the edge | bridges: no answer to interest | after the lifetime, topics stop arriving | interest is announced again at every refresh |
| One group's frames are lost on a switch port | listeners behind the port: gaps | nothing, if repair succeeds (Chapter 5) | repair; if not, host catch-up |
| The header source | every verifier on the host | new records wait; reads of proven data go on | a second source of another kind |
| A settlement leg | publishers | a change cannot be mined; reads go on | another leg; a publish is retried |
| An overlay host | its readers | answers from the other host | catch-up when it returns |
| A provider | readers of blobs only it holds | `503` for those objects | another advertiser; the hold market replaces it |

The column to watch in operation is the second. In almost every row the
component that notices is the one next to the failure, and it reports
in its own counters. Chapter 15, *Operating it*, builds the diagnosis
ladder from that.

## Summary

| Idea | What to remember |
|---|---|
| Who speaks multicast | no application. Listeners and edges join; proxies send; the b-stack is unicast behind them |
| The overlay host | engine (8280), bridge (lanes 9171 and 9172 in, facade 9175, roots 9178, metrics 9179), header daemon (8090, loopback) |
| Direction of dialing | lanes are dialed from the fabric side to the host; publishing is dialed from the host to a proxy (TCP 8725) |
| Topics | one per unit: a bucket (two), a site, a zone chain, a stream. A join on the fabric exists because an application asked |
| Interest | UDP 8729, hop by hop, relay then edge; lapses if not refreshed |
| Headers | several sources of different kinds, never one; a liar is refused, a silent source only delays |
| bstore | records topic to hosts, blob topic to providers only; bytes addressed by hash |
| bdns | proves a zone, writes files; an ordinary server answers on 53; the publisher signs DNSSEC with P-384 |
| bweb | one Internet-facing socket pair; fails closed with `503` |
| Failure | components fail closed and say "not yet"; a network fault never becomes an unproven answer |

## Review questions

1. A colleague asks which b-stack servers must be on the fabric VLAN.
   What do you answer, and why?
2. A new overlay host receives nothing. Its bridge logs that it is
   listening on 9171. Name two things outside the host to check.
3. Why does bstore use two topics for one bucket, and what does that
   let you do at a switch?
4. A host has one header source. Describe one way that source can harm
   the host, and one way it cannot.
5. A bdns name server loses its overlay host for an hour. What do
   resolvers receive during that hour?
6. A web node's provider links fail. What status does a browser get for
   an object the node never held, and for one it holds?
7. Two topics in Section 10.9 share the group `FF05::B:1001`. A
   provider wants only the bucket's bytes. What reaches its listener,
   and what reaches the provider?
8. An application stops refreshing its ask for a topic. List what
   happens next, in order, down to the fabric.
9. A publisher's submission is accepted by a facade while the proxy is
   unreachable. What happens to it?

### Answers

1. None. Only proxies, listeners, retry endpoints and the manifest
   sender are on the fabric. Every b-stack machine is unicast behind a
   listener (lanes in) and a proxy (publish out).
2. Whether a listener or edge is configured to dial that address on the
   lane port, and whether that listener holds the host's topics: by
   interest (does the edge answer the bridge on UDP 8729?) or by its own
   topic list. A firewall between the listener and port 9171 is the
   third.
3. Records are small and go to directory hosts; bytes are large and go
   only to providers. The two names hash to different groups, so bulk
   and records can be counted, queued and placed separately.
4. It can go silent or withhold new headers, which delays every proof on
   the host. It cannot make the host accept a header without the work,
   and so cannot make a false proof pass.
5. The answers of the last proven zone state, with their DNSSEC
   signatures, until those signatures expire. The zone is stale, not
   wrong.
6. `503` with `Retry-After` for the object it never held. The object it
   holds is served, as long as a host still proves the key and the
   header source answers.
7. Its listener joins the group and receives the frames of both topics.
   The listener keeps only objects whose TopicID is one it serves, so
   the provider receives the bucket's pieces only.
8. The ask lapses at the engine; the engine reloads without the topic;
   the bridge sees it gone from the engine's list and stops announcing
   it; the interest lapses at the edge after its lifetime; if no other
   consumer wants a topic in that group, the edge leaves the group.
9. The facade's own engine has already admitted it, so the publisher
   has its answer. The record is sent on the next connection to a
   proxy, a bounded number of times, then counted as failed; while the
   queue is full, new submissions are answered `503`.

## Specifications

- [BRC-148](../brc-148-shard-domain-beef-plane.md) and
  [BRC-149](../brc-149-beef-object-frame.md) (the object plane and its
  frame), [BRC-135](../brc-135-block-header-format.md) (the block header
  frame), [BRC-223](../brc-223-topic-interest.md) (topic interest)
- [Block header service interface](../brc-tbd-block-header-service.md)
  (draft)
- BRC-22 and BRC-24 (submit and lookup on an overlay host)
- The registry of topic names and lookup services:
  [bcommon `docs/registry.md`](https://github.com/lightwebinc/bcommon/blob/main/docs/registry.md)
- Each component's own documentation:
  [overlay-engine](https://github.com/lightwebinc/overlay-engine),
  [overlay-bridge](https://github.com/lightwebinc/overlay-bridge),
  [interest-relay](https://github.com/lightwebinc/interest-relay),
  [bheader](https://github.com/lightwebinc/bheader),
  [bstore](https://github.com/lightwebinc/bstore),
  [bdns](https://github.com/lightwebinc/bdns),
  [bweb](https://github.com/lightwebinc/bweb),
  [bfinger](https://github.com/lightwebinc/bfinger),
  [borg](https://github.com/lightwebinc/borg),
  [bbox](https://github.com/lightwebinc/bbox),
  [blogs](https://github.com/lightwebinc/blogs),
  [bsecret](https://github.com/lightwebinc/bsecret)
- RFC 1035 (DNS master files), RFC 6605 (ECDSA for DNSSEC), RFC 8555
  (ACME)
