package main

import (
	"bytes"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestBenchmarkRunsAndReportsEveryTool(t *testing.T) {
	tools := "pebble"
	if _, err := exec.LookPath("git"); err == nil {
		tools += ",git"
		if exec.Command("git", "lfs", "version").Run() == nil {
			tools += ",lfs"
		}
	}
	out := filepath.Join(t.TempDir(), "results.json")
	var buf bytes.Buffer
	if err := run([]string{"-dataset", "tiny", "-tools", tools, "-dir", t.TempDir(), "-json", out}, &buf); err != nil {
		t.Fatalf("%v\n%s", err, buf.String())
	}
	var rep report
	data, err := os.ReadFile(out)
	if err != nil {
		t.Fatal(err)
	}
	if err = json.Unmarshal(data, &rep); err != nil {
		t.Fatal(err)
	}
	if len(rep.Results) != strings.Count(tools, ",")+1 {
		t.Fatalf("results for %s: %+v", tools, rep.Results)
	}
	for _, r := range rep.Results {
		if r.StoreBytes <= 0 || len(r.CommitTimes) != 3 {
			t.Fatalf("%s: %+v", r.Tool, r)
		}
		if r.Tool == "git" && r.PackedBytes <= 0 {
			t.Fatalf("git packed size missing: %+v", r)
		}
	}
	if !strings.Contains(buf.String(), "| tiny | pebble |") {
		t.Fatalf("report:\n%s", buf.String())
	}
}

func TestDatasetsAreDeterministic(t *testing.T) {
	a, b := Datasets(), Datasets()
	for i := range a {
		for r := range a[i].Revisions {
			for f := range a[i].Revisions[r] {
				if !bytes.Equal(a[i].Revisions[r][f].Data, b[i].Revisions[r][f].Data) {
					t.Fatalf("%s revision %d file %d differs between generations", a[i].Name, r, f)
				}
			}
		}
	}
}
