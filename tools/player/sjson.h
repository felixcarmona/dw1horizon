/* A small read-only JSON accessor for the stream adapters: look a value up by a dotted path ("items.0.snippet.title")
 * in a JSON text, no tree built. Strings are unescaped (\uXXXX to UTF-8). Not a validator: it trusts the platforms'
 * replies enough to skip what it does not read, and never reads past the NUL. */
#ifndef SJSON_H
#define SJSON_H
#include <stddef.h>
/* the value's text start (a pointer into json) or NULL; path "" is the whole text */
const char *sj_find(const char *json, const char *path);
/* a string value, unescaped into out; 0 found, -1 missing or not a string. A number or boolean is copied as written. */
int sj_str(const char *json, const char *path, char *out, size_t n);
/* a number; 0 found, -1 missing */
int sj_num(const char *json, const char *path, double *out);
/* the number of elements of an array, -1 if not an array */
int sj_count(const char *json, const char *path);
#endif
