// Builds the worked examples of guide chapters 5 and 6 with the reference
// encoders and prints them as labelled hex dumps, decoding each one back.
package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"fmt"
	"net"
	"net/netip"

	ec "github.com/bsv-blockchain/go-sdk/primitives/ec"
	"github.com/lightwebinc/bcommon/interestsig"
	"github.com/lightwebinc/shard-common/frame"
	"github.com/lightwebinc/shard-common/interest"
	"github.com/lightwebinc/shard-common/objfmt"
	"github.com/lightwebinc/shard-common/seqhash"
	"github.com/lightwebinc/shard-common/shard"
	"github.com/lightwebinc/shard-listener/discovery"
	"github.com/lightwebinc/shard-listener/nack"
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
func le32(v uint32) []byte { b := make([]byte, 4); binary.LittleEndian.PutUint32(b, v); return b }
func le64(v uint64) []byte { b := make([]byte, 8); binary.LittleEndian.PutUint64(b, v); return b }

// tx builds a one-input transaction with nOut pay-to-public-key-hash outputs
// (the same builder as chapters 3 and 4).
func tx(seed byte, nOut int) []byte {
	var b []byte
	b = append(b, le32(1)...)
	b = append(b, 1)
	b = append(b, pat(seed, 32)...)
	b = append(b, le32(0)...)
	b = append(b, 0)
	b = append(b, le32(0xffffffff)...)
	b = append(b, byte(nOut))
	for i := 0; i < nOut; i++ {
		b = append(b, le64(1000)...)
		b = append(b, 25, 0x76, 0xa9, 0x14)
		b = append(b, pat(seed+byte(i)+100, 20)...)
		b = append(b, 0x88, 0xac)
	}
	return append(b, le32(0)...)
}

// beef wraps one transaction as a BRC-62 BEEF object with no proofs: the
// version word, zero BUMPs, one transaction, "no BUMP" flag.
func beef(rawtx []byte) []byte {
	b := []byte{0x01, 0x00, 0xBE, 0xEF, 0x00, 0x01}
	b = append(b, rawtx...)
	return append(b, 0x00)
}

