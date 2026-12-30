# DecodeLabs — Simulation

Original Blender scene generation and acoustic/encoder simulation for six machines, including gearbox layouts, fault definitions and the original pilot data.

Restore the exact original WAVs, model scene and visuals from the repository root:

```bash
cat assets/pilot-audio/pilot-audio.tar.gz.part* | tar -xz
cat assets/original-scene/original-scene.tar.gz.part* | tar -xz
```

Original simulation code is in `simulation/gearbox/`. The additional five showcase recordings are reproducible using `python -m simulation.gearbox.showcase` with NumPy and the pilot assets. The full-resolution video, Blender scene and renders are retained in the original-scene archive.

[Backend](../../tree/backend) · [AI](../../tree/ai) · [Full showcase](../../tree/frontend-deploy)
