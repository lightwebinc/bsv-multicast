// Command guidegen10 builds the worked example of chapter 10: the topic
// each b-stack unit of the example site is carried on, its TopicID and the
// multicast group that TopicID picks, with the reference functions of
// each public repository.
//
//	GOWORK=off go run .
package main

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"

	"github.com/lightwebinc/bdns/zonerec"
	"github.com/lightwebinc/bstore/storerec"
	"github.com/lightwebinc/bweb/siterec"
	"github.com/lightwebinc/shard-common/objfmt"
	"github.com/lightwebinc/shard-common/shard"
)

func main() {
	const shardBits = 4
	plane, err := shard.NewPlane(0xFF05, shard.DefaultGroupID, shardBits, 1)
	if err != nil {
		panic(err)
	}
	// Unit identifiers of the example site. A real site id or chain id
	// comes from the unit's first mined record; these stand in.
	site := sha256.Sum256([]byte("guide example site"))
	chain := sha256.Sum256([]byte("guide example zone chain"))
	const bucket = "guide_hmqzvtkwrx" // name, then 10 letters chosen at creation

	rows := []struct{ unit, topic string }{
		{"bstore bucket, records", storerec.RecordsTopic(bucket)},
		{"bstore bucket, blobs", storerec.BlobTopic(bucket)},
		{"bweb site", siterec.TopicPrefix + hex.EncodeToString(site[:])[:56]},
		{"bdns zone chain", zonerec.Topic(chain)},
		{"blogs stream", "tm_log_app_qzxkvbmwtr"},
		{"bbox office", "tm_bbox_office_kqzjwmvxrt"},
		{"borg hall", "tm_borg_hall_pxwqkzjmvr"},
		{"bsecret crypt", "tm_bsecret_crypt_zvkqxwjmrp"},
		{"bfinger (one topic)", "tm_finger"},
	}
	fmt.Printf("%-26s %-66s %-10s %-7s %s\n", "unit", "topic", "TopicID", "index", "group")
	for _, r := range rows {
		id := objfmt.TopicID(r.topic)
		gi := plane.GroupIndex(&id)
		fmt.Printf("%-26s %-66s %x   0x%04x  %s\n", r.unit, r.topic, id[:4], gi, plane.Addr(gi, 0).IP)
		if len(r.topic) > 64 {
			panic("topic name over 64 bytes: " + r.topic)
		}
	}
}
