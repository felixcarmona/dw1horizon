/* The stream effect queue: requests from every platform at once, one shared set of rules. Pure logic with an injected
 * clock, no threads inside: the caller (the network threads and the frame loop) takes the lock around each call. */
#ifndef STREAM_QUEUE_H
#define STREAM_QUEUE_H
#include <stddef.h>
#include <stdint.h>

#define SQ_MAX_QUEUE 64
#define SQ_MAX_RULES 64
#define SQ_MAX_VIEWERS 256

typedef struct {            /* one effect's settings (the config file's row) */
  char id[24];
  int enabled;
  int cooldown_s;           /* between two uses of this effect, all platforms together */
  int per_viewer;           /* uses per viewer in one session (0: no limit) */
  int amount;               /* 0: the effect's default */
} SqRule;

typedef struct { char platform[12], user[40], id[24]; int amount; uint64_t at_ms; } SqItem;

typedef struct {
  SqRule rules[SQ_MAX_RULES]; int nrules;
  int global_gap_s;         /* between any two effects */
  int paused;               /* the emergency switch */
  SqItem q[SQ_MAX_QUEUE]; int qn;
  uint64_t last_ms[SQ_MAX_RULES], last_any_ms;
  struct { char key[56]; uint16_t used[SQ_MAX_RULES]; } viewers[SQ_MAX_VIEWERS]; int nviewers;
} SqState;

typedef enum { SQ_OK = 0, SQ_PAUSED, SQ_UNKNOWN, SQ_OFF, SQ_COOLDOWN, SQ_LIMIT, SQ_FULL } SqReply;

void sq_init(SqState *s);
/* adds a rule (or replaces the one with the id); -1 when the table is full */
int sq_set_rule(SqState *s, const char *id, int enabled, int cooldown_s, int per_viewer, int amount);
/* a viewer asks for an effect: checks the switch, the rule, its cooldown and the viewer's limit, then queues it */
SqReply sq_request(SqState *s, const char *platform, const char *user, const char *id, uint64_t now_ms);
/* a paid effect: like sq_request without the cooldown and the viewer's limit */
SqReply sq_donate(SqState *s, const char *platform, const char *user, const char *id, uint64_t now_ms);
/* The frame loop: the next effect that may run now (the global gap and each effect's cooldown are measured from the
 * moment it runs), or NULL. take=1 removes it. */
const SqItem *sq_next(SqState *s, uint64_t now_ms, int take);
/* an effect could not be applied: the viewer gets the use back */
void sq_refund(SqState *s, const SqItem *it);
const char *sq_reply_text(SqReply r);
#endif
