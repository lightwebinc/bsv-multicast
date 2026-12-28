# Appendix C: Glossary

> **Status:** draft.

One definition for each term the guide uses, with the chapter that
defines it. Where a chapter and a specification differ, the
specification's meaning is given. A word with two meanings has two
entries, told apart in parentheses.


## A

| Term | Meaning | Defined in |
|---|---|---|
| **Access network** | a network that connects homes and offices and buys transit | 11 |
| **ACK (interest)** | message `0x52`, the answer to an ANNOUNCE or DIGEST | 6 |
| **ACK (repair)** | the 16-byte answer `0x12` that says a repair copy was sent. Not the interest ACK | 5 |
| **ADVERT** | the 56-byte beacon `0x20` by which a retry endpoint announces itself | 5 |
| **AMT** | Automatic Multicast Tunneling (RFC 7450): a receiver with no multicast path asks a relay at the edge of a multicast network for groups, and takes them inside UDP | 11 |
| **AMT gateway** | the receiving end of an AMT tunnel, on a host or a site router | 11 |
| **AMT relay** | the sending end of an AMT tunnel, at the edge of an island | 11 |
| **Anchor transaction frame** | a frame (`0x06`) for the first transaction of a chain that others build on; sent to every receiver on the block group and never fragmented | 4 |
| **ANNOUNCE** | message `0x50`; records that add, refresh or withdraw topics | 6 |
| **Announcer** | a program that wants topics and sends interest upward | 6 |
| **Any-source join, `(*,G)`** | a join that asks for a group from whoever sends to it | 8 |
| **Any-source multicast** | multicast in which a receiver joins a group and takes traffic from every sender to it. Not used between domains | 11 |
| **Anycast** | one unicast address announced from several places; routing delivers each packet to the nearest | 11 |
| **Attack surface** | every place where someone outside a party's control can send it something or observe it | 14 |
| **Autonomous system (AS)** | a network under one operator with its own routing policy | 11 |

## B

| Term | Meaning | Defined in |
|---|---|---|
| **BEEF** | a transaction packaged with the Merkle paths that prove its ancestors were mined | 1 |
| **BEEF object** | a transaction packaged with the proof data needed to check it against block headers | 5 |
| **Blob topic** | the topic that carries a bucket's stored pieces, `tm_bstoreblob_<bucket>` | 10 |
| **Block frame** | a frame (`0x04`) that carries a block's header, counts, subtree roots and coinbase to every receiver, on group index `0xFFFE` | 4 |
| **Block header** | the 80-byte summary of a block; the footing of every Merkle proof | 4 |
| **Block header frame** | a frame (`0x07`) holding one 80-byte block header, for consumers that need nothing more | 4 |
| **Bonding (link aggregation)** | several links used as one; each flow rides one member | 7 |
| **Border policy** | what a network accepts and announces at its edges, for unicast routes and multicast | 11 |
| **Bounded** | of an attack: it works only up to a limit the defender sets | 14 |
| **Bundle** | one datagram (`0x08`, 66-byte header) that packs many small transactions of one shard group; unpacked at the edge and never fragmented | 4 |

## C

| Term | Meaning | Defined in |
|---|---|---|
| **Capture** | a recording of packets taken from an interface | 15 |
| **Catch-up** | how an overlay host fills what it missed, from a peer host over HTTP, never from the plane | 10 |
| **Chain view** | a service or node that answers whether a transaction is mined, and where | 10 |
| **Closure** | an object as stored: its blobs, each named by its hash, under one root hash | 10 |
| **CNI** | Container Network Interface: the plugin that builds a Kubernetes cluster's pod network | 12 |
| **Content network** | a network that holds services and peers widely, buying little or no transit | 11 |
| **ContentID** | SHA-256 applied twice to a frame's payload; the object's identity on the plane | 5 |
| **Critical bit** | bit 7 of an extension type; an unknown critical extension refuses its records | 6 |
| **Crossing** | a way to get traffic from one island to another, or to a consumer, over the unicast Internet | 11 |

## D

