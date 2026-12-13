# busuko shell 18

music player i made. playlists, audio visualizer, themes, track list with search + drag to reorder, discord "listening to" status, local accounts

## run

```
pip install pygame-ce pydub numpy pypresence pillow mutagen
python busuko_shell_18.py
```

the visualizer needs ffmpeg on your PATH. songs aren't included, add your own mp3s (or make a `Default songs` folder next to the script and they load on first run)

## build exe

run `build_busuko_shell_18.bat`, it ends up in `%LOCALAPPDATA%\busuko_build\dist`
