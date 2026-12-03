#!/usr/bin/env python3
"""Set JDownloader's download-table progress bar FILL colour in JDownloader.jar.

How it works
------------
ExtColumn re-applies setForeground(...) on every cell paint, so a colour set in
the constructor is overwritten at once. This patch adds a getForeground()
override to RendererProgressBar:

    public Color getForeground() {
        if (callerMethodName.equals("paintString"))   // text painting
            return super.getForeground();             // untouched
        return new Color(R, G, B);                    // bar fill
    }

Swing UIs paint the fill via getForeground() and the percentage text inside
paintString(), so only the bar fill changes; text colours stay as they were.
Running the script again with a new colour updates the RGB values in place.
"""
import argparse, ctypes, os, shutil, struct, tempfile, zipfile
from datetime import datetime

ENTRY = "org/appwork/swing/exttable/renderercomponents/RendererProgressBar.class"
M_NAME, M_DESC = "getForeground", "()Ljava/awt/Color;"
NEW_LEN, OLD_LEN = 42, 17        # bytecode length of this / the previous version


def u2(b, p): return struct.unpack_from(">H", b, p)[0]
def u4(b, p): return struct.unpack_from(">I", b, p)[0]
def p2(v): return struct.pack(">H", v)
def p4(v): return struct.pack(">I", v)


def parse_constant_pool(data):
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Renderer class is not a valid Java class file")
    count, pos, entries, i = u2(data, 8), 10, {}, 1
    while i < count:
        tag, start = data[pos], pos
        pos += 1
        if tag == 1: pos += 2 + u2(data, pos)
        elif tag in (3, 4): pos += 4
        elif tag in (5, 6): pos += 8
        elif tag in (7, 8, 16, 19, 20): pos += 2
        elif tag in (9, 10, 11, 12, 17, 18): pos += 4
        elif tag == 15: pos += 3
        else: raise ValueError(f"Unknown constant-pool tag {tag}")
        entries[i] = (tag, start, pos)
        i += 2 if tag in (5, 6) else 1
    return count, entries, pos


def skip_attributes(data, p):
    n = u2(data, p); p += 2
    for _ in range(n):
        p += 6 + u4(data, p + 2)
    return p


