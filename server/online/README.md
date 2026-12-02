# Online battles server

Go module, not part of the game build. See `docs/handoff/online-battles-plan.md` for the design and its results,
and [DEPLOY.md](DEPLOY.md) to run it.

- `proto/`: the binary frame format (version, type, request id, fields). Tests round-trip and bad frames.
- `hub/`: identities (id from an install key), version gate (`dev`, `DEV` and `-dev` versions only with `-allow-dev`
  or no minimum), rooms with a 5-letter code that expire when idle, a room cap, the kill switch (`Closed`), the
  default time limit, counters; the battle stamp in `TReady` must be the referee's (DEPLOY.md, "Version gate"). No network in it: a session takes frames and sends frames, so the tests need no
  sockets.
- `match/`: one fight on the server. The hub's clock closes ticks (`TicksPerSecond`); each fighter's latest pad word
  is applied; every client gets `TTick` (tick number and all pads); a late order is used from the next tick, nobody
  waits. Client hashes are compared with the server's history (`TDesync`); surrender, time limit, disconnect with a
  grace period and reconnect with the same install key (the match start and the kept ticks are sent again) are
  handled; `TResult` carries winner and reason.
- `ws/`: WebSocket handler (`github.com/coder/websocket`), a send queue per client (a slow client is dropped),
  connection caps in all and per address.
- `server/`: the process: TLS, `/healthz`, `/metrics`, the maintenance file, graceful shutdown; the stand-in referee
  (`CountRef`) and `LoopFight` for load tests. `server_test.go` is the protocol conformance test (parallel rooms,
  slow client, malformed frames, version gate, limits, maintenance, shutdown, TLS).
- `referee/`: runs the combat module in wazero, one `Game` per fight, each fight's memory its own mapping on Linux.
  Its tests and benchmarks need the files that `tools/online/wasm_triage/` makes (`DW_WASM_DIR`, default
  `/tmp/wasm-triage`) and skip without them. `TestOnlineFightIsTheGames` replays a game's recorded online fight
  through the referee and compares every tick's hash (`DW_REFEREE_DIR`: b2p.wasm and the arena's image,
  `DW_REFEREE_RUN`: the run folder of `tools/dev/playtest/online_battle.py`).
- `cmd/online-server/`: the server. `cmd/online-load/`: the load test (200 matches of real WebSocket clients).
  `cmd/online-relay/`: joins one emulated game to the server in place of the player's link (two emulators, two relays:
  `online_battle.py live`).

`go test -race ./...` from this folder. The player's side is `tools/player/online_*.c`; its test
(`tools/player/test_online_net.c`) starts this server and plays a match through two players' mailboxes.
