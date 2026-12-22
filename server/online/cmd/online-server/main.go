// Command online-server runs the online battles server (DEPLOY.md: how it is run in staging and production).
//
//	online-server -addr 127.0.0.1:8300 -min-version 0.0.12 -maintenance-file /run/online/closed   (production)
//	online-server -addr 127.0.0.1:8301 -allow-dev -test-referee-ticks 600                          (staging)
//
// SIGINT or SIGTERM: graceful shutdown (no new matches, running ones finish up to -drain, then every connection
// is closed with "going away").
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"

	"dw1horizon/online/match"
	"dw1horizon/online/referee"
	"dw1horizon/online/server"
)

func main() {
	var o server.Options
	flag.StringVar(&o.Addr, "addr", ":8300", "listen address")
	flag.StringVar(&o.Cert, "cert", "", "TLS certificate file (PEM); empty: plain, with TLS in a reverse proxy in front")
	flag.StringVar(&o.Key, "key", "", "TLS key file (PEM)")
	flag.StringVar(&o.MaintenanceFile, "maintenance-file", "", "while this file exists no new rooms or matches start (kill switch)")
	flag.DurationVar(&o.Drain, "drain", 5*time.Minute, "on shutdown, how long running matches may take to finish")
	flag.StringVar(&o.Hub.MinVersion, "min-version", "", "oldest client version accepted (empty: any)")
	flag.StringVar(&o.Hub.MinVersionFile, "min-version-file", "", "file with a version, read again while running (a release step writes it); the minimum is the higher of it and -min-version")
	flag.BoolVar(&o.Hub.AllowDev, "allow-dev", false, "accept development builds (staging instance)")
	flag.IntVar(&o.Hub.MaxRooms, "max-rooms", 10000, "rooms open at once (0: no limit)")
	flag.DurationVar(&o.Hub.RoomTTL, "room-ttl", 15*time.Minute, "an idle room (no match) closes this long after its last change")
	flag.DurationVar(&o.Hub.TimeLimit, "time-limit", 3*time.Minute, "a match's time limit (0: none)")
	flag.IntVar(&o.WS.MaxConns, "max-conns", 20000, "connections at once (0: no limit)")
	flag.IntVar(&o.WS.MaxPerAddr, "max-per-addr", 8, "connections from one address (0: no limit)")
	flag.StringVar(&o.WS.RealIPHeader, "real-ip-header", "", "behind your own reverse proxy: the header carrying the client's address (X-Real-IP)")
	flag.StringVar(&o.Diag.Dir, "diag-dir", "", "folder for the players' diagnostics uploads (POST /diag); empty: off")
	flag.Int64Var(&o.Diag.MaxBytes, "diag-max-bytes", 64<<20, "one diagnostics upload at most")
	flag.Int64Var(&o.Diag.MaxTotal, "diag-max-total", 4<<30, "the diagnostics folder at most; when full, uploads are refused")
	flag.IntVar(&o.Diag.PerHour, "diag-per-hour", 6, "diagnostics uploads from one address in an hour")
	tps := flag.Int("tps", 20, "ticks per second of a match")
	testTicks := flag.Int("test-referee-ticks", 0, "use a stand-in referee whose fight ends after N ticks (tests, staging without the module)")
	refDir := flag.String("referee-dir", "", "folder with b2p.wasm (the combat module), arena-HASH.img start states (one per arena), kit-KEY.img (one per screen, species and techniques) and b2p.img (any arena: load tests)")
	refLoop := flag.Bool("referee-loop", false, "with -referee-dir: start the fight again when it ends (load tests)")
	printStamp := flag.Bool("print-stamp", false, "with -referee-dir: print b2p.wasm's battle stamp and exit (tools/online/make_kits.py)")
	install := flag.String("install", "", "with -referee-dir: check the package PKG (a build's make_kits.py output, manifest.json) whole and swap it in as -referee-dir (the old one kept as DIR.previous), then exit; restart the server to use it")
	flag.Parse()

	moduleStamp := func(wasm []byte) (uint32, error) {
		ctx := context.Background()
		mod, err := referee.Load(ctx, wasm)
		if err != nil {
			return 0, err
		}
		return mod.Stamp(ctx)
	}
	if *install != "" {
		if *refDir == "" {
			log.Fatal("-install needs -referee-dir (where the package goes)")
		}
		m, err := referee.InstallPackage(*install, *refDir, moduleStamp)
		if err != nil {
			log.Fatalf("not installed: %v", err)
		}
		log.Printf("installed %s in %s: battle stamp %d, %d arenas", *install, *refDir, m.Stamp, len(m.Kits))
		return
	}

	switch {
	case *refDir != "":
		wasm, err := os.ReadFile(*refDir + "/b2p.wasm")
		if err != nil {
			log.Fatal(err)
		}
		img, _ := os.ReadFile(*refDir + "/b2p.img") // any arena's start state (load tests); nil: per arena only
		ctx := context.Background()
		mod, err := referee.Load(ctx, wasm)
		if err != nil {
			log.Fatal(err)
		}
		// the version gate: the games send their battle stamp in TReady, a match with another one ends (ReasonVersion)
		stamp, err := mod.Stamp(ctx)
		if err != nil {
			log.Fatal(err)
		}
		if *printStamp {
			fmt.Println(stamp)
			return
		}
		log.Printf("referee battle stamp %d (0: not checked)", stamp)
		o.Stamp = stamp
		// a build's package (manifest.json, referee/package.go) is checked whole: module, every kit and its checksum;
		// a room whose arena it does not hold is refused when the match starts
		var pkg *referee.Manifest
		if _, err := os.Stat(filepath.Join(*refDir, referee.ManifestName)); err == nil {
			if pkg, _, err = referee.VerifyPackage(*refDir, func([]byte) (uint32, error) { return stamp, nil }); err != nil {
				log.Fatalf("referee package %s: %v; refusing to start", *refDir, err)
			}
			log.Printf("referee package: %d screens, %d partners", len(pkg.Kits), len(pkg.Partners))
			o.Hub.HasMap = pkg.HasScreen          // a room's map must be one of its screens
			o.Hub.CheckFighter = pkg.CheckFighter // a player's partner must be one of its partners
			b, err := os.ReadFile(filepath.Join(*refDir, pkg.Disc.File))
			var disc *referee.Disc
			if err == nil {
				disc, err = referee.ParseDisc(b)
			}
			if err != nil {
				log.Fatalf("referee package %s: %v; refusing to start", *refDir, err)
			}
			mod.SetDisc(disc)
			log.Printf("referee disc sectors: %d MB", disc.Size()>>20)
		}
		// every kit must be of this build (referee.KitCheck): a stale one would referee another game's fight
		kits, _ := filepath.Glob(*refDir + "/kit-*.img")
		stale := 0
		for _, k := range kits {
			b, err := os.ReadFile(k)
			if err == nil {
				err = referee.KitCheck(b, stamp, wasm)
			}
			if err != nil {
				log.Printf("stale kit %s: %v", filepath.Base(k), err)
				stale++
			}
		}
		if stale > 0 {
			log.Fatalf("%d of %d kits in %s are not of this build's combat module; refusing to start", stale, len(kits), *refDir)
		}
		log.Printf("%d kits of this build", len(kits))
		o.Hub.NewMatch = func(n int, arena []byte) (match.Config, match.Referee, error) {
			// the start state of the room's arena: arena-<FNV-1a of its bytes, hex>.img, a game's tick 0 of this very
			// fight; else kit-<referee.KitKey, hex>.img, a tick 0 of another fight with the same screen, species and
			// techniques, set up for this one (Fight.Setup). docs/handoff/online-battles-plan.md, 2.5 and 2.6
			start, kit := img, false
			if arena != nil && pkg != nil && !pkg.Has(arena) {
				return match.Config{}, nil, fmt.Errorf("this server's referee package has no kit for this screen (kit-%08x.img)", referee.KitKey(arena))
			}
			if arena != nil {
				b, err := os.ReadFile(fmt.Sprintf("%s/arena-%08x.img", *refDir, referee.StateHash(arena)))
				if err != nil {
					name := fmt.Sprintf("kit-%08x.img", referee.KitKey(arena))
					b, err = os.ReadFile(*refDir + "/" + name)
					kit = true
					if err == nil {
						if err = referee.KitCheck(b, stamp, wasm); err != nil {
							return match.Config{}, nil, fmt.Errorf("stale %s: %v", name, err)
						}
					}
				}
				if err != nil {
					return match.Config{}, nil, fmt.Errorf("no start state for this arena (arena-%08x.img or kit-%08x.img)",
						referee.StateHash(arena), referee.KitKey(arena))
				}
				start = b
			}
			if start == nil {
				return match.Config{}, nil, fmt.Errorf("no start state (b2p.img)")
			}
			if *refLoop {
				return match.Config{TicksPerSecond: *tps, Stamp: stamp}, &server.LoopFight{Mod: mod, Img: start, Ctx: ctx}, nil
			}
			f, err := mod.NewFight(ctx, start)
			if err == nil && kit {
				if err = f.Setup(arena); err != nil {
					f.Close()
				}
			}
			return match.Config{TicksPerSecond: *tps, Stamp: stamp}, f, err
		}
	case *testTicks > 0:
		o.Hub.NewMatch = func(n int, arena []byte) (match.Config, match.Referee, error) {
			return match.Config{TicksPerSecond: *tps}, server.NewCountRef(*testTicks), nil
		}
	}
	if o.Hub.NewMatch == nil {
		log.Println("no referee (-referee-dir or -test-referee-ticks): rooms work, matches cannot start")
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := server.New(o).Run(ctx, nil); err != nil {
		log.Fatal(err)
	}
}
