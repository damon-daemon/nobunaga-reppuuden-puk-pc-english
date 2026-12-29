/* Proportional Latin text. The game draws with a fixed-pitch Japanese font (MS Mincho, height -16: 8 px per letter); English
   needs less. The draw hooks (names.c) hand their strings to lat_ext / lat_draw / lat_size: if the font in the DC is such a
   font (Shift-JIS, fixed pitch by name), the string is drawn in runs: Japanese in the game's font, Latin in LATIN_FACE,
   condensed, on the same baseline.
   The game lays its columns out with spaces and printf widths, one byte = one half-width cell:
   - in a text with columns (2 or more spaces, or spaces at its start) digits keep the cell of the game's font, so "%5d"
     ends where it did;
   - after a run of 2 or more spaces (or spaces at the start of the text) the next character is at its byte column, or one
     space after the text before it if that is further right.
   Everything not understood (other fonts, tabs, '&' prefixes, odd alignments) goes to GDI as it is: return -1. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall
typedef struct { int l, t, r, b; } RECT;
typedef struct { int cx, cy; } SIZE;
typedef struct { int h, w, esc, ori, weight; u8 it, ul, so, cs, op, cp, q, pf; char face[32]; } LOGFONT;
typedef struct { int h, asc, desc, il, el, ave, max, wt, ov, ax, ay; u8 first, last, def, brk, it, ul, so, pf, cs, pad[3]; } TM;
#define G(ret, f, args) __declspec(dllimport) ret WINAPI f args;
G(HANDLE, CreateFontIndirectA, (const LOGFONT *))
G(HANDLE, SelectObject, (HANDLE, HANDLE))
G(HANDLE, GetCurrentObject, (HANDLE, u32))
G(int, GetObjectA, (HANDLE, int, void *))
G(BOOL, GetTextMetricsA, (HANDLE, TM *))
G(BOOL, GetTextExtentPoint32A, (HANDLE, const char *, int, SIZE *))
G(BOOL, ExtTextOutA, (HANDLE, int, int, u32, const RECT *, const char *, u32, const int *))
G(u32, GetTextAlign, (HANDLE))
G(u32, SetTextAlign, (HANDLE, u32))
G(int, GetBkMode, (HANDLE))
G(int, SaveDC, (HANDLE))
G(BOOL, RestoreDC, (HANDLE, int))
G(int, IntersectClipRect, (HANDLE, int, int, int, int))

#define LATIN_FACE "Arial"
#ifndef LAT_H
#define LAT_H 14                             /* sixteenths of the game font's height */
#endif
#ifndef LAT_W
#define LAT_W 6                              /* average letter width, sixteenths of the height */
#endif

extern int log_on;
void hook_str(const char *pre, const char *s);
void hook_note(const char *s, u32 a, u32 b);

struct lat {
    LOGFONT key;
    HANDLE font, jfont;
    int cell, h, dy;                         /* half-width cell, line height, y offset of the Latin font */
    int adv[128];
};
#define NLAT 12
static struct lat LAT[NLAT];
static int nlat;

static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }
static int same(const void *a, const void *b, int n)
{
    const u8 *p = a, *q = b;
    while (n--) if (*p++ != *q++) return 0;
    return 1;
}

