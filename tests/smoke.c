/* Exercise each packaged runtime through the native embedding API. */
#include "host.h"
#include <stdio.h>
#include <string.h>

int main(void)
{
    int failed;
    static const char test[] =
        "import sys, host, _socket, zipimport, zlib, math, datetime, re\n"
        "assert re.__file__.startswith('pylib-2.3.4.zip')\n"
        "assert zlib.decompress(zlib.compress('BF2')) == 'BF2'\n"
        "assert '_socket' in sys.builtin_module_names\n"
#if PY_MINOR_VERSION == 3
        "names = ('signal errno _sre _codecs zipimport _symtable xxsubtype marshal imp '\n"
        "         '__main__ __builtin__ sys exceptions gc zlib array cPickle cStringIO '\n"
        "         'itertools md5 operator sha strop struct time _weakref _socket math '\n"
        "         'datetime _random').split()\n"
        "names.sort()\n"
        "assert sys.builtin_module_names == tuple(names), sys.builtin_module_names\n"
        "assert 'nt' not in sys.modules and 'posix' not in sys.modules\n"
        "assert not hasattr(sys.modules.get('os'), 'path')\n"
        "import bf2_os\n"
        "assert 'nt' not in sys.modules and 'posix' not in sys.modules\n"
        "assert sys.builtin_module_names == tuple(names)\n"
        "import os\n"
#ifdef _WIN32
        "assert os.name == 'nt' and os.path.join('a', 'b') == 'a\\\\b'\n"
#else
        "assert os.name == 'posix' and os.path.join('a', 'b') == 'a/b'\n"
#endif
        "assert not hasattr(os, 'getcwd')\n"
#else
        "import os, thread, threading, json, select, unicodedata\n"
#ifdef _WIN32
        "assert os.name == 'nt', os.name\n"
#else
        "assert os.name == 'posix', os.name\n"
#endif
        "print 'sys.platform=%s os.name=%s' % (sys.platform, os.name)\n"
#endif
        "import socket\n"
        "assert socket.__file__.startswith('pylib-2.3.4.zip')\n"
        "sock = socket.socket()\n"
        "sock.close()\n"
#ifdef _WIN32
        "assert sys.platform == 'win32', sys.platform\n"
#elif defined(__linux__)
#if PY_MINOR_VERSION == 3
        "assert sys.platform == 'unknown', sys.platform\n"
#else
        "assert sys.platform == 'linux2', sys.platform\n"
#endif
        "assert sys.maxunicode == 65535\n"
        "assert sys.path == ['pylib-2.3.4.zip', 'scripts']\n"
        "s = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)\n"
        "s.settimeout(2)\n"
        "s.bind(('127.0.0.1', 0))\n"
        "assert s.sendto('bf2', s.getsockname()) == 3\n"
        "assert s.recvfrom(16)[0] == 'bf2'\n"
        "s.close()\n"
        "import gc\n"
        "gc.collect()\n"
#endif
#ifdef Py_TRACE_REFS
        "assert hasattr(sys, 'gettotalrefcount')\n"
#else
        "assert not hasattr(sys, 'gettotalrefcount')\n"
#endif
        ;

    printf("Loaded %s\n", Py_GetVersion());
    if (strncmp(Py_GetVersion(), PY_VERSION " ", strlen(PY_VERSION) + 1))
        return 1;
    Py_NoSiteFlag = 1;
    Py_Initialize();
#ifdef _WIN32
    PySys_SetPath("pylib-2.3.4.zip;python");
#endif
    if (!init_host()) {
        PyErr_Print();
        return 1;
    }
    failed = test_host() || PyRun_SimpleString(test);
    Py_Finalize();
    return failed != 0;
}
