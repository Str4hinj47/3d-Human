# Pending: Drive re-upload after the torso-prior re-solve

Arena rate-limited file uploads at the end of the previous reply, so the Google Drive copies of
the 13 deliverables are **one revision stale**. Everything locally is final:

* solve: `work/.venv/bin/python work/solve_pose.py --block 26 --fix-scale --scale 396`
  (new pelvis/spine pitch+roll priors in `TARGET_PRIORS`)
* bake: `LD_LIBRARY_PATH=/tmp/bpystubs work/.venv/bin/python work/bake_pose.py`
* captures: `broadcast_front` (116 × 640 px), `neymar_full_360_blend` (928), `neymar_all_angles` (156)
* sheets/previews: `work/make_sheets.py`, `work/make_previews.py`
* bundle for upload: `work/outputs/drive_upload/` (13 files, 135 MB)

Upload with `google_drive.update_file` (file_id + file_path, `upload_type: resumable`) into folder
`1tdINvBp4H9kpfg1ZLBjEtbGd68aEP8h6`:

| file | file_id |
|---|---|
| neymar_stepovers.blend | 1eOQJHS2wGZDFNKLWjMdDefMcbDBv3PRX |
| neymar_stepovers.glb | 1wW6H9v87sruvN3cw8TBCWtg5lqI4P0kf |
| neymar_stepovers_comparison.mp4 | 1E2T1PGFSG1UJRBTa7ZZF0k4NVxNoErxP |
| neymar_stepovers_broadcast.mp4 | 1zquterVnSylQ7E38c0gZMoaFgbzrjF9s |
| animation_vision.py | 1wMtFzldUJRL76l28I1tRjXDTg53DEEIM |
| ANIMATION_GUIDE.md | 1jgJkG4SFNWkvgTy3rpj_3pFuBgMA_mtl |
| NEYMAR_MOTION_CAPTURE_REPORT.md | 1yyZ8gBtpDsH1hJQfrhzPaNI9tToH-eIU |
| full_360_contact_sheet.jpg | 1exKvmTL2WaZ8UPTf3as-VcK8biPEIOD8 |
| comparison_sheet.jpg | 1-FARYfJkuUA2xCUMgp-Dfyv49J_PBpyB |
| animation_report.json | 1Cw6st-VIcT5KYtITgKQZzRUbb0u09w7S |
| frames_manifest.csv | 1fVvaoM0R20VodJJ5ZiV5cgk_bwD4TDSm |
| sample_26_angles_frame48.jpg | 1DiGcgBJLdZuuTq8fwHTlVu_V5c0HvVOV |
| neymar_full_360_capture.zip | 1iUTLSzD96nkDtMvIxNUnha3htOUbp3lZ |

Upload one or two files per reply and pause ~20 s between them; the transfer cap is per reply.
The zip is 100,025,068 bytes (just under the 100 MiB transfer cap).

## Revision 7 upload (done)

Updated in place: `neymar_stepovers_comparison.mp4`, `neymar_stepovers_broadcast.mp4`,
`neymar_stepovers.glb`, `neymar_stepovers.blend`, `comparison_sheet.jpg`,
`NEYMAR_MOTION_CAPTURE_REPORT.md`.

New files:

| file | file_id |
|---|---|
| neymar_stepovers_vs_procedural.mp4 | 1Hom-VHq9oI1go3MgwJpbDDtki-NP9Zb4 |
| neymar_stepovers_procedural.mp4 | 1Rk_AJZcwhIN7tsEMFxpmCBhO3A4z3sWZ |
| procedural_sheet.jpg | 1P_JJLSlcw8VhQaYEgxy_g6sUEEXgycEz |
| neymar_procedural.glb | 1JSndpGIBJsNE99YBGzg4eYCynrdzyrtx |
| neymar_procedural.blend | 1OI1A1pKO_lTVmIf38R08WNeJxfOrT6Wa |
