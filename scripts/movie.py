"""Render an animated scene in Blender, then verify and encode outside Blender."""
from pathlib import Path
import sys

FRAMES = 48
FPS = 12
ROOT = Path("frames")


def render():
    import bpy
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.frame_step = 1, FRAMES, 1
    scene.render.fps, scene.render.fps_base = FPS, 1.0
    scene.render.filepath = str(ROOT.resolve() / "frame_")
    scene.render.use_file_extension = True
    scene.render.use_overwrite = True
    scene.render.use_placeholder = False
    scene.cycles.samples = 12
    scene.cycles.seed = 0
    scene.cycles.use_animated_seed = False
    bpy.ops.render.render(animation=True)


def encode(iteration):
    import subprocess
    from PIL import Image, ImageChops, ImageStat

    sheet = Image.new("RGB", (768, 512))
    samples = [1, 10, 20, 29, 39, FRAMES]
    motion = 0
    for number in range(1, FRAMES + 1):
        with Image.open(ROOT / f"frame_{number:04}.png") as frame:
            if frame.size != (512, 512) or frame.format != "PNG":
                raise ValueError(f"Invalid frame {number}")
            rgb = frame.convert("RGB")
            thumb = rgb.resize((64, 64))
            if ImageStat.Stat(thumb.convert("L")).mean[0] < 5:
                raise ValueError(f"BLACK_IMAGE frame {number}")
            if number == 1:
                first = thumb
            else:
                delta = ImageChops.difference(first, thumb)
                motion = max(motion, sum(ImageStat.Stat(delta).mean) / 3)
            if number in samples:
                i = samples.index(number)
                sheet.paste(rgb.resize((256, 256)), (256 * (i % 3), 256 * (i // 3)))
    if motion < 0.5:
        raise ValueError("STATIC_VIDEO: add visible keyframed motion across frames 1-48")
    target = f"output/video_{iteration}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                    "-start_number", "1", "-i", str(ROOT / "frame_%04d.png"),
                    "-frames:v", str(FRAMES), "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", target], check=True)
    count = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                     "-count_frames", "-show_entries", "stream=nb_read_frames",
                                     "-of", "csv=p=0", target])
    if int(count) != FRAMES:
        raise ValueError("Incomplete MP4")
    sheet.save("output/render.png")


if __name__ == "__main__":
    if "--background" in sys.argv:
        render()
    else:
        encode(int(sys.argv[1]))