| Term | Meaning | Defined in |
|---|---|---|
| **DaemonSet** | a Kubernetes workload that runs one pod on every selected node | 12 |
| **Decision tree** | a figure that leads from a symptom through yes or no questions to one resource | 15 |
| **DeliverCount** | how many of a record's leading topics an edge may match on | 5 |
| **Delivered scope** | the groups of a plane that one path delivers | 6 |
| **Delivery address** | where the objects of a topic should arrive; meaningful to the next hop only | 6 |
| **Delivery edge** | a listener that joins a plane's groups for subscribers and applies their elections | 5 |
| **Delivery listener** | a listener that joins no group and takes frames over unicast from a receiving listener | 12 |
| **Delivery record** | matched TopicID, length and payload, written by an edge to a subscriber's stream | 5 |
| **DIGEST** | message `0x51`; a count and XOR digest of a set of topics | 6 |
| **Distributing relay** | an interest relay that also hands objects on to hosts behind it | 10 |
| **Domain** | the top four bits of the group index; names the plane | 5 |

## E

| Term | Meaning | Defined in |
|---|---|---|
| **Edge** | a listener that delivers to consumers the topics each asked for | 1 |
| **Egress cost** | what a cloud bills for bytes that leave a zone, a region or the provider | 12 |
| **Egress group** | a group a listener re-sends into, for a domain behind it | 8 |
| **Egress queue** | where a switch holds a frame copy waiting to leave a port | 7 |
| **Election** | a subscriber's standing choice of topics and encodings | 5 |
| **Errors** | the third check of the method: a resource reported a fault | 15 |
| **ESP** | the IPsec Encapsulating Security Payload (RFC 4303); in tunnel mode, an encrypted tunnel | 11 |
| **Exchange point** | a shared switch fabric where many networks meet to peer | 11 |
| **Extended Format** | a transaction payload that carries, for each input, the output it spends; marked by `00 00 00 00 00 EF` at payload bytes 4 to 9 | 3 |

## F

| Term | Meaning | Defined in |
|---|---|---|
| **Fabric VLAN** | the VLAN that carries the multicast frames and repair, and nothing else | 7 |
| **Failure domain** | the set of things that stop together when one thing fails | 7, 8 |
| **First-hop router** | the router attached to a source's segment | 8 |
| **Flow** | every frame from one sender, to one group, in one subtree; named by a HashKey and numbered by SeqNum | 3 |
| **Fragment** | a frame (`0x03`, 104-byte header) holding one piece of a payload too large for one packet | 3 |
| **Frame** | a fixed header and a payload, sent as one UDP datagram to an IPv6 multicast group | 3 |
| **Frame version** | byte 6 of every frame; it selects the layout of everything after it | 3 |
| **Front server** | the stock web server that ends TLS before a web node; the only part that faces the Internet | 10 |

## G

| Term | Meaning | Defined in |
|---|---|---|
| **Gap** | a missing sequence number in a flow | 5 |
| **Geneve** | Generic Network Virtualization Encapsulation (RFC 8926): an overlay that wraps Ethernet frames in UDP, with options | 12 |
| **GRE** | Generic Routing Encapsulation (RFC 2784, RFC 7676): a plain tunnel | 11 |
| **Group ID** | bytes 12 and 13 of a group address; `0x000B` | 2 |

## H

| Term | Meaning | Defined in |
|---|---|---|
| **HashKey** | the 64-bit name of a flow: a hash over the sender's address, the group index and the subtree ID, written by the ingress proxy | 3 |
| **Header daemon** | the local program that checks block headers from several sources and serves block roots on loopback | 10 |
| **Header lane** | a stream of bare 80-byte block headers from an edge to a host | 10 |
| **Header source** | anything that proposes block headers to a station; it is checked, never trusted. A station's own checked view of the chain's headers, by height, is what every proof is tested against | 10 |
| **Header tip** | the newest block header a station holds. Its age says whether the header sources are alive | 15 |
| **Held** | a receiver keeps soft state for a topic for one sender | 6 |
| **Hop limit** | the IPv6 field a router decrements; a frame sent with 1 never crosses a router | 9 |
| **Host networking** | a pod using its node's network stack and interfaces instead of the pod network | 12 |

## I

| Term | Meaning | Defined in |
|---|---|---|
| **In the clear** | readable by anyone on the path | 13 |
| **Index** | bytes 14 and 15 of a group address: plane and shard | 2 |
| **Inner packet** | the packet a tunnel carries, as the island's routers see it | 11 |
| **Inside segment** | an interface or overlay a tenant makes in a cloud so that group traffic and MLD reports can pass | 12 |
| **Interest** | a TopicID with a lifetime, held as soft state by the next hop up | 6 |
| **Interest key** | the key a sender signs with in signed mode | 6 |
| **Inventory** | the written list of every resource on a path, filled in for utilization, saturation and errors | 15 |
| **Island** | a set of routers under one operator that forward this system's groups natively | 11 |

