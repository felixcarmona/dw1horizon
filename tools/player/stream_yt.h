/* YouTube live chat as a source of stream effects. The streamer signs in once with Google's device flow (a code typed
 * at google.com/device, read-only scope youtube.readonly); the player then finds the channel's live broadcast, reads its
 * chat and turns a "!effectid" message into a request. Nothing is posted to YouTube. Tokens stay on this computer
 * (only the refresh token is stored, in one file). One worker thread; the calls are safe from any thread. */
#ifndef STREAM_YT_H
#define STREAM_YT_H
#include <stddef.h>

typedef const char *(*YtSink)(const char *platform, const char *user, const char *id, int amount);

/* The pure part (tested offline): one liveChatMessages.list reply. For each text message that is just 1, 2 or 3 (a vote) it calls
 * sink("youtube", channelId, "1".."3", 0). Gives back the next page token (nextpage), the wait the server asks for in
 * ms (*poll_ms, 0 if absent) and the number of messages handled; -1 if the text has no "items". first: the
 * first page is the chat's history, skipped (token and wait still read). */
int yt_parse_chat(const char *json, int first, YtSink sink, char *nextpage, size_t np, int *poll_ms);

void yt_start(const char *token_file, const char *client_id, const char *client_secret, YtSink sink, void (*log)(const char *));
void yt_stop(void);
/* begins the sign-in (the panel's Connect button); yt_disconnect deletes the tokens and revokes them */
/* a video (or Premiere) whose live chat is read when the channel has no live broadcast: its id, "" for none */
void yt_set_video(const char *id);
void yt_connect(void);
void yt_disconnect(void);
/* a JSON object for the panel: {"state":"off|idle|code|linked|live|error","code":"ABCD-EFGH","url":"...","message":"..."} */
void yt_status_json(char *out, size_t n);
#endif
