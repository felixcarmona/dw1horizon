# Online battles server (Phase 1)

Go module, not part of the game build. See `docs/handoff/online-battles-plan.md`.

- `proto/`: the binary frame format (version, type, request id, fields). Tests round-trip and bad frames.
- `hub/`: identities (id from an install key), version gate, rooms with a 5-letter code, room state events.
  No network in it: a session takes frames and sends frames, so the tests need no sockets.
- `ws/`: WebSocket handler (`github.com/coder/websocket`), a send queue per client, leave on disconnect.
- `cmd/online-server/`: `-addr`, `-min-version`, `-allow-dev` (staging), `-cert`/`-key`.
- `referee/`: runs the combat module in wazero, one `Game` per fight. Its test needs the files that
  `tools/online/wasm_triage/` makes (`DW_WASM_DIR`, default `/tmp/wasm-triage`) and skips without them.

`go test -race ./...` from this folder.

- `match/`: one fight on the server. The caller's clock closes ticks; each fighter's latest pad word is applied;
  every client gets `TTick` (tick number and all pads); a late order is used from the next tick, nobody waits.
  Client hashes are compared with the server's history (`TDesync`); surrender, time limit, disconnect with a grace
  period and reconnect with the same install key are handled; `TResult` carries winner and reason.
  The hub starts it (`TStartMatch` from the room's first member when the room is full) and runs the clock.
- Test `ws/match_test.go` plays the 46-tick fight between two WebSocket clients with the real module as referee.
