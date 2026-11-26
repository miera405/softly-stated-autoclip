#!/bin/bash
# Eenmalige installatie op een Mac. Vereist Homebrew (https://brew.sh).
set -e
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || brew install ffmpeg
python3 -m pip install --user -r requirements.txt
mkdir -p fonts
if [ ! -f fonts/Tanker-Regular.ttf ]; then
  curl -sSL -o /tmp/tanker.zip "https://api.fontshare.com/v2/fonts/download/tanker"
  unzip -o -q /tmp/tanker.zip -d /tmp/tanker
  find /tmp/tanker -name "Tanker-Regular.ttf" -exec cp {} fonts/ \;
fi
echo "Klaar. Gebruik: python3 autoclip.py pad/naar/video.mov --fix fixes.txt"
