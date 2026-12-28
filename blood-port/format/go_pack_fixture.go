//go:build ignore

// Synthetic test-only pack generator using Go's independent standard library.
// Only pointed at temporary repositories by check_packs.py.
package main
import("bytes";"compress/zlib";"crypto/sha256";"encoding/binary";"encoding/hex";"fmt";"os";"path/filepath";"sort";"strings")
func must(err error){if err!=nil{panic(err)}}
func appendSum(b []byte) []byte {h:=sha256.Sum256(b);return append(b,h[:]...)}
func main(){
 if len(os.Args)<2||len(os.Args)>3 {panic("disposable fixture root required")}
 root:=os.Args[1];strategy:="auto";if len(os.Args)==3{strategy=os.Args[2]}
 meta:=filepath.Join(root,".pebble");objects:=filepath.Join(meta,"objects")
 files,err:=os.ReadDir(objects);must(err)
 pack:=binary.BigEndian.AppendUint32([]byte("PBPACK\x00\x01"),uint32(len(files)))
 entries:=make([]byte,0,len(files)*58);rawCount,zlibCount:=0,0
 for _,f:=range files{
  if !f.Type().IsRegular(){panic("nonregular test input")}
  name:=f.Name();raw,err:=os.ReadFile(filepath.Join(objects,name));must(err)
  digest:=sha256.Sum256(raw);if name!=fmt.Sprintf("%02x-%x.obj",raw[4],digest){panic("fixture address mismatch")}
  var compressed bytes.Buffer;z:=zlib.NewWriter(&compressed);_,err=z.Write(raw);must(err);must(z.Close())
  codec:=byte(0);stored:=raw
  if strategy=="zlib"||strategy=="auto"&&compressed.Len()<len(raw){codec=1;stored=compressed.Bytes();zlibCount++}else{rawCount++}
  head:=append([]byte{raw[4]},digest[:]...);head=append(head,codec)
  head=binary.BigEndian.AppendUint64(head,uint64(len(raw)));head=binary.BigEndian.AppendUint64(head,uint64(len(stored)))
  offset:=uint64(len(pack)+len(head));pack=append(pack,head...);pack=append(pack,stored...)
  entries=append(entries,head...);entries=binary.BigEndian.AppendUint64(entries,offset)
 }
 packSum:=sha256.Sum256(pack);name:=hex.EncodeToString(packSum[:]);pack=append(pack,packSum[:]...)
 must(os.WriteFile(filepath.Join(meta,"pack-"+name+".pack"),pack,0600))
 index:=binary.BigEndian.AppendUint32([]byte("PBINDX\x00\x01"),uint32(len(files)));index=append(index,packSum[:]...);index=append(index,entries...)
 must(os.WriteFile(filepath.Join(meta,"pack-"+name+".idx"),appendSum(index),0600))
 all,err:=os.ReadDir(meta);must(err);names:=[]string{}
 for _,f:=range all{if strings.HasPrefix(f.Name(),"pack-")&&strings.HasSuffix(f.Name(),".pack"){names=append(names,f.Name()[5:69])}}
 sort.Strings(names);cat:=binary.BigEndian.AppendUint32([]byte("PBCATL\x00\x01"),uint32(len(names)))
 for _,n:=range names{d,e:=hex.DecodeString(n);must(e);cat=append(cat,d...)}
 must(os.WriteFile(filepath.Join(meta,"pack-catalog"),appendSum(cat),0600))
 fmt.Printf("%s %d %d\n",name,rawCount,zlibCount)
}
