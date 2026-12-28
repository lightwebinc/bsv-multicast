# Chapter 15: Operating it

> **Status:** draft.

## In this chapter

After this chapter you will be able to:

- apply one method, utilization, saturation and errors per resource, to
  every question about capacity or a fault
- name the counters each role exposes and say what each is for
- pick a few signals per plane that tell you the plane is healthy
- decide what should wake a person and what should open a ticket
- walk a decision tree from a symptom to a cause for two common
  symptoms
- capture frames on a wire and filter them by magic, frame version and
  group
- change one thing at a time and keep the evidence
- say what bounds each part of the network, so you know what to add
  when it fills

This chapter gives no rates, sizes or thresholds. Those belong to your
plant and your measurements. It gives the method and the names.

## 15.1 One method: utilization, saturation, errors

Chapter 7, *Physical design*, introduced the method for a LAN. It is
the method for everything else too. For **every resource on the path**, ask
three questions.

| Check | Question |
|---|---|
| **Utilization** | how busy is it, against what it can do? |
| **Saturation** | is work waiting, or being dropped for lack of room? |
| **Errors** | did it report a fault? |

Three rules make it work.

1. **Saturation and errors first.** A resource can drop while its
   average utilization looks low, because this traffic arrives in
   bursts: a block or a large object leaves the sender as many
   fragments back to back.
2. **Every resource, not the one you suspect.** Write the list down and
   fill every row, before, during and after. The row you did not expect
   is the finding.
3. **When nothing is saturated and nothing reports errors, the limit is
   waiting, not work.** Something is serial or slow: one core, one
   lock, one connection, a round trip. Look at where time is spent
   waiting, not at what is busy.

### The inventory

Chapter 7 lists the eight resources a frame crosses in a LAN. A whole
deployment adds more. This is the full list to fill in.

| Resource | Saturates when | Where to read it |
|---|---|---|
| Proxy worker and send buffer | submissions arrive faster than workers stamp and send | `bsp_packets_dropped_total`, `bsp_egress_errors_total` |
| Sender NIC transmit queue | the host offers more than the link carries | transmit queue drops on the host |
| Switch ingress buffer | rarely first | ingress discards |
| Switch multicast table | more groups, or source and group pairs, than it holds | table occupancy; groups that flood |
| Switch egress queue | a burst to one port exceeds its multicast queue | egress queue drops **on that port** |
| Receiver NIC queue | one flow outruns the one core that serves its queue | `ethtool -S` per-queue drops |
| Kernel backlog | a core cannot drain its queue | `/proc/net/softnet_stat`, second column |
| Socket receive buffer | the worker reads slower than frames arrive | `Udp6RcvbufErrors`, `Udp6InErrors` |
| Listener worker and reassembly | too many open reassemblies, or downstream delivery is slow | `bsl_frames_dropped_total`, `bsl_reassembly_abandoned_total`, `bsl_lane_drops_total` |
| Retry endpoint | requests exceed its limits, or the object has aged out | `bre_rate_limit_drops_total`, `bre_cache_misses_total`, `bre_cache_size` |
| Interest relay | senders or topics beyond what it holds; a slow upstream | `bir_topics_unserved`, `bir_upstream_in_flight`, `bir_publish_up_queue_depth`, `bir_publish_up_shed_total` |
| Delivery lane to a consumer | the consumer reads slower than its topics deliver | `bir_distributor_host_queued_bytes`, `bsl_lane_drops_total` |
| Tunnel between sites | the unicast path is slower than the fabric feeding it | the tunnel interface's drops |
| Header source | the tip stops advancing, or sources disagree | the header service's tip height and its age |

The last row is not a network resource in the usual sense. It belongs
on the list because it fails the same way: quietly, and with everything
else looking healthy.

## 15.2 Counters by role

Each public daemon exposes its counters in the Prometheus text format
on its metrics address (Chapter 9, *Configuration*). The prefix names the role. These
are the names as the daemons print them.

### Ingress proxy (`bsp_`)