## L

| Term | Meaning | Defined in |
|---|---|---|
| **Label** | a topic name in a record beyond the deliverable ones; seen by receivers, never matched | 5 |
| **Landing pattern** | one listener per node takes the trees and hands frames to ordinary pods by unicast | 12 |
| **Lane** | one TCP stream carrying one class of object in one grammar | 2 |
| **Lapse** | the end of an interest that was not refreshed within its lifetime | 6 |
| **Last-hop router** | the router attached to a receiver's segment; it speaks MLD to hosts | 8 |
| **Legacy frame** | the older transaction frame (version `0x01`, 44-byte header) with no flow fields | 3 |
| **Lifetime** | the seconds for which a receiver holds a topic without a refresh | 6 |
| **Listener** | a host that joins groups, checks sequence numbers and asks for what is missing | 1 |
| **Load balancer (layer 4)** | a service that spreads flows over several servers by addresses and ports | 12 |
| **Lookup service** | a named question an overlay host answers with proofs, `ls_<name>` | 10 |

## M

| Term | Meaning | Defined in |
|---|---|---|
| **MBone** | the experimental multicast network of the 1990s, built from tunnels between research sites | 11 |
| **Merkle path** | the sibling hashes from a transaction ID up to the Merkle root in a block header: the short proof that a transaction was mined | 5 |
| **MISS** | the 16-byte answer `0x11` that says the frame is not in this cache | 5 |
| **MLD** | Multicast Listener Discovery: how an IPv6 host tells its segment which groups it wants; version 2 can name sources | 7 |
| **MLD querier** | the device that periodically asks hosts to report their groups | 7 |
| **MLD snooping** | a switch reading MLD reports to send each group only to ports that asked | 7 |
| **Module** | an application's rules loaded into the overlay engine: what it admits to a topic and what it answers | 10 |
| **Multicast peering segment** | a segment of an exchange point that forwards IPv6 multicast between members | 11 |
| **Multicast table** | a switch's or router's list of groups (and sources) with their member ports | 7 |

## N

| Term | Meaning | Defined in |
|---|---|---|
| **NACK** | the 64-byte repair request `0x10`, naming a flow and a sequence number: a request to send a missing frame again | 1, 5 |
| **Network access list** | a stateless cloud filter: each direction needs its own rule | 12 |
| **Network magic** | `0xE3E1F3E8`, the first four bytes of every frame and control message | 3 |
| **Network service group** | a group index taken from the top of the 16-bit index space for traffic every receiver needs: blocks, headers, subtrees, manifests, beacons | 4 |
| **Numbering plan** | the written allocation of prefixes, source addresses, scope, group ID, shard bits and group ranges for a site | 8 |

## O

| Term | Meaning | Defined in |
|---|---|---|
| **Object** | one unit the system moves whole | 1 |
| **Object lane** | a stream of delivery records from an edge to a host | 10 |
| **Object plane** | the plane, domain `0x1`, that carries BEEF objects sorted by topic | 5 |
| **Observer** | a party that sees traffic: a switch or router on the path, a network that carries a tunnel, a hop that hears interest | 13 |
| **Open** | of a threat: nothing built prevents it, or the specification lists the question as open | 14 |
| **Outer header** | the unicast header a tunnel puts in front of the inner packet | 11 |
| **Overlay (encapsulation)** | a network built by wrapping packets in other packets between tunnel ends | 12 |
| **Overlay bridge** | the program that connects an overlay host to the plane: lanes in, publishing and interest out | 10 |
| **Overlay engine** | the program that verifies, stores and answers for application topics | 10 |
| **Overlay host** | a machine that runs the overlay engine, usually with a bridge and a header daemon: it stores records and answers lookup questions, and can withhold but never forge | 10 |

## P

