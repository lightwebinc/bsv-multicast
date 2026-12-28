// Builds the worked examples of guide chapters 3 and 4 with the reference
// encoders (shard-common) and prints them as labelled hex dumps.
package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"fmt"
	"net"

	"github.com/lightwebinc/shard-common/bundle"
	"github.com/lightwebinc/shard-common/frame"
	"github.com/lightwebinc/shard-common/objfmt"
	"github.com/lightwebinc/shard-common/seqhash"
	"github.com/lightwebinc/shard-common/shard"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func dump(title string, b []byte, max int) {
	fmt.Printf("\n### %s (%d bytes)\n", title, len(b))
	n := len(b)
	if max > 0 && n > max {
		n = max
	}
	for i := 0; i < n; i += 16 {
		e := i + 16
		if e > n {
			e = n
		}
		s := ""
		for j := i; j < e; j++ {
			if j > i && (j-i)%4 == 0 {
				s += " "
			}
			s += hex.EncodeToString(b[j : j+1])
		}
		fmt.Printf("%04d  %s\n", i, s)
	}
	if n < len(b) {
		fmt.Printf("....  (%d more bytes)\n", len(b)-n)
	}
}
func pat(seed byte, n int) []byte {
	b := make([]byte, n)
	h := sha256.Sum256([]byte{seed})
	for i := range b {
		if i%32 == 0 && i > 0 {
			h = sha256.Sum256(h[:])
		}
		b[i] = h[i%32]
	}
	return b
}
func sha256d(b []byte) (o [32]byte) {
	a := sha256.Sum256(b)
	return sha256.Sum256(a[:])
}
func le32(v uint32) []byte { b := make([]byte, 4); binary.LittleEndian.PutUint32(b, v); return b }
func le64(v uint64) []byte { b := make([]byte, 8); binary.LittleEndian.PutUint64(b, v); return b }
func be64(v uint64) []byte { b := make([]byte, 8); binary.BigEndian.PutUint64(b, v); return b }

// tx builds a one-input transaction with nOut pay-to-public-key-hash outputs.
func tx(seed byte, nOut int, ef bool) []byte {
	var b []byte
	b = append(b, le32(1)...)
	if ef {
		b = append(b, 0, 0, 0, 0, 0, 0xEF)
	}
	b = append(b, 1)
	b = append(b, pat(seed, 32)...)
	b = append(b, le32(0)...)
	b = append(b, 0)
	b = append(b, le32(0xffffffff)...)
	lock := func(s byte) []byte {
		l := []byte{0x76, 0xa9, 0x14}
		l = append(l, pat(s, 20)...)
		return append(l, 0x88, 0xac)
	}
	if ef {
		b = append(b, le64(5000)...)
		b = append(b, 25)
		b = append(b, lock(seed+100)...)
	}
	b = append(b, byte(nOut))
	for i := 0; i < nOut; i++ {
		b = append(b, le64(uint64(1000+i))...)
		b = append(b, 25)
		b = append(b, lock(seed+byte(i)+1)...)
	}
	return append(b, le32(0)...)
}

