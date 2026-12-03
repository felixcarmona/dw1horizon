# Running the online battles server

One Go binary, `online-server`, with no database: rooms and matches live in memory and are lost when it stops (a
running match lets the players finish first, see "Stopping"). Names below are examples (`example.com`); no real host
belongs in this file.

```
cd server/online
go build -o online-server ./cmd/online-server
./online-server -h
```

## Two instances: staging and production

| | staging | production |
|---|---|---|
| host name | `online-staging.example.com` | `online.example.com` |
| versions | `-allow-dev` (test builds, `-dev` versions and `DEV`) | `-min-version 0.0.12` (the oldest release that may play) |
| referee | `-referee-dir` with the module of the build under test, or `-test-referee-ticks N` | `-referee-dir` with the release's module |
| players | testers | everyone |

The referee folder holds `b2p.wasm` (the combat module) and one start state per arena, `arena-HASH.img`, HASH being
the FNV-1a of the arena bytes in `TStartMatch` (8 hex digits); a match on an arena without its image is refused with
that name. Instead of an exact image, a kit `kit-KEY.img` (the same file, KEY = `referee.KitKey`: the screen, both
species and their techniques) serves every fight with those, whatever the stats, places and seed: the server sets the
match up on it. Each kit ends with a stamp of the build it was made for (`referee/kit.go`: the battle stamp and the
SHA-1 of `b2p.wasm`; `tools/online/make_kits.py` writes it): the server checks every kit at start and refuses to start
("stale kit kit-KEY.img: made for battle stamp A, the module has B ...") while one of them is of another build, and
checks the kit again when a match opens it. Both players send `TReady` once their fight is at tick 0, and the server's clock starts then.

The build writes the whole referee folder as one package, `build/NAME-online` (`python3 -m tools.dev build`, or
`tools/online/make_kits.py`): `b2p.wasm`, one kit per proven arena (tools/online/arenas.txt) and `manifest.json`, which
lists every file with its SHA-256 and the build's battle stamp. Install it with
`online-server -install build/NAME-online -referee-dir /opt/online/referee`: the server checks the package (checksums,
stamp, every kit stamped for this module, no kit the manifest does not list), copies it beside the folder, checks the
copy and swaps it in (the old one stays as `referee.previous`); then restart the service. A folder with a
`manifest.json` is checked the same way at every start, and a match on an arena the package has no kit for is refused
when it starts, before any tick. The start state cannot be made on the server from `TStartMatch` alone: it is the
player's disc's data (map, models, techniques) run through the game, which the server must not carry; the build makes
it from the builder's own disc.

Version gate: `TReady` carries the game's battle stamp, a CRC of the battle code's C sources and headers made at
build (`online_stamp.h`); the module built from the same tree returns the same one (`BTL_onlineStamp`), and the
server logs it at start. A game with another stamp, or none, ends the match at once with no winner (`TResult` 255,
reason 4): its fight would desync. So the referee folder must hold the module of the very build the players run;
`-allow-dev` does not skip this. A module built before the stamp (stamp 0) checks nothing.

The player is pointed at a server with `--online wss://HOST/ws`, `online=wss://HOST/ws` in `options.txt`, or built
with `-DHORIZON_ONLINE_URL=wss://HOST/ws` and `online=default` (docs/player.md, "Online"). A release build is never
pointed at staging. Raising `-min-version` after a release with a protocol change sends older players a refusal
(`TReject`) that says which version they need; they are not dropped from a running match, only refused at their next
hello.

## Flags worth setting

- `-addr 127.0.0.1:8300` behind a proxy (below), or `-addr :443 -cert FULLCHAIN.pem -key KEY.pem` alone. The
  certificate files are read once at start; restart to load renewed ones.
- `-max-conns 20000`, `-max-per-addr 8` (`0` none). Behind a proxy every connection comes from the proxy, so set
  `-real-ip-header X-Real-IP` and have the proxy set that header; never set it when clients reach the server directly.
