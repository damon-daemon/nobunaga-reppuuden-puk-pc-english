#!/bin/bash
# Build our koeidev.dll -> ../build/koeidev.dll. Inputs in ../build: patches.h (tools/patchgen.py), dict.h (tools/names.py),
# rsrc.h (tools/rsrc.py). Needs clang, lld-link, llvm-dlltool. -march=pentium, version 4.0: Windows 95 loads and runs it.
set -e
cd "$(dirname "$0")"; B=../build; mkdir -p $B
printf 'LIBRARY KERNEL32.dll\nEXPORTS\nGetModuleFileNameA@12\nCreateFileA@28\nWriteFile@20\nGetFileAttributesA@4\nVirtualProtect@16\nFlushInstructionCache@12\nGetCurrentProcess@0\nSetFilePointer@16\nGetModuleHandleA@4\nGetProcAddress@8\nReadFile@20\nGetFileSize@8\nCloseHandle@4\nCreateDirectoryA@8\nMoveFileA@8\nDeleteFileA@4\nVirtualAlloc@16\nVirtualFree@12\n' > $B/kernel32.def
llvm-dlltool -m i386 -k -d $B/kernel32.def -l $B/kernel32.lib
printf 'LIBRARY USER32.dll\nEXPORTS\nLoadMenuIndirectA@4\nGetClassNameA@12\nGetDlgItem@8\nGetDC@4\nReleaseDC@8\nSendMessageA@16\nGetWindowTextA@12\nGetWindow@8\nSetWindowPos@28\nIsWindowVisible@4\nGetParent@4\nGetWindowLongA@8\n' > $B/user32.def
llvm-dlltool -m i386 -k -d $B/user32.def -l $B/user32.lib
printf 'LIBRARY GDI32.dll\nEXPORTS\nCreateFontIndirectA@4\nSelectObject@8\nGetCurrentObject@8\nGetObjectA@12\nGetTextMetricsA@8\nGetTextExtentPoint32A@16\nExtTextOutA@32\nGetTextAlign@4\nSetTextAlign@8\nGetBkMode@4\nSaveDC@4\nRestoreDC@8\nIntersectClipRect@20\n' > $B/gdi32.def
llvm-dlltool -m i386 -k -d $B/gdi32.def -l $B/gdi32.lib
CC="clang --target=i686-pc-windows-msvc -march=pentium -mno-stack-arg-probe $HOOK_CFLAGS -O2 -ffreestanding -fno-builtin -nostdlib -Wall -Wno-logical-op-parentheses -I$B"
OBJ=""; PIDS=""
for f in main log exepatch names font rsrc datafiles; do $CC -c $f.c -o $B/$f.o & PIDS="$PIDS $!"; OBJ="$OBJ $B/$f.o"; done
for p in $PIDS; do wait $p; done
lld-link /dll /nodefaultlib /entry:DllMain /machine:x86 /subsystem:windows,4.0 /osversion:4.0 /def:exports.def /out:$B/koeidev.dll $OBJ $B/kernel32.lib $B/user32.lib $B/gdi32.lib
echo built build/koeidev.dll
