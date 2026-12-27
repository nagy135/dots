#!/bin/zsh
# Usage: scripts/thumbnail.sh <clean 1920x1080 still> "<title>" <output.jpg>
set -euo pipefail
tmp=$(mktemp -d); trap 'rm -r "$tmp"' EXIT
cat > "$tmp/title.ass" <<A
[Script Info]
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: T,Georgia,150,&H00D8F4FF,&H0,&H001B1107,&H003B3A92,-1,-1,0,0,100,100,-2,0,1,7,7,2,80,80,60,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
Dialogue: 0,0:00:00.00,0:00:10.00,T,,0,0,0,,$2
A
ffmpeg -nostdin -v error -y -i "$1" -vf "subtitles=$tmp/title.ass:fontsdir=/System/Library/Fonts/Supplemental" -frames:v 1 -q:v 3 "$3"
