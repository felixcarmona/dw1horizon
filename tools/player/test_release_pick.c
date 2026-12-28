/* cc -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -o /tmp/rp tools/player/test_release_pick.c tools/player/release_pick.c && /tmp/rp
 * The listing is the one of tools/test_desktop_patcher.py test_beta_channel_takes_the_newest_published_release and of
 * tools/player/BetaChannelTest.py: the three players of the beta channel must pick the same release from it. */
#include "release_pick.h"
#include <stdio.h>
#include <string.h>

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

/* a release as GitHub writes it: nested objects and arrays, strings with quotes and braces inside, many assets */
static void release(char *out, size_t n, const char *tag, const char *name, int draft, int pre, int assets) {
  size_t k = (size_t)snprintf(out, n, "{\"url\":\"https://api.github.com/x\",\"author\":{\"login\":\"a\",\"name\":\"v9.9.9\"},"
                              "\"tag_name\":\"%s\",\"name\":\"%s\",\"draft\":%s,\"prerelease\":%s,\"body\":\"} ] [ \\\"tag_name\\\":\\\"v9.9.9\\\" {\","
                              "\"assets\":[", tag, name, draft ? "true" : "false", pre ? "true" : "false");
  for (int i = 0; i < assets; i++)
    k += (size_t)snprintf(out + k, n - k, "%s{\"name\":\"update-%d.zst\",\"tag_name\":\"v9.9.9\",\"uploader\":{\"id\":1}}", i ? "," : "", i);
  snprintf(out + k, n - k, "]}");
}

static int pick(const char *const *rel, int count, char *tag) {
  static char json[1 << 20];
  size_t k = (size_t)snprintf(json, sizeof json, "[");
  for (int i = 0; i < count; i++) k += (size_t)snprintf(json + k, sizeof json - k, "%s%s", i ? "," : "", rel[i]);
  snprintf(json + k, sizeof json - k, "]");
  return rp_pick(json, strlen(json), tag, 64);
}

int main(void) {
  static char r[8][20000];
  const char *rel[8];
  char tag[64] = "";
  release(r[0], sizeof r[0], "v0.0.19", "Horizon 0.0.19", 1, 0, 3);              /* a draft */
  release(r[1], sizeof r[1], "v0.0.18", "Horizon 0.0.18 beta (withdrawn)", 0, 1, 3);
  release(r[2], sizeof r[2], "v0.0.17", "Horizon 0.0.17 beta", 0, 1, 140);       /* the beta: 140 assets, as a real cut has */
  release(r[3], sizeof r[3], "v0.0.16", "Horizon 0.0.16", 0, 0, 140);
  release(r[4], sizeof r[4], "v0.0.15", "Horizon 0.0.15", 0, 0, 3);
  for (int i = 0; i < 5; i++) rel[i] = r[i];
  CHECK(pick(rel, 5, tag) == 0 && !strcmp(tag, "v0.0.17"));/* not the draft, not the withdrawn */
  /* a promoted beta: the same tag, now stable: still it (no loop, nothing newer) */
  release(r[2], sizeof r[2], "v0.0.17", "Horizon 0.0.17", 0, 0, 140);
  CHECK(pick(rel, 5, tag) == 0 && !strcmp(tag, "v0.0.17"));
  /* no beta newer than stable: the stable one */
  const char *only[3] = {r[3], r[4], r[1]};
  CHECK(pick(only, 3, tag) == 0 && !strcmp(tag, "v0.0.16"));
  /* a numeric (not text) order: 0.0.9 < 0.0.10 */
  release(r[5], sizeof r[5], "v0.0.9", "Horizon 0.0.9", 0, 0, 1);
  release(r[6], sizeof r[6], "v0.0.10", "Horizon 0.0.10", 0, 0, 1);
  const char *two[2] = {r[5], r[6]};
  CHECK(pick(two, 2, tag) == 0 && !strcmp(tag, "v0.0.10"));
  /* nothing usable: a draft only, a odd tag, an empty list, an error body, a cut text */
  const char *none[1] = {r[0]};
  CHECK(pick(none, 1, tag) == -1);
  release(r[7], sizeof r[7], "nightly", "Horizon nightly", 0, 1, 1);
  const char *odd[1] = {r[7]};
  CHECK(pick(odd, 1, tag) == -1);
  CHECK(rp_pick("[]", 2, tag, sizeof tag) == -1);
  static const char err[] = "{\"message\":\"API rate limit exceeded\"}";
  CHECK(rp_pick(err, strlen(err), tag, sizeof tag) == -1);
  static const char cut[] = "[{\"tag_name\":\"v0.0.5\",\"na";
  CHECK(rp_pick(cut, strlen(cut), tag, sizeof tag) == -1);   /* cut short: no release ended */
  int v[3];
  CHECK(rp_version("v1.22.3", v) == 0 && v[0] == 1 && v[1] == 22 && v[2] == 3);
  CHECK(rp_version("v1.2.3-rc1", v) == -1 && rp_version("1.2.3", v) == -1 && rp_version("v1.2", v) == -1);
  printf(fails ? "release_pick: %d FAILED\n" : "release_pick: ok\n", fails);
  return fails != 0;
}
