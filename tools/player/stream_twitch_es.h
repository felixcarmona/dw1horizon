/* Twitch bits and channel points as sources of stream effects. The streamer signs in once (Twitch's device flow: a code
 * typed at twitch.tv/activate, scopes bits:read and channel:read:redemptions, read-only); the player then listens to
 * EventSub over a WebSocket for the channel's cheers and reward redemptions. A cheer calls sink("twitch", user,
 * "$bits", bits); a redemption whose reward title (lowercase, a leading "!" ignored) is an effect's id calls
 * sink("twitch", user, id, 0). Nothing is posted or changed on Twitch. Tokens stay on this computer. */
#ifndef STREAM_TWITCH_ES_H
#define STREAM_TWITCH_ES_H
#include <stddef.h>
#include "stream_yt.h"

/* The pure part (tested offline): one EventSub message. Returns 1 for a welcome (the session id is copied to session),
 * 2 when the server asks to reconnect, 3 when a notification was handled, 0 otherwise. */
int tes_parse(const char *json, YtSink sink, char *session, size_t sn);

void tes_start(const char *token_file, const char *client_id, YtSink sink, void (*log)(const char *));
void tes_stop(void);
void tes_connect(void);
void tes_disconnect(void);
void tes_status_json(char *out, size_t n);   /* same shape as yt_status_json */
#endif
