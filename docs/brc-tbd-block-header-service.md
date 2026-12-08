# BRC draft: Block Header Service Interface

Jeff Harris (jeff@lightweb.net)

> **Status:** draft, not yet proposed. No BRC number is assigned; the file
> takes its number when the draft is proposed to
> [bsv-blockchain/BRCs](https://github.com/bsv-blockchain/BRCs).

## Abstract

This BRC defines a small HTTP interface by which a program asks a block
header service the one question simplified payment verification depends
on: which Merkle root does the block at this height commit to. Five
read-only routes answer the tip of the best chain, the root at a height, a
header by height and a header by hash, and push each new tip as it is
learned, with the blocks a reorganization removed. The interface keeps two
answers apart that verifiers must never confuse: "the chain has no such
header" and "this service cannot say". It carries no account, key, token or
other identifier of the caller, so the same interface serves a daemon on a
person's own machine, a service beside an overlay host, and a public
endpoint.

## Copyright

This BRC is licensed under the Apache License 2.0.

## Motivation

A transaction proven by a Merkle path
([BRC-74](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0074.md))
is only as trustworthy as the block header the path is checked against.
[BRC-67](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0067.md)
states the rule and leaves the source of headers to the implementation, and
every verifier of
[BRC-62](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0062.md)
data needs one: a wallet, an overlay host, a storage provider, a web node, a
name server. Today each takes its headers through whichever service its
authors met first, with a client written for that service's routes, its
envelope and its meaning of "not found".

Three costs follow.

- **A host runs several header clients.** Programs on one machine each poll
  a different service for the same 80 bytes, and can disagree about the
  chain for as long as their sources do.
- **Outage reads as forgery.** A service that answers 404, an empty body or
  a zero height while it is starting, behind or broken makes a good proof
  fail. A verifier that cannot tell "no such header" from "cannot say"
  either rejects good proofs during an outage or accepts unproven ones.
- **The caller is identified.** A header lookup needs nothing of the caller,
  yet the common services ask for an API key. A key is an identifier, and
  the heights a verifier asks about say which transactions it cares for.

The interface below is the smallest that removes all three. It is small
enough that a header daemon, a bridge that already receives headers from a
multicast lane
([BRC-135](brc-135-block-header-format.md)), and a full node can each serve
it, and a client of it is a few dozen lines. A wallet's own header calls
([BRC-100](https://github.com/bsv-blockchain/BRCs/blob/master/wallet/0100.md)
`getHeight` and `getHeaderForHeight`) ask the same question one level up; a
wallet answers them from a service like this one.

## Specification

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are to be read as in
[RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

### Terms

| Term | Meaning |
|---|---|
| service | the program that holds headers and answers the routes |
| client | a program that asks |
| best chain | the valid chain of headers with the most cumulative work the service holds |
| tip | the last header of the best chain |
| ready | the service can say what the best chain is |

### Transport

| Property | Value |
|---|---|
| Protocol | HTTP/1.1 or later |
| Methods | `GET` for every route; `OPTIONS` when cross-origin requests are allowed |
| Base | a base URL; the routes below are appended to it |
| Bodies | JSON, `Content-Type: application/json`, except the event stream |
| Listening | a Unix domain socket or a loopback address by default; any other address is the operator's deliberate setting |

A service MUST NOT require an API key, token, cookie, client certificate or
any other credential or identifier of the caller for these routes, and MUST
NOT answer differently by who asks. Nothing in an answer is private: every
header is public data. An operator who must limit use does so in front of
the service, by address or by rate.

A service MAY send `Access-Control-Allow-Origin` so that a wallet in a
browser can call it.

### Encodings

| Value | Form |
|---|---|
| height | a decimal integer, 0 to 4294967295; the genesis header is height 0 |
| hash, Merkle root | 64 lower-case hexadecimal characters in display order (the byte-reversed double SHA-256, as a block explorer shows it) |
| header | 160 hexadecimal characters: the 80 bytes of the header as serialized on the network |

A client compares a root as a string in this form, or as bytes after
decoding both sides the same way. A service MUST NOT answer a hash or root
in any other byte order under these field names.

### Status codes

| Status | Meaning | Client |
|---|---|---|
| `200` | the answer | uses it |
| `400` | the request is malformed (a height that is not a number, a hash that is not 64 hexadecimal characters) | does not retry |
| `404` | the best chain has no such header: the height is above the tip, or no header of the best chain has that hash | the proof cannot be checked yet, or is not of this chain |
| `503` | the service cannot say: it is not ready, or it failed. It SHOULD send `Retry-After` | retries; MUST NOT read it as `404` |

The distinction between `404` and `503` is the heart of this interface.

- A service that is not ready MUST answer `503` on every route below
  except the event stream, and MUST NOT answer `404`, a height of zero or
  an empty body in its place.
- A service MUST decide "not found" only from a chain it can read. If its
  storage fails between accepting a request and reading the header, the
  answer is `503`.
- A client MUST treat `404` as "false, and not an error" and every other
  failure (`503`, another status, a timeout, a body that does not parse)
  as an error that says nothing about the proof.

### Routes

| Route | `200` | `404` |
|---|---|---|
| `GET /v1/tip` | `{"hash", "height", "known"}` | never |
| `GET /v1/root/{height}` | `{"height", "merkleRoot", "known"}` | `{"height"}` |
| `GET /v1/header/height/{height}` | `{"hash", "height", "merkleRoot", "header", "known"}` | `{"height"}` |
| `GET /v1/header/{hash}` | `{"hash", "height", "merkleRoot", "header", "known"}` | `{"hash"}` |
| `GET /v1/tip/stream` | server-sent events | never |

Fields:

| Field | Type | Meaning |
|---|---|---|
| `hash` | string | the header's hash |
| `height` | number | the header's height on the best chain |
| `merkleRoot` | string | the Merkle root the header commits to |
| `header` | string | the header's 80 bytes |
| `known` | boolean | `true` when the service received this header and checked it itself; `false` when it answers from a record it was given and did not check |

A client MUST ignore fields it does not know. A service MAY add fields and
MUST NOT change the meaning of these.

#### `GET /v1/tip`

The tip of the best chain.

```json
{"hash": "000000000000000001a2c9b5e1d2f3...", "height": 978958, "known": true}
```

#### `GET /v1/root/{height}`

The Merkle root at a height of the best chain. This is the route a Merkle
path is checked against, and the only one a minimal client needs.

```json
{"height": 900000, "merkleRoot": "62272ce3662923219acd98587fdb5c0b01557597036d8635207bda8a3fa72a7e", "known": true}
```

#### `GET /v1/header/height/{height}` and `GET /v1/header/{hash}`

One header of the best chain, by its height or by its hash, with its 80
bytes so that a client can check the work itself.

A header on a branch, one the service holds that is not on the best chain,
is not found (`404`): nothing is to be verified against it.

#### `GET /v1/tip/stream`

Each new tip as the service learns of it, as server-sent events
(`Content-Type: text/event-stream`).

| Rule | |
|---|---|
| First event | the current tip, when the service is ready as the stream opens |
| Each event | one `data:` line holding one JSON object, then a blank line |
| Event object | `{"hash", "height", "known"}` as `/v1/tip` answers it |
| Reorganization | when the new tip's chain removed headers from the best chain, the object also carries `ancestor` and `removed` |
| `ancestor` | number: the height of the last header both chains share |
| `removed` | array of strings: the hashes that left the best chain, lowest height first |
| Idle | the service SHOULD send a comment line (`: keepalive`) at least every 30 seconds, so that an intermediary does not close the stream |
| Not ready | the stream opens and carries nothing until the service is ready |
| Limit | a service MAY bound the streams it serves at once; one more is answered `503` with `Retry-After` |
| Slow listener | a service MAY drop events for a listener that falls behind, oldest first, and MUST NOT drop the newest |

```text
data: {"hash":"00000000000000000b1c...","height":978959,"known":true}

data: {"hash":"00000000000000000f3a...","height":978959,"known":true,"ancestor":978958,"removed":["00000000000000000b1c..."]}

: keepalive
```

An event is a notice, not an answer. A client that acts on a new tip asks
for what it needs (`/v1/tip`, `/v1/root/{height}`) after the event, and
takes the answer to that request as the state of the chain.

### Service requirements

1. **It checks what it serves.** A service MUST NOT place a header on its
   best chain unless the header's hash meets the target its `bits` field
   encodes, that target is the one the network's difficulty rule requires at
   that height, and its previous-hash field names the header below it. A
   service that starts from a checkpoint states the checkpoint; the rule
   applies above it.
2. **It follows the most work.** The best chain is the valid chain with the
   most cumulative work, not the longest and not the first seen.
3. **It says when it does not know.** A service is ready only when it can
   answer for the best chain: a service that syncs from a checkpoint is not
   ready until its chain has passed it.
4. **It says what it did not check.** A header answered from a record the
   service was given and did not check carries `known: false`. A service
   that checks every header always answers `true`.
5. **It keeps no record of callers** beyond what its operator's ordinary
   logs hold, and needs none to answer.

Where a service takes its headers from (a multicast lane, peers, another
service, a node) is outside this interface. A service SHOULD take them from
more than one source and count, per source, the headers it refused.

### Client requirements

1. **A root is compared, never assumed.** The client asks for the root at
   the height the Merkle path names and compares all 32 bytes.
2. **`known: false` is not proof.** A client that needs a checked header
   treats an answer with `known` false or absent as it treats `404`, unless
   it checks the header itself (below).
3. **A service the client does not run is checked.** When the service is
   not on the client's own host or under the same operator, the client
   SHOULD fetch the header (`/v1/header/height/{height}`), hash its 80
   bytes, and require that the hash meets the target in its `bits` and that
   the target is at or below a floor the client sets for the network. A lie
   then costs a mined block, not an edited response.
4. **The stream is not trusted to be the chain standing still.** A client
   that follows the stream also asks for the tip at an interval, and opens
   the stream again when it ends.
5. **A reorganization empties what was kept.** A client that keeps roots it
   was answered drops them when an event carries `ancestor`, when the tip's
   height goes back, or when another hash is named at a height already
   named.

### Discovery

There is none in this interface. A program is told its service's base URL
by its operator. A service on a host SHOULD listen at
`http://127.0.0.1:8090` unless its operator says otherwise, so that the
programs of one host can be given one value. A program SHOULD prefer the
service on its own host over a remote one.

### Other header interfaces beside this one

A service MAY also answer the routes other header software defines (the
wallet toolbox's chain tracker routes, for example) from the same chain, so
that an existing client moves by changing a URL. Those routes are defined
by their authors and are not part of this BRC. A service that does so MUST
keep the `404` and `503` rule above on them as far as their format allows.

## Privacy considerations

A header service learns, from each request, a height or a block hash the
caller cares about, and from the pattern of requests, roughly which
transactions a verifier is checking. This interface gives the service
nothing else: no account and no key. The remaining exposure is removed by
running the service where the client is, which is why the default is the
local host and why the interface is kept small enough to run everywhere. A
client that must use a remote service can fetch headers in ranges it does
not need exactly, or keep its own chain from the stream and the header
routes, and ask nothing per proof.

## Security considerations

- **The service is the root of trust** for every proof checked against it.
  A program's choice of service is a security decision, and a deployment
  SHOULD make it once for the host, not once per program.
- **A network path can lie as well as a service.** A remote service is
  reached over TLS, and a client applies requirement 3.
- **Proxies.** A client SHOULD NOT send header requests through a proxy
  taken from its environment: whoever sets that variable would answer for
  the chain.
- **Resource use.** Every route is a bounded read. The stream is the only
  held resource, and the service bounds it.

## Implementations

| Implementation | Role |
|---|---|
| [overlay-bridge](https://github.com/lightwebinc/overlay-bridge) | serves `/v1/tip`, `/v1/root/{height}` and `/v1/header/{hash}` from the headers it receives on the BRC-135 lane |
| [bcommon](https://github.com/lightwebinc/bcommon) `headers` | a client: root at a height, the tip, and a follower of the stream that drops kept roots on a reorganization |
| [bheader](https://github.com/lightwebinc/bheader) | a header daemon (`bheaderd`) that serves every route here from more than one source, with the checks of the service requirements; beside them it answers the chaintracks routes a BRC-100 wallet's chain tracker calls, from the same chain |

## References

- [BRC-9](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0009.md) and
  [BRC-67](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0067.md): Simplified Payment Verification
- [BRC-62](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0062.md): Background Evaluation Extended Format (BEEF) Transactions
- [BRC-74](https://github.com/bsv-blockchain/BRCs/blob/master/transactions/0074.md): BSV Unified Merkle Path (BUMP) Format
- [BRC-100](https://github.com/bsv-blockchain/BRCs/blob/master/wallet/0100.md): wallet interface (`getHeight`, `getHeaderForHeight`)
- [BRC-135](brc-135-block-header-format.md): Multicast Block Header Frame Format
- [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119): key words for requirement levels
- [Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html), WHATWG HTML
