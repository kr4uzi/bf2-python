/* CPython 2.3.4 Win32 built-ins in the order used by the BF2 host.
 * The native thread API is enabled, but the thread module isn't registered.
 */
#include "Python.h"

#define BUILTINS(X) \
    X(signal) X(errno) X(_sre) X(_codecs) X(zipimport) X(_symtable) X(xxsubtype)
#define EXTENSIONS(X) \
    X(gc) X(zlib) X(array) X(cPickle) X(cStringIO) X(itertools) X(md5) \
    X(operator) X(sha) X(strop) X(struct) X(time) X(_weakref) X(_socket) \
    X(math) X(datetime) X(_random)

#define DECLARE(name) extern void init##name(void);
BUILTINS(DECLARE)
EXTENSIONS(DECLARE)
extern void PyMarshal_Init(void);
extern void initimp(void);

#define ENTRY(name) {#name, init##name},
struct _inittab _PyImport_Inittab[] = {
    BUILTINS(ENTRY)
    {"marshal", PyMarshal_Init},
    {"imp", initimp},
    {"__main__", NULL},
    {"__builtin__", NULL},
    {"sys", NULL},
    {"exceptions", NULL},
    EXTENSIONS(ENTRY)
    {0, 0}
};