def patch_class(data, rgb):
    r, g, b = rgb
    cp_count, entries, cp_end = parse_constant_pool(data)
    utf = {}
    for idx, (tag, st, en) in entries.items():
        if tag == 1:
            utf.setdefault(data[st + 3:en].decode("utf-8", "replace"), idx)
    def text(idx): return next((s for s, j in utf.items() if j == idx), "")

    p = cp_end + 6
    p += 2 + 2 * u2(data, p)
    # fields
    nfields = u2(data, p); p += 2
    for _ in range(nfields):
        p = skip_attributes(data, p + 6)
    methods_count_pos = p
    nmethods = u2(data, p); p += 2
    methods = []
    for _ in range(nmethods):
        start = p
        name, desc = text(u2(data, p + 2)), text(u2(data, p + 4))
        p = skip_attributes(data, p + 6)
        methods.append((start, p, name, desc))
    methods_end = p

    for start, end, name, desc in methods:
        if name != M_NAME or desc != M_DESC:
            continue
        q = start + 8
        for _ in range(u2(data, start + 6)):
            an, al = text(u2(data, q)), u4(data, q + 2)
            if an == "Code":
                clen, cs = u4(data, q + 10), q + 14
                code = data[cs:cs + clen]
                if clen == NEW_LEN and code[0] == 0xB8 and code[29] == 0x11:
                    out = bytearray(data)           # our patch: update colour
                    struct.pack_into(">H", out, cs + 30, r)
                    struct.pack_into(">H", out, cs + 33, g)
                    struct.pack_into(">H", out, cs + 36, b)
                    return bytes(out)
                if clen == OLD_LEN and code[0] == 0xBB and code[16] == 0xB0:
                    # previous version of this script: drop it, add the new one
                    stripped = (data[:methods_count_pos] + p2(nmethods - 1) +
                                data[methods_count_pos + 2:start] + data[end:])
                    return patch_class(stripped, rgb)
            q += 6 + al
        raise ValueError("Existing getForeground() is not ours; refusing to patch")

    additions, count = [], [cp_count]
    def new_entry(raw):
        additions.append(raw); count[0] += 1
        return count[0] - 1
    def add_utf(s):
        if s not in utf:
            bs = s.encode("utf-8")
            utf[s] = new_entry(b"\x01" + p2(len(bs)) + bs)
        return utf[s]
    def add_class(name):
        for idx, (tag, st, en) in entries.items():
            if tag == 7 and text(u2(data, st + 1)) == name: return idx
        return new_entry(b"\x07" + p2(add_utf(name)))
    def add_method(owner, name, desc):
        nat = new_entry(b"\x0c" + p2(add_utf(name)) + p2(add_utf(desc)))
        return new_entry(b"\x0a" + p2(add_class(owner)) + p2(nat))

    color_cls = add_class("java/awt/Color")
    m_color_init = add_method("java/awt/Color", "<init>", "(III)V")
    m_cur_thread = add_method("java/lang/Thread", "currentThread", "()Ljava/lang/Thread;")
    m_get_stack = add_method("java/lang/Thread", "getStackTrace", "()[Ljava/lang/StackTraceElement;")
    m_get_name = add_method("java/lang/StackTraceElement", "getMethodName", "()Ljava/lang/String;")
    m_equals = add_method("java/lang/String", "equals", "(Ljava/lang/Object;)Z")
    m_super_fg = add_method("javax/swing/JProgressBar", M_NAME, M_DESC)
    s_paint = new_entry(b"\x08" + p2(add_utf("paintString")))
    name_idx, desc_idx = add_utf(M_NAME), add_utf(M_DESC)
    code_idx, smt_idx = add_utf("Code"), add_utf("StackMapTable")

    code = (b"\xb8" + p2(m_cur_thread) +            #  0 Thread.currentThread()
            b"\xb6" + p2(m_get_stack) +             #  3 .getStackTrace()
            b"\x05\x32" +                           #  6 [2]  (caller of getForeground)
            b"\xb6" + p2(m_get_name) +              #  8 .getMethodName()
            b"\x13" + p2(s_paint) +                 # 11 ldc_w "paintString"
            b"\xb6" + p2(m_equals) +                # 14 .equals()
            b"\x99" + p2(8) +                       # 17 ifeq -> 25
            b"\x2a" + b"\xb7" + p2(m_super_fg) +    # 20 super.getForeground()
            b"\xb0" +                               # 24 areturn
            b"\xbb" + p2(color_cls) + b"\x59" +     # 25 new Color(r,g,b)
            b"\x11" + p2(r) + b"\x11" + p2(g) + b"\x11" + p2(b) +   # 29/32/35
            b"\xb7" + p2(m_color_init) +             # 38
            b"\xb0")                                # 41 areturn
    assert len(code) == NEW_LEN
    smt = p2(smt_idx) + p4(3) + p2(1) + bytes([25])   # same_frame @ offset 25
    code_attr = (p2(code_idx) + p4(12 + len(code) + len(smt)) + p2(5) + p2(1) +
                 p4(len(code)) + code + p2(0) + p2(1) + smt)
    method = p2(0x0001) + p2(name_idx) + p2(desc_idx) + p2(1) + code_attr

    return (data[:8] + p2(count[0]) + data[10:cp_end] + b"".join(additions) +
            data[cp_end:methods_count_pos] + p2(nmethods + 1) +
            data[methods_count_pos + 2:methods_end] + method + data[methods_end:])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("color", help="RGB hex colour, e.g. #35A7FF")
    ap.add_argument("--jar", default=r"C:\Program Files\JDownloader\JDownloader.jar")
    args = ap.parse_args()
    color = args.color.lstrip("#")
    if len(color) != 6:
        ap.error("Colour must be six hexadecimal digits, optionally prefixed with #")
    try: rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError: ap.error("Colour must be six hexadecimal digits")

    jar = os.path.abspath(args.jar)
    if not os.path.isfile(jar): raise SystemExit("ERROR: JDownloader.jar not found: " + jar)
    if os.name == "nt" and not ctypes.windll.shell32.IsUserAnAdmin():
        raise SystemExit("ERROR: Administrator privileges are required to modify this JAR. "
                         "Run the PowerShell script as Administrator.")

    backup = jar + ".bak-color-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    fd, tmp = tempfile.mkstemp(suffix=".jar", dir=os.path.dirname(jar)); os.close(fd)
    try:
        with zipfile.ZipFile(jar, "r") as src, zipfile.ZipFile(tmp, "w") as dst:
            found = False
            for item in src.infolist():
                content = src.read(item.filename)
                if item.filename == ENTRY:
                    content = patch_class(content, rgb); found = True
                dst.writestr(item, content)
            if not found: raise ValueError("RendererProgressBar.class is missing from JAR")
        with zipfile.ZipFile(tmp, "r") as check:
            bad = check.testzip()
            if bad: raise ValueError("JAR validation failed at " + bad)
        shutil.copy2(jar, backup)
        try:
            os.replace(tmp, jar)
        except PermissionError as exc:
            raise PermissionError(
                "Windows denied replacement of JDownloader.jar. Close JDownloader "
                "completely (including its tray process), then rerun as Administrator. "
                "The original JAR has not been changed.") from exc
    except Exception:
        if os.path.exists(tmp):
            try: os.remove(tmp)
            except OSError: pass
        raise
    print(f"Progress bar colour set to #{color.upper()}")
    print("Backup: " + backup)
    print("Restart JDownloader to apply.")


if __name__ == "__main__":
    main()
