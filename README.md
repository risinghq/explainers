# explainers

Short documentaries for people who did not plan to learn something today. Each one follows a single
odd question to its answer.

An episode is one file, [`episode.toml`](episodes/dengue/episode.toml): the question, the sourced
claims, the licensed footage and the beats. Everything it shows plays on an old television in a
Blender set, which gives film of any age and quality one look.

## Stages

Each stage is cheaper than the next. Approve one before you pay for the one after it.

| Stage          | Command                               | What you judge                           |
| -------------- | ------------------------------------- | ---------------------------------------- |
| Preproduction  | `explainers check --online EPISODE`   | Facts, sources and licences              |
|                | `explainers voice EPISODE`            | How the script sounds                    |
|                | `explainers previs EPISODE`           | Pace, shots and camera, in `previs.mp4`  |
| Look           | `explainers look EPISODE`             | Light and colour, one still from each shot |
| Production     | `explainers final EPISODE`            | The film, graded and mixed, in `final.mp4` |

Edit `episode.toml` and run `previs` again until the cut is right. `look` and `final` film what the
last `previs` built. A `final` that was stopped goes on where it was.

## Setup

```sh
mise install && mise run install
uv run explainers check --online episodes/dengue
```

`voice` and the stages after it need `ffmpeg` and `ELEVENLABS_API_KEY`. Recorded takes are kept in
`~/.cache/explainers`, so the key is used only when the script changes. `previs`, `look` and `final`
need Blender 5 and an NVIDIA RTX card. Set `BLENDER` to its path. From WSL that can be the Windows
`blender.exe`.

How we choose and tell a story: [docs/method.md](docs/method.md).

The code is MIT. The font is under the [SIL Open Font License](assets/Anton-OFL.txt). The models
are CC0, from [Poly Haven](https://polyhaven.com). Each film keeps the licence its episode file
records.