| Counter | Meaning |
|---|---|
| `bsp_packets_received_total`, `bsp_packets_forwarded_total` | frames in, frames sent to groups |
| `bsp_packets_dropped_total` | frames not sent |
| `bsp_ingress_errors_total`, `bsp_egress_errors_total` | faults reading and sending |
| `bsp_ingress_deduped_total` | copies of a frame already seen |
| `bsp_beef_submissions_total`, `bsp_beef_topics_total` | objects submitted, and their topics |
| `bsp_frames_fragmented_total`, `bsp_fragments_emitted_total` | large frames cut, and the pieces sent |
| `bsp_block_pow_rejected_total` | block frames refused for their proof of work (Chapter 4, *Block, subtree, header, manifest and bundle frames*) |
| `bsp_privileged_frame_rejected_total` | block and subtree frames that arrived on an ingress other than the privileged one (Chapter 4) |
| `bsp_active_groups`, `bsp_workers_active`, `bsp_tcp_connections_total` | state |

### Listener (`bsl_`)

| Counter | Meaning |
|---|---|
| `bsl_frames_received_total`, `bsl_frames_forwarded_total` | frames in, frames delivered |
| `bsl_frames_dropped_total`, `bsl_frames_deduped_total`, `bsl_frames_invalid_payload_total` | not delivered, and why |
| `bsl_gaps_detected_total` | a sequence number was skipped |
| `bsl_gaps_late_filled_total`, `bsl_gaps_suppressed_total` | gaps that closed without a request, or needed none |
| `bsl_nacks_dispatched_total`, `bsl_nacks_throttled_total`, `bsl_nack_send_errors_total` | repair requests sent, held back, failed |
| `bsl_gaps_unrecovered_total`, `bsl_gaps_abandoned_total` | repair did not fill the gap |
| `bsl_beacon_adverts_received_total`, `bsl_beacon_registry_endpoints` | caches heard, caches known |
| `bsl_reassembly_started_total`, `_completed_total`, `_abandoned_total` | large frames put back together |
| `bsl_reassembly_hash_mismatch_total`, `bsl_reassembly_bad_fragment_total` | pieces that did not make the object they named |
| `bsl_seq_rebaselines_total` | a flow started over (a proxy restarted) |
| `bsl_lane_bytes_total`, `_objects_total`, `_drops_total`, `_reconnects_total` | delivery to consumers |
| `bsl_subtree_group_announces_rejected_total` | announcements refused (Chapter 4) |

### Retry endpoint (`bre_`)

| Counter | Meaning |
|---|---|
| `bre_frames_received_total`, `bre_frames_cached_total`, `bre_cache_size` | what it heard and holds |
| `bre_nack_requests_total` | requests received |
| `bre_cache_hits_total`, `bre_cache_misses_total` | could it answer |
| `bre_rate_limit_drops_total` | requests refused by a limit (Chapter 5, *The object plane, gaps and repair*) |
| `bre_retransmits_total`, `bre_responses_sent_total`, `bre_response_send_errors_total` | answers |
| `bre_beacon_adverts_sent_total` | it is announcing itself |

### Manifest sender (`bsm_`)

| Counter | Meaning |
|---|---|
| `bsm_announcements_sent_total`, `bsm_send_errors_total` | manifests sent, and failures |
| `bsm_last_send_unixtime` | when it last sent; its age is the signal |
| `bsm_publisher_count`, `bsm_shard_bits`, `bsm_joined_groups` | what it announces |

### Interest relay (`bir_`)

| Counter | Meaning |
|---|---|
| `bir_datagrams_total`, `bir_senders` | requests heard, and from how many |
| `bir_topics_wanted`, `bir_topics_held`, `bir_topics_live`, `bir_topics_unserved` | asked for, held upstream, delivering, not served |
| `bir_topics_refused_total` | refusals, labeled by reason |
| `bir_tokens_issued_total` | return-path tokens handed out |
| `bir_ready`, `bir_upstream_reachable`, `bir_upstream_synced` | 1 or 0 |
| `bir_upstream_topics_held`, `bir_upstream_in_flight` | state toward the next hop |
| `bir_distributor_lanes`, `bir_distributor_host_connected`, `bir_distributor_host_queued_bytes`, `bir_distributor_records_unrouted_total` | delivery to hosts |
| `bir_publish_up_queue_depth`, `bir_publish_up_shed_total`, `bir_publish_up_failed_total`, `bir_publish_up_unconfirmed_total` | publishing upstream |

### The host and the switch

| Where | Read |
|---|---|
| Host UDP | `nstat -az Udp6InErrors Udp6RcvbufErrors` |
| Host NIC | `ethtool -S` per-queue drops |
| Host kernel | `/proc/net/softnet_stat`, second column, one line per core |
| Switch | per-port egress queue drops, multicast table occupancy, the querier's address and age |

## 15.3 A few signals per plane