- `-max-rooms 10000`, `-room-ttl 15m` (an idle room without a match closes; its members get `TLeftRoom`).
- `-time-limit 3m` (`0` none): sent to the clients in `TMatchStart`; a match that reaches it ends with reason 3.
- `-tps 20`: ticks per second.
- `-maintenance-file /run/online/maintenance`: the kill switch, below.
- `-drain 5m`: how long running matches may take to finish on a stop.

## systemd

```
# /etc/systemd/system/online-battles.service
[Unit]
Description=Digimon World: Horizon online battles
After=network-online.target
Wants=network-online.target

[Service]
User=online
Group=online
ExecStart=/opt/online/online-server -addr 127.0.0.1:8300 -real-ip-header X-Real-IP \
  -min-version 0.0.12 -referee-dir /opt/online/referee -maintenance-file /run/online/maintenance
RuntimeDirectory=online
Restart=on-failure
RestartSec=2
# a stop waits for running matches (-drain), then closes every connection
KillSignal=SIGTERM
TimeoutStopSec=330
LimitNOFILE=65536
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
```

`systemctl reload` is not supported; a restart is a stop (with the drain) and a start.

## Reverse proxy

nginx, TLS ending at the proxy:

```
server {
    listen 443 ssl;
    server_name online.example.com;
    ssl_certificate     /etc/letsencrypt/live/online.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/online.example.com/privkey.pem;

    location /ws {
        proxy_pass http://127.0.0.1:8300;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;      # the player pings every 15 s
        proxy_buffering off;
    }
    location = /healthz { proxy_pass http://127.0.0.1:8300; }
    location = /metrics { allow 127.0.0.1; deny all; proxy_pass http://127.0.0.1:8300; }
}
```

Caddy does the same with:

```
online.example.com {
    reverse_proxy /ws 127.0.0.1:8300 {
        header_up X-Real-IP {remote_host}
    }
    reverse_proxy /healthz 127.0.0.1:8300
}
```

The player checks the certificate against ISRG Root X1 and X2 (Let's Encrypt) built into it
(`tools/player/online_roots.h`); a certificate from another authority needs its root added there, or `online_ca=FILE`
on the player.

## Health, metrics, kill switch

- `GET /healthz`: `ok`, `ok maintenance` while the kill switch is on, `503 draining` while stopping. Point the uptime
  monitor here.
- `GET /metrics`: plain-text counters in the Prometheus format: `online_connections`, `online_connections_total`,
  `online_connections_refused_total`, `online_connections_dropped_total` (slow clients), `online_rooms`,
  `online_rooms_total`, `online_rooms_expired_total`, `online_matches`, `online_matches_total`, `online_ticks_total`,
  `online_version_rejects_total`, `online_maintenance`. Keep it private (the nginx example allows only the machine).
- **Kill switch**: `touch /run/online/maintenance`. While the file exists no room is created and no match starts
  (`TError` 20, "closed"); running matches finish; connected players stay connected. `rm` it to open again. Checked
  on every create and start, no restart needed.

## Stopping

SIGTERM (or SIGINT): `/healthz` says draining, no room or match starts (as with the kill switch), running matches
play on for up to `-drain`
(5 minutes by default: longer than a match with the default time limit), then every connection is closed with
"going away" and the process exits. The players reconnect with backoff (1 s doubling to 30 s) and come back when the
new process is up; matches do not survive a restart.

## Capacity (measured 2026-12-02, one 16-core machine, server and clients on it)

`go run ./cmd/online-load` (see its first comment): 200 matches (400 WebSocket clients) at 20 ticks a second for 30 s.

- Stand-in referee: 0.42 cores, 57 MB resident, every tick delivered, the longest gap between two ticks 62 ms.
- Real combat module (wazero), the hash over the game's 1800-byte combat state: 2.01 cores, 659 MB resident, every
  tick delivered, the longest gap 56 ms. Plan about 100 matches per core and 3.3 MB per match. (Before, hashing all
  2.4 MB of the module's memory took 11.1 cores.)
