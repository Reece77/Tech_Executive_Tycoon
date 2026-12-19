"""In a 1995 game, compare the launch check's feature score (shown_turn, clamped at 0) with the
score at the month just played (state.turn - 1)."""
from tst.balance import m50, m50c
from tst.sim.products.phases import current_feature, shown_turn
from tst.sim.products import formulas as f

game = m50.start(1, 1995)
d = game.loaded.game_data
for cat in ("dev_tools", "b2b_saas", "consumer_apps"):
    c = d.category(cat)
    print(cat, "F_exp(-180)", round(f.expected_features(c, -180), 2), "F_exp(-1)", round(f.expected_features(c, -1), 2), "F_exp(0)", round(f.expected_features(c, 0), 2))
for _ in range(14):
    m50c.web_product(game)
    game.turn()
s = game.state
print("turn", s.turn, "shown_turn", shown_turn(s))
for p in s.company_products(1):
    print(p.name, p.status, "points", round(p.feature_points, 1),
          "score@shown_turn", round(current_feature(p, d, shown_turn(s)), 1),
          "score@turn-1", round(current_feature(p, d, s.turn - 1), 1), "launched", p.launched_turn)
