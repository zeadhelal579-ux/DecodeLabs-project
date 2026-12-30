"""Build a 30-gear machine and synchronize a synthetic fault with its rotation."""

import argparse
import csv
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acoustics import (
    DURATION, FAULT_GEAR, FAULT_OFFSET, FAULT_SECTOR, FAULT_TIMES,
    FPS, ROTATION_SECONDS, SAMPLE_RATE, TEETH, create_recordings,
)


ROWS = 5
COLS = 6
SPACING = 1.43
TAU = math.tau
PALETTE = {
    "shell": (0.034, 0.056, 0.077),
    "panel": (0.017, 0.030, 0.045),
    "track": (0.07, 0.12, 0.16),
    "metal": (0.38, 0.52, 0.57),
    "hub": (0.086, 0.18, 0.21),
    "ink": (0.58, 0.75, 0.80),
    "title": (0.87, 0.94, 0.94),
    "cyan": (0.10, 0.72, 0.67),
    "amber": (1.00, 0.45, 0.15),
    "copper": (0.66, 0.30, 0.12),
    "crack": (0.055, 0.013, 0.012),
}


def material(name, metallic=0.0, roughness=0.45, emission=0.0):
    color = (*PALETTE[name], 1.0)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Emission Color"].default_value = color
    shader.inputs["Emission Strength"].default_value = emission
    return mat


