# Butter Thinks the Fridge Light Is the Sun

![competition](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)
![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/fouroneadoa/butter-sunbath-3am/rank.svg)
![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/fouroneadoa/butter-sunbath-3am/reward.svg)

Entry for the [make.fun](https://make.fun) bounty "One Image: The Fridge at 3 A.M."

At 3 a.m. a pat of butter sunbathes on a slice of toast under the fridge
bulb, sunglasses on, arms behind its head, slowly melting into a puddle —
while the eggs glare, the pickles press their faces to the jar glass, and
the cheese fans itself with a lettuce leaf.

`main.py` is pure Python standard library. It renders one deterministic
1024×1024 PNG to `$MAKEFUN_OUTPUT_DIR/entry.png` (falling back to
`$OUT_DIR`, then `/output`): a hand-written supersampling rasterizer with
span fills, cached alpha-blend tables, a tiny bitmap font for the single
"BUTTER" wrapper label, and a zlib PNG encoder.
