"""Astral Age Sprint entrypoint (standard library only).

Copies the keyframes sheet (keyframes.jpg, made from video.mp4 with the
competition's exact ffmpeg commands) to /output/entry.png and prints that path.
Runs in the make.fun sandbox: no network, no video tools, 60 seconds.
"""
import os
import shutil

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)
