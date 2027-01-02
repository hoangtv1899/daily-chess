"""How tricky a position is for people.

Maia is a small neural network that learned from millions of Lichess games which move a player of a certain level plays.
chances() runs it with numpy alone. rating() turns the chance that someone finds a good move into a puzzle rating, with
a formula fitted on 6,000 Lichess puzzles. On 6,000 others it was 238 points off on average. Always guessing the average
puzzle would be 313 points off."""
import math
import os

import chess
import numpy as np

QUEEN = [(0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)]
KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
_NET = {}


def net():
    if not _NET:
        with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'maia1500.npz')) as f:
            _NET.update({k: f[k].astype(np.float32) for k in f.files})
    return _NET


def planes(b):
    """What the network looks at: the last 8 positions, seen from the side to move, then castling, colour and the 50-move count."""
    me, x, h = b.turn, np.zeros((112, 64), np.float32), b.copy()
    for i in range(8):
        for j in range(12):
            for s in chess.scan_forward(h.pieces_mask(j % 6 + 1, me if j < 6 else not me)):
                x[13 * i + j, s if me else s ^ 56] = 1
        if h.move_stack and h.is_repetition(2):
            x[13 * i + 12] = 1
        if h.move_stack:
            h.pop()                                       # without older moves the oldest position is repeated
        elif h.fen() == chess.STARTING_FEN:
            break
    x[104], x[105] = b.has_queenside_castling_rights(me), b.has_kingside_castling_rights(me)
    x[106], x[107] = b.has_queenside_castling_rights(not me), b.has_kingside_castling_rights(not me)
    x[108], x[109], x[111] = not me, b.halfmove_clock, 1
    return x.reshape(112, 8, 8)


def conv(x, name):
    """A 3 by 3 convolution over the board."""
    n, p = net(), np.zeros((len(x), 10, 10), np.float32)
    p[:, 1:9, 1:9] = x
    v = np.lib.stride_tricks.sliding_window_view(p, (3, 3), axis=(1, 2)).transpose(1, 2, 0, 3, 4).reshape(64, -1)
    return (v @ n[name + 'w'].T + n[name + 'b']).T.reshape(-1, 8, 8)


def place(b, m):
    """Where the network's answer for this move is: one board for each direction and distance, seen from the side to move."""
    flip = 0 if b.turn else 56
    a, c = m.from_square ^ flip, m.to_square ^ flip
    if b.is_castling(m):
        c = 7 if c > a else 0                             # the king takes its own rook
    dx, dy = c % 8 - a % 8, c // 8 - a // 8
    if m.promotion in (chess.QUEEN, chess.ROOK, chess.BISHOP):
        k = 64 + 3 * (dx + 1) + (chess.ROOK, chess.BISHOP, chess.QUEEN).index(m.promotion)
    elif (dx, dy) in KNIGHT:
        k = 56 + KNIGHT.index((dx, dy))
    else:
        far = max(abs(dx), abs(dy))
        k = 7 * QUEEN.index((dx // far, dy // far)) + far - 1
    return k, a // 8, a % 8


def chances(b):
    """{move: chance that a player rated about 1500 plays it}"""
    n, relu = net(), lambda v: np.maximum(v, 0)
    with np.errstate(all='ignore'):                       # numpy on a Mac warns about nothing here
        x = relu(conv(planes(b), 'in'))
        for i in range(6):
            y = conv(relu(conv(x, f'a{i}')), f'b{i}')
            s = n[f't{i}w'] @ relu(n[f's{i}w'] @ y.mean(axis=(1, 2)) + n[f's{i}b']) + n[f't{i}b']
            half = len(s) // 2
            x = relu(x + y / (1 + np.exp(-s[:half, None, None])) + s[half:, None, None])
        out = conv(relu(conv(x, 'p')), 'q')
    moves = list(b.legal_moves)
    v = np.array([out[place(b, m)] for m in moves], float)
    v = np.exp(v - v.max())
    return dict(zip(moves, (v / v.sum()).tolist()))


def rating(b, good, cont=()):
    """The rating of a position in which each of the good moves counts, the best one first. cont is the rest of the solution
    as continuation() in analyse.py writes it, because a longer one is harder."""
    def chance(moves):
        c = chances(b)
        return min(0.999, max(0.001, sum(c.get(m, 0) for m in moves)))

    b, best, p = b.copy(), good[0], chance(good)
    r = 1370 - 50 * math.log(p / (1 - p))                 # people see it less often
    r += -190 if b.gives_check(best) else 0 if b.is_capture(best) or best.promotion else 70      # a check is easy to find, a quiet move hard
    for step in cont:
        b.push(best)
        b.push(chess.Move.from_uci(step['o'].split(' ')[1]))
        best = chess.Move.from_uci(step['s'].split(' ')[1])
        r += 90 - 115 * math.log(chance([chess.Move.from_uci(u) for u in step['a']]))
    return 10 * round(r / 10)
