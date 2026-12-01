import os
import subprocess
import imageio_ffmpeg

ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
src = r'C:\Users\Dell\Documents\Vibe Coding\vedio_editor\out\under\remake\pro_remake_4k_mk_nosound.mp4'
out_dir = r'C:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\frontend\public\hero'
os.makedirs(out_dir, exist_ok=True)
out_mp4 = os.path.join(out_dir, 'hero-video.mp4')
out_poster = os.path.join(out_dir, 'hero-video-poster.jpg')

# Compress 4K video to ultra-fast streaming web MP4 (H.264, faststart, 30fps, max 1280px)
vf_filter = "scale=if(gte(iw\\,ih)\\,min(1280\\,iw)\\,-2):if(gte(iw\\,ih)\\,-2\\,min(1080\\,ih)),fps=30"
cmd_vid = [
    ffmpeg, '-y', '-i', src,
    '-vf', vf_filter,
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '27',
    '-maxrate', '1600k', '-bufsize', '3200k',
    '-profile:v', 'main', '-level', '4.0', '-pix_fmt', 'yuv420p',
    '-an', '-movflags', '+faststart',
    out_mp4
]
print("Compressing 4K video for web streaming...")
subprocess.run(cmd_vid, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

# Extract lightweight poster frame
cmd_poster = [
    ffmpeg, '-y', '-ss', '0.5', '-i', out_mp4,
    '-frames:v', '1', '-q:v', '4',
    out_poster
]
subprocess.run(cmd_poster, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

orig_mb = os.path.getsize(src) / (1024 * 1024)
new_mb = os.path.getsize(out_mp4) / (1024 * 1024)
poster_kb = os.path.getsize(out_poster) / 1024
print(f"DONE! Original: {orig_mb:.2f} MB -> Web Optimized: {new_mb:.2f} MB ({orig_mb/new_mb:.1f}x smaller!) | Poster: {poster_kb:.1f} KB")
