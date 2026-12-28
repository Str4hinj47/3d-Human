import subprocess, os, glob, re
B="work/venv/lib/python3.11/site-packages/bpy"
bpy_so=f"{B}/__init__.so"; bpy_lib=f"{B}/lib"
stubdir="work/stublibs2"; os.makedirs(stubdir,exist_ok=True)

def syms(path, undef=False):
    flag="--undefined-only" if undef else "--defined-only"
    out=subprocess.run(["nm","-D",flag,path],capture_output=True,text=True).stdout
    return {p.split()[-1].split("@")[0] for p in out.splitlines() if len(p.split())>=2}

provided=set()
ldd=subprocess.run(["ldd",bpy_so],capture_output=True,text=True).stdout
for line in ldd.splitlines():
    m=re.search(r'=>\s+(\S+)',line)
    if m and os.path.exists(m.group(1)): provided|=syms(m.group(1))
for p in glob.glob(bpy_lib+"/*.so*"): provided|=syms(p)
# python executable symbols
provided|=syms("/usr/bin/python3.11")

def missing_of(obj):
    return syms(obj,undef=True)-provided

# soname -> list of needer objects
mapping={
 "libXrender.so.1":[bpy_so],
 "libXxf86vm.so.1":[bpy_so],
 "libXfixes.so.3":[bpy_so],
 "libXi.so.6":[bpy_so],
 "libxkbcommon.so.0":[bpy_so],
 "libSM.so.6":[f"{bpy_lib}/libusd_ms.so", f"{bpy_lib}/libMaterialXRenderGlsl.so.1", f"{bpy_lib}/libMaterialXRenderHw.so.1"],
 "libICE.so.6":[f"{bpy_lib}/libusd_ms.so", f"{bpy_lib}/libMaterialXRenderGlsl.so.1", f"{bpy_lib}/libMaterialXRenderHw.so.1"],
 "libGL.so.1":[f"{bpy_lib}/libusd_ms.so"],
 "libGLX.so.0":[f"{bpy_lib}/libMaterialXRenderGlsl.so.1"],
 "libOpenGL.so.0":[f"{bpy_lib}/libMaterialXRenderGlsl.so.1"],
 "libXt.so.6":[f"{bpy_lib}/libMaterialXRenderGlsl.so.1", f"{bpy_lib}/libMaterialXRenderHw.so.1"],
}
# filter patterns per soname to avoid grabbing unrelated (cuda etc) symbols from needer
patterns={
 "libXrender.so.1":r"^XRender", "libXxf86vm.so.1":r"^XF86", "libXfixes.so.3":r"^XFixes",
 "libXi.so.6":r"^(_)?Xi|^X(CloseDevice|OpenDevice|ListInputDevices|FreeDeviceList|FreeDeviceState|QueryDeviceState|GetExtensionVersion|SelectExtensionEvent|SendExtensionEvent|ChangeDeviceControl|GetDeviceControl|DeviceBell|GetDevicePresenceNotifyEvent)",
 "libxkbcommon.so.0":r"^xkb_",
 "libSM.so.6":r"^Sm", "libICE.so.6":r"^Ice",
 "libGL.so.1":r"^gl", "libGLX.so.0":r"^glX", "libOpenGL.so.0":r"^gl",
 "libXt.so.6":r"^Xt|^xt|WidgetClass|ShellWidgetClass",
}
for soname, needers in mapping.items():
    sym=set()
    for o in needers:
        if os.path.exists(o): sym|=missing_of(o)
    sym={s for s in sym if re.match(patterns[soname],s)}
    print(soname, len(sym), sorted(sym)[:12])
    lines=[f"long {s}(void){{return 0;}}" for s in sorted(sym) if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$',s)]
    if not lines: lines=["int __stub_dummy_"+soname.replace(".","_")+"(void){return 0;}"]
    src=f"{stubdir}/{soname}.c"; open(src,"w").write("\n".join(lines)+"\n")
    r=subprocess.run(["gcc","-shared","-fPIC",f"-Wl,-soname,{soname}","-o",f"{stubdir}/{soname}",src],capture_output=True,text=True)
    print("  compiled rc=",r.returncode, r.stderr[:300])
