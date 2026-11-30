#!/bin/zsh
# Self-generated fixture: macOS `say` voice Samantha reads sentences.txt (self-written).
# Output: meeting_01.wav, 16 kHz mono 16-bit PCM. Run from this directory.
set -e
sed 's/$/ [[slnc 1200]]/' sentences.txt > /tmp/meeting_01.txt
say -v Samantha -f /tmp/meeting_01.txt -o /tmp/meeting_01.aiff
afconvert -f WAVE -d LEI16@16000 -c 1 /tmp/meeting_01.aiff meeting_01.wav