func main() {
	const shardBits = 4
	sender := net.ParseIP("2001:db8:0:1::10")
	var s16 [16]byte
	copy(s16[:], sender.To16())
	var zero [32]byte
	plane, err := shard.NewPlane(0xFF05, shard.DefaultGroupID, shardBits, 1)
	must(err)

	// ---- Chapter 5 ----
	fmt.Println("## Chapter 5")
	topics := []string{"tm_guide_files", "tm_guide_index"}
	for _, n := range []string{"tm_guide_files", "tm_guide_index", "tm_guide_notes"} {
		id := objfmt.TopicID(n)
		gi := plane.GroupIndex(&id)
		fmt.Printf("topic %-16s id %x idx 0x%04x group %s\n", n, id, gi, plane.Addr(gi, 0).IP)
	}

	obj := beef(tx(61, 1))
	dump("5.1 BEEF object (BRC-62, one transaction, no proofs)", obj, 0)
	w, _ := objfmt.BEEFVersionWord(obj)
	fmt.Printf("version word %d is BEEF object: %v\n", w, objfmt.IsBEEFObject(obj))

	rec, err := objfmt.EncodeBEEFRecord(topics, obj)
	must(err)
	dump("5.2 submission record", rec, 0)
	rd, n, err := objfmt.DecodeBEEFRecord(rec)
	must(err)
	fmt.Printf("decoded: topics %q object %d bytes, record %d bytes\n", rd.Topics, len(rd.Object), n)

	fr, err := objfmt.BEEFMulticastRecord(rec, 1)
	must(err)
	tid := objfmt.TopicID(topics[0])
	gi := plane.GroupIndex(&tid)
	hk := seqhash.Hash(s16, gi, zero)
	binary.BigEndian.PutUint64(fr[40:48], hk)
	binary.BigEndian.PutUint64(fr[48:56], 41)
	dump("5.3 BEEF object frame, stamped", fr, 0)
	bf, err := frame.DecodeBEEF(fr)
	must(err)
	fmt.Printf("decoded: deliver %d content %x\n  topic %x\n  hashkey %016x seq %d payload %d, content id ok %v, group idx 0x%04x %s\n",
		bf.DeliverCount, bf.ContentID, bf.TopicID, bf.HashKey, bf.SeqNum, len(bf.Payload), objfmt.ContentID(bf.Payload) == bf.ContentID, gi, plane.Addr(gi, 0).IP)
	fmt.Printf("datagram %d B, IPv6 packet %d B\n", len(fr), len(fr)+48)

	del := objfmt.EncodeBEEFDelivery(tid, rec)
	dump("5.4 delivery record", del, 48)
	dt, dobj, dn, err := objfmt.DecodeBEEFDelivery(del)
	must(err)
	fmt.Printf("decoded: topic %x payload %d bytes, record %d bytes\n", dt, len(dobj), dn)

	// A larger object, fragmented on a 1500-byte path.
	bigObj := beef(tx(62, 100))
	bigRec, err := objfmt.EncodeBEEFRecord(topics[:1], bigObj)
	must(err)
	cid := objfmt.ContentID(bigRec)
	const grid = 1500 - 48 - frame.HeaderSizeV3
	total := (len(bigRec) + grid - 1) / grid
	fmt.Printf("\nlarge object %d B, record %d B, grid %d, fragments %d, content id %x\n", len(bigObj), len(bigRec), grid, total, cid)
	for i := 0; i < total; i++ {
		lo, hi := i*grid, (i+1)*grid
		if hi > len(bigRec) {
			hi = len(bigRec)
		}
		fb := make([]byte, frame.HeaderSizeV3+hi-lo)
		_, err := frame.EncodeFragment(fb, cid, tid, hk, uint64(42+i), uint32(len(bigRec)), uint16(i), uint16(total), frame.FrameVerV9, bigRec[lo:hi])
		must(err)
		fb[7] = 1 // DeliverCount is carried through; the encoder writes 0
		fd, err := frame.DecodeFragment(fb)
		must(err)
		fmt.Printf("fragment %d: datagram %d B (IPv6 packet %d B), data %d, seq %d, orig ver 0x%02x\n", fd.FragIndex, len(fb), len(fb)+48, len(fd.FragData), fd.SeqNum, fb[100])
		if i == 0 {
			dump("5.5 fragment 0 of the large object", fb, 144)
		}
	}

	// Repair messages.
	adv := make([]byte, discovery.ADVERTSize)
	discovery.EncodeADVERT(&discovery.ADVERT{
		Scope: 0x05, NACKAddr: net.ParseIP("2001:db8:0:1::20"), NACKPort: 9300,
		Tier: 0, Preference: 128, BeaconInterval: 60,
		Flags: discovery.FlagMulticastRetransmit, InstanceID: 0x6a1b2c3d,
	}, adv)
	dump("5.6 ADVERT", adv, 0)
	ad, err := discovery.DecodeADVERT(adv)
	must(err)
	fmt.Printf("decoded: scope 0x%02x addr %s tier %d pref %d interval %d flags 0x%04x instance %08x; beacon group %s\n",
		ad.Scope, ad.NACKAddr, ad.Tier, ad.Preference, ad.BeaconInterval, ad.Flags, ad.InstanceID, shard.GroupAddr(0xFF05, shard.DefaultGroupID, shard.GroupBeacon))

	nk := make([]byte, nack.NACKSize)
	nack.Encode(&nack.NACK{MsgType: nack.MsgTypeNACK, HashKey: hk, StartSeq: 43, EndSeq: 43}, nk)
	dump("5.7 NACK for sequence 43", nk, 0)
	nd, err := nack.Decode(nk)
	must(err)
	fmt.Printf("decoded: hashkey %016x start %d end %d subtree zero %v\n", nd.HashKey, nd.StartSeq, nd.EndSeq, nd.SubtreeID == zero)

	for _, r := range []struct {
		t string
		r nack.Response
	}{
		{"6.8 ACK, multicast copy sent", nack.Response{MsgType: nack.MsgTypeACK, Flags: 0x01, SeqNum: 43}},
		{"6.9 MISS", nack.Response{MsgType: nack.MsgTypeMISS}},
		{"6.10 THROTTLED, bucket 2", nack.Response{MsgType: nack.MsgTypeTHROTTLED, Flags: 0x02, SeqNum: 43}},
	} {
		b := make([]byte, nack.ResponseSize)
		nack.EncodeResponse(&r.r, b)
		dump(r.t, b, 0)
		d, err := nack.DecodeResponse(b)
		must(err)
		fmt.Printf("decoded: type 0x%02x flags 0x%02x seq %d\n", d.MsgType, d.Flags, d.SeqNum)
	}

	// ---- Chapter 6 ----
	fmt.Println("\n## Chapter 6")
	t1 := interest.TopicID(objfmt.TopicID("tm_guide_files"))
	t2 := interest.TopicID(objfmt.TopicID("tm_guide_notes"))
	const sid, token = 0x00000000c0ffee01, 0x8f3a51c27d09e4b6
	seq := uint64(1000)

	first := &interest.Digest{Header: interest.Header{Version: interest.Version0, SenderID: sid, Seq: seq, Flags: interest.FlagScopeWanted}}
	b, err := first.Append(nil)
	must(err)
	dump("6.1 first-contact DIGEST", b, 0)
	dd, err := interest.DecodeDigest(b)
	must(err)
	fmt.Printf("decoded: ver %d flags 0x%02x sender %016x token %016x seq %d since %d count %d\n", dd.Version, dd.Flags, dd.SenderID, dd.Token, dd.Seq, dd.Since, dd.SetCount)

	tok := &interest.Ack{Header: interest.Header{Version: interest.Version0, Result: interest.ResultToken, SenderID: sid, Token: token, Seq: seq}}
	b, err = tok.Append(nil)
	must(err)
	dump("6.2 ACK, result 1 (token)", b, 0)
	ak, err := interest.DecodeAck(b)
	must(err)
	fmt.Printf("decoded: result %d (%s) token %016x seq %d\n", ak.Result, ak.Result, ak.Token, ak.Seq)

	seq++
	an := &interest.Announce{
		Header: interest.Header{Version: interest.Version0, SenderID: sid, Token: token, Seq: seq, Flags: interest.FlagScopeWanted | interest.FlagSync},
		Records: []interest.Record{
			{Topic: t1, Lifetime: interest.LifetimeDefault},
			{Topic: t2, Lifetime: 600},
		},
	}
	b, err = an.Append(nil)
	must(err)
	dump("6.3 ANNOUNCE, two topics", b, 0)
	ad2, err := interest.DecodeAnnounce(b)
	must(err)
	for i, r := range ad2.Records {
		fmt.Printf("decoded record %d: topic %x lifetime %d ext %d, group 0x%04x\n", i, r.Topic, r.Lifetime, len(r.Ext), interest.GroupIndex(1, shardBits, r.Topic))
	}

	var gen [16]byte
	copy(gen[:], pat(70, 16))
	g1 := interest.GroupIndex(1, shardBits, t1)
	sc, err := interest.NewScope(1, shardBits, gen, []uint16{g1})
	must(err)
	var set interest.SetDigest
	set.Toggle(t1)
	ack := &interest.Ack{
		Header:  interest.Header{Version: interest.Version0, Result: interest.ResultOK, SenderID: sid, Token: token, Seq: seq},
		LastSeq: seq, SetCount: 1, ScopeGen: sc.Gen(), SetDigest: set,
		LifetimeMin: 30, LifetimeDefault: 300, LifetimeMax: 3600,
		Statuses: []interest.RecordStatus{{Index: 1, Status: interest.StatusNotServed}},
		Ext:      interest.AppendTLV(nil, interest.ExtScope, sc.Value()),
	}
	b, err = ack.Append(nil)
	must(err)
	dump("6.4 ACK, result 0, one refusal, scope", b, 0)
	ak, err = interest.DecodeAck(b)
	must(err)
	tl, err := interest.ParseTLVs(ak.Ext)
	must(err)
	sv, _ := interest.FindTLV(tl, interest.ExtScope)
	ps, err := interest.ParseScope(sv)
	must(err)
	fmt.Printf("decoded: result %d lastseq %d count %d scopegen %08x digest %x\n  lifetimes %d/%d/%d statuses %v\n  scope domain %d bits %d groups %04x contains t1 %v t2 %v (t2 group 0x%04x)\n",
		ak.Result, ak.LastSeq, ak.SetCount, ak.ScopeGen, ak.SetDigest, ak.LifetimeMin, ak.LifetimeDefault, ak.LifetimeMax, ak.Statuses,
		ps.Domain(), ps.ShardBits(), ps.Groups(), ps.Contains(t1), ps.Contains(t2), interest.GroupIndex(1, shardBits, t2))

	seq++
	ref := &interest.Digest{Header: interest.Header{Version: interest.Version0, SenderID: sid, Token: token, Seq: seq}, SetCount: 1, SetDigest: set}
	b, err = ref.Append(nil)
	must(err)
	dump("6.5 refresh DIGEST", b, 0)

	seq++
	wd := &interest.Announce{Header: interest.Header{Version: interest.Version0, SenderID: sid, Token: token, Seq: seq},
		Records: []interest.Record{{Topic: t1, Lifetime: interest.LifetimeWithdraw}}}
	b, err = wd.Append(nil)
	must(err)
	dump("6.6 ANNOUNCE that withdraws", b, 0)

	rs := &interest.Resync{Header: interest.Header{Version: interest.Version0, SenderID: sid}}
	b, err = rs.Append(nil)
	must(err)
	dump("6.7 RESYNC", b, 0)

	// A record with a delivery address (kind 1 unicast, records on a stream).
	dv := &interest.Delivery{Kind: interest.DeliverUnicast, Encoding: interest.EncodeRecords, Addr: netip.MustParseAddr("2001:db8:0:2::25"), Port: 9000}
	val, err := dv.AppendValue(nil)
	must(err)
	ext := interest.AppendTLV(nil, interest.ExtDelivery, val)
	dump("6.8 delivery extension", ext, 0)
	pd, err := interest.ParseDelivery(val)
	must(err)
	fmt.Printf("decoded: kind %d encoding %d addr %s\n", pd.Kind, pd.Encoding, pd.Addr)
	ssm := &interest.Delivery{Kind: interest.DeliverMulticastSSM, Encoding: interest.EncodeFrames, Addr: netip.MustParseAddr("ff05::b:1004"), Port: 9000, Source: netip.MustParseAddr("2001:db8:0:1::10")}
	val, err = ssm.AppendValue(nil)
	must(err)
	fmt.Printf("kind 3 value %d bytes; kind 1 value %d bytes\n", len(val), len(ext)-3)

	// Version 1: a signed ANNOUNCE.
	key, _ := ec.PrivateKeyFromBytes(func() []byte { h := sha256.Sum256([]byte("guide interest key")); return h[:] }())
	seq++
	sa := &interest.Announce{Header: interest.Header{Version: interest.Version, SenderID: sid, Token: token, Seq: seq},
		Records: []interest.Record{{Topic: t1, Lifetime: 300}}}
	unsigned, err := sa.Append(nil)
	must(err)
	sig, err := interestsig.Signer(key)(unsigned)
	must(err)
	signedMsg := interest.AppendSignature(unsigned, sig)
	dump("6.9 signed ANNOUNCE (version 1)", signedMsg, 0)
	da, err := interest.DecodeAnnounce(signedMsg)
	must(err)
	sgn, sg, rest, err := interest.SplitSignature(signedMsg, da.Ext)
	must(err)
	who, err := interestsig.Verify(sgn, sg)
	must(err)
	fmt.Printf("decoded: version %d signed bytes %d signature value %d (DER %d) rest %d\n  signer %x\n  verifies %v, extension %d bytes, room reserved %d\n",
		da.Version, len(sgn), len(sg), len(sg)-70, len(rest), who, err == nil, len(sg)+3, interest.SignatureRoom)
	fmt.Printf("max records unsigned %d; with signature room %d\n", interest.MaxRecords, (interest.MaxDatagram-interest.HeaderSize-interest.SignatureRoom)/interest.RecordFixedSize)
}
