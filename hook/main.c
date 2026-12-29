/* Our koeidev.dll for Nobunaga no Yabou Reppuuden with Power-Up Kit (Windows, DVD-ROM version): runtime patches of Nobu8.exe.

   The game imports one function (CheckMemory) of koeidev.dll. Ours takes that name, the player's original is renamed to
   koeidevj.dll and serves the calls (export forwarders, exports.def). No file of the game is changed, and since only this
   game has a koeidev.dll, Wine loads ours without an override. The loader runs our DllMain before the EXE's first
   instruction: patches (exepatch.c) and import table hooks (names.c) go in there. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall
__declspec(dllimport) HANDLE WINAPI GetModuleHandleA(const char *);
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);

void log_init(HANDLE self);                  /* log.c: TEXTLOG.TXT, only if it exists */
void hook_note(const char *s, u32 a, u32 b);
void exe_patches(u8 *base);                  /* exepatch.c */
extern int patch_ok, patch_bad;
struct hook { const char *dll, *fn; void *ours; void **real; };
extern const struct hook NAME_HOOKS[], RSRC_HOOKS[], DATA_HOOKS[];     /* names.c, rsrc.c, datafiles.c */
void data_init(HANDLE self);                 /* datafiles.c */

#define GAME_STAMP 951456146u                /* Nobu8.exe PE timestamp (2000-02-25) */

static int streqi(const char *a, const char *b)
{
    for (;; a++, b++) {
        if ((*a | 0x20) != (*b | 0x20)) return 0;
        if (!*a) return 1;
    }
}

static void **import_slot(u8 *base, const char *dll, const char *fn)
{
    u32 pe = *(u32 *)(base + 0x3c), irva = *(u32 *)(base + pe + 0x80);
    for (u32 *d = (u32 *)(base + irva); d[3]; d += 5) {
        if (!streqi((const char *)(base + d[3]), dll) || !d[0]) continue;
        u32 *names = (u32 *)(base + d[0]);
        for (int i = 0; names[i]; i++)
            if (!(names[i] & 0x80000000) && streqi((const char *)(base + names[i] + 2), fn))
                return (void **)(base + d[4]) + i;
    }
    return 0;
}

static void hooks(u8 *exe, const struct hook *h)
{
    for (; h->dll; h++) {
        void **s = import_slot(exe, h->dll, h->fn);
        u32 old;
        if (!s) { hook_note(h->fn, 0, 0); continue; }
        *h->real = *s;
        VirtualProtect(s, 4, 0x04, &old);
        *s = h->ours;
        VirtualProtect(s, 4, old, &old);
    }
}

BOOL WINAPI DllMain(HANDLE inst, u32 reason, void *res)
{
    (void)res;
    if (reason == 1) {
        u8 *exe = GetModuleHandleA(0);       /* not the PEB: Windows 95 / 98 have none */
        log_init(inst);
        if (exe != (u8 *)0x400000 || *(u32 *)(exe + *(u32 *)(exe + 0x3c) + 8) != GAME_STAMP) {
            hook_note("not the known Nobu8.exe", (u32)exe, 0);
            return 1;
        }
        exe_patches(exe);
        hook_note("exe patches ok/bad", patch_ok, patch_bad);
        hooks(exe, NAME_HOOKS);
        hooks(exe, RSRC_HOOKS);
        hooks(exe, DATA_HOOKS);
        data_init(inst);
    }
    return 1;
}