static struct lat *lat_of(HANDLE dc)
{
    LOGFONT f, k;
    TM a, b;
    SIZE z;
    HANDLE old;
    struct lat *l;
    int i, n;
    for (u32 j = 0; j < sizeof k; j++) ((u8 *)&k)[j] = 0;
    if (!GetObjectA(GetCurrentObject(dc, 6 /* OBJ_FONT */), sizeof f, &f)) return 0;
    k = f;
    for (i = 0; i < 32 && f.face[i]; i++) ;
    for (; i < 32; i++) k.face[i] = 0;
    for (i = 0; i < nlat; i++) if (same(&LAT[i].key, &k, sizeof k)) return LAT[i].font ? &LAT[i] : 0;
    if (nlat == NLAT) return 0;
    l = &LAT[nlat++];
    l->key = k;
    if (log_on) { hook_str("font", k.face); hook_note("  height, charset/weight", k.h, k.cs << 16 | k.weight); }
    /* "MS " in full-width letters, then not the full-width P of the proportional faces; "MS Gothic", "MS Mincho" */
    if (k.esc || !((same(k.face, "\x82\x6c\x82\x72 ", 5) && !same(k.face + 5, "\x82\x6f", 2))
                   || same(k.face, "MS Gothic", 10) || same(k.face, "MS Mincho", 10))) return 0;
    GetTextMetricsA(dc, &a);
    GetTextExtentPoint32A(dc, "0", 1, &z);
    l->cell = z.cx;
    l->h = a.h;
    n = a.h - a.il;                          /* em height */
    f.h = -((n * LAT_H + 8) / 16);
    f.w = (n * LAT_W + 8) / 16;
    f.cs = 0; f.pf = 0x22 /* VARIABLE_PITCH | FF_SWISS */; f.op = 0; f.cp = 0; f.q = 0;
    for (i = 0; i < 32; i++) f.face[i] = 0;
    for (i = 0; LATIN_FACE[i]; i++) f.face[i] = LATIN_FACE[i];
    if (!(l->font = CreateFontIndirectA(&f))) return 0;
    old = SelectObject(dc, l->font);
    GetTextMetricsA(dc, &b);
    l->dy = a.asc - b.asc;
    for (i = 32; i < 127; i++) {
        char c = (char)i;
        GetTextExtentPoint32A(dc, &c, 1, &z);
        l->adv[i] = z.cx - b.ov;
    }
    SelectObject(dc, old);
    if (log_on) for (i = 32; i < 127; i += 2) hook_note("  adv", i, l->adv[i] << 16 | (i < 126 ? l->adv[i + 1] : 0));
    if (log_on) { hook_note("  cell, height", l->cell, l->h); hook_note("  latin height, dy", b.h, l->dy); hook_note("  a, m", l->adv['a'], l->adv['m']); }
    return l;
}

/* one line of text at x, y (top left); draw = 0: only measure. Returns the width. */
static int line(HANDLE dc, struct lat *l, int x, int y, const char *str, int n, int draw)
{
    const u8 *s = (const u8 *)str;
    int i = 0, w = 0, dx[256], cells = n && s[0] == ' ';
    for (int j = 0; j + 1 < n; j++) if (s[j] == ' ' && s[j + 1] == ' ') cells = 1;
    while (i < n) {
        int j = i, k = 0, rw = 0;
        if (s[i] == ' ') {
            while (j < n && s[j] == ' ') j++;
            if (j - i > 1 || !i) {
                int col = j * l->cell, sp = i ? l->adv[' '] : 0;
                w = col > w + sp ? col : w + sp;
            } else w += l->adv[' '];
        } else if (s[i] > 32 && s[i] < 127) {
            HANDLE old = 0;
            for (; j < n && s[j] > 32 && s[j] < 127 && k < 256; j++, k++) {
                dx[k] = cells && s[j] >= '0' && s[j] <= '9' ? l->cell : l->adv[s[j]];
                rw += dx[k];
            }
            if (draw) {
                old = SelectObject(dc, l->font);
                ExtTextOutA(dc, x + w, y + l->dy, 0, 0, str + i, k, dx);
                SelectObject(dc, old);
            }
            w += rw;
        } else {
            SIZE z;
            while (j < n && !(s[j] >= 32 && s[j] < 127)) j += lead(s[j]) && j + 1 < n ? 2 : 1;
            GetTextExtentPoint32A(dc, str + i, j - i, &z);
            if (draw) ExtTextOutA(dc, x + w, y, 0, 0, str + i, j - i, 0);
            w += z.cx;
        }
        i = j;
    }
    return w;
}

static int plain(const char *s, int n)       /* has Latin text, no control characters */
{
    int r = 0;
    for (int i = 0; i < n; i++) {
        u8 c = (u8)s[i];
        if (lead(c)) { i++; continue; }
        if (c < 32 && c != '\n' && c != '\r') return 0;
        if (c > 32 && c < 127) r = 1;
    }
    return r;
}

static void trace(const char *what, HANDLE dc, int x, int y, const char *s, int n, u32 fmt)
{
    char b[200];
    int i;
    if (!log_on || !s) return;
    for (i = 0; i < n && i < 199; i++) b[i] = s[i] == '\n' ? '|' : s[i];
    b[i] = 0;
    hook_note(what, (u32)x << 16 | (y & 0xffff), fmt);
    hook_str(" ", b);
    (void)dc;
}

