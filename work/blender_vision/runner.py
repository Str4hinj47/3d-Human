"""Host-side runner that executes headless Blender in the sandbox and produces screenshots + diagnostics."""

from __future__ import annotations

import json
import os
import platform
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .compositor import build_contact_sheet
from .diagnostics import analyze_scene, format_llm_summary


PRESETS: dict[str, list[str]] = {
    "quad": ["iso_front", "front", "right", "top"],
    "inspect": ["iso_front", "iso_back", "front", "right", "top", "wireframe"],
    "turntable": ["turn_0", "turn_60", "turn_120", "turn_180", "turn_240", "turn_300"],
    "ortho6": ["front", "back", "left", "right", "top", "bottom"],
    "hero": ["iso_front"],
    "clay_wire": ["iso_front", "clay", "wireframe", "top"],
}


@dataclass
class RenderConfig:
    source: str | Path | None = None
    code: str | None = None
    output_dir: str | Path | None = None
    preset: str = "quad"
    views: list[str] | None = None
    mode: str = "studio"              # studio | clay | wireframe | scene
    engine: str = "cycles"            # cycles (headless CPU) | workbench (requires xvfb)
    width: int = 512
    height: int = 512
    samples: int = 24
    denoise: bool = True
    background: str = "light"         # light | dark | transparent
    ortho: bool = True                # true orthographic projection for cardinal views (front/right/top/etc.)
    force_ortho_all: bool = False
    lens_mm: float = 52.0
    fill_ratio: float = 0.78
    zoom: float = 1.0
    focus: str | None = None
    isolate: bool = False
    show_grid: bool = True
    keep_default_cube: bool = False
    strict_scene_lighting: bool = False
    annotate_individual: bool = False
    save_blend: str | Path | None = None
    export_glb: str | Path | None = None
    script_args: list[str] = field(default_factory=list)
    threads: int = 0
    timeout: int = 180
    inspect_only: bool = False
    blender_bin: str | None = None


@dataclass
class RenderResult:
    success: bool
    contact_sheet_path: str | None = None
    view_paths: list[str] = field(default_factory=list)
    report_path: str | None = None
    saved_blend_path: str | None = None
    exported_glb_path: str | None = None
    report: dict[str, Any] = field(default_factory=dict)
    diagnostics: dict[str, Any] = field(default_factory=dict)
    summary_text: str = ""
    error: str | None = None
    traceback: str | None = None
    stdout: str = ""
    stderr: str = ""
    elapsed_sec: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "contact_sheet_path": self.contact_sheet_path,
            "view_paths": self.view_paths,
            "report_path": self.report_path,
            "saved_blend_path": self.saved_blend_path,
            "exported_glb_path": self.exported_glb_path,
            "diagnostics": self.diagnostics,
            "scene": self.report.get("scene"),
            "timings": self.report.get("timings"),
            "peak_rss_mb": self.report.get("peak_rss_mb"),
            "summary_text": self.summary_text,
            "error": self.error,
            "elapsed_sec": self.elapsed_sec,
        }


