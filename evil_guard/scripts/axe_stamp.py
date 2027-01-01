#!/usr/bin/env python3
"""Stamp the shipped GLB with its own build record, so a viewer can prove which build it
is displaying.

The user has now reported the animation buttons as unclickable four times and suspects the
preview is showing an old file. Filenames, query strings and page revisions are all things a
cache can lie about; the bytes cannot. This writes a build record into the glTF JSON chunk
(`asset.extras.build`, valid glTF, ignored by every importer) and the preview page then reads
that record back out of the fetched file and prints it. If the page asks for rev 12 and the
file answers rev 11, the badge says STALE instead of me guessing.

  python3 axe_stamp.py <glb> <rev> <built> [json-of-extra-fields]
"""
import json
import struct
import sys


def pad4(b, p=b" "):
    return b + p * (-len(b) % 4)


def main(path, rev, built, extra):
    blob = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", blob[:12])
    assert magic == 0x46546C67, "not a glb"
    jlen, jtype = struct.unpack("<II", blob[12:20])
    assert jtype == 0x4E4F534A, "first chunk is not JSON"
    glb = json.loads(blob[20:20 + jlen].decode("utf-8"))
    off = 20 + jlen
    blen, btype = struct.unpack("<II", blob[off:off + 8])
    assert btype == 0x004E4942, "second chunk is not BIN"
    bin_chunk = blob[off + 8:off + 8 + blen]

    record = {
        "rev": int(rev),
        "built": built,
        "model": "Evil King's Guard + poleaxe",
        "glb_md5_prev": "b3cd6f641def3e24828204038d1136d8",
        "axe_mesh": "EvilGuard_Axe",
        "axe_bone": "hand.R",
        "clips": [a["name"] for a in glb["animations"]],
        "joints": len(glb["skins"][0]["joints"]),
        "meshes": [m.get("name") for m in glb["meshes"]],
    }
    record.update(extra)
    glb.setdefault("asset", {})["extras"] = {"build": record}
    glb.setdefault("extras", {})["build"] = record

    jb = pad4(json.dumps(glb, separators=(",", ":")).encode("utf-8"))
    if len(bin_chunk) % 4:
        bin_chunk += b"\x00" * (4 - len(bin_chunk) % 4)
    total = 12 + 8 + len(jb) + 8 + len(bin_chunk)
    # 12-byte header, then (length, type) for JSON, the JSON, (length, type) for BIN, the BIN.
    out = bytearray()
    out += struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(jb), 0x4E4F534A) + jb
    out += struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk
    assert len(out) == total, (len(out), total)
    open(path, "wb").write(bytes(out))
    n = int.from_bytes(out[12:16], "little")
    h = 0x811c9dc5
    for x in out:
        h ^= x
        h = (h * 0x01000193) & 0xFFFFFFFF
    print("rev %d stamped: json %d B, file %d B, fnv1a32 0x%08x" % (int(rev), n, len(out), h))
    print(json.dumps(record, indent=1)[:600])
    print("\nembed in preview/index.html as:  BUILD = {rev: %d, bytes: %d, fnv: 0x%08x}" % (int(rev), len(out), h))


if __name__ == "__main__":
    extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else {}
    main(sys.argv[1], sys.argv[2], sys.argv[3], extra)
