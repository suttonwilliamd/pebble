//go:build ignore

// Independent synthetic loose format-2 repository generator. It does not
// import the Blood codec; uses Go's binary and sha256 as a byte-level oracle.
package main
import ("crypto/sha256";"encoding/binary";"fmt";"os";"path/filepath";"bytes")
type object struct {kind byte; digest [32]byte}
func (o object) link() []byte {return append([]byte{o.kind},o.digest[:]...)}
func (o object) text() string {return fmt.Sprintf("pv2:%s:sha256:%x",map[byte]string{1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}[o.kind],o.digest)}
func check(err error){if err!=nil{panic(err)}}
func put(root string,k byte,p []byte) object {
    wire:=binary.BigEndian.AppendUint64([]byte{'P','B','2',0,k},uint64(len(p)));wire=append(wire,p...)
    s:=sha256.Sum256(wire);check(os.WriteFile(filepath.Join(root,".pebble","objects",fmt.Sprintf("%02x-%x.obj",k,s)),wire,0600));return object{k,s}
}
func linklength(b []byte,o object,n uint64) []byte{return binary.BigEndian.AppendUint64(append(b,o.link()...),n)}
func txt(b []byte,s string) []byte{return append(binary.BigEndian.AppendUint32(b,uint32(len(s))),[]byte(s)...)}
func main(){
    if len(os.Args)!=2{panic("expected disposable empty root")}
    root:=os.Args[1];check(os.MkdirAll(filepath.Join(root,".pebble","objects"),0700));check(os.Mkdir(filepath.Join(root,".pebble","refs"),0700))
    check(os.WriteFile(filepath.Join(root,".pebble","format"),[]byte("pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n"),0600))
    a:=[]byte{0,1,2,255};b:=[]byte("Pebble/Blood\n")
    ca,cb:=put(root,1,a),put(root,1,b)
    pageBytes:=binary.BigEndian.AppendUint32(nil,3)
    pageBytes=linklength(pageBytes,ca,uint64(len(a)));pageBytes=linklength(pageBytes,cb,uint64(len(b)));pageBytes=linklength(pageBytes,ca,uint64(len(a)))
    page:=put(root,2,pageBytes)
    raw:=bytes.Join([][]byte{a,b,a},nil);sum:=sha256.Sum256(raw)
    manifestBytes:=binary.BigEndian.AppendUint64(nil,uint64(len(raw)))
    manifestBytes=append(manifestBytes,sum[:]...)
    manifestBytes=binary.BigEndian.AppendUint32(manifestBytes,1)
    manifest:=put(root,3,linklength(manifestBytes,page,uint64(len(raw))))
    treeBytes:=binary.BigEndian.AppendUint32(nil,1);treeBytes=txt(treeBytes,"nested/synthetic.bin");treeBytes=append(treeBytes,0);treeBytes=append(treeBytes,manifest.link()...)
    tree:=put(root,4,treeBytes)
    commitBytes:=binary.BigEndian.AppendUint32(tree.link(),0);commitBytes=txt(commitBytes,"Go oracle");commitBytes=txt(commitBytes,"go@example.invalid")
    commitBytes=binary.BigEndian.AppendUint64(commitBytes,0);commitBytes=binary.BigEndian.AppendUint32(commitBytes,0);commitBytes=append(commitBytes,"+0000"...);commitBytes=txt(commitBytes,"synthetic graph")
    commitBytes=append(commitBytes,1);commitBytes=txt(commitBytes,"Go oracle committer");commitBytes=txt(commitBytes,"commit@example.invalid")
    commit:=put(root,5,commitBytes)
    tagBytes:=txt(nil,"portable-fixture");tagBytes=append(tagBytes,commit.link()...);tagBytes=txt(tagBytes,"Go oracle");tagBytes=txt(tagBytes,"go@example.invalid")
    tagBytes=binary.BigEndian.AppendUint64(tagBytes,0);tagBytes=binary.BigEndian.AppendUint32(tagBytes,0);tagBytes=append(tagBytes,"+0000"...);tagBytes=txt(tagBytes,"synthetic native graph")
    tag:=put(root,6,tagBytes)
    fmt.Println(tag.text())
}