def find_blender(explicit: str | None = None) -> str | None:
    """Locate the Blender binary on the sandbox/host."""
    candidates = [
        explicit,
        os.environ.get("BLENDER_PATH"),
        shutil.which("blender"),
        "/usr/bin/blender",
        "/usr/local/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ]
    for c in candidates:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return str(Path(c).resolve())
    return None


def _harness_path() -> Path:
    return (Path(__file__).resolve().parent / "blender_harness.py").resolve()


def _run_subprocess_safe(cmd: list[str], env: dict[str, str], timeout: int) -> tuple[int, str, str, bool]:
    """Run command in its own process group so timeouts cleanly kill Blender + children."""
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
        return proc.returncode, stdout, stderr, False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            proc.kill()
        stdout, stderr = proc.communicate()
        return -1, stdout, stderr, True


def doctor(blender_bin: str | None = None) -> dict[str, Any]:
    """Check whether the current sandbox environment is ready to render Blender models."""
    bpath = find_blender(blender_bin)
    xvfb = shutil.which("xvfb-run")
    blender_ver = None
    cycles_ok = False
    oidn_ok = False
    probe_error = None

    if bpath:
        try:
            out = subprocess.check_output([bpath, "--version"], text=True, timeout=15)
            blender_ver = out.strip().splitlines()[0] if out.strip() else "unknown"
            probe = subprocess.check_output(
                [
                    bpath, "--background", "--factory-startup", "--python-expr",
                    "import bpy, json; s=bpy.context.scene; s.render.engine='CYCLES'; "
                    "den=[i.identifier for i in s.cycles.bl_rna.properties['denoiser'].enum_items]; "
                    "print('BV_PROBE:' + json.dumps({'cycles': bool(bpy.app.build_options.cycles), 'denoisers': den}))",
                ],
                text=True,
                stderr=subprocess.STDOUT,
                timeout=30,
            )
            for line in probe.splitlines():
                if line.startswith("BV_PROBE:"):
                    data = json.loads(line.split("BV_PROBE:", 1)[1])
                    cycles_ok = bool(data.get("cycles"))
                    oidn_ok = len(data.get("denoisers", [])) > 0
        except Exception as exc:
            probe_error = str(exc)

    mem_mb = None
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    mem_mb = round(int(line.split()[1]) / 1024.0, 1)
                    break
    except Exception:
        pass

    try:
        import PIL
        pil_ver = PIL.__version__
    except Exception:
        pil_ver = None

    ready = bool(bpath and cycles_ok and pil_ver)
    return {
        "ready": ready,
        "blender_path": bpath,
        "blender_version": blender_ver,
        "cycles_cpu_available": cycles_ok,
        "openimagedenoise_available": oidn_ok,
        "xvfb_available": bool(xvfb),
        "pillow_version": pil_ver,
        "cpu_count": os.cpu_count(),
        "memory_mb": mem_mb,
        "platform": platform.platform(),
        "probe_error": probe_error,
        "install_hint": None if bpath else "Run `./setup_sandbox.sh` or `sudo apt-get update && sudo apt-get install -y blender`.",
    }


def render_model(config: RenderConfig) -> RenderResult:
    """Execute headless Blender on a .py script or 3D file and render multi-view screenshots."""
    t0 = time.time()

    if not config.source and not config.code:
        return RenderResult(success=False, error="Either `source` (file path) or `code` (Python string) must be provided.")

    bpath = find_blender(config.blender_bin)
    if not bpath:
        return RenderResult(
            success=False,
            error=(
                "Blender executable not found. Install it in the sandbox with: "
                "`sudo apt-get update && sudo apt-get install -y --no-install-recommends blender` "
                "or run `setup_sandbox.sh`."
            ),
        )

    # Resolve output directory
    if config.source:
        src_path = Path(config.source).expanduser().resolve()
        if not src_path.exists():
            return RenderResult(success=False, error=f"Source file not found: {src_path}")
        stem = src_path.stem
    else:
        stem = "inline_model"
        src_path = None

    out_dir = Path(config.output_dir).expanduser().resolve() if config.output_dir else (Path.cwd() / "renders" / stem)
    out_dir.mkdir(parents=True, exist_ok=True)
    views_dir = out_dir / "views"
    views_dir.mkdir(parents=True, exist_ok=True)

    # If inline code was supplied, write it into out_dir so it's reproducible & inspectable
    if config.code is not None and src_path is None:
        src_path = out_dir / "model_script.py"
        src_path.write_text(config.code, encoding="utf-8")

    # Resolve views
    if config.views:
        view_list = list(config.views)
    else:
        preset_key = config.preset.lower()
        if preset_key not in PRESETS:
            return RenderResult(
                success=False,
                error=f"Unknown preset {config.preset!r}. Available presets: {sorted(PRESETS.keys())}",
            )
        view_list = list(PRESETS[preset_key])

    # Auto-enable ortho for ortho6 preset unless explicitly overridden
    ortho_flag = config.ortho or (config.preset.lower() == "ortho6" and not config.views)
    # Hero preset defaults to slightly higher quality if user kept base defaults
    width = config.width
    height = config.height
    samples = config.samples
    if config.preset.lower() == "hero" and not config.views:
        if width == 512 and height == 512:
            width, height = 768, 768
        if samples == 24:
            samples = 36

    result_json_path = out_dir / "raw_harness_result.json"
    job_payload = {
        "source": str(src_path),
        "views_dir": str(views_dir),
        "result_json": str(result_json_path),
        "views": view_list,
        "mode": config.mode,
        "engine": config.engine,
        "width": width,
        "height": height,
        "samples": samples,
        "denoise": config.denoise,
        "background": config.background,
        "ortho": ortho_flag,
        "force_ortho_all": config.force_ortho_all,
        "lens_mm": config.lens_mm,
        "fill_ratio": config.fill_ratio,
        "zoom": config.zoom,
        "focus": config.focus,
        "isolate": config.isolate,
        "show_grid": config.show_grid,
        "keep_default_cube": config.keep_default_cube,
        "strict_scene_lighting": config.strict_scene_lighting,
        "save_blend": str(Path(config.save_blend).expanduser().resolve()) if config.save_blend else None,
        "export_glb": str(Path(config.export_glb).expanduser().resolve()) if config.export_glb else None,
        "script_args": list(config.script_args),
        "threads": config.threads,
        "inspect_only": config.inspect_only,
    }

    with tempfile.NamedTemporaryFile("w", suffix="_bv_job.json", delete=False, encoding="utf-8") as tf:
        json.dump(job_payload, tf, indent=2)
        job_file = Path(tf.name)

    cmd = [
        bpath,
        "--background",
        "--factory-startup",
        "--python-exit-code", "1",
        "--python", str(_harness_path()),
        "--", str(job_file),
    ]
    env = os.environ.copy()
    if config.engine.lower() == "workbench":
        xvfb = shutil.which("xvfb-run")
        if not xvfb:
            job_file.unlink(missing_ok=True)
            return RenderResult(
                success=False,
                error="Engine 'workbench' requires `xvfb-run` in headless sandboxes. Use `--engine cycles` instead.",
            )
        cmd = [xvfb, "-a", "-s", "-screen 0 1280x1024x24"] + cmd
        env["LIBGL_ALWAYS_SOFTWARE"] = "1"

    try:
        rc, stdout, stderr, timed_out = _run_subprocess_safe(cmd, env=env, timeout=config.timeout)
    finally:
        job_file.unlink(missing_ok=True)

    elapsed = round(time.time() - t0, 3)

    if timed_out:
        return RenderResult(
            success=False,
            error=f"Blender render timed out after {config.timeout}s. Reduce resolution/samples or simplify mesh.",
            stdout=stdout[-4000:],
            stderr=stderr[-4000:],
            elapsed_sec=elapsed,
        )

    if not result_json_path.exists():
        return RenderResult(
            success=False,
            error=f"Blender exited (code {rc}) without writing harness report.",
            stdout=stdout[-4000:],
            stderr=stderr[-4000:],
            elapsed_sec=elapsed,
        )

    report = json.loads(result_json_path.read_text(encoding="utf-8"))
    if not report.get("success", False):
        return RenderResult(
            success=False,
            report=report,
            error=report.get("error") or f"Blender harness failed (exit code {rc}).",
            traceback=report.get("traceback"),
            stdout=stdout[-4000:],
            stderr=stderr[-4000:],
            elapsed_sec=elapsed,
        )

    # Run automated geometry diagnostics
    diag = analyze_scene(report.get("scene", {}), mode=config.mode)
    report["diagnostics"] = diag

    contact_sheet_path = None
    view_paths = [v["path"] for v in report.get("views", []) if Path(v["path"]).exists()]

    if not config.inspect_only and view_paths:
        cs_out = out_dir / "contact_sheet.png"
        contact_sheet_path = build_contact_sheet(
            report,
            output_path=cs_out,
            annotate_individual=config.annotate_individual,
        )
        report["contact_sheet"] = contact_sheet_path

    report_path = out_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    # Clean up intermediate raw file
    result_json_path.unlink(missing_ok=True)

    summary = format_llm_summary(report)
    return RenderResult(
        success=True,
        contact_sheet_path=contact_sheet_path,
        view_paths=view_paths,
        report_path=str(report_path),
        saved_blend_path=report.get("saved_blend"),
        exported_glb_path=report.get("exported_glb"),
        report=report,
        diagnostics=diag,
        summary_text=summary,
        stdout=stdout,
        stderr=stderr,
        elapsed_sec=elapsed,
    )


def inspect_model(
    source: str | Path | None = None,
    code: str | None = None,
    output_dir: str | Path | None = None,
    timeout: int = 60,
    blender_bin: str | None = None,
) -> RenderResult:
    """Fast geometry-only inspection (no rendering) for bounds, objects, and sanity diagnostics."""
    cfg = RenderConfig(
        source=source,
        code=code,
        output_dir=output_dir,
        inspect_only=True,
        timeout=timeout,
        blender_bin=blender_bin,
    )
    return render_model(cfg)
