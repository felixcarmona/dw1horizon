/* The beta channel's pick from GitHub's release list (docs/release/releasing.md "Beta, then stable"): the same rule as
 * tools/patcher/desktop.py beta_release() and BetaChannel.java. Plain C, no program-specific calls. */
#ifndef RELEASE_PICK_H
#define RELEASE_PICK_H
#include <stddef.h>
/* json: the text of GET /repos/OWNER/NAME/releases?per_page=N. Takes the highest vX.Y.Z over every release that is not a
 * draft and whose title does not say "withdrawn" (a published beta counts, a stable release too: a beta newer than
 * stable wins, otherwise the stable one does). The tag goes in out. Returns 0 when one was found, -1 when none. */
int rp_pick(const char *json, size_t len, char *out, size_t n);
/* the version triple of "vX.Y.Z" (exactly that, nothing after): 0, or -1 */
int rp_version(const char *tag, int v[3]);
#endif
