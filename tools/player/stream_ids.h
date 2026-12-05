/* The public client ids of the apps Horizon Play signs in with for stream effects. A client id is not a secret (every
 * program that uses it carries it). Never put a client secret here: the sign-ins use the device-code flow of a public
 * client, which has none. Empty: that platform is off. */
#ifndef STREAM_IDS_H
#define STREAM_IDS_H
#define STREAM_TWITCH_CLIENT_ID "38fbl3klwnc7e8ley8un023cl0fahj"
#define STREAM_GOOGLE_CLIENT_ID ""   /* YouTube: waiting for the owner's Google app */
#define STREAM_KICK_CLIENT_ID ""     /* Kick: waiting for the owner's Kick app */
#endif
