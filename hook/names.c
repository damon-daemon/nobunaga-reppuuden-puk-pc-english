/* Names at draw time: the game's records keep their Japanese names (officers, castles, provinces, treasures, court
   titles); every string on its way to the screen goes through names_xlat(), which replaces the names found in it from
   a dictionary (build/dict.h, tools/names.py: FNV-1a hash + length of the cp932 key, flags, English).

   All text is drawn by GDI: the EXE's imports of TextOutA, ExtTextOutA, TabbedTextOutA, DrawTextA are hooked here, and
   GetTextExtentPointA, so that the game measures what is drawn.

   Longest key first. Flags: K_ANY matches anywhere; without it (one-kanji names, names that are also words) only with
   no other 2-byte character next to it. K_S family + K_G given name in a row -> "Family Given" (full names of the
   game's people are whole keys; this is for new combinations). A space is added between a name and a Latin letter
   ("clan" right after a name). Columns ("%-16s"): a run of 2+ spaces after a name ends at the byte column it has in the
   Japanese (one byte = one column of the game's fixed-pitch font), but at least one space is left. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall

enum { K_ANY = 1, K_S = 2, K_G = 4, K_ALL = 7, K_P = 8 };
struct dent { u32 h; u8 klen, flags; u32 off; };
#include "dict.h"

static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }
static int kan(const u8 *p) { return lead(p[0]) && p[0] != 0x81; }    /* not a full-width space, bracket, mark */
static int latin(u8 c) { return (c | 32) >= 'a' && (c | 32) <= 'z'; }

static const struct dent *find(const u8 *s, int n, int mask)
{
    u32 h = 0x811c9dc5u;
    int lo = 0, hi = NDICT - 1;
    for (int i = 0; i < n; i++) h = (h ^ s[i]) * 16777619u;
    while (lo < hi) {                        /* DICT is sorted by (h, klen) */
        int m = (lo + hi) / 2;
        if (DICT[m].h < h) lo = m + 1; else hi = m;
    }
    for (; lo < NDICT && DICT[lo].h == h; lo++)
        if (DICT[lo].klen == n) return mask == K_ALL || DICT[lo].flags & mask ? &DICT[lo] : 0;
    return 0;
}

/* the longest key at s (at most n bytes) with one of the flags */
static const struct dent *longest(const u8 *s, int n, int mask)
{
    int len = 0;
    while (len + 1 < n && len < DICT_MAXK && lead(s[len])) len += 2;
    for (; len >= 2; len -= 2) {
        const struct dent *d = find(s, len, mask);
        if (d) return d;
    }
    return 0;
}

/* a princess's name at s, right after a family name, nothing Japanese behind it: key = name + 0x9550 (hime) */
static const struct dent *princess(const u8 *s, int n)
{
    u8 b[12];
    int len = 0;
    while (len + 1 < n && kan(s + len)) {
        if (len > 8) return 0;
        b[len] = s[len]; b[len + 1] = s[len + 1]; len += 2;
    }
    if (!len) return 0;
    b[len] = 0x95; b[len + 1] = 0x50;
    return find(b, len + 2, K_P);
}

