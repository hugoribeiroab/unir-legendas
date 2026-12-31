/* Programa principal do .app: liga o Python embutido e chama inicio.py.
 * Só usa arquivos de dentro do pacote; nada do computador é lido ou exigido. */
#include <Python.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TENTAR(x) do { status = (x); if (PyStatus_Exception(status)) goto falha; } while (0)

static PyStatus acrescentar(PyConfig *c, const char *raiz, const char *resto) {
    char caminho[PATH_MAX * 2];
    snprintf(caminho, sizeof caminho, "%s/%s", raiz, resto);
    wchar_t *w = Py_DecodeLocale(caminho, NULL);
    if (!w) return PyStatus_NoMemory();
    PyStatus s = PyWideStringList_Append(&c->module_search_paths, w);
    PyMem_RawFree(w);
    return s;
}

int main(int argc, char **argv) {
    char bruto[PATH_MAX], raiz[PATH_MAX], recursos[PATH_MAX + 32], tmp[PATH_MAX + 64];
    uint32_t tamanho = sizeof bruto;
    if (_NSGetExecutablePath(bruto, &tamanho) != 0 || !realpath(bruto, raiz)) return 1;
    for (int i = 0; i < 2; i++) {  /* tira /MacOS/<nome>: sobra .../Contents */
        char *barra = strrchr(raiz, '/');
        if (!barra) return 1;
        *barra = 0;
    }
    snprintf(recursos, sizeof recursos, "%s/Resources", raiz);
    snprintf(tmp, sizeof tmp, "%s/lib/tcl9.0", recursos);
    setenv("TCL_LIBRARY", tmp, 1);
    snprintf(tmp, sizeof tmp, "%s/lib/tk9.0", recursos);
    setenv("TK_LIBRARY", tmp, 1);

    PyStatus status;
    PyPreConfig pre;
    PyPreConfig_InitIsolatedConfig(&pre);
    pre.utf8_mode = 1;
    status = Py_PreInitialize(&pre);
    if (PyStatus_Exception(status)) Py_ExitStatusException(status);

    PyConfig c;
    PyConfig_InitIsolatedConfig(&c);
    c.site_import = 0;
    c.write_bytecode = 0;
    c.module_search_paths_set = 1;
    TENTAR(PyConfig_SetBytesString(&c, &c.program_name, bruto));
    TENTAR(PyConfig_SetBytesString(&c, &c.executable, bruto));
    TENTAR(PyConfig_SetBytesString(&c, &c.home, recursos));
    c.parse_argv = 0;  /* os argumentos são do app (--autoteste), não do Python */
    TENTAR(PyConfig_SetBytesArgv(&c, argc, argv));
    TENTAR(acrescentar(&c, raiz, "Resources/app.zip"));
    TENTAR(acrescentar(&c, raiz, "Resources/python.zip"));
    TENTAR(acrescentar(&c, raiz, "Frameworks/python/modulos"));
    TENTAR(Py_InitializeFromConfig(&c));
    PyConfig_Clear(&c);
    int erro = PyRun_SimpleString("import inicio");
    if (Py_FinalizeEx() < 0) erro = 1;
    return erro ? 1 : 0;

falha:
    PyConfig_Clear(&c);
    Py_ExitStatusException(status);
}