int lat_size(HANDLE dc, const char *s, int n, SIZE *z)
{
    struct lat *l = lat_of(dc);
    trace("size", dc, 0, 0, s, n, l != 0);
    if (!l || !plain(s, n)) return -1;
    z->cx = line(dc, l, 0, 0, s, n, 0);
    z->cy = l->h;
    return 1;
}

int lat_ext(HANDLE dc, int x, int y, u32 opt, const RECT *rc, const char *s, int n)
{
    struct lat *l = lat_of(dc);
    u32 al = GetTextAlign(dc);
    int w, save = 0;
    trace("ext", dc, x, y, s, n, opt | al << 8 | (l != 0) << 16);
    if (!l || !plain(s, n) || al & ~6u) return -1;     /* left / right / centre, top */
    w = line(dc, l, 0, 0, s, n, 0);
    if ((al & 6) == 6) x -= w / 2; else if (al & 2) x -= w;
    if (opt & 2 && rc) ExtTextOutA(dc, 0, 0, 2, rc, "", 0, 0);
    else if (GetBkMode(dc) == 2) { RECT b = { x, y, x + w, y + l->h }; ExtTextOutA(dc, 0, 0, 2, &b, "", 0, 0); }
    if (opt & 4 && rc) { save = SaveDC(dc); IntersectClipRect(dc, rc->l, rc->t, rc->r, rc->b); }
    SetTextAlign(dc, 0);
    line(dc, l, x, y, s, n, 1);
    SetTextAlign(dc, al);
    if (save) RestoreDC(dc, save);
    return 1;
}

/* the next line of s: its length; *next = where the one after it starts. width > 0: wrapped at spaces */
static int cut(HANDLE dc, struct lat *l, const char *s, int n, int width, int *next)
{
    int e = 0, sp = -1;
    while (e < n && s[e] != '\n' && s[e] != '\r') {
        int k = lead((u8)s[e]) && e + 1 < n ? 2 : 1;
        if (width > 0 && e) {
            if (s[e] == ' ') sp = e;
            else if (line(dc, l, 0, 0, s, e + k, 0) > width) {
                if (sp > 0) { *next = sp + 1; return sp; }
                if (k == 2 || lead((u8)s[e - 1])) { *next = e; return e; }
            }
        }
        e += k;
    }
    *next = e;
    if (e < n) *next += e + 1 < n && s[e] == '\r' && s[e + 1] == '\n' ? 2 : 1;
    return e;
}

/* Messages: tools/tl.py wraps with room for the longest names and writes its own breaks as " \n". Here, with the names in
   place, the words are filled again into lines as long as the longest one was (never more lines). The paper scroll of the
   event scenes has a larger bold font and a fixed width: SCROLL_W. Returns the length in out, or 0 = text left as it is. */
#define SCROLL_W 340
#define FLOW 1024
static int reflow(HANDLE dc, struct lat *l, const char *s, int n, char *out)
{
    int scroll = l->key.h == -18 && l->key.weight == 700, soft = 0, w = 0, i, o = 0, o0 = 0, gap = 0;
    if (n > FLOW - 1) return 0;
    for (i = 0; i + 1 < n; i++) {
        if (s[i] == ' ' && s[i + 1] == ' ') return 0;
        if (s[i] == ' ' && s[i + 1] == '\n') soft = 1;
    }
    if (!soft && !scroll) return 0;
    for (i = 0; i < n; ) {                                     /* the longest line */
        int e = i, k;
        while (e < n && s[e] != '\n') e++;
        k = line(dc, l, 0, 0, s + i, e > i && s[e - 1] == ' ' ? e - 1 - i : e - i, 0);
        if (k > w) w = k;
        i = e + 1;
    }
    if (scroll) w = SCROLL_W;
    for (i = 0; i < n; ) {
        int e = i;
        if (s[i] == '\n' && (!i || s[i - 1] != ' ')) { out[o++] = '\n'; o0 = o; gap = 0; i++; continue; }
        if (s[i] == ' ' || s[i] == '\n') { gap = o > o0; i++; continue; }
        while (e < n && s[e] != ' ' && s[e] != '\n') e++;
        if (gap) out[o++] = ' ';
        for (int j = i; j < e; j++) out[o + j - i] = s[j];
        if (gap && line(dc, l, 0, 0, out + o0, o - o0 + e - i, 0) > w) { out[o - 1] = '\n'; o0 = o; }
        o += e - i;
        gap = 0;
        i = e;
    }
    return o;
}