/* s (n bytes) -> out (cap bytes, NUL added); returns the length, or -1 if no name was found (out unused) */
int names_xlat(const u8 *s, int n, u8 *out, int cap)
{
    int i = 0, k = 0, hit = 0;
    int start = 0, ostart = 0;               /* of this line, in s / out */
    int glued = -1;                          /* end of the last 2-byte character */
    int last = 0;                            /* last character written; 1 = a name ends here, 0 = 2 bytes */
    while (i < n && k < cap - 4) {
        u8 c = s[i];
        const struct dent *d;
        if (!lead(c) || i + 1 >= n) {
            int sp = 0;
            while (i + sp < n && s[i + sp] == ' ') sp++;
            if (sp > 1 && hit) {
                int want = (i + sp - start) - (k - ostart);
                if (want < 1) want = 1;
                i += sp;
                while (want-- && k < cap - 4) out[k++] = ' ';
                last = ' ';
                continue;
            }
            if (last == 1 && latin(c)) out[k++] = ' ';
            if (last >= 'a' && last <= 'z' && c >= 'A' && c <= 'Z') { out[k++] = ' '; hit = 1; }    /* Latin names typed by the player: "SmithJohn" */
            out[k++] = c;
            last = c;
            i++;
            if (c == '\n') { start = i; ostart = k; }
            continue;
        }
        d = longest(s + i, n - i, K_ANY);
        if (!d && i != glued && (i + 3 >= n || !kan(s + i + 2))) d = find(s + i, 2, K_ALL);
        if (!d && i != glued) {              /* a name that is also a word: alone only */
            int len = 0;
            while (i + len + 1 < n && kan(s + i + len)) len += 2;
            if (len && len <= DICT_MAXK) d = find(s + i, len, K_ALL);
        }
        if (!d && (d = longest(s + i, n - i, K_S)) && !longest(s + i + d->klen, n - i - d->klen, K_G) && !princess(s + i + d->klen, n - i - d->klen)) d = 0;
        if (!d) {
            out[k++] = s[i++];
            out[k++] = s[i++];
            glued = kan(s + i - 2) ? i : -1;
            last = 0;
            continue;
        }
        if (last == 1 || latin((u8)last) || last == ',' || last == '!' || last == '?') out[k++] = ' ';
        for (;;) {
            for (const u8 *e = DICT_EN + d->off; *e && k < cap - 4; e++) out[k++] = *e;
            i += d->klen;
            if (!(d->flags & K_S)) break;
            if ((d = princess(s + i, n - i))) {
                out[k++] = ' ';
                for (const u8 *e = DICT_EN + d->off; *e && k < cap - 4; e++) out[k++] = *e;
                i += d->klen - 2;
                break;
            }
            if (!(d = longest(s + i, n - i, K_G))) break;
            out[k++] = ' ';
        }
        glued = i;
        last = hit = 1;
    }
    out[k] = 0;
    return hit ? k : -1;
}

#define CAP 2048                             /* frame below one page: no stack probe needed */
struct tr { const char *s; int n; char b[CAP]; };
static void xl(struct tr *t, const char *s, int n)
{
    int m;
    t->s = s; t->n = n;
    if (!s) return;
    if (n < 0) for (n = 0; s[n]; n++) ;
    if (n > 1 && n < CAP / 2 && (m = names_xlat((const u8 *)s, n, (u8 *)t->b, CAP)) >= 0) { t->s = t->b; t->n = m; }
}

static BOOL (WINAPI *r_TextOutA)(HANDLE, int, int, const char *, int);
static BOOL (WINAPI *r_ExtTextOutA)(HANDLE, int, int, u32, const void *, const char *, u32, const int *);
static int (WINAPI *r_TabbedTextOutA)(HANDLE, int, int, const char *, int, int, const int *, int);
static int (WINAPI *r_DrawTextA)(HANDLE, const char *, int, void *, u32);
static BOOL (WINAPI *r_GetTextExtentPointA)(HANDLE, const char *, int, void *);

/* font.c: proportional Latin; -1 = not handled */
int lat_size(HANDLE dc, const char *s, int n, void *size);
int lat_ext(HANDLE dc, int x, int y, u32 opt, const void *rc, const char *s, int n);
int lat_draw(HANDLE dc, const char *s, int n, void *rc, u32 fmt);

static BOOL WINAPI h_TextOutA(HANDLE dc, int x, int y, const char *s, int n)
{
    struct tr t;
    xl(&t, s, n);
    if (t.s && lat_ext(dc, x, y, 0, 0, t.s, t.n) >= 0) return 1;
    return r_TextOutA(dc, x, y, t.s, t.n);
}
static BOOL WINAPI h_ExtTextOutA(HANDLE dc, int x, int y, u32 opt, const void *rc, const char *s, u32 n, const int *dx)
{
    struct tr t;
    t.s = s; t.n = (int)n;
    if (!(opt & 0x10)) xl(&t, s, (int)n);    /* ETO_GLYPH_INDEX */
    if (t.s && !(opt & 0x10) && (!dx || t.s != s) && lat_ext(dc, x, y, opt, rc, t.s, t.n) >= 0) return 1;
    return r_ExtTextOutA(dc, x, y, opt, rc, t.s, (u32)t.n, t.s == s ? dx : 0);
}
static int WINAPI h_TabbedTextOutA(HANDLE dc, int x, int y, const char *s, int n, int nt, const int *tabs, int org)
{
    struct tr t;
    xl(&t, s, n);
    return r_TabbedTextOutA(dc, x, y, t.s, t.n, nt, tabs, org);
}
static int WINAPI h_DrawTextA(HANDLE dc, const char *s, int n, void *rc, u32 fmt)
{
    struct tr t;
    xl(&t, s, n);
    int h;
    if (t.s && n < 0 && t.s == s) for (t.n = 0; s[t.n]; t.n++) ;
    if (t.s && (h = lat_draw(dc, t.s, t.n, rc, fmt)) >= 0) return h;
    return r_DrawTextA(dc, t.s, t.n, rc, fmt);
}
static BOOL WINAPI h_GetTextExtentPointA(HANDLE dc, const char *s, int n, void *size)
{
    struct tr t;
    xl(&t, s, n);
    if (t.s && lat_size(dc, t.s, t.n, size) >= 0) return 1;
    return r_GetTextExtentPointA(dc, t.s, t.n, size);
}

