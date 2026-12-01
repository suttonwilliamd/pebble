// Command pebble-measure records elapsed time and process I/O for local
// snapshots and checkouts on repeatable workloads, verifying after every
// checkout that the paths, bytes and tracked metadata are exact.
//
//	go run ./cmd/pebble-measure [-workload all|mixed|many-small|large-binary|tiny] [-runs 3] [-dir DIR] [-json FILE]
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"runtime"
	"sort"
	"strings"
	"time"

	"github.com/suttonwilliamd/pebble/internal/measure"
)

func main() {
	if err := run(os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, "Error:", err)
		os.Exit(1)
	}
}

type report struct {
	Started  time.Time        `json:"started"`
	GOOS     string           `json:"goos"`
	GOARCH   string           `json:"goarch"`
	CPUs     int              `json:"cpus"`
	Go       string           `json:"go"`
	Label    string           `json:"label,omitempty"`
	Runs     int              `json:"runs"`
	Samples  []measure.Sample `json:"samples"`
	Verified bool             `json:"verified_exact"`
}

func run(args []string, w io.Writer) error {
	flags := flag.NewFlagSet("pebble-measure", flag.ContinueOnError)
	name := flags.String("workload", "all", "workload: all, mixed, many-small, large-binary or tiny")
	runs := flags.Int("runs", 3, "fresh repositories per workload")
	dir := flags.String("dir", "", "directory for the disposable repositories (default: system temporary directory)")
	jsonOut := flags.String("json", "", "also write every sample to this JSON file")
	label := flags.String("label", "", "free-text label recorded with the results, e.g. a commit")
	tool := flags.String("tool", "pebble", "pebble, or git to run the same workflow with Git for comparison")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *runs < 1 || *runs > 100 {
		return fmt.Errorf("-runs must be 1..100")
	}
	workloads, err := measure.Workloads()
	if err != nil {
		return err
	}
	var selected []measure.Workload
	for _, wl := range workloads {
		if *name == wl.Name || *name == "all" && wl.Name != "tiny" {
			selected = append(selected, wl)
		}
	}
	if len(selected) == 0 {
		return fmt.Errorf("unknown workload %q", *name)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	rep := report{Started: time.Now().UTC(), GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, CPUs: runtime.NumCPU(), Go: runtime.Version(), Label: *label, Runs: *runs}
	for _, wl := range selected {
		fmt.Fprintf(w, "measuring %s (%d run%s): %s\n", wl.Name, *runs, map[bool]string{true: "", false: "s"}[*runs == 1], wl.Description)
		var samples []measure.Sample
		var err error
		switch *tool {
		case "pebble":
			samples, err = measure.Run(ctx, wl, *runs, *dir)
		case "git":
			samples, err = measure.RunGit(ctx, wl, *runs, *dir)
		default:
			return fmt.Errorf("unknown -tool %q", *tool)
		}
		rep.Samples = append(rep.Samples, samples...)
		if err != nil {
			return err
		}
	}
	rep.Verified = true
	if *jsonOut != "" {
		data, err := json.MarshalIndent(rep, "", "  ")
		if err != nil {
			return err
		}
		if err = os.WriteFile(*jsonOut, append(data, '\n'), 0644); err != nil {
			return err
		}
	}
	return printTable(w, rep)
}

func printTable(w io.Writer, rep report) error {
	fmt.Fprintf(w, "\n%s/%s, %d CPUs, %s%s; %d runs per workload; every checkout verified exact.\n",
		rep.GOOS, rep.GOARCH, rep.CPUs, rep.Go, map[bool]string{true: "", false: ", " + rep.Label}[rep.Label == ""], rep.Runs)
	if len(rep.Samples) > 0 {
		fmt.Fprintf(w, "I/O source: %s\n\n", rep.Samples[0].IO.Source)
	}
	fmt.Fprintln(w, "| Workload | Phase | Elapsed median (min–max) | Read | Written | Read ops | Write ops |")
	fmt.Fprintln(w, "|---|---|---|---:|---:|---:|---:|")
	groups := map[string][]measure.Sample{}
	var order []string
	for _, s := range rep.Samples {
		key := s.Workload + "\x00" + s.Phase
		if groups[key] == nil {
			order = append(order, key)
		}
		groups[key] = append(groups[key], s)
	}
	for _, key := range order {
		samples := groups[key]
		elapsed := make([]time.Duration, len(samples))
		var read, written, rops, wops []uint64
		for i, s := range samples {
			elapsed[i] = s.Elapsed
			read, written = append(read, s.IO.ReadBytes), append(written, s.IO.WriteBytes)
			rops, wops = append(rops, s.IO.ReadOps), append(wops, s.IO.WriteOps)
		}
		sort.Slice(elapsed, func(i, j int) bool { return elapsed[i] < elapsed[j] })
		parts := strings.SplitN(key, "\x00", 2)
		fmt.Fprintf(w, "| %s | %s | %s (%s–%s) | %s | %s | %d | %d |\n", parts[0], parts[1],
			round(elapsed[len(elapsed)/2]), round(elapsed[0]), round(elapsed[len(elapsed)-1]),
			bytesText(median(read)), bytesText(median(written)), median(rops), median(wops))
	}
	return nil
}

func median(values []uint64) uint64 {
	sorted := append([]uint64(nil), values...)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i] < sorted[j] })
	return sorted[len(sorted)/2]
}

func round(d time.Duration) string {
	if d < time.Second {
		return d.Round(time.Millisecond).String()
	}
	return d.Round(10 * time.Millisecond).String()
}

func bytesText(n uint64) string {
	switch {
	case n < 1<<10:
		return fmt.Sprintf("%d B", n)
	case n < 1<<20:
		return fmt.Sprintf("%.1f KiB", float64(n)/(1<<10))
	}
	return fmt.Sprintf("%.1f MiB", float64(n)/(1<<20))
}
