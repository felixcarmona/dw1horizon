#include "stream_queue.h"
#include <string.h>
#include <stdio.h>

void sq_init(SqState *s) { memset(s, 0, sizeof *s); s->global_gap_s = 5; }

static int find_rule(const SqState *s, const char *id) {
  for (int i = 0; i < s->nrules; i++) if (!strcmp(s->rules[i].id, id)) return i;
  return -1;
}
int sq_set_rule(SqState *s, const char *id, int enabled, int cooldown_s, int per_viewer, int amount) {
  int i = find_rule(s, id);
  if (i < 0) { if (s->nrules >= SQ_MAX_RULES || strlen(id) >= sizeof s->rules[0].id) return -1; i = s->nrules++; }
  snprintf(s->rules[i].id, sizeof s->rules[i].id, "%s", id);
  s->rules[i].enabled = enabled; s->rules[i].cooldown_s = cooldown_s;
  s->rules[i].per_viewer = per_viewer; s->rules[i].amount = amount;
  return i;
}
/* the same name on two platforms is two viewers */
static int viewer(SqState *s, const char *platform, const char *user, int create) {
  char key[56]; snprintf(key, sizeof key, "%s:%s", platform, user);
  for (int i = 0; i < s->nviewers; i++) if (!strcmp(s->viewers[i].key, key)) return i;
  if (!create || s->nviewers >= SQ_MAX_VIEWERS) return -1;
  memset(&s->viewers[s->nviewers], 0, sizeof s->viewers[0]);
  snprintf(s->viewers[s->nviewers].key, sizeof s->viewers[0].key, "%s", key);
  return s->nviewers++;
}

SqReply sq_request(SqState *s, const char *platform, const char *user, const char *id, uint64_t now_ms) {
  if (s->paused) return SQ_PAUSED;
  int r = find_rule(s, id);
  if (r < 0) return SQ_UNKNOWN;
  const SqRule *rule = &s->rules[r];
  if (!rule->enabled) return SQ_OFF;
  /* the cooldown also counts the effects still waiting, so a burst of the same one cannot fill the queue */
  uint64_t last = s->last_ms[r];
  for (int i = 0; i < s->qn; i++) if (!strcmp(s->q[i].id, id)) last = now_ms;
  if (rule->cooldown_s > 0 && last && now_ms < last + (uint64_t)rule->cooldown_s * 1000) return SQ_COOLDOWN;
  int v = viewer(s, platform, user, 1);
  if (rule->per_viewer > 0 && v >= 0 && s->viewers[v].used[r] >= rule->per_viewer) return SQ_LIMIT;
  if (s->qn >= SQ_MAX_QUEUE) return SQ_FULL;
  SqItem *it = &s->q[s->qn++];
  snprintf(it->platform, sizeof it->platform, "%s", platform);
  snprintf(it->user, sizeof it->user, "%s", user);
  snprintf(it->id, sizeof it->id, "%s", id);
  it->amount = rule->amount; it->at_ms = now_ms;
  if (v >= 0) s->viewers[v].used[r]++;
  return SQ_OK;
}

const SqItem *sq_next(SqState *s, uint64_t now_ms, int take) {
  static SqItem out;
  if (s->paused || !s->qn) return NULL;
  if (s->last_any_ms && now_ms < s->last_any_ms + (uint64_t)s->global_gap_s * 1000) return NULL;
  out = s->q[0];
  if (take) {
    memmove(&s->q[0], &s->q[1], (size_t)(s->qn - 1) * sizeof s->q[0]); s->qn--;
    int r = find_rule(s, out.id);
    if (r >= 0) s->last_ms[r] = now_ms;
    s->last_any_ms = now_ms;
  }
  return &out;
}

void sq_refund(SqState *s, const SqItem *it) {
  int r = find_rule(s, it->id), v = viewer(s, it->platform, it->user, 0);
  if (r >= 0 && v >= 0 && s->viewers[v].used[r]) s->viewers[v].used[r]--;
  if (r >= 0) s->last_ms[r] = 0;   /* an effect that did not run does not start its cooldown */
}

const char *sq_reply_text(SqReply r) {
  static const char *t[] = { "queued", "paused", "unknown effect", "turned off", "cooling down", "limit reached", "queue full" };
  return r <= SQ_FULL ? t[r] : "?";
}

/* a paid effect (a donation): the switch and the effect's own on/off still count, the cooldown and the per-viewer limit do
 * not (the viewer paid), and it waits in the queue until the game is free */
SqReply sq_donate(SqState *s, const char *platform, const char *user, const char *id, uint64_t now_ms) {
  if (s->paused) return SQ_PAUSED;
  int r = find_rule(s, id);
  if (r < 0) return SQ_UNKNOWN;
  if (!s->rules[r].enabled) return SQ_OFF;
  if (s->qn >= SQ_MAX_QUEUE) return SQ_FULL;
  SqItem *it = &s->q[s->qn++];
  snprintf(it->platform, sizeof it->platform, "%s", platform);
  snprintf(it->user, sizeof it->user, "%s", user);
  snprintf(it->id, sizeof it->id, "%s", id);
  it->amount = s->rules[r].amount; it->at_ms = now_ms;
  return SQ_OK;
}
