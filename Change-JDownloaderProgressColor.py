#!/usr/bin/env python3
"""Set JDownloader's download-table progress bar colour in JDownloader.jar."""
import argparse, ctypes, os, shutil, struct, sys, tempfile, zipfile
from datetime import datetime

ENTRY = "org/appwork/swing/exttable/renderercomponents/RendererProgressBar.class"

def u2(b, p): return struct.unpack_from(">H", b, p)[0]
def u4(b, p): return struct.unpack_from(">I", b, p)[0]
def p2(v): return struct.pack(">H", v)
def p4(v): return struct.pack(">I", v)

def patch_class(data, rgb):
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Renderer class is not a valid Java class file")
    cp_count = u2(data, 8)
    pos, cp = 10, []
    i = 1
    while i < cp_count:
        tag = data[pos]; start = pos; pos += 1
        if tag == 1:
            n = u2(data, pos); pos += 2+n
        elif tag in (3, 4): pos += 4
        elif tag in (5, 6):
            pos += 8; cp.append((i, tag, start, pos)); i += 1
        elif tag in (7, 8, 16, 19, 20): pos += 2
        elif tag in (9, 10, 11, 12, 17, 18): pos += 4
        elif tag == 15: pos += 3
        else: raise ValueError(f"Unknown constant-pool tag {tag}")
        cp.append((i, tag, start, pos)); i += 1
    cp_end = pos
    cp_raw = data[10:cp_end]

    utf = {}
    classes = {}
    for idx, tag, st, en in cp:
        if tag == 1:
            n = u2(data, st+1)
            utf[data[st+3:st+3+n].decode("utf-8", "replace")] = idx
        elif tag == 7:
            classes[u2(data, st+1)] = idx

    def add_utf(s):
        nonlocal cp_count
        if s in utf: return utf[s]
        b=s.encode("utf-8")
        idx=cp_count; cp_count+=1
        additions.append(b"\x01"+p2(len(b))+b)
        utf[s]=idx
        return idx
    def add_class(name):
        nonlocal cp_count
        ni=add_utf(name); idx=cp_count; cp_count+=1
        additions.append(b"\x07"+p2(ni))
        return idx
    def add_nat(name, desc):
        nonlocal cp_count
        ni=add_utf(name); di=add_utf(desc); idx=cp_count; cp_count+=1
        additions.append(b"\x0c"+p2(ni)+p2(di))
        return idx
    def add_method(owner, name, desc):
        nonlocal cp_count
        ci=add_class(owner); nti=add_nat(name,desc); idx=cp_count; cp_count+=1
        additions.append(b"\x0a"+p2(ci)+p2(nti))
        return idx

    additions=[]
    color_class=add_class("java/awt/Color")
    color_init=add_method("java/awt/Color","<init>","(III)V")
    # Use this class as the method owner; setForeground is inherited from JProgressBar.
    this_class=u2(data, cp_end+2)
    sf_nat=add_nat("setForeground","(Ljava/awt/Color;)V")
    sf_ref=cp_count; cp_count+=1
    additions.append(b"\x0a"+p2(this_class)+p2(sf_nat))

    # Skip access_flags, this_class, super_class, interfaces, fields.
    p=cp_end
    access, this_idx, super_idx = u2(data,p),u2(data,p+2),u2(data,p+4); p+=6
    interfaces=u2(data,p); p+=2+2*interfaces
    fields=u2(data,p); p+=2
    for _ in range(fields):
        p+=6
        ac=u2(data,p); p+=2
        for __ in range(ac):
            ln=u4(data,p+2); p+=6+ln
    methods=u2(data,p); p+=2
    patched=False
    for _ in range(methods):
        m_access=u2(data,p); name_idx=u2(data,p+2); desc_idx=u2(data,p+4)
        ac=u2(data,p+6); p+=8
        name=next((s for s,j in utf.items() if j==name_idx), "")
        desc=next((s for s,j in utf.items() if j==desc_idx), "")
        for __ in range(ac):
            attr_name_idx=u2(data,p); attr_len=u4(data,p+2); body=p+6
            attr_name=next((s for s,j in utf.items() if j==attr_name_idx), "")
            if name=="<init>" and desc=="()V" and attr_name=="Code":
                if patched: raise ValueError("Multiple constructor Code attributes found")
                max_stack=u2(data,body); max_locals=u2(data,body+2)
                code_len=u4(data,body+4); code_start=body+8
                code=data[code_start:code_start+code_len]
                # Constructor begins with aload_0; invokespecial JProgressBar.<init>()V.
                if code[:4] != bytes([0x2a,0xb7,0,1]):
                    raise ValueError("Unexpected constructor bytecode; refusing unsafe patch")
                r,g,b=rgb
                # If this script has already patched the constructor, update its
                # three RGB operands in place instead of adding another patch.
                if (len(code) >= 24 and code[4:9] == bytes([0x2a, 0xbb, code[6], code[7], 0x59])
                        and code[9] == 0x11 and code[12] == 0x11 and code[15] == 0x11
                        and code[18] == 0xb7 and code[21] == 0xb6):
                    updated=bytearray(data)
                    struct.pack_into(">H", updated, code_start+10, r)
                    struct.pack_into(">H", updated, code_start+13, g)
                    struct.pack_into(">H", updated, code_start+16, b)
                    return bytes(updated)
                inject=(bytes([0x2a,0xbb])+p2(color_class)+bytes([0x59])+
                        bytes([0x11])+p2(r)+bytes([0x11])+p2(g)+
                        bytes([0x11])+p2(b)+bytes([0xb7])+p2(color_init)+
                        bytes([0xb6])+p2(sf_ref))
                new_code=code[:4]+inject+code[4:]
                tail=code_start+code_len
                exc_count=u2(data,tail); tail+=2+8*exc_count
                nested_count=u2(data,tail); nested_pos=tail+2
                nested=[]
                for ___ in range(nested_count):
                    ni=u2(data,nested_pos); nl=u4(data,nested_pos+2)
                    nb=nested_pos+6; payload=data[nb:nb+nl]
                    aname=next((s for s,j in utf.items() if j==ni), "")
                    # Adjust source line starts and local variable ranges for inserted bytes.
                    if aname=="LineNumberTable":
                        count=u2(payload,0); q=2; out=bytearray(payload[:2])
                        for ____ in range(count):
                            start=u2(payload,q); line=u2(payload,q+2); q+=4
                            if start>=4: start+=len(inject)
                            out+=p2(start)+p2(line)
                        payload=bytes(out)
                    elif aname in ("LocalVariableTable","LocalVariableTypeTable"):
                        count=u2(payload,0); q=2; out=bytearray(payload[:2])
                        for ____ in range(count):
                            start=u2(payload,q); length=u2(payload,q+2)
                            rest=payload[q+4:q+10]; q+=10
                            end=start+length
                            if start>=4: start+=len(inject)
                            if end>=4: end+=len(inject)
                            out+=p2(start)+p2(end-start)+rest
                        payload=bytes(out)
                    nested.append(p2(ni)+p4(len(payload))+payload)
                    nested_pos=nb+nl
                # Reject unexpected StackMapTable: this straight-line constructor shouldn't need one.
                if any(next((s for s,j in utf.items() if j==u2(x,0)), "")=="StackMapTable"
                       for x in nested):
                    raise ValueError("Unexpected StackMapTable; refusing unsafe patch")
                new_body=(p2(max(6,max_stack))+p2(max_locals)+p4(len(new_code))+
                          new_code+data[code_start+code_len:tail]+p2(nested_count)+b"".join(nested))
                data=data[:body]+new_body+data[body+attr_len:]
                delta=len(new_body)-attr_len
                data=data[:p+2]+p4(attr_len+delta)+data[p+6:]
                patched=True
                attr_len+=delta
            p+=6+attr_len
    if not patched: raise ValueError("Could not locate RendererProgressBar() constructor")
    # Rebuild class with appended constant-pool entries.
    return data[:8]+p2(cp_count)+cp_raw+b"".join(additions)+data[cp_end:]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("color", help="RGB hex colour, e.g. #35A7FF")
    ap.add_argument("--jar", default=r"C:\Program Files\JDownloader\JDownloader.jar")
    args=ap.parse_args()
    color=args.color.lstrip("#")
    if len(color)!=6:
        ap.error("Colour must be six hexadecimal digits, optionally prefixed with #")
    try: rgb=tuple(int(color[i:i+2],16) for i in (0,2,4))
    except ValueError: ap.error("Colour must be six hexadecimal digits")
    jar=os.path.abspath(args.jar)
    if not os.path.isfile(jar): raise SystemExit("ERROR: JDownloader.jar not found: "+jar)
    # Program Files requires an elevated process. Check before creating any files.
    if os.name == "nt" and not ctypes.windll.shell32.IsUserAnAdmin():
        raise SystemExit(
            "ERROR: Administrator privileges are required to modify this JAR. "
            "Run the PowerShell script as Administrator."
        )
    backup=jar+".bak-color-"+datetime.now().strftime("%Y%m%d-%H%M%S")
    fd,tmp=tempfile.mkstemp(suffix=".jar",dir=os.path.dirname(jar)); os.close(fd)
    try:
        with zipfile.ZipFile(jar,"r") as src, zipfile.ZipFile(tmp,"w") as dst:
            found=False
            for item in src.infolist():
                content=src.read(item.filename)
                if item.filename==ENTRY:
                    content=patch_class(content,rgb); found=True
                dst.writestr(item,content)
            if not found: raise ValueError("RendererProgressBar.class is missing from JAR")
        # Validate archive before replacing original.
        with zipfile.ZipFile(tmp,"r") as check:
            bad=check.testzip()
            if bad: raise ValueError("JAR validation failed at "+bad)
        # Create the backup only after the patched archive is complete and validated.
        shutil.copy2(jar, backup)
        try:
            os.replace(tmp,jar)
        except PermissionError as exc:
            raise PermissionError(
                "Windows denied replacement of JDownloader.jar. "
                "Close JDownloader completely (including its tray process), "
                "then rerun this script as Administrator. "
                "The original JAR has not been changed."
            ) from exc
    except Exception:
        if os.path.exists(tmp):
            try: os.remove(tmp)
            except OSError: pass
        raise
    print(f"Progress bar colour set to #{color.upper()}")
    print("Backup: "+backup)
    print("Restart JDownloader to apply.")
if __name__=="__main__":
    main()
