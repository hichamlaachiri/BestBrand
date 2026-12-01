import os
import subprocess
import imageio_ffmpeg

ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
hero_dir = r'C:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\public\hero'
src = os.path.join(hero_dir, 'SLIDER 2.mov')
out_mp4 = os.path.join(hero_dir, 'slider-1.mp4')
out_poster = os.path.join(hero_dir, 'slider-1-poster.jpg')

vf_filter = "scale=if(gte(iw\\,ih)\\,min(1280\\,iw)\\,-2):if(gte(iw\\,ih)\\,-2\\,min(1080\\,ih)),fps=30"
cmd_vid = [
    ffmpeg, '-y', '-i', src,
    '-vf', vf_filter,
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '26',
    '-maxrate', '2000k', '-bufsize', '4000k',
    '-profile:v', 'main', '-level', '4.0', '-pix_fmt', 'yuv420p',
    '-an', '-movflags', '+faststart',
    out_mp4
]
subprocess.run(cmd_vid, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

cmd_poster = [
    ffmpeg, '-y', '-ss', '0.5', '-i', out_mp4,
    '-frames:v', '1', '-q:v', '4',
    out_poster
]
subprocess.run(cmd_poster, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

orig_mb = os.path.getsize(src) / (1024 * 1024)
new_mb = os.path.getsize(out_mp4) / (1024 * 1024)
poster_kb = os.path.getsize(out_poster) / 1024
print(f"SLIDER 2.mov ({orig_mb:.2f} MB) -> slider-1.mp4 ({new_mb:.2f} MB) | Poster: {poster_kb:.1f} KB")