def box(name, xyz, size, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        modifier = obj.modifiers.new("Rounded edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    obj.data.materials.append(mat)
    return obj


def disc(name, xyz, radius, depth, mat, parent=None, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def label(body, xyz, size, mat, font, *, center=False):
    data = bpy.data.curves.new(body, "FONT")
    data.body, data.size = body, size
    if font is not None:
        data.font = font
    data.align_x = "CENTER" if center else "LEFT"
    obj = bpy.data.objects.new(body, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = xyz
    data.materials.append(mat)
    return obj


def camera(name, xyz, target, scale):
    bpy.ops.object.camera_add(location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    obj.data.type = "ORTHO"
    obj.data.ortho_scale = scale
    return obj


def light(xyz, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=xyz)
    obj = bpy.context.object
    obj.rotation_euler = (-obj.location).to_track_quat("-Z", "Y").to_euler()
    obj.data.energy, obj.data.shape, obj.data.size, obj.data.color = energy, "DISK", size, color


def angle_distance(a, b):
    return abs((a - b + math.pi) % TAU - math.pi)


def gear_mesh(name, mat, crack_angle=None):
    profile = ((-0.50, 0.645), (-0.30, 0.645), (-0.20, 0.777),
               (0.20, 0.777), (0.30, 0.645))
    outline = []
    for tooth in range(TEETH):
        for step, radius in profile:
            angle = TAU * (tooth + step) / TEETH
            if crack_angle is not None and angle_distance(angle, crack_angle) < 0.10:
                radius -= 0.028
            outline.append((radius * math.cos(angle), radius * math.sin(angle)))
    count = len(outline)
    vertices = [(x, y, z) for z in (-0.11, 0.11) for x, y in outline]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces.extend((i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    return mesh


def stroke(name, points, width, mat, parent):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth, curve.bevel_resolution = width, 2
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, xyz in zip(spline.points, points):
        point.co = (*xyz, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    curve.materials.append(mat)
    return obj


def add_crack(gear, angle, mat):
    # Draw the jagged split on the moving gear face and branch it near the root.
    def path(profile):
        return [(r * math.cos(angle + a), r * math.sin(angle + a), 0.124) for r, a in profile]

    main = [(0.613, 0), (0.58, 0.048), (0.55, -0.025), (0.53, 0.032),
            (0.50, -0.045), (0.47, -0.010), (0.43, -0.055)]
    branch = [(0.53, 0.032), (0.55, 0.11), (0.52, 0.16)]
    stroke("G17 / main crack", path(main), 0.016, mat, gear)
    stroke("G17 / crack branch", path(branch), 0.010, mat, gear)


def set_linear(obj, path, start, end, frame_end):
    prop = path.split(".")[-1]
    setattr(obj, prop, start)
    obj.keyframe_insert(data_path=path, frame=1)
    setattr(obj, prop, end)
    obj.keyframe_insert(data_path=path, frame=frame_end)
    action = obj.animation_data.action
    slot = obj.animation_data.action_slot
    for fcurve in action.layers[0].strips[0].channelbag(slot).fcurves:
        for key in fcurve.keyframe_points:
            key.interpolation = "LINEAR"


def build_train(mats, small_font):
    healthy = gear_mesh("24-tooth gear blank", mats["metal"])
    fault_center = None
    for row in range(ROWS):
        for col in range(COLS):
            name = f"G{row * COLS + col + 1:02}"
            is_fault = name == FAULT_GEAR
            sign = 1 if (row + col) % 2 == 0 else -1
            start = 0 if sign == 1 else math.pi / TEETH
            x, y = -6.25 + SPACING * col, 2.65 - SPACING * row
            crack_angle = -(start + sign * TAU * FAULT_OFFSET / ROTATION_SECONDS)
            mesh = gear_mesh("G17 cracked teeth", mats["copper"], crack_angle) if is_fault else healthy
            gear = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(gear)
            gear.location = (x, y, 0.24)
            gear["rotation_period_seconds"] = ROTATION_SECONDS
            gear["rotation_direction"] = "CCW" if sign == 1 else "CW"
            gear["condition"] = "cracked tooth root" if is_fault else "healthy"
            set_linear(gear, "rotation_euler", (0, 0, start),
                       (0, 0, start + sign * TAU * DURATION / ROTATION_SECONDS), DURATION * FPS + 1)
            disc(f"{name} / hub", (0, 0, 0.125), 0.315, 0.063, mats["hub"], gear)
            disc(f"{name} / phase mark", (0.37, 0, 0.12), 0.031, 0.02,
                 mats["amber"] if is_fault else mats["ink"], gear, vertices=12)
            for index in range(3):
                angle = TAU * index / 3
                disc(f"{name} / bolt", (0.236 * math.cos(angle), 0.236 * math.sin(angle), 0.16),
                     0.038, 0.028, mats["metal"], gear, vertices=6)
            label(name, (x, y - 0.050, 0.425), 0.173,
                  mats["amber"] if is_fault else mats["title"], small_font, center=True)
            if is_fault:
                add_crack(gear, crack_angle, mats["crack"])
                fault_center = (x, y)
    return fault_center


def add_timeline_panel(scene, mats, font, mono, fault_center):
    x = 2.13
    box("Instrumentation panel", (4.30, -0.34, -0.025), (4.77, 7.97, 0.25), mats["panel"], 0.14)
    label("ACOUSTIC MONITOR", (x, 3.05, 0.235), 0.33, mats["title"], font)
    label("MIC-01   /   MOTOR GEARBOX", (x, 2.60, 0.235), 0.195, mats["cyan"], mono)
    box("Panel rule", (4.33, 2.28, 0.20), (4.42, 0.024, 0.023), mats["track"])

    label("8.00 s", (x, 1.52, 0.235), 0.66, mats["title"], font)
    label("PER REVOLUTION  /  7.50 RPM", (x, 1.13, 0.235), 0.178, mats["ink"], mono)
    label("G17", (x, 0.15, 0.235), 0.51, mats["amber"], font)
    label("CRACK AT TOOTH ROOT", (x, -0.23, 0.235), 0.195, mats["ink"], mono)
    label("SECTOR 04   [3.0, 4.0) s", (x, -0.59, 0.235), 0.2, mats["amber"], mono)
    label("ROTATION PHASE", (x, -1.38, 0.235), 0.2, mats["title"], mono)

    width, spacing = 0.45, 0.55
    for i in range(8):
        cell_x = x + 0.23 + i * spacing
        box(f"Sector {i + 1}", (cell_x, -1.95, 0.21), (width, 0.45, 0.045),
            mats["copper"] if i == FAULT_SECTOR - 1 else mats["track"], 0.03)
        label(str(i + 1).zfill(2), (cell_x, -2.01, 0.26), 0.173, mats["title"], mono, center=True)
    cursor = box("Phase cursor", (x + 0.01, -2.34, 0.22), (0.105, 0.08, 0.027), mats["cyan"], 0.024)
    phase_driver = cursor.driver_add("location", 0).driver
    phase_driver.expression = f"{x + 0.01} + ((frame - 1) % {FPS * ROTATION_SECONDS}) / {FPS * ROTATION_SECONDS} * 4.4"

    label("ONE TICK PER REVOLUTION", (x, -2.97, 0.235), 0.20, mats["ink"], mono)
    label("3.50 s    /    11.50 s", (x, -3.39, 0.235), 0.225, mats["title"], mono)
    status = disc("Transient signal LED", (6.31, -3.26, 0.22), 0.097, 0.05, mats["amber"], vertices=24)

    for instant in FAULT_TIMES:
        frame = round(instant * FPS) + 1
        for key_frame, visible in [(frame - 1, False), (frame, True), (frame + 8, False)]:
            status.hide_render = status.hide_viewport = not visible
            for prop in ("hide_render", "hide_viewport"):
                status.keyframe_insert(data_path=prop, frame=key_frame)
        scene.timeline_markers.new(f"G17 tick / {instant:.2f}s", frame=frame)
    for index in range(DURATION // ROTATION_SECONDS):
        scene.timeline_markers.new(f"Encoder zero / turn {index + 1}", frame=index * ROTATION_SECONDS * FPS + 1)

    gx, gy = fault_center
    # The neighboring tooth contact is fixed in machine coordinates.
    for delta_y in (-0.105, 0.105):
        box("G17 contact witness", (gx + SPACING / 2, gy + delta_y, 0.48),
            (0.085, 0.032, 0.021), mats["amber"], 0.012)


def save_metadata(output):
    with (output / "phase_reference.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("frame", "time_s", "revolution", "phase_deg", "sector", "encoder_index"))
        for frame in range(1, DURATION * FPS + 1):
            second = (frame - 1) / FPS
            phase = second % ROTATION_SECONDS
            writer.writerow((frame, f"{second:.6f}", int(second // ROTATION_SECONDS) + 1,
                             f"{phase * 360 / ROTATION_SECONDS:.4f}", int(phase) + 1, int(phase == 0)))

    events = [{"gear_id": FAULT_GEAR, "time_s": t, "frame": round(t * FPS) + 1,
               "audio_sample": round(t * SAMPLE_RATE), "sector": FAULT_SECTOR,
               "phase_deg": FAULT_OFFSET * 360 / ROTATION_SECONDS, "defect": "cracked tooth root"}
              for t in FAULT_TIMES]
    metadata = {
        "gear_count": ROWS * COLS, "teeth_per_gear": TEETH,
        "rotation_period_s": ROTATION_SECONDS, "fps": FPS, "duration_s": DURATION,
        "sample_rate_hz": SAMPLE_RATE, "audio_channels": 1, "audio_synthetic": True,
        "encoder_phase_convention": "0 at frame 1; sector 1 = [0, 1) seconds after index",
        "events": events,
    }
    (output / "ground_truth.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    audio = create_recordings(output / "audio")
    save_metadata(output)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Gearbox Acoustic Simulation"
    scene.frame_start, scene.frame_end = 1, DURATION * FPS
    scene.render.fps = FPS
    scene.sync_mode = "AUDIO_SYNC"
    scene.use_audio_scrub = True
    scene.render.resolution_x, scene.render.resolution_y = 1536, 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.10, 0.17, 0.21, 1)
    scene.world.node_tree.nodes.get("Background").inputs[1].default_value = 0.35
    scene.view_settings.view_transform = "AgX"

    finishes = {"metal": (0.69, 0.29, 0), "hub": (0.38, 0.38, 0),
                "copper": (0.50, 0.39, 0), "ink": (0, 0.45, 0.42),
                "title": (0, 0.45, 0.63), "cyan": (0, 0.4, 0.85), "amber": (0, 0.4, 0.70)}
    mats = {name: material(name, *finishes.get(name, (0, 0.52, 0))) for name in PALETTE}

    font_dir = Path("/usr/share/fonts/liberation")
    bold_path = font_dir / "LiberationSans-Bold.ttf"
    mono_path = font_dir / "LiberationMono-Regular.ttf"
    bold = bpy.data.fonts.load(str(bold_path)) if bold_path.exists() else None
    mono = bpy.data.fonts.load(str(mono_path)) if mono_path.exists() else None

    box("Machine backing", (0, 0, -0.77), (40, 34, 0.30), mats["panel"])
    box("Drive module housing", (-2.7, -0.18, -0.26), (9.00, 7.65, 0.54), mats["shell"], 0.23)
    for edge in (-6.98, 1.57):
        for y in (-3.72, 3.39):
            disc("Housing screw", (edge, y, 0.03), 0.092, 0.075, mats["metal"], vertices=8)

    label("DRIVE MODULE", (-7.0, 4.13, 0.22), 0.54, mats["title"], bold)
    label("LINE 01   /   30-GEAR TRANSMISSION", (-6.96, 3.76, 0.22), 0.196, mats["cyan"], mono)
    fault_center = build_train(mats, mono)
    add_timeline_panel(scene, mats, bold, mono, fault_center)
    overview = camera("01 / Gearbox overview", (0, -1.55, 22), (0, 0.04, 0), 15.2)
    gx, gy = fault_center
    detail = camera("02 / G17 tooth-root detail", (gx + 0.16, gy - 0.5, 6), (gx + 0.38, gy, 0.25), 2.88)
    light((-4, -3, 9), 1750, 11, (0.79, 0.91, 1.0))
    light((6, 5, 7), 2250, 7.5, (1.0, 0.76, 0.53))
    light((-7, 4, 5), 950, 6, (0.46, 0.76, 1.0))

    scene.camera = overview
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.overlay.show_overlays = False
                space.shading.type = "SOLID"
                space.shading.color_type = "MATERIAL"
                space.shading.show_cavity = True

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.use_sequencer = False
    fault_frame = round(FAULT_TIMES[0] * FPS) + 1
    scene.frame_set(fault_frame)
    scene.render.filepath = str(output / "gearbox_overview.png")
    bpy.ops.render.render(write_still=True)
    scene.camera = detail
    scene.render.resolution_x, scene.render.resolution_y = 1280, 900
    scene.render.filepath = str(output / "gear_crack_detail.png")
    bpy.ops.render.render(write_still=True)

    scene.camera = overview
    scene.render.resolution_x, scene.render.resolution_y = 1536, 960
    scene.render.filepath = "//render/"
    scene.frame_set(1)
    scene.sequence_editor_create().strips.new_sound("MIC-01 / fault simulation", str(audio["faulty"]), 1, 1)
    bpy.context.preferences.filepaths.save_version = 0
    path = output / "gearbox_acoustic_simulation.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    strip = scene.sequence_editor.strips[0]
    strip.sound.filepath = bpy.path.relpath(str(audio["faulty"]))
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/gearbox"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    build(args.out.resolve())


if __name__ == "__main__":
    main()
