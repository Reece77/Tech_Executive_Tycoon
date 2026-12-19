"""sim-core's derivation packs each spawn-key int into little-endian 32-bit words with no length
marker, and ADR-0024 maps a negative turn t to 2**32 + |t|, i.e. the words [|t|, 1]. Stream id 1
is people_gen, so stream(-t, X, *key) and stream(t, 'people_gen', id(X), *key) are one generator."""
from tst.sim.rng import RngFactory, STREAM_IDS
f = RngFactory(7)
print({k: STREAM_IDS[k] for k in ("people_gen", "events", "founder")})
for t in (5, 60, 150, 179):
    a = f.stream(-t, "events").random(4)
    b = f.stream(t, "people_gen", STREAM_IDS["events"]).random(4)
    c = f.stream(-t, "careers", 1, 99, -t, 0).standard_normal(2)
    d = f.stream(t, "people_gen", STREAM_IDS["careers"], 1, 99, t, 1, 0).standard_normal(2)
    print(t, "events(-t) == people_gen(t, events id):", (a == b).all(), "| careers(-t, ..., month -t) == people_gen(t, 78, ..., t, 1, 0):", (c == d).all())
# a negative key part at a non-negative turn: (k, 1) and (-k,) are one key
print("stream(3, 'talks', -4) == stream(3, 'talks', 4, 1):", (f.stream(3, "talks", -4).random(3) == f.stream(3, "talks", 4, 1).random(3)).all())
