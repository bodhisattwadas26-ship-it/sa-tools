#!/usr/bin/env bash
# Final assembly (laptop step "mux with -map 0:v:0 -map 1:a:0"): silent render + mixed audio [+ burned .ass subs] -> final mp4.
# usage: finalize.sh video.mp4 audio.(wav|m4a) out.mp4 [subs.ass]
set -euo pipefail
v=$1; a=$2; out=$3; subs=${4:-}
vf=()
# Segoe UI Black (laptop) does not exist on Linux: same .ass, Noto Sans Black (fonts-noto-core)
[ -n "$subs" ] && { sed 's/Segoe UI Black/Noto Sans Black/' "$subs" > /tmp/subs_linux.ass; subs=/tmp/subs_linux.ass; }
[ -n "$subs" ] && vf=(-vf "ass=$subs" -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p) || vf=(-c:v copy)
ffmpeg -v error -y -i "$v" -i "$a" -map 0:v:0 -map 1:a:0 "${vf[@]}" -c:a aac -b:a 320k -shortest -movflags +faststart "$out"
# QA: both streams present, duration within 0.2 s of the render
dv=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$v"); do_=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$out")
ffprobe -v error -show_entries stream=codec_type -of csv=p=0 "$out" | sort | tr '\n' ' ' | grep -q "audio video" || { echo "QA FAIL: missing stream"; exit 1; }
python3 -c "import sys; d=abs(float(sys.argv[1])-float(sys.argv[2])); print(f'duration render={sys.argv[1]} final={sys.argv[2]}'); sys.exit(d>0.2)" "$dv" "$do_" || { echo "QA FAIL: duration"; exit 1; }
echo FINALIZE_OK
