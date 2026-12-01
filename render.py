#!/usr/bin/env python3
import json, subprocess
from pathlib import Path

ASSET = Path('assets')
OUT = Path('output')
OUT.mkdir(exist_ok=True)

videos = sorted(p for p in ASSET.iterdir() if p.suffix.lower() in {'.mp4','.mov','.mkv','.webm'})
audios = sorted(p for p in ASSET.iterdir() if p.suffix.lower() in {'.mp3','.wav','.m4a','.aac','.ogg'})
if not videos:
    raise SystemExit('Upload one visual video file to assets/.')
if not audios:
    raise SystemExit('Upload one separate narration audio file to assets/.')
video, audio = videos[0], audios[0]

probe = subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(audio)], text=True)
duration = float(json.loads(probe)['format']['duration'])
if duration <= 0:
    raise SystemExit('Could not read narration duration.')
final = OUT / 'KathaStudio_Short.mp4'
cmd = ['ffmpeg','-y','-stream_loop','-1','-i',str(video),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-vf','scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-t',f'{duration:.3f}','-shortest','-movflags','+faststart',str(final)]
subprocess.run(cmd, check=True)
print(f'Rendered {final} with narration duration {duration:.2f} seconds; source visuals looped and original video audio ignored.')
