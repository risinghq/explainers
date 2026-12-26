# explainers

Short documentaries for people who did not plan to learn something today. Each one follows a single
odd question to its answer.

An episode is one file, [`episode.toml`](episodes/dengue/episode.toml): the question, the sourced
claims, the licensed footage, the music and the beats. Every shot is filmed in Blender on one of the
[sets](explainers/stage). Archive film plays on an old television, so film of any age and quality
belongs. The rest is shown as an object: a map with pins, letters on a desk, the portrait of a person,
a jar of larvae, a candle for each death. What a source describes and nobody filmed is staged in
one house, seen from inside, where people are dark shapes against the light of the door.

## Stages

Each stage is cheaper than the next. Approve one before you pay for the one after it.

| Stage          | Command                               | What you judge                           |
| -------------- | ------------------------------------- | ---------------------------------------- |
| Preproduction  | `explainers check --online EPISODE`   | Facts, sources and licences              |
|                | `explainers voice EPISODE`            | How the script sounds                    |
|                | `explainers previs EPISODE`           | Pace, shots and camera, in `previs.mp4`  |
| Look           | `explainers look EPISODE`             | Light and colour, one still from each shot |
| Production     | `explainers final EPISODE`            | The film, graded and mixed, in `final.mp4` |
|                | `explainers sources EPISODE`          | The page of sources, in [`SOURCES.md`](episodes/dengue/SOURCES.md) |

Edit `episode.toml` and run `previs` again until the cut is right. `look` and `final` film what the
last `previs` built. A `final` that was stopped goes on where it was.

## Setup

```sh
mise install && mise run install
uv run explainers check --online episodes/dengue
```

`voice` and the stages after it need `ffmpeg` and `ELEVENLABS_API_KEY`. Recorded takes are kept in
`~/.cache/explainers`, one for each chapter of the script. A changed line records its chapter again,
and the rest stay as they were. `previs`, `look` and `final` need Blender 5. Set `BLENDER` to its path. From WSL that can be the Windows `blender.exe`. They use
an NVIDIA RTX card if there is one, and the processor if not, which is much slower.

Music is not in this repository, because its licence does not let us hand it on. An episode names
its track and page. Download it to `~/.cache/explainers/music`.

Films and papers download themselves, but some libraries only answer a browser. Then `explainers`
prints the name it expects. Download the file from its page and save it in `~/.cache/explainers`
under that name.

How we choose and tell a story: [docs/method.md](docs/method.md). What to check before you leave each
stage: [docs/checklist.md](docs/checklist.md).

The code is MIT. The fonts in [assets](assets) are under the SIL Open Font License. The models
are CC0, from [Poly Haven](https://polyhaven.com), and so are the people and the heads, made with
[MakeHuman](https://static.makehumancommunity.org). The borders and rivers are public domain, from
[Natural Earth](https://www.naturalearthdata.com). Each film keeps the licence its episode file
records.