int lat_draw(HANDLE dc, const char *s, int n, RECT *rc, u32 f)
{
    struct lat *l = lat_of(dc);
    char flow[FLOW];
    int i, y, nl = 0, max = 0, save = 0, width, h;
    trace("draw", dc, rc->l, rc->t, s, n, f | (l != 0) << 28);
    if (!l || !plain(s, n) || f & ~0xd37u || GetTextAlign(dc)) return -1;
    if (!(f & 0x800)) for (i = 0; i < n; i++) if (s[i] == '&') return -1;
    width = f & 0x10 && !(f & 0x20) ? rc->r - rc->l : 0;
    if (!width && !(f & 0x20) && (i = reflow(dc, l, s, n, flow))) { s = flow; n = i; }
    for (i = 0; i < n; nl++) {
        int nx, e = cut(dc, l, s + i, n - i, width, &nx), w = line(dc, l, 0, 0, s + i, e, 0);
        if (w > max) max = w;
        i += nx;
    }
    h = nl * l->h;
    if (f & 0x400) {                         /* DT_CALCRECT */
        rc->r = rc->l + max;
        rc->b = rc->t + h;
        return h;
    }
    y = rc->t;
    if (f & 0x20) { if (f & 4) y += (rc->b - rc->t - h) / 2; else if (f & 8) y = rc->b - h; }
    if (!(f & 0x100)) { save = SaveDC(dc); IntersectClipRect(dc, rc->l, rc->t, rc->r, rc->b); }
    for (i = 0; i < n; y += l->h) {
        int nx, e = cut(dc, l, s + i, n - i, width, &nx), w = line(dc, l, 0, 0, s + i, e, 0), x = rc->l;
        if (f & 1) x += (rc->r - rc->l - w) / 2; else if (f & 2) x = rc->r - w;
        if (GetBkMode(dc) == 2) { RECT b = { x, y, x + w, y + l->h }; ExtTextOutA(dc, 0, 0, 2, &b, "", 0, 0); }
        line(dc, l, x, y, s + i, e, 1);
        i += nx;
    }
    if (save) RestoreDC(dc, save);
    return h;
}

/* Static controls draw their text themselves (USER32, past the hooks): they get the Latin font while their text is
   English, and a copy of the game's font back when it is not (or has columns of spaces). */
G(HANDLE, GetDC, (HANDLE))
G(int, ReleaseDC, (HANDLE, HANDLE))
G(int, SendMessageA, (HANDLE, u32, u32, u32))
G(int, GetClassNameA, (HANDLE, char *, int))
G(int, GetWindowTextA, (HANDLE, char *, int))
G(int, GetWindowLongA, (HANDLE, int))

static HANDLE static_font(HANDLE w, HANDLE cur, const char *s)      /* the font for text s, or 0 = leave it */
{
    char c[16];
    HANDLE dc, old;
    struct lat *l = 0;
    int i, n, col = 0, jp = 0, txt = 0;
    if (!cur) return 0;
    n = GetClassNameA(w, c, sizeof c);
    if (n == 15 && c[3] == 'T' || n == 11 && c[3] == 'H') s = "Tab";    /* SysTabControl32, SysHeader32: all labels are English */
    else if (n != 6 || !((c[0] | 32) == 's' && (c[2] | 32) == 'a' || (c[0] | 32) == 'b' && (c[2] | 32) == 't')) return 0;
    for (i = 0; i < nlat; i++) if (LAT[i].font == cur) l = &LAT[i];
    if (!l) {
        if (!(dc = GetDC(0))) return 0;
        old = SelectObject(dc, cur);
        l = lat_of(dc);
        SelectObject(dc, old);
        ReleaseDC(0, dc);
        if (!l) return 0;
    }
    for (n = 0; s[n]; n++) {
        if ((u8)s[n] >= 127) jp = 1;
        if (s[n] == ' ' && s[n + 1] == ' ' && txt) col = 1;
        if (s[n] != ' ') txt = 1;
    }
    if (jp || col || !n) {
        if (cur != l->font) return 0;
        if (!l->jfont) l->jfont = CreateFontIndirectA(&l->key);
        return l->jfont;
    }
    return cur == l->font ? 0 : l->font;
}
/* before SetWindowText: sets the font; returns the text. Spaces at the start ("%4d") become as many of the narrower Latin
   spaces as fill the same width, so that numbers end where they did (b: 128 bytes). */
