# explainers

Short documentaries for people who did not plan to learn something today. Each one follows a single
odd question to its answer.

An episode is one file, [`episode.toml`](episodes/dengue/episode.toml): the question, the sourced
claims, the licensed footage and the beats. A beat that states a number its source does not state
stops the render.

```sh
mise install && mise run install
uv run explainers check --online episodes/dengue   # finds quotes missing from their page
uv run explainers cut episodes/dengue              # writes episodes/dengue/out/cut.mp4
```

Needs `ffmpeg` and `curl`. The guide voice comes from Microsoft's online speech service, so the
narration text leaves your machine.

How we choose and tell a story: [docs/method.md](docs/method.md).

The code is MIT. The font is under the [SIL Open Font License](assets/Anton-OFL.txt). Each film
keeps the licence its episode file records.
