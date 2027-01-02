"""Find the key mistakes in each new game and explain them. Needs python-chess, numpy and Stockfish."""
import datetime as dt
import io
import json
import math
import os
import random
import re
import shutil
import time
import zlib
from zoneinfo import ZoneInfo

import chess
import chess.engine
import chess.pgn

from download import HERE, NEW, VERSION, load_data, save_data
from maia import rating
from tactics import VALUE, pattern

MIN_DROP = 10      # a mistake costs at least this many points of win chance
CALM = 3           # calm moves in a row that separate one event from the next
DEPTH, DEEP = 16, 18
NAME = {1: 'pawn', 2: 'knight', 3: 'bishop', 4: 'rook', 5: 'queen'}
COUNT = {1: 'a', 2: 'two', 3: 'three', 4: 'four'}
EXTRA = 2          # at most this many more moves after the first one
RECENT = 80        # drill positions are kept for this many of the newest games
LONGEST = 20       # no search takes more seconds than this. At a fixed depth one can run away, mostly in endgames
BUDGET = 40 * 60   # stop bringing older games up to date after this many seconds; the next run goes on


def upto(depth):
    return chess.engine.Limit(depth=depth, time=LONGEST)


def win_chance(score, me):
    cp = score.pov(me).score(mate_score=100000)
    if abs(cp) >= 99000:
        return 100.0 if cp > 0 else 0.0
    cp = max(-2000, min(2000, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def play_through(eng, game, me, base, inc):
    """One row per half-move, with my win chance before and after it."""
    def look(b):
        if b.is_game_over():
            return (50.0 if not b.is_checkmate() else 0.0 if b.turn == me else 100.0), []
        info = eng.analyse(b, upto(DEPTH))
        return win_chance(info['score'], me), info['pv']

    board, clock, rows = game.board(), {True: base, False: base}, []
    before, line = look(board)
    for node in game.mainline():
        prior, mover = board.copy(), board.turn
        board.push(node.move)
        after, reply = look(board)
        left, spent = node.clock(), None
        if left is not None:
            spent = max(0, round(clock[mover] - left + inc, 1))
            clock[mover] = left
        rows.append({'board': prior, 'move': node.move, 'mine': mover == me, 'before': before, 'after': after,
                     'best': line[0] if line else None, 'line': reply, 'spent': spent, 'clk': left, 'ply': node.ply()})
        before, line = after, reply
    return rows


def events(rows):
    """Group mistakes that belong together, so that each event is shown once."""
    out = []
    for i, r in enumerate(rows):
        if not (r['mine'] and r['before'] - r['after'] >= MIN_DROP and r['before'] >= 20
                and r['after'] <= 80 and r['best'] != r['move']):
            continue
        if out:
            j, run, calm = out[-1][-1], 0, 0
            for x in rows[j + 1:i]:
                if abs(x['after'] - x['before']) >= 10:
                    run = 0
                elif x['mine']:
                    run += 1
                    calm = max(calm, run)
            if calm < CALM or (r['best'] == rows[j]['best'] and i - j <= 20):
                out[-1].append(i)
                continue
        out.append([i])
    return out


def material(board, line, me):
    """(points I gain or lose along the line, the same in words), read at a quiet point."""
    b, hist = board.copy(), []
    for m in line[:10]:
        taken = 1 if b.is_en_passant(m) else b.piece_type_at(m.to_square) if b.is_capture(m) else None
        hist.append((b.turn == me, taken, bool(m.promotion)))
        b.push(m)
    quiet = [k for k in range(1, len(hist) + 1) if (hist[k][1] is None if k < len(hist) else hist[k - 1][1] is None)]
    won, lost, queens = [], [], set()
    for mine, taken, promoted in hist[:quiet[-1] if quiet else 0]:
        if taken:
            (won if mine else lost).append(taken)
        if promoted:
            queens.add(mine)
    for p in list(won):                                   # equal trades cancel out
        q = next((x for x in lost if VALUE[x] == VALUE[p]), None)
        if q:
            won.remove(p)
            lost.remove(q)
    points = sum(VALUE[p] for p in won) - sum(VALUE[p] for p in lost)
    if len(queens) == 1:
        return (points + 8, 'gets you a new queen') if True in queens else (points - 8, 'lets a pawn become a queen')
    if not points:
        return 0, ''
    say = lambda ps: ' and '.join(f"{COUNT.get(ps.count(t), ps.count(t))} {NAME[t]}{'s' if ps.count(t) > 1 else ''}"
                                  for t in sorted(set(ps), key=lambda t: -VALUE[t]))
    big, small = (won, lost) if points > 0 else (lost, won)
    if [VALUE[p] for p in big] == [5] and [VALUE[p] for p in small] == [3]:
        what = 'the exchange'
    elif small and (len(set(big)) > 1 or len(set(small)) > 1):
        if abs(points) < 2:
            return 0, ''
        what = 'material'
    else:
        what = say(big) + (f' for {say(small)}' if small else '')
    return points, ('wins ' if points > 0 else 'loses ') + what


def threat(board, move):
    """', which attacks your queen' and the like, or '' when the move attacks nothing important."""
    b = board.copy()
    b.push(move)
    if b.is_check():
        return ', which is check'
    piece = b.piece_at(move.to_square)
    if b.is_attacked_by(b.turn, move.to_square) and not b.is_attacked_by(piece.color, move.to_square):
        return ''
    hit = [b.piece_type_at(s) for s in b.attacks(move.to_square) if b.color_at(s) == b.turn and b.piece_type_at(s) in (2, 3, 4, 5)
           and (VALUE[b.piece_type_at(s)] > VALUE[piece.piece_type] or not b.is_attacked_by(b.turn, s))]
    return f', which attacks your {NAME[max(hit, key=lambda t: VALUE[t])]}' if hit else ''


def state(p):
    return 'a winning' if p >= 85 else 'a better' if p >= 60 else 'an equal' if p > 40 else 'a worse' if p > 15 else 'a losing'


def explain(b, mv, pv, ref, best_score, after_score, before, after):
    me, us, bs = b.turn, b.san(mv), b.san(pv[0])
    b2 = b.copy()
    b2.push(mv)
    rs = b2.san(ref[0]) if ref else ''
    gain, gain_text = material(b, pv, me)
    mine, mine_text = material(b, [mv] + ref, me)
    mate, mated = best_score.pov(me).mate(), after_score.pov(me).mate() if after_score else None
    out = []
    if b2.is_stalemate():
        out.append(f'{us} is stalemate, so the game ends in a draw.')
    elif mated is not None and mated < 0:
        out.append(f'{us} allows mate in {-mated}, starting with {rs}.' if mated > -5 else f'{us} allows a forced mate, starting with {rs}.')
    elif mine < 0 and mine < gain:
        out.append(f'{us} {mine_text} after {rs}.')
    if mate is not None and mate > 0:
        out.append(f'{bs} is checkmate.' if mate == 1 else f'{bs} forces mate in {mate}.')
    elif gain >= 1 and gain > mine:
        out.append(f'{bs} {gain_text}.')
    if not out:
        a, c = state(before), state(after)
        out.append(f'{us} turns {a} position into {c} one.' if a != c and c != 'a better' else f'{us} gives away some of your chances.')
        if rs:
            out.append(f'The best reply is {rs}{threat(b2, ref[0])}.')
    return ' '.join(out)


def kind_of(why):
    """'allowed' when your move let the opponent win material or mate, 'missed' when you had a
    tactic, else 'strategy'. Read from the reason explain() wrote, so label and reason always agree."""
    if re.search(r' (allows|is stalemate|loses |lets a pawn)', why.split('. ')[0]):
        return 'allowed'
    if re.search(r' (wins |forces mate|is checkmate|gets you a new queen)', why):
        return 'missed'
    return 'strategy'


ORDER = ['threat', 'reply', 'mine', 'only', 'calc', 'plan', 'trade', 'greedy', 'passive', 'book']   # keys of REASONS in docs/index.html


def was_threat(eng, b, reply):
    """True when the opponent could already play the reply, or take on the same square, before your move."""
    if b.is_check():
        return False
    x = b.copy(stack=False)
    x.push(chess.Move.null())
    x = chess.Board(x.fen())
    info = eng.analyse(x, upto(DEPTH))
    pv, mate = info.get('pv') or [], info['score'].pov(x.turn).mate()
    real = bool(pv) and (material(x, pv, x.turn)[0] >= 1 or (mate or 0) > 0)
    return real and (pv[0] == reply or pv[0].to_square == reply.to_square)


def tags_of(eng, b, m):
    """The answers the position and the clock point to, as keys of REASONS in docs/index.html."""
    me, mv, best = b.turn, chess.Move.from_uci(m['uci']), chess.Move.from_uci(m['best'])
    ref = [chess.Move.from_uci(x.split(' ')[1]) for x in m['yours'][1:]]
    allowed = bool(re.search(r' (allows|is stalemate|loses |lets a pawn)', m['why'].split('. ')[0]))
    missed = bool(re.search(r' (wins |forces mate|is checkmate|gets you a new queen)', m['why']))
    after = b.copy()
    after.push(mv)
    back = bool(ref) and ref[0].to_square == mv.to_square and after.is_capture(ref[0])   # they take back on that square
    retake = False                                                                    # you take back on their square
    if b.move_stack:
        y = b.copy()
        last = y.pop()
        retake = last.to_square == mv.to_square and y.is_capture(last)
    step = lambda u: (chess.square_rank(u.to_square) - chess.square_rank(u.from_square)) * (1 if me == chess.WHITE else -1)
    infos = [i for i in eng.analyse(b, upto(DEEP), multipv=2) if i.get('pv')]
    t = set()
    if allowed:                    # their threat was already there; or new: a long think means it was calculated wrong
        t.add('threat' if ref and was_threat(eng, b, ref[0]) else 'calc' if (m.get('spent') or 0) >= 15 else 'reply')
    if missed:
        t.add('mine')
    if len(infos) > 1 and win_chance(infos[0]['score'], me) - win_chance(infos[1]['score'], me) >= 10:
        t.add('only')                                                                 # every other move loses 10 points too
    if b.is_capture(mv) and not b.is_capture(best) and not retake and not back:
        t.add('greedy')
    if not (allowed or missed) and back and material(b, [mv] + ref, me)[0] == 0:
        t.add('trade')
    if (not b.is_capture(mv) and not b.gives_check(mv) and step(mv) < 0
            and (b.is_capture(best) or threat(b, best))):                         # it retreats, the best move hits something
        t.add('passive')
    if b.fullmove_number <= 10:
        t.add('book')
    if not (allowed or missed) and not t & {'trade', 'greedy', 'passive', 'book'}:
        t.add('plan')
    return [k for k in ORDER if k in t]


def tactic(b, line, mate):
    """(size, type) of the tactic the side to move has in this line, or None when it wins nothing."""
    k = pattern(b, line, mate)
    if k in ('mate', 'backrank'):
        return 100, k
    points = material(b, line, b.turn)[0]
    return (points, k) if points >= 1 or k == 'promotion' and points >= 0 else None


def main_tactic(gave, had):
    """[type, 0 or 1]: 0 for a tactic the move allowed, 1 for a tactic of your own that it missed. A type with a name goes
    before 'other', then the bigger one counts. [] for a mistake without a tactic."""
    both = [(t[1] == 'other', -t[0], missed, t[1]) for missed, t in enumerate((gave, had)) if t]
    return [min(both)[3], min(both)[2]] if both else []


def tactic_of(b, m, best, reply):
    """The tactic behind a key mistake, from the best line and the reply to your move."""
    a = b.copy(stack=False)
    a.push(chess.Move.from_uci(m['uci']))
    if a.is_stalemate():
        return ['stalemate', 0]
    return main_tactic(tactic(a, reply, bool(re.search(r'allows (mate|a forced mate)', m['why']))),
                       tactic(b, best, bool(re.search(r'forces mate|is checkmate', m['why']))))


def longer(eng, b, line):
    """The moves of a stored line and what follows, because the capture that decides can come right after its last move."""
    moves, x = [chess.Move.from_uci(t.split(' ')[1]) for t in line], b.copy()
    for mv in moves:
        x.push(mv)
    return moves + ([] if x.is_game_over() else eng.analyse(x, upto(DEPTH)).get('pv', []))


def phase(b):
    """0 for the opening, which is the first 10 moves, 2 for an endgame, where at most 6 pieces are left besides kings and
    pawns, and 1 for everything between. The page works it out the same way for the key mistakes."""
    return 0 if b.fullmove_number <= 10 else 1 if chess.popcount(b.occupied & ~b.pawns & ~b.kings) > 6 else 2


def mistakes(rows, moments):
    """[type, allowed 0 or missed 1, cost, yours 1 or your opponent's 0, phase of the game] for every move that cost 10 points
    or more, for the tactic radar. The type is '' for a mistake without a tactic. A key mistake keeps the type from its closer look."""
    own, out = {m['ply']: m for m in moments}, []
    cost = lambda r: (r['before'] - r['after']) * (1 if r['mine'] else -1)
    # when even the best move costs that much, the engine changed its mind, so that move and the one before it were no mistakes
    unsure = {r['ply'] - k for r in rows if r['move'] == r['best'] and cost(r) >= MIN_DROP for k in (0, 1)}
    for i, r in enumerate(rows):
        m = own.get(r['ply'])
        if m:
            t, c = m['tac'], m['before'] - m['after']
        elif cost(r) < MIN_DROP or r['ply'] in unsure:
            continue
        else:
            a = r['board'].copy(stack=False)
            a.push(r['move'])
            t = main_tactic(tactic(a, r['line'], r['after'] == (0 if r['mine'] else 100)),
                            tactic(r['board'], rows[i - 1]['line'] if i else [], r['before'] == (100 if r['mine'] else 0)))
            c = round(cost(r))
        out.append([t[0] if t else '', t[1] if t else 0, c, int(r['mine']), phase(r['board'])])
    return out


def clamp_of(b, m):
    """Which letters of the CLAMP check (Checks, Loose pieces, Alignments, Mobility, Passed pawns) would have caught
    the tactic, each with a detail: {'side': 'theirs' for one you walked into or 'yours' for one you missed, 'c': [...]}."""
    if not m['tac']:
        return {}
    kind, side = m['tac'][0], 'yours' if m['tac'][1] else 'theirs'
    mv = chess.Move.from_uci(m['uci'])
    start = b.copy(stack=False)
    if side == 'theirs':
        start.push(mv)
    att, x, check, loose, pawn = start.turn, start.copy(stack=False), None, None, None
    mating, last, worth = kind in ('mate', 'backrank'), None, 0
    for i, t in enumerate(m['yours'][1:] if side == 'theirs' else m['better']):
        san, u = t.split(' ')
        u = chess.Move.from_uci(u)
        if u not in x.legal_moves:
            break
        if x.turn == att:
            if check is None and x.gives_check(u) and (i == 0 or mating):      # the first reply, or the checks of a mating attack
                check = [san, i]
            s = u.to_square
            if (i <= 4 and x.is_capture(u) and not x.is_en_passant(u) and last != (s, True)       # not a recapture
                    and VALUE[x.piece_type_at(s)] > worth                                        # the most valuable one
                    and start.piece_at(s) == x.piece_at(s)):                                     # and it already stood there
                cheapest = min(VALUE[x.piece_type_at(a)] or 100 for a in x.attackers(att, s))
                if len(x.attackers(att, s)) > len(x.attackers(not att, s)) or cheapest < VALUE[x.piece_type_at(s)]:
                    loose, worth = [f"{NAME[x.piece_type_at(s)]} on {chess.square_name(s)}"], VALUE[x.piece_type_at(s)]
                    if side == 'theirs' and s != mv.to_square and s in b.attacks(mv.from_square) and s not in start.attacks(mv.to_square):
                        loose.append(1)                               # your move stopped defending it
            if pawn is None and u.promotion:
                pawn = chess.square_name(u.from_square)
        last = (u.to_square, x.is_capture(u))
        x.push(u)
    out = [['C'] + check] if check else []
    if loose:
        out.append(['L'] + loose)
    if kind in ('pin', 'skewer', 'discovered'):
        out.append(['A', kind])
    if kind in ('backrank', 'stalemate', 'trapped'):
        out.append(['M', kind])
    if pawn or kind == 'promotion':
        out.append(['P', pawn or ''])
    return {'side': side, 'c': out} if out else {}


def continuation(eng, b, best):
    """After the best move: the reply, then the next move, while there is only one good move.
    Each step is {'o': reply, 's': next move, 'a': moves that also count, 'l': legal moves}."""
    me, x, out = b.turn, b.copy(), []
    x.push(best)
    for _ in range(EXTRA):
        if x.is_game_over():
            break
        reply = eng.analyse(x, upto(DEEP))['pv'][0]
        y = x.copy()
        y.push(reply)
        if y.is_game_over():
            break
        infos = [i for i in eng.analyse(y, upto(DEEP), multipv=3) if i.get('pv')]
        top = win_chance(infos[0]['score'], me)
        second = win_chance(infos[1]['score'], me) if len(infos) > 1 else 0.0
        mates = [i['score'].pov(me).mate() or 0 for i in infos] + [0]
        only = top - second >= 10 or (mates[0] > 0 and mates[1] <= 0)
        if not only or top < 15:
            break
        sol = infos[0]['pv'][0]
        out.append({'o': f'{x.san(reply)} {reply.uci()}', 's': f'{y.san(sol)} {sol.uci()}',
                    'a': [i['pv'][0].uci() for i in infos if top - win_chance(i['score'], me) <= 3],
                    'l': [m.uci() for m in y.legal_moves]})
        x = y
        x.push(sol)
    return out


def rate(b, m):
    """How tricky it is to find a good move here, as a puzzle rating."""
    return rating(b, [chess.Move.from_uci(u) for u in dict.fromkeys([m['best']] + m['accept'])], m['cont'])


def moment(eng, row):
    """A closer look at one mistake. Returns None if it turns out to be small."""
    b, mv = row['board'], row['move']
    me = b.turn
    infos = [i for i in eng.analyse(b, upto(DEEP), multipv=5) if i.get('pv')]
    pv, before = infos[0]['pv'], win_chance(infos[0]['score'], me)
    b2, ref, score = b.copy(), [], None
    b2.push(mv)
    if b2.is_game_over():
        after = 50.0
    else:
        info = eng.analyse(b2, upto(DEEP))
        ref, score = info['pv'], info['score']
        after = win_chance(score, me)
    drop = before - after
    if drop < MIN_DROP - 2 or pv[0] == mv:
        return None
    why = explain(b, mv, pv, ref, infos[0]['score'], score, before, after)
    near = max(3, min(5, drop / 2))                       # how close a move must be to count as also good

    def line(moves):
        x, res = b.copy(), []
        for m in moves[:8]:
            res.append(f'{x.san(m)} {m.uci()}')
            x.push(m)
        return res
    m = {'ply': row['ply'], 'no': b.fullmove_number, 'fen': b.fen(), 'uci': mv.uci(), 'san': b.san(mv),
         'best': pv[0].uci(), 'bestSan': b.san(pv[0]), 'before': round(before), 'after': round(after),
         'spent': row['spent'], 'clk': row['clk'], 'prev': b.peek().uci() if b.move_stack else None,
         'cont': continuation(eng, b, pv[0]),
         'why': why, 'kind': kind_of(why),
         'accept': [i['pv'][0].uci() for i in infos if before - win_chance(i['score'], me) <= near and i['pv'][0] != mv],
         'legal': [x.uci() for x in b.legal_moves], 'better': line(pv), 'yours': line([mv] + ref)}
    m['tags'] = tags_of(eng, b, m)
    m['tac'] = tactic_of(b, m, pv, ref)
    m['clamp'] = clamp_of(b, m)
    m['hold'] = holding(eng, b, pv[0])
    m['r'] = rate(b, m)
    return m


def summary(rows, tac):
    """[your highest win chance, your lowest, your 10+ point mistakes, your opponent's], for the Stats tab."""
    w = [rows[0]['before']] + [r['after'] for r in rows]
    return [round(max(w)), round(min(w)), sum(t[3] == 1 for t in tac), sum(t[3] == 0 for t in tac)]


def every(eng, b):
    """[(move, win chance)] for every legal move, best first."""
    infos = [i for i in eng.analyse(b, upto(13), multipv=b.legal_moves.count()) if i.get('pv')]
    return [(i['pv'][0], win_chance(i['score'], b.turn)) for i in infos]


def close(ws, points):
    """How many moves lose fewer than this many points against the best one."""
    return sum(ws[0][1] - w < points for _, w in ws)


def easy(b, ws):
    """How tricky a position is in which many moves are fine. Good are all moves up to 7 points behind the best one, more than the
    4 of calm(), because a quick look is a few points off."""
    return rating(b, [m for m, w in ws if ws[0][1] - w <= 7])


def holding(eng, b, best):
    """How many legal moves were fine, for Think or move?. None in check and when the best move just takes back."""
    if b.is_check() or b.move_stack and b.peek().to_square == best.to_square and b.is_capture(best):
        return None
    return close(every(eng, b), 10)


def fine(rows, gid, cost=2):
    """Your fine moves in open positions, in a mixed but fixed order, so that the stage of the game gives nothing away."""
    ok = [r for r in rows if r['mine'] and r['board'].fullmove_number >= 11 and 25 <= r['before'] <= 85 and r['before'] - r['after'] <= cost
          and not r['board'].is_check() and r['board'].legal_moves.count() >= 12]
    random.Random(gid).shuffle(ok)
    return ok


def is_long(r):
    """About twice your usual time at that stage of the game."""
    return (r['spent'] or 0) >= (20 if r['board'].fullmove_number <= 30 else 14)


def base(r, gid, kind):
    b = r['board']
    return {'id': f"{gid}-{kind}{r['ply']}", 'fen': b.fen(), 'no': b.fullmove_number, 'prev': b.peek().uci() if b.move_stack else None}


def calm(eng, rows, gid):
    """For Any position: one position where at least 5 moves were good and you found one of them."""
    for r in [r for r in fine(rows, gid) if not is_long(r)][:4]:
        b, ws = r['board'], every(eng, r['board'])
        good = [m for m, w in ws if ws[0][1] - w <= 7]
        if sum(ws[0][1] - w <= 4 for _, w in ws) >= 5 and ws[0][1] - dict(ws).get(r['move'], 0) <= 4:
            return [dict(base(r, gid, 'q'), good=[m.uci() for m in good], names=[b.san(m) for m in good[:4]], legal=[m.uci() for m in b.legal_moves], r=easy(b, ws))]
    return []


def long_thinks(eng, rows, gid):
    """For Think or move?: up to 2 long thinks where at least half of all moves were fine, the longest first. Not when you were
    losing, because then even dropping a piece costs few points."""
    out = []
    for r in sorted((r for r in fine(rows, gid, 5) if is_long(r)), key=lambda r: -r['spent'])[:5]:
        b, ws = r['board'], every(eng, r['board'])
        if ws[0][1] < 35 or close(ws, 5) < 5 or 2 * close(ws, 10) < len(ws) or ws[0][1] - dict(ws).get(r['move'], 0) > 5:
            continue
        out.append(dict(base(r, gid, 't'), san=b.san(r['move']), spent=r['spent'], clk=r['clk'], hold=close(ws, 10), of=len(ws),
                        good=[m.uci() for m, _ in ws[:3]], names=[b.san(m) for m, _ in ws[:3]], r=easy(b, ws)))
        if len(out) == 2:
            break
    return out


def tempting(b, move):
    """Their replies that look dangerous: they win a piece at first sight, or give a check that you can't simply take."""
    me, x, out = b.turn, b.copy(), []
    x.push(move)
    worth = lambda s: VALUE[x.piece_type_at(s)] or 100
    even = b.is_en_passant(move) or b.is_capture(move) and VALUE[b.piece_type_at(move.to_square)] >= VALUE[b.piece_type_at(move.from_square)]
    for m in x.legal_moves:
        if even and m.to_square == move.to_square:                       # they just take back
            continue
        won, back = worth(m.to_square) if x.is_capture(m) and not x.is_en_passant(m) else 0, x.is_attacked_by(me, m.to_square)
        if won and (not back or worth(m.from_square) < won) or x.gives_check(m) and (not back or won >= worth(m.from_square)):
            out.append((won, f'{x.san(m)} {m.uci()}'))
    return max(out, key=lambda t: t[0])[1] if out else None


def answer(eng, r, reply):
    """What you would play against that reply."""
    b = r['board'].copy()
    b.push(r['move'])
    b.push(chess.Move.from_uci(reply.split(' ')[1]))
    pv = eng.analyse(b, upto(DEPTH)).get('pv')
    return ' ' + b.san(pv[0]) if pv else ''


def safe(eng, rows, gid, used):
    """For Safe or blunder?: your fine moves, up to 3 that look risky and in every second game one that does not, so that the
    look gives little away. 'try' is the scary reply and your answer to it."""
    ok = [(r, tempting(r['board'], r['move'])) for r in fine(rows, gid)
          if not is_long(r) and r['ply'] not in used and not (r['board'].move_stack and r['board'].peek().to_square == r['move'].to_square)
          and material(r['board'], [r['move']] + r['line'], r['board'].turn)[0] >= 0]
    risky, quiet = [x for x in ok if x[1]], [x for x in ok if not x[1]]
    return [dict(base(r, gid, 's'), uci=r['move'].uci(), san=r['board'].san(r['move']), after=round(r['after']),
                 **({'try': reply + answer(eng, r, reply)} if reply else {}), r=easy(r['board'], every(eng, r['board'])))
            for r, reply in risky[:3] + quiet[:zlib.crc32(gid.encode()) % 2]]


def spot(rows, moments):
    """For Spot the mistake: a mistake that lets them win something after 3 or more fine moves in a row. Shows 0 to 4 of those
    moves and then the mistake, starting with their move, so that its place can't be guessed."""
    out = []
    for m in moments:
        if m['kind'] != 'allowed' or m['before'] - m['after'] < 15 or 'book' in m['tags'] or len(m['yours']) < 2:
            continue
        i, run = next(i for i, r in enumerate(rows) if r['ply'] == m['ply']), 0
        while i - 2 * run - 2 >= 0 and rows[i - 2 * run - 2]['before'] - rows[i - 2 * run - 2]['after'] <= 5:
            run += 1
        if run < 3:
            continue
        part = rows[max(0, i - 2 * (zlib.crc32(m['id'].encode()) % (min(run, 4) + 1)) - 1):i + 1]
        out.append({'m': m['id'], 'fen': part[0]['board'].fen(), 'w': round(part[0]['before']),
                    'line': [[r['board'].san(r['move']), r['move'].uci()] for r in part]})
    return out


def drills(eng, rows, gid, moments):
    q = calm(eng, rows, gid)
    return {'calm': q, 'long': long_thinks(eng, rows, gid), 'safe': safe(eng, rows, gid, {int(x['id'].rsplit('q', 1)[1]) for x in q}), 'spot': spot(rows, moments)}


def clocks(game, white):
    """Seconds left after each move, yours and your opponent's, or {} when the game has no clock."""
    out = {'me': [], 'them': []}
    for node in game.mainline():
        c = node.clock()
        if c is None:
            return {}
        out['me' if (node.ply() % 2 == 1) == white else 'them'].append(round(c, 1) if c % 1 else int(c))
    return out


_BOOK = {}


def opening_of(game):
    """[eco, name] of the last named position in the first 30 half-moves, from the Lichess opening list (CC0)."""
    if not _BOOK:
        with open(os.path.join(HERE, 'openings.tsv'), encoding='utf-8') as f:
            for line in f.read().splitlines()[1:]:
                eco, name, pgn = line.split('\t')
                b = chess.Board()
                for tok in pgn.split():
                    if not tok.endswith('.'):
                        b.push_san(tok)
                _BOOK[b.epd()] = [eco, name]
    b, found = game.board(), None
    for node in list(game.mainline())[:30]:
        b.push(node.move)
        found = _BOOK.get(b.epd(), found)
    return found


def after_ten(eng, game, me):
    """Your win chance once both sides have played 10 moves, or None for a shorter game."""
    nodes = list(game.mainline())
    if len(nodes) < 20:
        return None
    b = game.board()
    for node in nodes[:20]:
        b.push(node.move)
    return round(50.0 if b.is_game_over() else win_chance(eng.analyse(b, upto(DEPTH))['score'], me))


def analyse_game(eng, item, cfg, zone):
    game = chess.pgn.read_game(io.StringIO(item['pgn']))
    h, names = game.headers, {cfg['lichess'].lower(), cfg['chesscom'].lower()}
    white = h['White'].lower() in names
    tc = re.match(r'(\d+)(?:\+(\d+))?$', h.get('TimeControl', ''))
    base, inc = (int(tc.group(1)), int(tc.group(2) or 0)) if tc else (600, 0)
    start = dt.datetime.strptime(f"{h['UTCDate']} {h['UTCTime']}", '%Y.%m.%d %H:%M:%S').replace(tzinfo=dt.timezone.utc)
    rows = play_through(eng, game, chess.WHITE if white else chess.BLACK, base, inc)
    cost = lambda i: rows[i]['before'] - rows[i]['after']
    found = []
    for ev in events(rows):
        top = max(cost(i) for i in ev)
        m = moment(eng, rows[next(i for i in ev if cost(i) >= top - 5)])   # the earliest of the costliest
        if m:
            found.append(m)
    found = sorted(found, key=lambda m: m['after'] - m['before'])[:cfg['moments_per_game']]
    for m in found:
        m['id'] = f"{item['id']}-{m['ply']}"
    found.sort(key=lambda m: m['ply'])
    tac = mistakes(rows, found)
    link = h.get('Link') or h.get('Site', '')
    local = start.astimezone(zone)
    res = 'Draw' if h['Result'] == '1/2-1/2' else 'Win' if (h['Result'] == '1-0') == white else 'Loss'
    return {'id': item['id'], 'v': VERSION, 'base': base, 'inc': inc, 'at': int(start.timestamp()), 'day': local.strftime('%Y-%m-%d'), 'site': item['site'], 'res': res,
            'onTime': bool(re.search(r'time forfeit|won on time', h.get('Termination', ''), re.I)) and res != 'Draw',
            'color': 'white' if white else 'black', 'elo': h.get('BlackElo' if white else 'WhiteElo', '?'),
            'me': h.get('WhiteElo' if white else 'BlackElo', '?'), 'clocks': clocks(game, white),
            'opening': opening_of(game), 'w10': round(rows[19]['after']) if len(rows) >= 20 else None,
            'link': link if link.startswith(('https://lichess.org/', 'https://www.chess.com/')) else '',
            'sum': summary(rows, tac), 'tac': tac, **drills(eng, rows, item['id'], found), 'moments': found}


def ready():
    """Work done beforehand on a faster computer, so that a new version does not mean a long wait: {game id: fields}."""
    try:
        with open(os.path.join(HERE, 'ready.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d['games'] if d['v'] == VERSION else {}
    except (OSError, ValueError, KeyError):
        return {}


def take_ready(g, r):
    """True when everything a newer version adds to this game was worked out beforehand."""
    if not r or {m['id'] for m in g['moments']} != set(r['moments']):
        return False
    for m in g['moments']:
        m.update(r['moments'][m['id']])
        m.pop('motifs', None)
    g.update({k: x for k, x in r.items() if k != 'moments'}, v=VERSION)
    return True


def upgrade(eng, item, g, recent):
    """Add what newer versions store (last move, follow-up moves, kind, clock, tags, rating, all clocks, CLAMP, opening, the summary, drill positions, how many moves were fine, the tactic behind every mistake and the phase of the game it was in, how tricky a position is) without choosing new moments."""
    game = chess.pgn.read_game(io.StringIO(item['pgn']))
    board, todo = game.board(), {m['ply']: m for m in g['moments']}
    other = {p['fen']: p for k in ('calm', 'long', 'safe') for p in g.get(k, [])}
    for node in game.mainline():
        m = todo.get(node.ply())
        if m and board.fen() == m['fen']:
            if 'prev' not in m:
                m['prev'] = board.peek().uci() if board.move_stack else None
            if 'cont' not in m:
                m['cont'] = continuation(eng, board.copy(), chess.Move.from_uci(m['best']))
            if 'kind' not in m:
                m['kind'] = kind_of(m['why'])
            if 'tags' not in m:
                m['tags'] = tags_of(eng, board.copy(), m)
            if 'tac' not in m:
                m['tac'] = tactic_of(board, m, longer(eng, board, m['better']), longer(eng, board, m['yours'])[1:])
                m.pop('motifs', None)                        # an older version sorted them another way
            m['clamp'] = clamp_of(board.copy(), m)
            if 'hold' not in m:
                m['hold'] = holding(eng, board.copy(), chess.Move.from_uci(m['best']))
            m['r'] = rate(board, m)
        p = other.get(board.fen())
        if p:
            p['r'] = easy(board, every(eng, board))
        board.push(node.move)
    tc = re.match(r'(\d+)(?:\+(\d+))?$', game.headers.get('TimeControl', ''))
    g['base'], g['inc'] = (int(tc.group(1)), int(tc.group(2) or 0)) if tc else (600, 0)
    g['me'] = game.headers.get('WhiteElo' if g['color'] == 'white' else 'BlackElo', '?')
    if 'opening' not in g:
        g['opening'] = opening_of(game)
    if 'w10' not in g:
        g['w10'] = after_ten(eng, game, chess.WHITE if g['color'] == 'white' else chess.BLACK)
    if 'clocks' not in g:
        g['clocks'] = clocks(game, g['color'] == 'white')
    drill = recent and 'calm' not in g
    if any(len(t) < 5 for t in g.get('tac', [[]])) or drill:       # none yet, or without the phase
        rows = play_through(eng, game, chess.WHITE if g['color'] == 'white' else chess.BLACK, g['base'], g['inc'])
        g['tac'] = mistakes(rows, g['moments'])
        new = summary(rows, g['tac'])
        g['sum'] = g.get('sum', new)[:2] + new[2:]           # another look at the game must not change if you were winning
        if drill:
            g.update(drills(eng, rows, g['id'], g['moments']))
    g['v'] = VERSION


def trim(data):
    """Drop the drill positions of older games, so that the page stays quick to load. The sequences for Spot the mistake stay,
    because they are small and only one game in five has one."""
    for g in sorted(data['games'], key=lambda g: g['at'])[:-RECENT]:
        for k in ('calm', 'long', 'safe'):
            g.pop(k, None)


def main():
    with open(os.path.join(HERE, 'settings.json'), encoding='utf-8') as f:
        cfg = json.load(f)
    with open(NEW, encoding='utf-8') as f:
        new = json.load(f)
    data, zone = load_data(), ZoneInfo(cfg['timezone'])
    eng = chess.engine.SimpleEngine.popen_uci(os.environ.get('STOCKFISH_PATH') or shutil.which('stockfish') or '/usr/games/stockfish')
    eng.configure({'Threads': min(4, os.cpu_count() or 1), 'Hash': 256})
    start, recent = time.time(), {g['id'] for g in sorted(data['games'], key=lambda g: g['at'])[-RECENT:]}
    new.sort(key=lambda x: bool(x.get('upgrade')))         # new games first
    done = ready()
    try:
        for n, item in enumerate(new, 1):
            old = next((g for g in data['games'] if g['id'] == item['id']), None)
            if old and take_ready(old, done.get(old['id'])):
                continue
            if old:
                if time.time() - start > BUDGET:
                    continue
                upgrade(eng, item, old, old['id'] in recent)
                save_data(data)
                print(f"{n}/{len(new)} {old['day']} brought up to date", flush=True)
                continue
            try:
                g = analyse_game(eng, item, cfg, zone)
            except (KeyError, ValueError, AttributeError, IndexError) as e:      # IndexError: a game without moves
                print(f"{item['id']}: skipped ({e!r})")
                continue
            data['games'].append(g)
            save_data(data)                                # keep what is done if the job stops early
            print(f"{n}/{len(new)} {g['day']} {g['res']} {[m['san'] for m in g['moments']]}", flush=True)
        trim(data)
        save_data(data)
    finally:
        eng.quit()


if __name__ == '__main__':
    main()
