"""Render the Blender gearbox with its synchronized fault recording."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def render(output: Path, step: int) -> None:
    scene = bpy.context.scene
    source_fps = scene.render.fps
    if source_fps % step:
        raise ValueError("Frame step must divide the scene frame rate.")
    if (scene.frame_end - scene.frame_start + 1) % step:
        raise ValueError("The selected timeline must contain a whole number of preview frames.")

    audio = output.parent / "audio" / "gearbox_faulty.wav"
    if not audio.is_file():
        raise FileNotFoundError(audio)

    with tempfile.TemporaryDirectory(prefix="gearbox-render-") as folder:
        frames = Path(folder)
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 12
        scene.render.resolution_x, scene.render.resolution_y = 1152, 720
        scene.render.resolution_percentage = 100
        scene.render.use_sequencer = False
        scene.render.filepath = str(frames / "frame_")
        scene.frame_step = step
        bpy.ops.render.render(animation=True)

        expected = (scene.frame_end - scene.frame_start + 1) // step
        if len(list(frames.glob("frame_*.png"))) != expected:
            raise RuntimeError(f"Blender did not render all {expected} preview frames.")

        result = output.with_name(f".{output.stem}.partial.mp4")
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-framerate", str(source_fps // step), "-pattern_type", "glob",
                "-i", str(frames / "frame_*.png"), "-i", str(audio),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "fast",
                "-crf", "19", "-r", str(source_fps), "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(result),
            ],
            check=True,
        )
        result.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(bpy.data.filepath).parent / "gearbox_demo.mp4")
    parser.add_argument("--step", type=int, default=2, choices=(1, 2, 3, 4, 6))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    render(args.out.resolve(), args.step)


if __name__ == "__main__":
    main()
