/* Twitch bits and channel points as sources of stream effects. The streamer signs in once (Twitch's device flow: a code
 * typed at twitch.tv/activate, scopes bits:read, channel:read:redemptions and channel:manage:redemptions); the player then listens to
 * EventSub over a WebSocket for the channel's cheers and reward redemptions. A cheer calls sink("twitch", user,
 * "$bits", bits); a redemption whose reward title (lowercase, a leading "!" ignored) is an effect's id calls
 * sink("twitch", user, id, 0). It can also create the channel's reward list (one reward per effect, from the panel) and marks each redemption
 * fulfilled when the effect was queued, or cancelled (points refunded) when it was refused (cooldown, pause, full queue). Tokens stay on this computer. */
#ifndef STREAM_TWITCH_ES_H
#define STREAM_TWITCH_ES_H
#include <stddef.h>
#include "stream_yt.h"

/* The pure part (tested offline): one EventSub message. Returns 1 for a welcome (the session id is copied to session),
 * 2 when the server asks to reconnect, 3 when a notification was handled, 0 otherwise. */
int tes_parse(const char *json, YtSink sink, char *session, size_t sn);

/* the last redemption handled by tes_parse (its reward and redemption ids, the sink's reply), for the refund step */
typedef struct { int valid; char id[64], reward[64], reply[64]; } TesRedemption;
const TesRedemption *tes_last_redemption(void);
void tes_clear_redemption(void);
/* rewards to create: "id|prompt|cost" lines separated by newlines; done on the worker, the result is in the status */
void tes_create_rewards(const char *spec);

void tes_start(const char *token_file, const char *client_id, YtSink sink, void (*log)(const char *));
void tes_stop(void);
void tes_connect(void);
void tes_disconnect(void);
void tes_status_json(char *out, size_t n);   /* same shape as yt_status_json */
#endif
