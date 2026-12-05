# Stream effects: viewers act on the game (plan)

Status (2026-12-05): the game patch, the effect engine, the queue and the player side are built and tested (the player
runs them with `--stream PORT`: `tools/player/stream_host.c`, a loopback-only HTTP server whose every request needs
the key in `stream-key.txt`, and effects applied between frames; checked in the real player, queue to RAM). YouTube is built (`stream_yt.c`: Google device-flow sign-in, finds the live broadcast, reads chat votes (1, 2 or 3); HTTPS client `ows_http`, roots for Google, Twitch and Kick, JSON reader `sjson.c`; the sign-in start was checked against the real Google, the chat part against recorded replies only). Twitch is built too (`stream_twitch.c`: anonymous read-only chat over IRC/WebSocket, the streamer only types the channel name; tested live against Twitch's chat server, votes from recorded lines). TikTok works through the local input (`/effect` with the key: TikFinity, Streamer.bot and similar). Kick: tried 2026-12-05 and dropped: the chat-room number is public (`kick.com/api/v2/channels/NAME`, field `chatroom.id`) but the old Pusher key is refused ("not in this cluster") and Kick's site now offers `pusher` and `centrifugo` providers through `/v1/realtime/auth`, so an unofficial reader needs reverse-engineering again, or the official webhooks through a relay. The config file is built (`stream-config.txt` next to the key: `profile=calm|balanced|chaos`, `gap=`, `effect=enabled,cooldown,per_viewer,amount`; the panel switches profiles) and so is the OBS overlay (`/overlay?key=...`, a transparent browser source that polls `/events`). Donations: YouTube Super Chats and Super Stickers arrive as `$money` (hundredths of the viewer's currency) and Twitch cheers as `$bits`; `stream_twitch_es.c` signs the streamer in with Twitch's device flow (bits:read, channel:read:redemptions; the code step was checked against real Twitch) and listens to EventSub; a redemption whose reward title is an effect id fires it. Tiers (`money=100:bits,500:feast`, `bits=...`) map an amount to an effect, skip cooldown and viewer limits, and wait in the queue until the game is free. The panel's "Create the reward list" makes one channel-point reward per enabled effect (title = the effect id with a capital; 300 points good, 500 neutral, 800 bad; the streamer edits costs on Twitch) and every redemption is marked fulfilled when queued or cancelled (points back) when refused (scope channel:manage:redemptions; a token made before it must connect again). Not done: the EventSub and rewards HTTP parts are only tested with recorded messages, never against a real Affiliate channel. Rule (2026-12-05): a chat message never acts on the game, good or bad. Chat only votes 1/2/3 in a vote the streamer opens (panel button, or `autovote=MINUTES` in the config; `vote=SECONDS`); the winner is queued. Effects otherwise come from donations (Super Chat, bits), channel-point rewards and the local input (TikFinity gifts). Viewer names reach the overlay (adapters send `key\x1fname`). Still open:  in the overlay (the adapters only pass ids), Kick. YouTube quota: 10 000 units a day for the whole Google project, a chat poll costs 5 (15 s apart = about 3 h of one stream a day), so a quota extension must be asked before many streamers use it.

**Design as built (it replaces the game-side applier below).** The game carries no effect code: a 48-byte table inside
`MOD_QS` (patch "Stream effects: a table in the quick-save mailbox...") gives the player the addresses of the
partner's care record and stats, the bits and the four "player is free" words, plus the two struct sizes. The player
(`tools/player/stream.c`) finds the marker "HZST", checks the sizes, and applies the effects itself between frames, only
when the player is free (the quick-save rule). So there is no heap cost beyond those 48 bytes, no overlay and no limit on
the catalogue. Effects can only write fields (care, stats, bits); anything needing game logic would go through a request
word like the quick saves'. Checked live against the real game: attach ok, free in the world, 8 effects applied on a
real save, values held. Still to verify in play: that `poop` and `hunger` show their bubbles (their meaning is read from
the code, not seen). Goal: a streamer connects Horizon Play to their channel and
viewers trigger effects on the partner and the game, plug and play, on Twitch, YouTube, Kick and TikTok.

## What already exists and is reused

- `tools/player/online_ws.c`: a WebSocket client (ws:// and wss:// with mbedTLS), blocking, one network thread.
- `tools/player/online_queue.h`: a mailbox in the 8 MB machine's extra RAM at 0x80700000, written by the host only
  when a mode is on, checked by magic in the game, reset after a quick load or reset (`online_mailbox_reset`).
  The lobby block (0x80700C00) shows the pattern: `cmd`, `cmd_seq` from the game, `cmd_done` from the host.
- `mod_lab_menu.inc` (Cheats): the care and stat field table and its bounds rules. Effects reuse those rules, not
  raw pokes.

## Contract between host and game (a new block, "stream")

A block in the extra RAM with its own magic, built like the lobby block and placed where nothing else is (check
`online.h`: mailbox 0x80700000-0x80700BFF, lobby from 0xC00, dress code at 0x80760000, dress variables near
0x80708110). Fields: magic and version (host, written only when stream mode is on); `safe` (game: 1 only at a point
where an effect can run); `seq`/`done` (host/game); `effect` id and two arguments (host); `result` (game: applied,
refused, or not now). The game applies one effect per frame at a safe point and answers; the host keeps the rest
queued. Never while `OQ_GAME_ONLINE` is set (a write during a lockstep fight desyncs it). A 2 MB console never touches
the block (same guard as the mailbox).

Heap: stream mode only runs on Horizon Play, which always gives the machine 8 MB, so the effects' code does not go
in the main exe. It follows the online battles' `olDress` precedent: linked into an overlay, copied to the extra RAM
(above 2 MB, a fixed address with a magic word written last), and called through a small hook that checks the magic.
The exe only pays for the hook, so the catalogue can be large. On a 2 MB console the magic is absent and nothing runs.

Why a game-side applier and not host pokes: the host cannot know that a video, a menu or a screen change is running,
and addresses for the partner's care and stats must be identical in all eight language builds (to be measured with
`tools/xref.py` on each full-build ELF). Its heap cost has to be measured: every byte of the main exe counts.

## Host side (tools/player)

1. An effect queue with cooldowns, per-viewer limits, a pause switch and a refund path when an effect cannot run.
2. A local input (WebSocket on 127.0.0.1) taking `{"effect": "...", "user": "..."}`: the test panel, and the way
   TikTok, Streamer.bot, TikFinity or SAMMI plug in.
3. A JSON config (effects, prices, cooldowns, durations, profiles) with safe defaults; the in-player panel edits it.
4. One network thread per platform adapter, like `online_net.c`; the frame loop only moves effects into the block.
5. A CA bundle for the platforms: `online_roots.h` has only the ISRG roots, which do not cover Twitch, Google or Kick.
   Check the bundle's licence against `THIRD-PARTY.md`, or use each system's store.
6. A small HTTPS request helper (OAuth, Helix) on top of the TLS code, and a JSON parser (check what is vendored).

## Several platforms at once

Streamers often broadcast to several platforms together (multistream), so the adapters are independent and all run
at the same time: each has its own thread and pushes into one shared effect queue. The queue does not care where an
effect came from:

- Cooldowns, the global gap between effects and the pause switch are shared across platforms.
- Per-viewer limits are keyed by platform and user name.
- A chat vote adds up the votes of every platform.
- A refund goes back to the platform the effect came from.
- The overlay and the log show who triggered it and from which platform.
- One platform failing or disconnecting does not touch the others; the panel shows each one's state.
- The same viewer on two platforms is two viewers (no way to know otherwise).

## Platform adapters (order: Twitch, YouTube, Kick, TikTok)

These notes are from memory; each adapter starts by reading the platform's official documentation.

| Platform | Source of effects | Open questions |
|---|---|---|
| Twitch | EventSub WebSocket: channel point redemptions, cheers, chat. Device-code login. The program creates the rewards through Helix | Only the client that created a reward can update it or refund its redemptions. Channel points need an Affiliate or Partner channel |
| YouTube | Live chat messages (commands) and Super Chats. Limited-input device login | No channel points. Check the scopes allowed in device flow and the daily quota polling chat costs |
| Kick | Chat commands and kicks | Official events may need a public webhook URL, which a local app cannot offer. Alternatives: the unofficial chat socket, or a relay on our own server |
| TikTok | Through the local input (TikFinity or similar) | As far as known there is no official live-events API; third-party libraries depend on reverse-engineered signing. To be verified before any adapter |

Channel points and a "create rewards" button exist only on Twitch. On the others effects map to chat commands or paid
events.

## Needs from the owner

- Developer apps registered on Twitch, Google and Kick (one client id each; no client secret in the public repo, device
  or PKCE flows). Until then the adapters build against config placeholders.
- A decision on Kick: unofficial socket or a relay on our server.
- A decision on TikTok: local input only, if the check confirms there is no official API.

## Effects (first list)

Story safety is the first rule. An effect may only touch the partner's care and stats, bits, ordinary consumables,
cosmetics and short timed input changes. It never touches story or event flags, the map or position, NPC state, who
is recruited, key items or the save. So there is no teleport to a random screen (it can skip or break a story
scene) and no forced evolution. Timed effects also undo themselves before any save is written.

Good: feast (hunger), pampering (mood, discipline), rest (tiredness, mild illness), blessing (HP, MP), a small capped
bits rain, a food or medicine gift, +1 to one random stat. Bad: hunger, laziness, a poop now, a mild curable cold,
tiredness, a small tax with a floor, inverted controls or slow speed for 30 s, a wild battle (off by default, only in free roaming, with no script
running and away from any story trigger). Chaotic: palette swap, language surprise, random music, a viewer's message
in a text box, a chat vote.

Never: death or old age, forced evolution, deleting or overwriting a save, a teleport, anything that sets or clears a story flag, anything that blocks a recruit or a story
scene, bits without a cap (no repeatable bits-to-bits loop, see the economy rule). Effects wait for a safe state
(no video, menu, save or transition), timed effects undo themselves, caps are not configurable.

## Order of work

1. The block's layout and the game-side applier with 3 or 4 effects; heap measured in all eight languages.
2. The host queue, config and local input, with a panel to fire effects by hand; run in the emulator in Docker.
3. Twitch, then YouTube, then Kick, each with recorded-message fixtures through a test driver like
   `test_online_net.c`, no network.
4. The rest of the effects; the Android build keeps compiling (behind a CMake option).
5. Before the PR: full-language build and heap check.
