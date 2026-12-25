/* Build once with 2.3.4 headers, then load each release via its BF2 SONAME. */
#include "host.h"
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv)
{
    int failed;
    if (argc != 2 || strncmp(Py_GetVersion(), argv[1], strlen(argv[1])))
        return 1;
    printf("2.3 host loaded %s\n", Py_GetVersion());
    Py_NoSiteFlag = 1;
    Py_VerboseFlag = 0;
    Py_Initialize();
    if (!init_host()) {
        PyErr_Print();
        return 1;
    }
    failed = PyRun_SimpleString("import re\n") || test_host();
    Py_Finalize();
    return failed != 0;
}
