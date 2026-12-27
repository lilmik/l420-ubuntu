/* ld.so has already saved its search path. Keep it out of new child
 * programs, e.g. a shell launched by Ptyxis. Never unset an unrelated path. */
#include <stdlib.h>
#include <string.h>
__attribute__((constructor))
static void application_scope(void)
{
    const char *owned = getenv("L420_GTK_PATH");
    const char *active = getenv("LD_LIBRARY_PATH");
    if (owned && active && !strcmp(owned,active)) {
        unsetenv("L420_GTK_PATH");
        unsetenv("LD_LIBRARY_PATH");
    }
}
