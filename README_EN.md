# make-3d-timelapse

[简体中文](README.md) · [Skill instructions](SKILL.md) · [CLI guide](references/toolkit.md)

Give Codex a scene and a change you want the viewer to see. Start from a sentence, an existing Blender scene, a shot list or a frame sequence.

![Four frames from the procedural demo showing a seedling, a bud, a flower and a field of sunflowers](docs/season.jpg)

*The included 24-second example runs at 24 fps. Its geometry, cameras and stereo score are generated locally.*

## Install

Clone the repository into your Codex skills directory, or extract the [skill ZIP](https://github.com/LeonEthan/make-3d-timelapse/releases/latest/download/make-3d-timelapse.zip) there. The entry point should be `~/.codex/skills/make-3d-timelapse/SKILL.md`.

```sh
git clone https://github.com/LeonEthan/make-3d-timelapse.git "$HOME/.codex/skills/make-3d-timelapse"
python3 "$HOME/.codex/skills/make-3d-timelapse/scripts/film.py" doctor
```

Use Python 3.9 or later. The 3D workflow uses Blender. Encoding and verification use FFmpeg and ffprobe. Optional text overlays need Pillow and a font containing the required glyphs. Set `BLENDER_BIN`, `FFMPEG_BIN` or `FFPROBE_BIN` if a program is outside your `PATH`.

## Try a prompt in a new Codex session

> $make-3d-timelapse Show an empty street becoming a bustling night market in 30 seconds. Start close on a vendor switching on a light, then pull back to reveal the whole street. Deliver a vertical MP4 with original music and the editable Blender scene.

> $make-3d-timelapse Follow the assembly of a mechanical watch. Move inside the gear train and time the first movement of the balance wheel to the score.

## Plan your own scene

Start close on a concrete action, reveal the setting and compress the passage of time. Pause or change perspective before the decisive action. Give the viewer a moment to see the result in context.

Choose a pacing template for a place (`place`), a natural process (`nature`), an assembly sequence (`craft`), an event (`event`) or a custom subject (`open`). The planner creates editable shots, camera directions and sound cues. Codex builds or adapts scene geometry and motion to fit your subject.

```sh
F="$HOME/.codex/skills/make-3d-timelapse/scripts/film.py"
python3 "$F" init night-market --title "Night Market" --arc event --size 1080x1920 --fps 24 --seconds 30
python3 "$F" plan night-market --beats
```

The `init` command creates a project and a draft timeline. Only `--demo` adds the sunflower modelling script.

## Render the included example

Run the commands from a writable workspace. Use a new project directory and a fresh background Blender process.

```sh
F="$HOME/.codex/skills/make-3d-timelapse/scripts/film.py"
P="$PWD/season-demo"
python3 "$F" init "$P" --demo
python3 "$F" plan "$P" --audit --beats
"${BLENDER_BIN:-blender}" --background --factory-startup --python-exit-code 1 --python "$P/build_scene.py"
python3 "$P/sound.py"
python3 "$F" render "$P" --keys --samples 4
python3 "$F" render "$P" --samples 4
python3 "$F" encode "$P" --out "$P/delivery/preview.mp4"
python3 "$F" verify "$P" "$P/delivery/preview.mp4" --report "$P/delivery/qc.json" --sheet "$P/delivery/frames.jpg"
```

Use `film.json` to edit timing, `sources.csv` for provenance and usage rights, and `review.csv` for iteration notes. The detailed [research](references/research.md), [pacing](references/style.md), [scene](references/scene.md), [finishing](references/finish.md) and [command](references/toolkit.md) guides are written in Chinese.
