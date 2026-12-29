package repository

import (
    "bytes"
    "context"
    "fmt"
    "io"
    "os"
    "strconv"
    "testing"
    "github.com/suttonwilliamd/pebble/internal/storev2"
)

// TestBloodMultiCheckoutProcessHelper is only a disposable interop/fault
// harness. Actual checkout and recovery are unmodified pinned Go methods.
// Select the Nth occurrence (zero-based) of an actual upstream boundary.
func TestBloodMultiCheckoutProcessHelper(t *testing.T) {
    root := os.Getenv("PEBBLE_TEST_MULTI_ROOT")
    if root == "" { return }
    r, err := Open(root)
    if err != nil { t.Fatal(err) }
    want := os.Getenv("PEBBLE_TEST_MULTI_STAGE")
    nth, err := strconv.Atoi(os.Getenv("PEBBLE_TEST_MULTI_OCCURRENCE"))
    if err != nil || nth < 0 { t.Fatal("invalid occurrence") }
    seen := 0
    r.fault = func(stage, path string) error {
        if stage != want { return nil }
        if seen == nth {
            fmt.Printf("GO INTERRUPTED %s %d %s\n",stage,nth,path)
            os.Exit(73)
        }
        seen++
        return nil
    }
    branch := os.Getenv("PEBBLE_TEST_MULTI_BRANCH")
    if branch == "" { branch = "old" }
    if os.Getenv("PEBBLE_TEST_MULTI_RECOVER") == "1" { err = r.Recover(context.Background()) } else { err = r.Checkout(branch) }
    t.Fatal("selected actual Go fault boundary not reached", want, nth, err)
}

// Build one alternate ordered chunk manifest over the same exact current
// bytes, alongside two genuinely changed leaves. All object constructors
// and the branch CAS are original Go storev2, no synthetic wire bypass.
func TestBloodMultiCheckoutKeepFixture(t *testing.T) {
    root := os.Getenv("PEBBLE_TEST_MULTI_KEEP_ROOT")
    if root == "" { return }
    r, err := Open(root)
    if err != nil { t.Fatal(err) }
    ctx := context.Background()
    prior,err:=r.GetRef("heads/old");if err!=nil{t.Fatal(err)}
    current,err:=r.GetRef("heads/main");if err!=nil{t.Fatal(err)}
    before,err:=r.store.ReadCommit(ctx,prior);if err!=nil{t.Fatal(err)}
    entries,err:=r.store.ReadTree(ctx,before.Tree);if err!=nil{t.Fatal(err)}
    raw,err:=os.ReadFile(root+"/a.bin");if err!=nil||len(raw)<2{t.Fatal("fixture a.bin",err)}
    refs:=[]storev2.ChunkRef{}
    for _,part:=range [][]byte{raw[:1],raw[1:]}{
        id,err:=storev2.NewID(storev2.Chunk,part);if err!=nil{t.Fatal(err)}
        header,err:=storev2.Header(storev2.Chunk,uint64(len(part)));if err!=nil{t.Fatal(err)}
        if err=r.store.Put(ctx,id,io.MultiReader(bytes.NewReader(header[:]),bytes.NewReader(part)));err!=nil{t.Fatal(err)}
        refs=append(refs,storev2.ChunkRef{ID:id,Length:uint64(len(part))})
    }
    n:=0
    manifest,err:=r.store.CreateManifest(ctx,func()(storev2.ChunkRef,error){if n==len(refs){return storev2.ChunkRef{},io.EOF};ref:=refs[n];n++;return ref,nil})
    if err!=nil{t.Fatal(err)}
    found:=false
    for i:=range entries{
        if entries[i].Path=="a.bin"{entries[i].Manifest=manifest;entries[i].Executable=false;found=true}
    }
    if !found{t.Fatal("fixture missing a.bin")}
    tree,err:=r.store.CreateTree(ctx,entries);if err!=nil{t.Fatal(err)}
    commit,err:=r.store.CreateCommit(ctx,storev2.CommitData{Tree:tree,Parents:[]storev2.ID{current},Author:"Synthetic",Email:"fixture@example.invalid",Seconds:1,Offset:"+0000",Message:"different manifest keep case"})
    if err!=nil{t.Fatal(err)}
    if err=r.store.UpdateRef(ctx,"heads/keep-mixed",nil,commit);err!=nil{t.Fatal(err)}
}