func main() {
	sender := net.ParseIP("2001:db8:0:1::10")
	var s16 [16]byte
	copy(s16[:], sender.To16())
	const shardBits = 4
	eng := shard.New(0xFF05, shard.DefaultGroupID, shardBits)
	var zero [32]byte

	// 1. BRC-124 transaction frame
	raw := tx(1, 1, false)
	id, err := objfmt.TxID(raw)
	must(err)
	gi := eng.GroupIndex(&id)
	fmt.Printf("sender %s shardBits %d\n", sender, shardBits)
	fmt.Printf("tx len %d txid(internal) %x\n", len(raw), id)
	fmt.Printf("txid[0:4]=%x groupIndex=%d (0x%04X) group=%s\n", id[0:4], gi, gi, eng.Addr(gi, 9001))
	hk := seqhash.Hash(s16, gi, zero)
	fmt.Printf("HashKey=%016x\n", hk)
	f := &frame.Frame{Version: frame.FrameVerV2, TxID: id, Payload: raw}
	buf := make([]byte, frame.HeaderSize+len(raw))
	_, err = frame.Encode(f, buf)
	must(err)
	dump("BRC-124 frame as the sender hands it to the proxy (unstamped)", buf, 0)
	f.HashKey, f.SeqNum = hk, 7
	_, err = frame.Encode(f, buf)
	must(err)
	dump("BRC-124 frame as the proxy forwards it (stamped, SeqNum 7)", buf, 0)
	d, err := frame.Decode(buf)
	must(err)
	fmt.Printf("decode ok: ver %d seq %d paylen %d IsEF %v\n", d.Version, d.SeqNum, len(d.Payload), frame.IsEF(d.Payload))

	// 2. BRC-128 EF payload of the same transaction
	efb := tx(1, 1, true)
	std, err := objfmt.ToStandard(efb)
	must(err)
	if hex.EncodeToString(std) != hex.EncodeToString(raw) {
		panic("EF does not de-extend to raw")
	}
	eid, err := objfmt.TxID(efb)
	must(err)
	if eid != id {
		panic("EF txid differs")
	}
	ff := &frame.Frame{Version: frame.FrameVerV2, TxID: eid, HashKey: hk, SeqNum: 8, Payload: efb}
	buf2 := make([]byte, frame.HeaderSize+len(efb))
	_, err = frame.Encode(ff, buf2)
	must(err)
	dump("BRC-128 frame: the same transaction in Extended Format (SeqNum 8)", buf2, 0)
	fmt.Printf("IsEF %v, EF len %d, raw len %d, same TxID %v\n", frame.IsEF(efb), len(efb), len(raw), eid == id)

	// legacy BRC-12 frame, by the spec layout (44-byte header)
	leg := make([]byte, 44+len(raw))
	binary.BigEndian.PutUint32(leg[0:4], frame.MagicBSV)
	binary.BigEndian.PutUint16(leg[4:6], frame.ProtoVer)
	leg[6] = frame.FrameVerV1
	copy(leg[8:40], id[:])
	binary.BigEndian.PutUint32(leg[40:44], uint32(len(raw)))
	copy(leg[44:], raw)
	ld, err := frame.Decode(leg)
	must(err)
	fmt.Printf("legacy decode ok: ver %d paylen %d\n", ld.Version, len(ld.Payload))
	dump("Legacy 44-byte frame", leg, 48)

	// 3. BRC-130 fragments of a large transaction
	big := tx(2, 90, false) // 90 outputs
	bid, err := objfmt.TxID(big)
	must(err)
	bgi := eng.GroupIndex(&bid)
	bhk := seqhash.Hash(s16, bgi, zero)
	const fragData = 1500 - 40 - 8 - frame.HeaderSizeV3
	total := (len(big) + fragData - 1) / fragData
	fmt.Printf("\nbig tx len %d txid %x group %d (%s) fragData %d fragments %d\n", len(big), bid, bgi, eng.Addr(bgi, 9001), fragData, total)
	for i := 0; i < total; i++ {
		lo, hi := i*fragData, (i+1)*fragData
		if hi > len(big) {
			hi = len(big)
		}
		fb := make([]byte, frame.HeaderSizeV3+hi-lo)
		_, err := frame.EncodeFragment(fb, bid, zero, bhk, uint64(20+i), uint32(len(big)), uint16(i), uint16(total), frame.FrameVerV2, big[lo:hi])
		must(err)
		fd, err := frame.DecodeFragment(fb)
		must(err)
		fmt.Printf("fragment %d: datagram %d B (IPv6 packet %d B), data %d, seq %d\n", fd.FragIndex, len(fb), len(fb)+48, len(fd.FragData), fd.SeqNum)
		dump(fmt.Sprintf("BRC-130 fragment %d of %d", i, total), fb, 112)
	}

	// 4. BRC-144 block object and its BRC-131 frame
	hdr := append(le32(0x20000000), pat(10, 32)...)
	hdr = append(hdr, pat(11, 32)...)
	hdr = append(hdr, le32(1767225600)...)
	hdr = append(hdr, le32(0x1d00ffff)...)
	hdr = append(hdr, le32(42)...)
	// coinbase: one input with null prevout, one output
	cb := le32(1)
	cb = append(cb, 1)
	cb = append(cb, make([]byte, 32)...)
	cb = append(cb, le32(0xffffffff)...)
	cb = append(cb, 4, 0x03, 0x40, 0x42, 0x0f) // height 1000000 push
	cb = append(cb, le32(0xffffffff)...)
	cb = append(cb, 1)
	cb = append(cb, le64(312500000)...)
	cb = append(cb, 25, 0x76, 0xa9, 0x14)
	cb = append(cb, pat(12, 20)...)
	cb = append(cb, 0x88, 0xac)
	cb = append(cb, le32(0)...)
	blk := append([]byte{}, hdr...)
	blk = append(blk, be64(3)...)      // TransactionCount
	blk = append(blk, be64(700)...)    // SizeInBytes
	blk = append(blk, be64(2)...)      // SubtreeCount
	blk = append(blk, pat(13, 32)...)  // subtree root 0
	blk = append(blk, pat(14, 32)...)  // subtree root 1
	blk = append(blk, cb...)           // coinbase, no length prefix
	blk = append(blk, be64(1000000)...) // Height
	blk = append(blk, be64(0)...)      // CoinbaseBUMPLen
	n, err := objfmt.BlockSize(blk)
	must(err)
	if n != len(blk) {
		panic("block size")
	}
	fmt.Printf("\ncoinbase len %d\n", len(cb))
	dump("BRC-144 block object", blk, 0)
	bf, err := objfmt.MulticastBytes(objfmt.ClassBlock, blk)
	must(err)
	bh := sha256d(hdr)
	bhkey := seqhash.Hash(s16, uint32(shard.GroupBlockBroadcast), zero)
	binary.BigEndian.PutUint64(bf[40:48], bhkey)
	binary.BigEndian.PutUint64(bf[48:56], 3)
	bd, err := frame.DecodeBlock(bf)
	must(err)
	fmt.Printf("block hash %x content id match %v msgtype %d group %s\n", bh, bd.ContentID == bh, bd.MsgType, shard.GroupAddr(0xFF0E, shard.DefaultGroupID, shard.GroupBlockBroadcast))
	dump("BRC-131 block frame carrying that object (stamped, SeqNum 3)", bf, 0)

	// 5. BRC-135 header frame
	hb := make([]byte, frame.BlockHeaderFrameSize)
	hhk := seqhash.Hash(s16, uint32(shard.GroupBlockHeader), zero)
	_, err = frame.EncodeBlockHeader(bh, hhk, 3, hdr, hb)
	must(err)
	_, err = frame.DecodeBlockHeader(hb)
	must(err)
	dump("BRC-135 block header frame", hb, 0)

	// 6. BRC-143 subtree object and its BRC-132 frame
	root := pat(13, 32)
	st := append([]byte{}, root...)
	st = append(st, be64(3)...)
	ffs := make([]byte, 32)
	for i := range ffs {
		ffs[i] = 0xFF
	}
	st = append(st, ffs...)
	st = append(st, id[:]...)
	st = append(st, bid[:]...)
	_, err = objfmt.SubtreeSize(st)
	must(err)
	dump("BRC-143 subtree object (first subtree of the block: coinbase placeholder, then two transactions)", st, 0)
	sf, err := objfmt.MulticastBytes(objfmt.ClassSubtree, st)
	must(err)
	var rootA [32]byte
	copy(rootA[:], root)
	shk := seqhash.Hash(s16, uint32(shard.GroupSubtreeDataAnnounce), rootA)
	binary.BigEndian.PutUint64(sf[40:48], shk)
	binary.BigEndian.PutUint64(sf[48:56], 1)
	sd, err := frame.DecodeSubtreeData(sf)
	must(err)
	sp, err := frame.DecodeSubtreeDataPayload(sd.Payload, sd.MsgType)
	must(err)
	fmt.Printf("subtree frame msgtype %d nodes %d conflicts %d\n", sd.MsgType, len(sp.Nodes), len(sp.ConflictHashes))
	dump("BRC-132 subtree data frame, hashes only (stamped, SeqNum 1)", sf, 0)
	fp, err := frame.EncodeSubtreeDataPayload(&frame.SubtreeDataPayload{TotalFees: 450, TotalSizeBytes: uint64(len(raw) + len(big)),
		Nodes: []frame.SubtreeNode{{TxHash: id, Fee: 200, Size: uint64(len(raw))}, {TxHash: bid, Fee: 250, Size: uint64(len(big))}}}, frame.SubtreeMsgFullNodes)
	must(err)
	dump("BRC-132 payload, full nodes (two nodes, no conflicts)", fp, 0)

	// 7. BRC-134 anchor frame
	anc := tx(3, 2, false)
	aid, _ := objfmt.TxID(anc)
	af := &frame.Frame{Version: frame.FrameVerV2, TxID: aid, HashKey: seqhash.Hash(s16, uint32(shard.GroupAnchorFlow), zero), SeqNum: 1, Payload: anc}
	ab := make([]byte, frame.HeaderSize+len(anc))
	_, err = frame.Encode(af, ab)
	must(err)
	ab[6] = frame.FrameVerV6
	_, err = frame.DecodeAnchor(ab)
	must(err)
	fmt.Printf("\nanchor txid %x would shard to group %d; sent to %s instead\n", aid, eng.GroupIndex(&aid), shard.GroupAddr(0xFF0E, shard.DefaultGroupID, shard.GroupBlockBroadcast))
	dump("BRC-134 anchor frame (stamped, SeqNum 1)", ab, 96)

	// 8. BRC-127 subtree group announcement
	var gid [16]byte
	copy(gid[:], pat(20, 16))
	sga := make([]byte, frame.SubtreeGroupAnnounceSize)
	_, err = frame.EncodeSubtreeGroupAnnounce(&frame.SubtreeGroupAnnounce{SubtreeID: rootA, GroupID: gid, Epoch: 1767225600, TTL: 900}, sga)
	must(err)
	_, err = frame.DecodeSubtreeGroupAnnounce(sga)
	must(err)
	dump("BRC-127 subtree group announcement", sga, 0)

	// 9. BRC-139 shard manifest
	var gen [16]byte
	copy(gen[:], pat(30, 16))
	m := &frame.ShardManifest{
		Flags:   frame.ShardManifestFlagGroupsValid | frame.ShardManifestFlagSourceModeSSM | frame.ShardManifestFlagSourcesValid,
		SrcIPv6: s16, InstanceID: 0x1badb002, Epoch: 1767225600, TTL: 0, AnnounceInterval: 30,
		ShardBits: shardBits, RoleHint: frame.RoleHintProxy, GenerationID: gen,
		Groups: []uint16{0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15}, Sources: [][16]byte{s16},
	}
	mb := make([]byte, frame.ShardManifestSize(m))
	_, err = frame.EncodeShardManifest(m, mb)
	must(err)
	md, err := frame.DecodeShardManifest(mb)
	must(err)
	fmt.Printf("\nmanifest flags 0x%02x groups %d sources %d beacon %s\n", md.Flags, len(md.Groups), len(md.Sources), shard.GroupAddr(0xFF05, shard.DefaultGroupID, shard.GroupBeacon))
	dump("BRC-139 shard manifest (list form, 16 groups, one source)", mb, 0)

	// 10. BRC-142 bundle: three small transactions of one group
	var mem []bundle.Member
	seed := byte(40)
	for len(mem) < 3 {
		t := tx(seed, 1, false)
		tid, _ := objfmt.TxID(t)
		if eng.GroupIndex(&tid) == gi {
			mem = append(mem, bundle.Member{TxID: tid, Tx: t})
			fmt.Printf("member seed %d txid %x\n", seed, tid)
		}
		seed++
	}
	bn := &bundle.Bundle{Flags: bundle.FlagTxIDsPresent, HashKey: hk, SeqNum: 9, GroupIdx: uint16(gi), ShardBits: shardBits, Members: mem}
	bb, err := bn.Encode()
	must(err)
	bdd, err := bundle.Decode(bb)
	must(err)
	fmt.Printf("bundle members %d len %d; as three frames %d B of datagrams\n", len(bdd.Members), len(bb), 3*(92+len(mem[0].Tx)))
	dump("BRC-142 bundle of three transactions (TxIDs present, SeqNum 9)", bb, 0)
}