/* Texts that a control of Windows draws (USER32 calls GDI past our hooks). Edit boxes keep the Japanese: the game reads them back. */
__declspec(dllimport) int WINAPI GetClassNameA(HANDLE, char *, int);
__declspec(dllimport) HANDLE WINAPI GetDlgItem(HANDLE, int);
extern int log_on;
void hook_str(const char *pre, const char *s);
void hook_note(const char *s, u32 a, u32 b);
int WINAPI h_SendMessageA(HANDLE, u32, u32, u32);
static BOOL (WINAPI *r_SetWindowTextA)(HANDLE, const char *);
static BOOL (WINAPI *r_SetDlgItemTextA)(HANDLE, int, const char *);

static const char *control(HANDLE w, const char *s, struct tr *t)
{
    char c[32];
    if (!s) return s;
    xl(t, s, -1);
    if (t->s == s || !GetClassNameA(w, c, sizeof c)) return s;
    if (log_on) { hook_str("control", c); hook_str("  text", t->s); }
    if ((c[0] | 32) == 'e' && (c[1] | 32) == 'd') {
        int n = 0, max = h_SendMessageA(w, 0xd5 /* EM_GETLIMITTEXT */, 0, 0);
        while (t->s[n]) n++;
        if (log_on) hook_note("  edit: limit, length", max, n);
        /* the title offered for a saved game, "<name>  1P": free text, not read back as a name. Too long: "Family G. 1P" */
        if (n > 2 && t->s[n - 1] == 'P' && t->s[n - 2] >= '1' && t->s[n - 2] <= '8') {
            char *b = t->b;                  /* t->s, as a name was found */
            int i = 0, k;
            if (n <= max) return b;
            while (b[i] && b[i] != ' ') i++;
            if (b[i] == ' ' && latin((u8)b[i + 1]) && i + 6 <= max) {
                k = i + 2; b[k++] = '.'; b[k++] = ' '; b[k++] = b[n - 2]; b[k++] = 'P'; b[k] = 0;
                return b;
            }
        }
        return s;
    }
    {                                        /* location bar "<clan> <full name>": the clan once */
        int n = 0, i = 0;
        while (t->s[n] && t->s[n] != ' ') n++;
        if (n && t->s[n] == ' ') {
            while (i <= n && t->s[n + 1 + i] == t->s[i]) i++;
            if (i > n && t->s[n + 1 + i]) return t->s + n + 1;
        }
    }
    return t->s;
}
const char *static_text(HANDLE w, const char *s, char *b);   /* font.c */
extern int (WINAPI *r_SendMessageA)(HANDLE, u32, u32, u32);
int WINAPI h_SendMessageA(HANDLE, u32, u32, u32);

static BOOL WINAPI h_SetWindowTextA(HANDLE w, const char *s)
{
    struct tr t;
    char b[128];
    s = control(w, s, &t);
    return r_SetWindowTextA(w, static_text(w, s, b));
}
static BOOL WINAPI h_SetDlgItemTextA(HANDLE d, int id, const char *s)
{
    struct tr t;
    char b[128];
    s = control(GetDlgItem(d, id), s, &t);
    return r_SetDlgItemTextA(d, id, static_text(GetDlgItem(d, id), s, b));
}
/* USER32 writes the number itself: only the font is changed here */
static BOOL (WINAPI *r_SetDlgItemInt)(HANDLE, int, u32, BOOL);
static BOOL WINAPI h_SetDlgItemInt(HANDLE d, int id, u32 v, BOOL sgn)
{
    char b[128];
    static_text(GetDlgItem(d, id), "0", b);
    return r_SetDlgItemInt(d, id, v, sgn);
}

/* Wine: when an adviser's message over a command dialog closes, the main window comes to the front and covers the dialog
   it owns: the game seems stuck. Windows keeps owned windows above their owner; here the dialog is raised again. */
