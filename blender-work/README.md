# Blender base human mesh — sandbox notes

Official source: Human Base Meshes v1.4.1 (Blender Studio + community), CC0.
Bundle: https://mirror.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip
  -> NOT downloadable from this sandbox (blender.org hosts fail TLS; GitHub LFS object for the
     Starter-library copy is 403 without credentials).

Available here (CC0, derived from the official bundle, per castcut LICENSE.md):
  meshes/body-male.glb    - 'Body Male - Realistic' decimated to ~16k verts, 19-bone rig
  meshes/body-female.glb  - 'Body Female - Realistic' decimated to ~16k verts, 19-bone rig
  meshes/LICENSE.md       - credit and licence

Blender: bpy 4.2.23 installed in venv/ from PyPI, but it cannot load because system
libraries (libXrender etc.) are missing and apt is unavailable without root.
