/* English menus, dialogs, string tables: build/rsrc.h (tools/rsrc.py) holds the changed resources. MFC reads resources with
   FindResource + LoadResource + LockResource (+ SizeofResource); a resource handle is the address of the data entry in the
   mapped .rsrc, so LoadResource gives out our copy for the entries we know. LoadStringA and LoadMenuA look inside USER32,
   past our hooks: answered here. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef void *HANDLE;
#define WINAPI __stdcall
struct res { u32 type, id, entry, size; const u8 *data; };
#include "rsrc.h"
#define NRES (sizeof RES / sizeof *RES)

static HANDLE (WINAPI *r_LoadResource)(HANDLE, HANDLE);
static u32 (WINAPI *r_SizeofResource)(HANDLE, HANDLE);
static int (WINAPI *r_LoadStringA)(HANDLE, u32, char *, int);
static HANDLE (WINAPI *r_LoadMenuA)(HANDLE, const char *);
__declspec(dllimport) HANDLE WINAPI LoadMenuIndirectA(const void *);

static HANDLE WINAPI h_LoadResource(HANDLE m, HANDLE r)
{
    for (u32 i = 0; i < NRES; i++) if (RES[i].entry == (u32)r) return (HANDLE)RES[i].data;
    return r_LoadResource(m, r);
}
static u32 WINAPI h_SizeofResource(HANDLE m, HANDLE r)
{
    for (u32 i = 0; i < NRES; i++) if (RES[i].entry == (u32)r) return RES[i].size;
    return r_SizeofResource(m, r);
}
static int WINAPI h_LoadStringA(HANDLE inst, u32 id, char *buf, int cap)
{
    if ((!inst || inst == (HANDLE)0x400000) && cap > 0)
        for (u32 i = 0; i < NRES; i++)
            if (RES[i].type == 6 && RES[i].id == (id >> 4) + 1) {
                const u16 *p = (const u16 *)RES[i].data;
                int n, k;
                for (k = id & 15; k; k--) p += *p + 1;
                n = *p++;
                for (k = 0; k < n; k++) if (p[k] > 0x7e) return r_LoadStringA(inst, id, buf, cap);   /* kept Japanese */
                if (!n) break;
                for (k = 0; k < n && k < cap - 1; k++) buf[k] = (char)p[k];
                buf[k] = 0;
                return k;
            }
    return r_LoadStringA(inst, id, buf, cap);
}
static HANDLE WINAPI h_LoadMenuA(HANDLE inst, const char *name)
{
    if (inst == (HANDLE)0x400000)
        for (u32 i = 0; i < NRES; i++)
            if (RES[i].type == 4 && RES[i].id == (u32)name) return LoadMenuIndirectA(RES[i].data);
    return r_LoadMenuA(inst, name);
}

struct hook { const char *dll, *fn; void *ours; void **real; };
#define H(dll, f) { dll, #f, (void *)h_##f, (void **)&r_##f }
const struct hook RSRC_HOOKS[] = {
    H("KERNEL32.dll", LoadResource), H("KERNEL32.dll", SizeofResource),
    H("USER32.dll", LoadStringA), H("USER32.dll", LoadMenuA), { 0, 0, 0, 0 } };
