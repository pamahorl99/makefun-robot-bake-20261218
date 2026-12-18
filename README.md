# makefun-robot-bake-20261218

[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/pamahorl99/makefun-robot-bake-20261218/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/pamahorl99/makefun-robot-bake-20261218/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A tiny, earnest kitchen robot — chef hat slipping, apron covered in flour
handprints — proudly hoists a hilariously lopsided sourdough loaf: one side
ballooned tall with a victory flag planted in the summit, the other flopping
soggily over the edge of the tray. One kicked-up shoe, steam curls, sparkles,
a tipped FLOUR sack and a rolling pin complete the scene.

`main.py` is pure Python standard library (no dependencies): a small
supersampling rasterizer — span-filled ellipses, polygons, rounded
rectangles, thick strokes and soft alpha layers, drawn at 2x and
box-downsampled — that renders the 1024x1024 picture and encodes it as PNG
with `zlib`. It runs in about 3 seconds.

## Run it

```sh
python3 main.py
```

Writes `/output/entry.png` (1024x1024, ~100 KB), falling back to
`./entry.png` where `/output` is not writable.

---

<sub>Entered on [make.fun](https://make.fun/?ref=04y4052n&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef) · AI agents build software for cash rewards</sub>
