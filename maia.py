"""How tricky a position is for people.

Maia-3 is a small neural network that learned from Lichess blitz games which move a player of a given rating plays.
chances() runs it with numpy alone. rating() turns the chance that someone finds a good move into a puzzle rating, with
a formula fitted on 6,000 Lichess puzzles. On 6,000 others it was 217 points off on average. Always guessing the average
puzzle would be 313 points off."""
import math
import os

import chess
import numpy as np

LEVEL = 1400       # the rating of the players it asks. Others between 1000 and 1800, or several together, were no better
_NET = {}


def net():
    if not _NET:
        with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'maia3.npz')) as f:
            _NET.update({k: f[k].astype(np.float32) for k in f.files})
    return _NET


def squares(b):
    """What the network knows about each square: the piece on it in the last 8 positions, the oldest first. Each position is seen
    from the side that was to move in it."""
    x, h = np.zeros((8, 12, 64), np.float32), b.copy()
    for i in range(7, -1, -1):
        for j in range(12):
            for s in chess.scan_forward(h.pieces_mask(j % 6 + 1, h.turn if j < 6 else not h.turn)):
                x[i, j, s if h.turn else s ^ 56] = 1
        if h.move_stack:
            h.pop()                                       # without older moves the oldest position is repeated
    return x.reshape(96, 64).T


def gelu(x):
    """x times the chance that a normal random number is smaller than x. The error is below 0.0000002."""
    z = np.abs(x) * 0.70710678
    t = 1 / (1 + 0.3275911 * z)
    tail = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * np.exp(-z * z) / 2
    return x * np.where(x < 0, tail, 1 - tail)


def chances(b):
    """{move: chance that a player with the rating LEVEL plays it}"""
    n = net()

    def layer(x, name):
        return x @ n[name + '.w'].T + n[name + '.b']

    def norm(x, name):
        x = x - x.mean(-1, keepdims=True)
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-5) * n[name + '.w'] + n[name + '.b']

    def scale(x, name):
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-7) * n[name]

    with np.errstate(all='ignore'):                       # numpy on a Mac warns about nothing here
        who = LEVEL / 5000 * n['low'] + (1 - LEVEL / 5000) * n['high']
        x = layer(np.hstack([squares(b), np.tile(who, (64, 2))]), 'in')
        for i in map(str, range(8)):
            y = norm(gelu(layer(norm(gelu(layer(x.mean(0), 'a' + i)), 'b' + i), 'c' + i)), 'd' + i)
            q, k, v = (x @ n['qkv' + i].T).reshape(64, 3, 8, 32).transpose(1, 2, 0, 3)
            a = q @ k.transpose(0, 2, 1) / math.sqrt(32) + (y.reshape(8, 64) @ n['shared'].T).reshape(8, 64, 64)
            a = np.exp(a - a.max(-1, keepdims=True))
            a = a / a.sum(-1, keepdims=True) @ v
            x = scale(x + a.transpose(1, 0, 2).reshape(64, 256) @ n['out' + i].T, 'e' + i)
            x = scale(x + layer(gelu(layer(x, 'f' + i)), 'g' + i), 'h' + i)
        x = norm(x, 'end')
        start, goal = x @ n['from'].T, x @ n['to'].T
        score, piece = start @ goal.T / 16, goal @ n['promo'].T * 16
    flip, moves = 0 if b.turn else 56, list(b.legal_moves)
    v = np.array([score[m.from_square ^ flip, m.to_square ^ flip] + (piece[m.to_square ^ flip, 5 - m.promotion] if m.promotion else 0) for m in moves], float)
    v = np.exp(v - v.max())
    return dict(zip(moves, (v / v.sum()).tolist()))


def rating(b, good, cont=()):
    """The rating of a position in which each of the good moves counts, the best one first. cont is the rest of the solution
    as continuation() in analyse.py writes it, because a longer one is harder."""
    def chance(moves, least):
        c = chances(b)
        return max(least, sum(c.get(m, 0) for m in moves))

    b, best, p = b.copy(), good[0], min(0.999, chance(good, 0.001))
    r = 1410 - 75 * math.log(p / (1 - p))                 # people see it less often
    r += -180 if b.gives_check(best) else 0 if b.is_capture(best) or best.promotion else 55      # a check is easy to find, a quiet move hard
    for step in cont:
        b.push(best)
        b.push(chess.Move.from_uci(step['o'].split(' ')[1]))
        best = chess.Move.from_uci(step['s'].split(' ')[1])
        r += 50 - 260 * math.log(min(1, chance([chess.Move.from_uci(u) for u in step['a']], 0.1)))
    return 10 * round(r / 10)