| Term | Meaning | Defined in |
|---|---|---|
| **Page** | an alarm that wakes a person, sent only when someone must act now and can | 15 |
| **Peering** | two networks exchanging traffic for each other's customers only | 11 |
| **PIM** | Protocol Independent Multicast: how routers build multicast trees between segments | 8 |
| **Plane** | a range of group indexes with its own shard key and width | 2, 5 |
| **Pod network** | the unicast network a Kubernetes cluster gives its pods | 12 |
| **Principal** | whoever a limit belongs to at a receiver | 6 |
| **Privacy** | what a party in between cannot read | 13 |
| **Provable** | checkable by anyone from block headers alone, with no server asked | 13 |
| **Provenance** | what can be proven about a thing: what it is and where it came from | 13 |
| **Provider** | a bstore station that keeps blobs, advertises them on chain and serves them over HTTPS | 10 |
| **Proxied (NACK flag)** | marks a request a cache sends upstream on behalf of receivers below it | 5 |
| **Proxy** | the ingress that numbers each frame and sends it to its group | 1 |
| **Pseudonym** | a key that answers for an action without naming a person | 13 |
| **Publish point** | where a relay accepts objects to send upward to the plane | 10 |

## R

| Term | Meaning | Defined in |
|---|---|---|
| **Reassembly** | putting the fragments of one payload back together, keyed by the ID at offset 8 | 3 |
| **Receive-side scaling** | a NIC spreading packets across receive queues by a hash of addresses and ports | 7 |
| **Records topic** | the topic that carries a bucket's entries, `tm_bstore_<bucket>` | 10 |
| **Refused** | of an attack: a check fails, and the traffic is dropped and counted | 14 |
| **Region** | a group of cloud zones close together | 12 |
| **Regional provider** | a network that peers where it can and buys transit for the rest | 11 |
| **Relay** | a hop that holds the union of interest below it and announces it upward | 6 |
| **Renderer** | the bdns command that reads proven records and writes zone files for a stock name server | 10 |
| **Rendezvous point** | the meeting router any-source multicast needs; not used with source-specific joins | 8 |
| **Replay (attack)** | sending a valid frame a second time (Chapter 14 calls it a frame shown again) | 14 |
| **Replay (interest)** | a sender says its whole wanted set again, then closes with a DIGEST | 6 |
| **Result** | the outcome of a whole message, in an ACK | 6 |
| **RESYNC** | message `0x53`; a poke that asks a sender to send a DIGEST now | 6 |
| **Retry endpoint** | a station that joins the groups like any receiver, keeps recent frames and answers NACKs (`retry-endpoint`); "the cache" for short | 1, 5, 8 |
| **Reverse path rule** | a router accepts a source's frames only on the interface its unicast route to that source uses | 8 |
| **Rogue source** | a host that sends to a group it has no business sending to | 14 |

## S

| Term | Meaning | Defined in |
|---|---|---|
| **Saturation** | work waiting or dropped for lack of room | 7, 15 |
| **Scope** | how far a multicast group reaches: link, site, organization, global | 2 |
| **Scope boundary** | a router interface setting that keeps groups of a scope from crossing it | 8, 11 |
| **ScopeGen** | a check value over the delivered scope; changes when the scope does | 6 |
| **Second interface** | an extra pod interface attached directly to a node's network, beside the pod network | 12 |
| **Security group** | a stateful cloud filter attached to an interface: answers to allowed flows pass | 12 |
| **Sender** | whoever submits an object to a proxy | 1 |
| **SenderID** | a nonzero 64-bit value naming one sender at its source address | 6 |
| **SeqNum** | a frame's number within its flow, counting from 1; a jump is a gap | 3 |
| **Set digest** | the XOR of the TopicIDs of a set | 6 |
| **Settlement leg** | the path by which a component gets a transaction mined | 10 |
| **Settlement-free peering** | peering in which neither side pays the other | 11 |
| **Shard** | one multicast group of a plane | 1, 2 |
| **Shard manifest** | a control message (`0x40`) by which the network states its groups, sources and shard bits, and announces a change before it happens | 4 |
| **`shard_bits`** | how many top bits of the shard key pick the group | 2 |
| **Shared (anycast) address** | one unicast address held by several proxies, for the submit side only | 8 |
| **Shared submit address** | the anycast address senders use to reach the nearest ingress proxy | 11 |
| **Signal** | one of the few counters per plane that say whether it works or is failing | 15 |
| **Signed mode** | wire version 1, in which every ANNOUNCE and DIGEST carries a signature | 6 |
| **Silence** | a group on which no frame arrives. No gap is counted, so it needs its own alarm | 15 |
| **Soft state** | state that ends by itself unless refreshed | 6 |
| **Source and destination check** | a cloud setting that drops packets an instance forwards for other addresses | 12 |
| **Source filtering** | dropping packets whose source address does not belong to the port they came from (BCP 38, BCP 84) | 11 |
| **Source list** | the source addresses a receiver joins a group for | 8 |
| **Source-specific join, `(S,G)`** | a join that asks for a group from one named source | 2, 8 |
| **Source-specific range** | the group range a router treats as source-specific; here `FF0X::B` must be added to it | 8, 9 |
| **Stamping** | the ingress proxy writing HashKey and SeqNum into a frame; a sender leaves both at zero | 3 |
| **Station** | any host that takes part above the underlay: a proxy, a listener, a retry endpoint, an edge, an overlay host | 3 |
| **Status** | the outcome of one record | 6 |
| **Storage gateway** | the bstore part that speaks S3 to clients and proves what it reads | 10 |
| **Submission record** | the envelope a publisher sends: tag, topic names, object length, object | 5 |
| **Submit facade** | the bridge's HTTP entry: one submit that reaches the plane and the local engine | 10 |
| **Subtree** | a Merkle tree over an ordered list of transaction IDs; a block names its transactions through subtrees | 4 |
| **Subtree data frame** | a frame (`0x05`) carrying a subtree's list of transaction IDs; always fragmented | 4 |
| **Subtree group announcement** | a control message (`0x30`) stating which subtrees belong to which group of interest | 4 |
| **Subtree ID** | the 32-byte batch name a sender puts in a transaction frame; zeros when unset | 3 |
| **Successor** | the section of a shard manifest that announces the layout to come and when it takes effect | 4 |