A dashboard with every counter is a dashboard nobody reads. For each
plane, watch one signal that says it is working and the few that say it
is saturated or failing.

![The signals to watch on each plane](figures/fig-15-signals.svg)

*Figure 15-1. Saturation and errors in the third column come first.*

Two signals deserve a rule each.

**Silence.** On the multicast planes a gap is detected by the frame
after it. If a group falls silent, no frame comes and no gap is
counted (Chapter 8, *Logical design*). Alarm on the absence of frames where frames
are expected: `bsl_frames_received_total` not rising, the age of
`bsm_last_send_unixtime`, a beacon no longer heard.

**The header tip.** A station that checks objects against block
headers is as sound as the headers it holds (Chapter 10, *Joining
overlay services*). A header source that stands still fails nothing at
first; proofs that end at new blocks simply stop verifying (Section
14.8). Watch the age of the tip and whether your sources agree.

## 15.4 Page or ticket

A page wakes a person. Send one only when someone must act now and can.
Everything else is a ticket, read in working hours.

| Signal | Page or ticket | Why |
|---|---|---|
| Frames expected and none arriving | page | delivery stopped, and nothing else will tell you |
| `bsl_gaps_unrecovered_total` rising on several listeners | page | loss that repair is not covering |
| Header tip not advancing, or sources disagree | page | every proof is about to fail the same way |
| No querier on a fabric VLAN | page | membership ages out in minutes |
| `bsl_gaps_detected_total` rising, all recovered | ticket | repair is working; find the queue that drops |
| One listener's host counters rising | ticket | one host needs tuning (Chapter 7) |
| `bsl_frames_deduped_total` rising | neither | a second copy of a frame is the same frame; it is dropped by ID |
| `bsl_seq_rebaselines_total` after a proxy restart | neither | a new flow, not loss |

Alarm on the cause's absence, not on its symptom. A missing querier
shows as groups that flood or fall silent minutes later; the alarm
belongs on the querier (Chapter 8).

## 15.5 From a symptom to a cause

Each tree starts from what you see and ends at one resource. Take the
first "yes".

### Receivers see gaps

![A decision tree for gaps](figures/fig-15-tree-gaps.svg)

*Figure 15-2. The first question, one listener or several, removes
half the plant.*

The reasoning behind the first question: a switch egress queue drops
the same frames for every listener behind that port, and a host drops
only its own (Chapter 7). Compare listeners before you log in to
anything.

### A topic went quiet

![A decision tree for a quiet topic](figures/fig-15-tree-topic-quiet.svg)

*Figure 15-3. Rule out silence of the whole group first. Then follow
the interest, the publisher and the lane.*

For a fault in a new deployment, before any of these trees, climb the
six rungs of the verification ladder and read the fault table, both in
Chapter 9.
The trees here assume the plant once worked.

## 15.6 Capturing frames

A capture answers what a counter cannot: is the frame on this wire, and
what is in it. Three facts make filtering simple.

- Every frame of the multicast set begins with the same four magic
  bytes, `E3 E1 F3 E8`, and the frame version is the seventh byte
  (Chapter 3, *Transaction frames and fragmentation*).
- In an IPv6 packet with no extension header, the UDP payload begins at
  byte 48 of the IPv6 packet. So the magic is `ip6[48:4]` and the frame
  version is `ip6[54]`.
- The filter language does not index into UDP for IPv6 (`udp[...]`
  works for IPv4 only), which is why the offsets count from the IPv6
  header.

The script
[tools/examples-ch13-15/capture-demo.sh](tools/examples-ch13-15/capture-demo.sh)
builds a link in a private network namespace, runs a proxy and a
listener on it, sends frames and runs each recipe below. It needs no
privilege on the host:

```sh
unshare -rn sh capture-demo.sh /path/to/daemon/binaries
```

The output below is from that script. Inside such a namespace tcpdump
must be told to stay root (`-Z root`); on a real host leave that out.

### Recipe 1: every frame of the multicast set

```console
$ tcpdump -ni v1 -c 4 'ip6 and udp and ip6[48:4] = 0xe3e1f3e8'
IP6 2001:db8:0:1::10.42882 > ff05::b:0.9001: UDP, length 120
IP6 2001:db8:0:1::10.42882 > ff05::b:0.9001: UDP, length 120
IP6 2001:db8:0:1::10.42882 > ff05::b:0.9001: UDP, length 120
IP6 2001:db8:0:1::10.42882 > ff05::b:0.9001: UDP, length 120
```

