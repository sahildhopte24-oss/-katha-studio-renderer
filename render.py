#!/usr/bin/env python3
import subprocess, json
from pathlib import Path
ASSET_DIR=Path('assets'); OUT=Path('output'); OUT.mkdir(exist_ok=True)
audios=[]
for ext in ('*.mp3','*.wav','*.m4a','*.aac','*.ogg'): audios.extend(ASSET_DIR.glob(ext))
if not audios: raise SystemExit('No narration file found in assets/. Add one MP3/WAV/M4A/AAC/OGG.')
clips=[]
for ext in ('*.mp4','*.mov','*.mkv','*.webm'): clips.extend(ASSET_DIR.glob(ext))
clips=sorted(clips)
if not clips: raise SystemExit('No video clips found in assets/. Add one or more clips.')
audio=audios[0]
probe=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(audio)],text=True)
duration=float(json.loads(probe)['format']['duration']); segment=duration/len(clips)
parts=[]
for i,clip in enumerate(clips):
    part=OUT/f'scene_{i:02d}.mp4'
    subprocess.run(['ffmpeg','-y','-stream_loop','-1','-i',str(clip),'-t',str(segment),'-vf','scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30','-an','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p',str(part)],check=True)
    parts.append(part)
concat=OUT/'concat.txt'; concat.write_text(''.join(f"file '{p.resolve()}'\n" for p in parts))
joined=OUT/'joined.mp4'
subprocess.run(['ffmpeg','-y','-f','concat','-safe','0','-i',str(concat),'-c','copy',str(joined)],check=True)
final=OUT/'KathaStudio_Short.mp4'
subprocess.run(['ffmpeg','-y','-i',str(joined),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(final)],check=True)
print(f'Rendered {final}; narration {duration:.2f}s; scenes {len(clips)}')
