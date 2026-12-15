/* The BF2 Linux host sets the mod search path after Py_Initialize(). */
#include <Python.h>

char *Py_GetPath(void) { return "pylib-2.3.4.zip:scripts"; }
char *Py_GetPrefix(void) { return "<prefix>"; }
char *Py_GetExecPrefix(void) { return "<exec prefix>"; }
char *Py_GetProgramFullPath(void) { return "<full path>"; }
