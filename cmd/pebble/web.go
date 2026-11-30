package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"time"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/web"
)

const defaultWebPort = 7417

const webUsage = "usage: pebble web [--write] [--port N] <repository>   (port 0 picks a free port)"

// handleWeb serves the browser for one explicitly named repository. The
// address is always IPv4 loopback: there is deliberately no host option. It is
// read-only unless --write enables local write mode, in which only the
// repository's issues can be changed, and only from this computer.
func handleWeb(params []string, cwd string, w io.Writer) error {
	port := defaultWebPort
	write := false
	var target string
	for i := 0; i < len(params); i++ {
		switch p := params[i]; {
		case p == "--write":
			write = true
		case p == "--port":
			i++
			if i == len(params) {
				return errors.New(webUsage)
			}
			n, err := strconv.Atoi(params[i])
			if err != nil || n < 0 || n > 65535 {
				return fmt.Errorf("invalid port %q; %s", params[i], webUsage)
			}
			port = n
		case len(p) > 0 && p[0] == '-':
			return fmt.Errorf("unknown option %q; %s", p, webUsage)
		case target != "":
			return errors.New(webUsage)
		default:
			target = p
		}
	}
	if target == "" {
		return errors.New("missing repository path; " + webUsage)
	}
	if !filepath.IsAbs(target) {
		target = filepath.Join(cwd, target)
	}
	repo, err := repository.OpenExact(target)
	if err != nil {
		return fmt.Errorf("%s is not a Pebble format-2 repository root (pass the directory that contains .pebble): %w", target, err)
	}
	listener, err := net.Listen("tcp4", net.JoinHostPort("127.0.0.1", strconv.Itoa(port)))
	if err != nil {
		return fmt.Errorf("cannot listen on 127.0.0.1:%d (try --port 0 for a free port): %w", port, err)
	}
	defer listener.Close()
	hosts, err := web.LoopbackHosts(listener.Addr())
	if err != nil {
		return err
	}
	options := web.Options{Write: write}
	if write {
		// No accounts: issues record the repository's configured identity.
		if identity, err := resolveIdentity(repo.RootPath()); err == nil {
			options.Author = identity.Author
		}
	}
	viewer, err := web.New(repo, os.Stderr, options)
	if err != nil {
		return err
	}
	server := &http.Server{
		Handler:           viewer.Handler(hosts...),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       15 * time.Second,
		WriteTimeout:      2 * time.Minute,
		IdleTimeout:       time.Minute,
		MaxHeaderBytes:    64 << 10,
	}
	if write {
		fmt.Fprintf(w, "Pebble web: local write mode for %s\nOpen http://%s/\nLoopback only. Only issues (saved in .pebble/issues) and restores you preview and confirm change anything; history and branches are never changed. Press Ctrl+C to stop.\n", repo.RootPath(), hosts[0])
	} else {
		fmt.Fprintf(w, "Pebble web: read-only view of %s\nOpen http://%s/\nLoopback only; nothing is written to the repository. Press Ctrl+C to stop.\n", repo.RootPath(), hosts[0])
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	go func() {
		<-ctx.Done()
		shutdown, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		defer cancel()
		_ = server.Shutdown(shutdown)
	}()
	if err = server.Serve(listener); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}
