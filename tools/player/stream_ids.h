/* The public client ids of the apps Horizon Play signs in with for stream effects. A client id is not a secret (every
 * program that uses it carries it). Never put a client secret here: the sign-ins use the device-code flow of a public
 * client, which has none. Empty: that platform is off. */
#ifndef STREAM_IDS_H
#define STREAM_IDS_H
#define STREAM_TWITCH_CLIENT_ID "38fbl3klwnc7e8ley8un023cl0fahj"
#define STREAM_GOOGLE_CLIENT_ID "26807220506-k6ickaf71fc1e4vumgfj47qon9n9ju9g.apps.googleusercontent.com"   /* YouTube */
/* Google's token step for this kind of client asks for a secret that is not a secret in practice, but this repository
 * is public: it is given at build time (-DSTREAM_GOOGLE_CLIENT_SECRET=\"...\"), never written here. */
#ifndef STREAM_GOOGLE_CLIENT_SECRET
#define STREAM_GOOGLE_CLIENT_SECRET ""
#endif
#define STREAM_KICK_CLIENT_ID ""     /* Kick: waiting for the owner's Kick app */
#endif
