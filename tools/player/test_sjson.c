#include "sjson.h"
#include <stdio.h>
#include <string.h>
static int bad;
#define CHK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
int main(void) {
  const char *j = "{\"a\":1,\"nextPageToken\":\"tok/+=\",\"items\":[{\"id\":\"x\",\"snippet\":{\"displayMessage\":\"!hambre \\u00e9\\ud83d\\ude00 \\\"q\\\"\",\"n\":[1,2,{\"z\":3}]}},{\"id\":\"y\"}],\"o\":{},\"e\":[],\"t\":true}";
  char s[128]; double d;
  CHK(!sj_str(j, "nextPageToken", s, sizeof s) && !strcmp(s, "tok/+="));
  CHK(!sj_str(j, "items.0.id", s, sizeof s) && !strcmp(s, "x"));
  CHK(!sj_str(j, "items.1.id", s, sizeof s) && !strcmp(s, "y"));
  CHK(sj_str(j, "items.2.id", s, sizeof s) < 0);
  CHK(!sj_str(j, "items.0.snippet.displayMessage", s, sizeof s) && !strcmp(s, "!hambre \xc3\xa9\xf0\x9f\x98\x80 \"q\""));
  CHK(!sj_num(j, "items.0.snippet.n.2.z", &d) && d == 3);
  CHK(!sj_num(j, "a", &d) && d == 1);
  CHK(sj_count(j, "items") == 2 && sj_count(j, "e") == 0 && sj_count(j, "snippet") < 0);
  CHK(!sj_str(j, "t", s, sizeof s) && !strcmp(s, "true"));
  CHK(sj_str(j, "o.q", s, sizeof s) < 0 && sj_str(j, "nope", s, sizeof s) < 0);
  CHK(sj_str("{\"a\":\"cut", "a", s, sizeof s) == 0);   /* a cut text does not run past the NUL */
  CHK(sj_find("{\"a\":", "a") == NULL);
  CHK(sj_count("[1,2", "") < 0);
  printf(bad ? "FAILED\n" : "sjson ok\n"); return bad;
}