__declspec(dllimport) HANDLE WINAPI GetWindow(HANDLE, u32);
__declspec(dllimport) BOOL WINAPI SetWindowPos(HANDLE, HANDLE, int, int, int, int, u32);
static BOOL (WINAPI *r_DestroyWindow)(HANDLE);
static void raise_popup(HANDLE w)
{
    HANDLE p = w ? GetWindow(w, 6 /* GW_ENABLEDPOPUP */) : 0;
    if (log_on) hook_note("  popup of", (u32)w, (u32)p);
    if (p && p != w) SetWindowPos(p, 0, 0, 0, 0, 0, 0x13 /* NOSIZE | NOMOVE | NOACTIVATE */);
}
static BOOL WINAPI h_DestroyWindow(HANDLE w)
{
    HANDLE o = GetWindow(w, 4 /* GW_OWNER */);
    BOOL r = r_DestroyWindow(w);
    if (log_on && o) hook_note("  destroyed, owner", (u32)w, (u32)o);
    if (o) raise_popup(o);
    return r;
}

/* Wine: a click on the map puts the main window above the panels it owns (small map, castle panel, command dialogs): still
   open, only hidden. After a mouse message, owned windows found below their owner go back above it, in their order.
   Windows never lets an owned window fall below: nothing is found there. */
__declspec(dllimport) BOOL WINAPI IsWindowVisible(HANDLE);
__declspec(dllimport) HANDLE WINAPI GetParent(HANDLE);
__declspec(dllimport) int WINAPI GetWindowLongA(HANDLE, int);
static void raise_owned(HANDLE w)
{
    HANDLE a[16];
    int n = 0;
    while (w && GetWindowLongA(w, -16 /* GWL_STYLE */) & 0x40000000 /* WS_CHILD: the map is a view in the main window */) w = GetParent(w);
    if (!w) return;
    for (HANDLE p = GetWindow(w, 2 /* GW_HWNDNEXT */); p && n < 16; p = GetWindow(p, 2))
        if (GetWindow(p, 4 /* GW_OWNER */) == w && IsWindowVisible(p)) a[n++] = p;
    if (n && log_on) hook_note("  owned windows raised", (u32)w, n);
    while (n) SetWindowPos(a[--n], 0, 0, 0, 0, 0, 0x13);
}
static int (WINAPI *r_DispatchMessageA)(const u32 *);
static int WINAPI h_DispatchMessageA(const u32 *msg)
{
    HANDLE w = (HANDLE)msg[0];
    u32 m = msg[1];
    int r = r_DispatchMessageA(msg);
    if ((m >= 0x200 && m <= 0x206) || (m >= 0xa0 && m <= 0xa6)) raise_owned(w);
    return r;
}

/* Wine: the "?" of a window title asks for the page in the second help window ("Nobu8.hlp >2nd"); Wine's viewer takes that
   as the file name and does not find it. There the suffix is left out (the page opens in the main help window). */
__declspec(dllimport) HANDLE WINAPI GetModuleHandleA(const char *);
__declspec(dllimport) void *WINAPI GetProcAddress(HANDLE, const char *);
static BOOL (WINAPI *r_WinHelpA)(HANDLE, const char *, u32, u32);
static BOOL WINAPI h_WinHelpA(HANDLE w, const char *file, u32 cmd, u32 data)
{
    char b[300];
    int n = 0;
    HANDLE nt = GetModuleHandleA("ntdll.dll");
    if (file && nt && GetProcAddress(nt, "wine_get_version")) {
        while (file[n] && file[n] != '>' && n < 299) { b[n] = file[n]; n++; }
        if (file[n] == '>') {
            while (n && b[n - 1] == ' ') n--;
            b[n] = 0;
            file = b;
        }
    }
    return r_WinHelpA(w, file, cmd, data);
}

struct hook { const char *dll, *fn; void *ours; void **real; };
#define H(dll, f) { dll, #f, (void *)h_##f, (void **)&r_##f }
const struct hook NAME_HOOKS[] = {
    H("GDI32.dll", TextOutA), H("GDI32.dll", ExtTextOutA), H("GDI32.dll", GetTextExtentPointA),
    H("USER32.dll", TabbedTextOutA), H("USER32.dll", DrawTextA),
    H("USER32.dll", SetWindowTextA), H("USER32.dll", SetDlgItemTextA), H("USER32.dll", SendMessageA),
    H("USER32.dll", SetDlgItemInt), H("USER32.dll", DestroyWindow), H("USER32.dll", DispatchMessageA),
    H("USER32.dll", WinHelpA), { 0, 0, 0, 0 } };
