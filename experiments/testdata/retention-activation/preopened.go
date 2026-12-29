package main
import (
 "context"
 "fmt"
 "os"
 "github.com/suttonwilliamd/pebble/internal/storev2"
)
func main(){
 if len(os.Args)!=2{os.Exit(2)}
 s,err:=storev2.Open(os.Args[1]);if err!=nil{panic(err)}
 fmt.Println("OPEN")
 var one [1]byte
 if n,e:=os.Stdin.Read(one[:]);e!=nil||n!=1{panic("signal")}
 a:=s.WriteIndex(context.Background(),nil)
 b:=s.RebuildPackIndexes(context.Background())
 // Both are real mutation entry points called on a Store opened while
 // the legacy marker was still valid.
 if a==nil||b==nil{fmt.Printf("UNEXPECTED index=%v rebuild=%v\n",a,b);os.Exit(1)}
 fmt.Printf("REFUSED index=%v rebuild=%v\n",a,b)
}
