/* Twitch chat as a source of stream effects: the streamer types their channel name, the player reads the channel's
 * chat anonymously (Twitch's IRC over WebSocket, the read-only "justinfan" login: no account, no token, nothing is
 * posted) and turns a "!effectid" message into a request. */
#ifndef STREAM_TWITCH_H
#define STREAM_TWITCH_H
#include <stddef.h>
#include "stream_yt.h"   /* YtSink */

/* The pure part (tested offline): text from the IRC socket, one or more lines. A PRIVMSG that is just 1, 2 or 3 (a vote) calls
 * sink("twitch", user-id, "1".."3", 0). pong gets "PONG ..." (to send back) when the server pinged, else "". Returns the
 * number of votes handled. */
int tw_parse(const char *text, YtSink sink, char *pong, size_t pn);

void tw_start(const char *channel_file, YtSink sink, void (*log)(const char *));
void tw_stop(void);
/* set the channel (letters, digits, underscore) and connect; "" disconnects and forgets it. 0 done, -1 bad name */
int tw_set_channel(const char *name);
void tw_status_json(char *out, size_t n);
#endif