const char *static_text(HANDLE w, const char *s, char *b)
{
    static char hard[FLOW];                  /* " \n" (see reflow) -> "\n": USER32 would draw the space */
    HANDLE cur, f;
    int i, n, sp, k = 0;
    for (i = n = sp = 0; s && s[i] && n < FLOW - 1; i++) if (s[i] == ' ' && s[i + 1] == '\n') sp = 1; else hard[n++] = s[i];
    if (sp && !s[i]) { hard[n] = 0; s = hard; }
    if (!s || !(cur = (HANDLE)SendMessageA(w, 0x31 /* WM_GETFONT */, 0, 0))) return s;
    f = static_font(w, cur, s);
    if (f) SendMessageA(w, 0x30 /* WM_SETFONT */, (u32)f, 0);
    else f = cur;
    for (sp = 0; s[sp] == ' '; sp++) ;
    if (!sp || !s[sp]) return s;
    for (i = 0; i < nlat && LAT[i].font != f; i++) ;
    if (i == nlat) return s;
    for (n = sp; s[n]; n++) k += LAT[i].adv[s[n] & 127];
    k = (n * LAT[i].cell - k) / LAT[i].adv[' '];      /* rounded down: a text wider than its field goes to a second line, not seen (Spirit in battles) */
    if (k < 0) k = 0;
    if (k + n - sp > 127) return s;
    for (i = 0; i < k; i++) b[i] = ' ';
    while (sp <= n) b[i++] = s[sp++];
    return b;
}
int (WINAPI *r_SendMessageA)(HANDLE, u32, u32, u32);
int WINAPI h_SendMessageA(HANDLE w, u32 m, u32 wp, u32 lp)
{
    if (log_on && (m == 0x101b || m == 0x1201 || m == 0x101e || m == 0x1204 || m == 0x1307)) {
        const int *c = (const int *)lp;
        hook_note(m == 0x101b ? "LVM_INSERTCOLUMN" : m == 0x1201 ? "HDM_INSERTITEM" : m == 0x1307 ? "TCM_INSERTITEM" : "column width", wp, m == 0x101e ? lp : m == 0x1201 ? c[1] : c[2]);
        if (m == 0x101b && c[0] & 4) hook_str("  ", (const char *)c[3]);
        if (m == 0x1201 && c[0] & 2) hook_str("  ", (const char *)c[2]);
    }
    if (m == 0x101b && lp && (((const int *)lp)[0] & 6) == 6) {      /* list column with a width and a heading */
        const char *h = (const char *)((const int *)lp)[3], *h0 = h != (const char *)-1 ? h : 0;
        int c[8], i, k = 14;                 /* 14: margins of a heading */
        for (i = 0; i < 6; i++) c[i] = ((const int *)lp)[i];
        for (i = 0; i < nlat && LAT[i].cell != 8; i++) ;
        if (i < nlat && h && h != (const char *)-1) for (; *h; h++) k += (u8)*h < 127 && (u8)*h >= 32 ? LAT[i].adv[(u8)*h] : 8;
        i = !(GetWindowLongA(w, -16) & 4 /* LVS_SINGLESEL */);      /* several choices: the game draws check boxes before the names */
        if (i && wp == 1 && c[2] == 0x50) c[2] = 0x40;                     /* the wide first number makes room for them */
        if (c[2] == 0x68) c[2] = i ? 0x90 : 0x80;       /* names of people, castles: 6 kanji -> 122 px of text */
        if (c[2] == 0x58 && h0 && h0[0] == 'P' && h0[1] == 'o' && h0[2] == 's' && h0[3] == 't' && !h0[4]) c[2] = 0x88;   /* "Constable of Shimotsuke" */
        if (c[2] && c[2] < k) c[2] = k;
        return r_SendMessageA(w, m, wp, (u32)c);
    }
    if (m == 0x30 && wp) {
        char b[256];
        HANDLE f;
        b[0] = 0;
        GetWindowTextA(w, b, sizeof b);
        if ((f = static_font(w, (HANDLE)wp, b))) wp = (u32)f;
    }
    return r_SendMessageA(w, m, wp, lp);
}