Read the source (a proxy's fabric address), the group and the scope
digit of the group (Chapter 2, *Addressing scopes*).

### Recipe 2: one frame version

```console
$ tcpdump -ni v1 -c 4 'ip6 and udp and ip6[48:4] = 0xe3e1f3e8 and ip6[54] = 0x02'
```

In the run, this filter matched all four frames: they were version 2
frames.

### Recipe 3: one group, or a range of groups

```sh
tcpdump -ni v1 'ip6 dst net ff05::b:0/112 and udp'
```

A prefix on the destination selects a block of shard groups. Use one
address to select one group.

### Recipe 4: the bytes

```console
$ tcpdump -nr magic.pcap -c 1 -x
	0x0000:  6005 5815 0080 1101 2001 0db8 0000 0001
	0x0010:  0000 0000 0000 0010 ff05 0000 0000 0000
	0x0020:  0000 0000 000b 0000 a782 2329 0080 2d6c
	0x0030:  e3e1 f3e8 02bf 0200 0000 0000 10b7 fe75
	...
```

| Offset | Bytes | Meaning |
|---|---|---|
| `0x0000` | `6...` | IPv6 |
| `0x0004` | `0080` | payload length 128 |
| `0x0006` | `11` | next header: UDP, so no extension header and the offsets above hold |
| `0x0007` | `01` | hop limit 1: this frame does not cross a router (the hop limit is a daemon setting, Chapter 9) |
| `0x0008` | `2001 0db8 ...` | source |
| `0x0018` | `ff05 ...` | group |
| `0x0028` | `a782 2329 0080 2d6c` | UDP ports, length, checksum |
| `0x0030` | `e3e1 f3e8` | the magic |
| `0x0036` | `02` | frame version |

The hop limit is the first thing to read when a frame is seen on one
segment and not the next.

### Recipe 5: fields for a script

```console
$ tshark -r magic.pcap -c 2 -T fields -e ipv6.src -e ipv6.dst -e udp.length -e data.data
2001:db8:0:1::10	ff05::b:0	128	e3e1f3e802bf0200...
```

### Recipe 6: the counters at both ends

```console
$ curl -s http://[::1]:9200/metrics | grep -E "^bsl_(frames_received|gaps_detected|gaps_unrecovered)_total"
bsl_frames_received_total{network_interface_name="v1",version="brc124",worker="0"} 16
$ curl -s http://[::1]:9100/metrics | grep -E "^bsp_(packets_forwarded|packets_dropped|egress_errors)_total"
bsp_packets_forwarded_total{network_interface_name="v0",worker="0"} 16
```

Sixteen sent, sixteen received. A counter that has never counted prints
no line, which is why no gap or drop line appears. When the two differ, the capture says
which side of the wire the loss is on.

A capture shows what Chapter 13, *Privacy and provenance, end to end*,
says it shows. On the object plane you see topics' frames in the clear.
A capture file is as sensitive as the traffic: keep it as you would
keep the data.

## 15.7 Changing things

| Rule | Why |
|---|---|
| **No change without evidence.** Fill the inventory of 15.1 first | otherwise you tune what is not the limit |
| **One change at a time** | two changes and one result tell you nothing about either |
| **Before and after, the same table** | keep both; the pair is the result |
| **Watch during, not only after** | a burst saturates for moments; an average hides it |
| **Leave the plant quiet before and after a test** | a test's leftovers are the next person's fault |
| **Know how to go back** before you start | |

A change record needs only this:

```text
change:     socket receive buffer on listener hosts, doubled
evidence:   Udp6RcvbufErrors rising on 3 of 3 listeners during bursts;
            switch egress drops 0; NIC queue drops 0
before:     table of 15.1, every row
after:      same table, same load
result:     Udp6RcvbufErrors 0; nothing else moved
```

If "nothing else moved" is false, the limit moved to the next
resource. That is progress, and the table shows where it went.

Some changes are not tuning and need the other parties:

| Change | Who must change together |
|---|---|
| Shard bits | every proxy, listener and manifest sender of the fabric (Chapter 8) |
| The source list of a group | every receiver that joins for named sources (Chapter 8) |
| The beacon port | every retry endpoint and every listener (Chapter 9) |

## 15.8 What bounds each thing

Capacity planning here is knowing, for each part, what fills first.
The answer says what to add.

| Part | Bounded by | Add |
|---|---|---|
| Frames to one listener | the egress queue of its switch port, then one NIC queue and one core per flow | queue room, flows spread over queues, another listener |
| Groups | the switch's multicast table; with named sources, entries are per source and group (Chapter 7) | fewer bits, a larger table, fewer sources per group |
| A proxy | its workers and the sender link | another proxy behind the same ingress address (Chapter 8) |
| Large objects | the path MTU and open reassemblies | a larger MTU end to end; nothing else helps |
| Repair | the cache's window and its limits; where it sits relative to the queue that drops | a cache upstream of each place that can drop |
| Topics at a relay | senders, topics held, and the upstream's own bounds | another relay; interest ends at the edge (Chapter 8) |
| A consumer | how fast it reads its lane | a faster consumer; the network cannot help |

What bounds nothing: the number of receivers of a group on a LAN. A
frame is sent once whatever the count; each new receiver adds a port
to a forwarding entry (Chapter 1, *The network and its planes*).

## Privacy and provenance notes

- Counters describe your receivers and your topics. Serve
  metrics on a management network, never on the fabric or to strangers
  (Chapter 9).
- Labels can leak. A counter labeled by sender key or topic is a list
  of keys and topics.
- A capture of the object plane contains the objects. A capture of an
  encrypted tunnel contains sizes and timing (Chapter 13).

## Summary

| Question | Answer |
|---|---|
| Where do I start | the inventory of 15.1: saturation and errors, every row |
| What do I watch | Figure 15-1: one working signal and a few failing ones per plane |
| What wakes someone | silence, unrecovered loss, a stalled header tip, a lost querier |
| What is normal | duplicates dropped by ID; a flow that starts over after a proxy restart; gaps that repair fills |
| Gaps on several listeners | a shared queue upstream |
| Gaps on one listener | that host |
| A topic quiet, no gaps | silence, interest, publisher or lane, in that order |
| How do I change things | one at a time, with the same table before and after |

## Review questions

1. Why check saturation and errors before utilization?
2. Three listeners behind one switch port report the same gaps. A
   fourth on another port reports none. Where do you look?
3. A group falls silent. Which listener counter rises?
4. `bsl_gaps_detected_total` is rising and
   `bsl_gaps_unrecovered_total` is flat. Page or ticket?
5. Write a capture filter for version 2 frames of the multicast set on
   IPv6, and say why it does not use `udp[...]`.
6. In a hex dump, the byte at offset 7 of the IPv6 packet is `01`. What
   does that tell you about where this frame can go?
7. A consumer stops receiving one topic and no listener reports a gap.
   Name the four things to rule out, in order.
8. A station's header tip has not moved for an hour and nothing else
   has alarmed. Why does it still deserve a page?
9. You doubled a socket buffer and added a NIC queue in one change.
   Drops went to zero. What do you know?

### Answers

1. Because traffic arrives in bursts. A queue can overflow for a moment
   and drop while its average utilization is low (15.1).
2. At what the three share and the fourth does not: the egress queue of
   that switch port (15.5).
3. None. A gap is detected by the frame after it, and no frame comes.
   Alarm on frames not arriving (15.3).
4. Ticket. Repair is covering the loss. Find the queue that drops in
   working hours (15.4).
5. `ip6 and udp and ip6[48:4] = 0xe3e1f3e8 and ip6[54] = 0x02`. The
   filter language indexes into UDP only for IPv4, so the offsets count
   from the IPv6 header, where the UDP payload begins at byte 48 when
   there is no extension header (15.6).
6. Its hop limit is 1. It will not cross a router (15.6).
7. Silence of the whole group, interest no longer held upstream, a
   publisher that stopped, and a delivery lane that is down (15.5).
8. Because a header source that stands still fails nothing at first.
   Proofs that end at new blocks stop verifying, and every station fed
   by the same sources fails the same way (15.3, 15.4).
9. That the two together removed the drops. You do not know which one
   did, or whether one was needed (15.7).

## Specifications

- [BRC-124](../brc-124-frame-format.md): the frame header, the magic
  and the frame version
- [BRC-126](../brc-126-retransmission-protocol.md): gaps and repair
- [BRC-130](../brc-130-fragmentation.md): fragments and reassembly
- [BRC-139](../brc-139-shard-manifest.md): the shard manifest
- [BRC-223](../brc-223-topic-interest.md): topic interest
- The public daemons (shard-proxy, shard-listener, retry-endpoint,
  shard-manifest, interest-relay) for the counter names