## T

| Term | Meaning | Defined in |
|---|---|---|
| **Terminus** | the delivery edge at which interest ends | 6 |
| **THROTTLED** | the 16-byte answer `0x13` that asks the listener to wait and ask the same endpoint again | 5 |
| **Ticket** | an alarm read in working hours | 15 |
| **Tier (Internet)** | a network's place in the Internet's business relationships: who it pays for transit, and who pays it | 11 |
| **Tier (repair)** | a retry endpoint's rank; a listener tries the lowest number first | 5, 8 |
| **Token (interest)** | a value a receiver issues and a sender echoes, showing the sender can receive at its address | 6 |
| **Topic** | a named stream of objects that an application community publishes to; hashed to a TopicID | 1, 2, 5 |
| **Topic interest** | the messages by which a consumer tells its edge which topics it wants | 1, 6 |
| **Topic on demand (ask)** | a topic a host starts to carry because a local application asked, for a lifetime | 10 |
| **TopicID** | SHA-256 of a topic's name, 32 bytes; the object plane's shard key | 2, 5 |
| **Traffic analysis** | learning from the sizes and timing of traffic one cannot read | 13, 14 |
| **Transaction frame** | the frame (`0x02`, 92-byte header) that carries one transaction to its shard group | 3 |
| **Transit** | one network carrying another's traffic to and from the whole Internet, for pay | 11 |
| **Transit-free backbone** | a network that reaches the whole Internet by peering alone | 11 |
| **Tunnel** | a link made of unicast: each packet is wrapped in an outer header addressed to the far end | 11 |

## U

| Term | Meaning | Defined in |
|---|---|---|
| **Underlay** | the network that carries an overlay's or a tunnel's outer packets | 1, 12 |
| **Unit topic** | a topic for one bucket, site, zone or stream; never one for a whole application | 10 |
| **Unrecovered** | the final state of a gap that no reachable cache could fill; counted and reported | 5 |
| **Upstream** | the next hop toward the terminus | 6 |
| **USE method** | for every resource on a path, check utilization, saturation and errors; saturation and errors first | 15 |
| **Utilization** | how busy a resource is | 7, 15 |

## V

| Term | Meaning | Defined in |
|---|---|---|
| **Verification ladder** | the bottom-up order of checks: link, host join, switch, router tree, frames, daemon | 9 |
| **Virtual private cloud** | a tenant's software-built network inside a cloud provider | 12 |
| **VXLAN** | Virtual Extensible LAN (RFC 7348): an overlay that wraps Ethernet frames in UDP | 12 |

## W

| Term | Meaning | Defined in |
|---|---|---|
| **Web node** | a machine that serves a site from proven records behind a front server | 10 |

## Z

| Term | Meaning | Defined in |
|---|---|---|
| **Zone** | one or more cloud data centers with their own power and network | 12 |
