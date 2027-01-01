"""Merge one-animation GLBs into a single GLB (Blender 5.0's layered actions
mis-export several NLA clips at once, so each clip is exported separately)."""
import json, struct, sys, os

def read_glb(path):
    raw = open(path, "rb").read()
    assert raw[:4] == b"glTF" and struct.unpack("<I", raw[4:8])[0] == 2
    jlen, jtype = struct.unpack("<II", raw[12:20])
    gj = json.loads(raw[20:20 + jlen])
    off = 20 + jlen
    blen, btype = struct.unpack("<II", raw[off:off + 8])
    binchunk = raw[off + 8: off + 8 + blen]
    return gj, binchunk

def write_glb(path, gj, binchunk):
    while len(binchunk) % 4:
        binchunk += b"\x00"
    jb = json.dumps(gj, separators=(",", ":")).encode()
    while len(jb) % 4:
        jb += b" "
    out = b"glTF" + struct.pack("<I", 2) + struct.pack("<I", 12 + 8 + len(jb) + 8 + len(binchunk))
    out += struct.pack("<I", len(jb)) + struct.pack("<I", 0x4E4F534A) + jb
    out += struct.pack("<I", len(binchunk)) + struct.pack("<I", 0x004E4942) + binchunk
    open(path, "wb").write(out)

def merge(base_path, clip_paths, out_path):
    gj, blob = read_glb(base_path)
    if gj.get("buffers"):
        gj["buffers"][0]["byteLength"] = len(blob)
    node_names = [n.get("name") for n in gj["nodes"]]
    added_clips = [gj["animations"][0]["name"]] if gj.get("animations") else []
    for path in clip_paths:
        sg, sblob = read_glb(path)
        if [n.get("name") for n in sg["nodes"]] != node_names:
            raise SystemExit("node order differs between GLBs - refusing to merge " + path)
        an = sg["animations"][0]
        remap_acc, remap_bv = {}, {}
        new_samplers = []
        for s in an["samplers"]:
            ns = {}
            for key in ("input", "output"):
                aidx = s[key]
                if aidx not in remap_acc:
                    acc = dict(sg["accessors"][aidx])
                    bv = dict(sg["bufferViews"][acc.pop("bufferView")])
                    start = bv.get("byteOffset", 0)
                    data = sblob[start:start + bv["byteLength"]]
                    bv["byteOffset"] = len(blob)
                    bv.pop("buffer", None)
                    bv["buffer"] = 0
                    blob += data
                    while len(blob) % 4:
                        blob += b"\x00"
                    gj.setdefault("bufferViews", []).append(bv)
                    acc["bufferView"] = len(gj["bufferViews"]) - 1
                    gj.setdefault("accessors", []).append(acc)
                    remap_acc[aidx] = len(gj["accessors"]) - 1
                ns[key] = remap_acc[aidx]
            ns["interpolation"] = s.get("interpolation", "LINEAR")
            new_samplers.append(ns)
        chan = [{"sampler": i, "target": c["target"]} for i, c in enumerate(an["channels"])]
        gj.setdefault("animations", []).append({"name": an["name"], "samplers": new_samplers,
                                                "channels": chan})
        added_clips.append(an["name"])
    if gj.get("buffers"):
        gj["buffers"][0]["byteLength"] = len(blob)
    write_glb(out_path, gj, blob)
    return added_clips

if __name__ == "__main__":
    files = sys.argv[1:]
    base, rest, out = files[0], files[1:-1], files[-1]
    clips = merge(base, rest, out)
    print("merged clips:", clips)
    print("out:", out, f"{os.path.getsize(out)/1e6:.1f} MB")
