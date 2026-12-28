"""Name the tactic in a line of moves, such as a fork or a pin. Needs only python-chess.

pattern() finds the exchange that wins the most for the side to move, and reason() asks why the other side could not stop
it. The rules were tuned on 1,500 Lichess puzzles with known themes and then checked on 1,500 others."""
import chess

VALUE = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
SLIDER = (chess.BISHOP, chess.ROOK, chess.QUEEN)


def worth(b, s):
    t = b.piece_type_at(s)
    return 100 if t == chess.KING else VALUE[t] if t else 0


def between(a, b):
    return chess.SquareSet(chess.between(a, b))


def swap(b, s):
    """Points the side to move wins by taking on s, when both sides go on taking there with their cheapest piece."""
    takers = [m for m in b.generate_legal_captures(to_mask=chess.BB_SQUARES[s]) if m.to_square == s]
    if not takers:
        return 0
    x = b.copy(stack=False)
    x.push(min(takers, key=lambda m: worth(b, m.from_square)))
    return max(0, worth(b, s) - swap(x, s))


def loose(b, s, me):
    """True when `me` would win something by taking on s, if it were their move."""
    if not b.attackers(me, s):
        return False
    if b.turn != me:
        b = b.copy(stack=False)
        b.turn, b.ep_square = me, None
    return swap(b, s) > 0


def mate_threat(b):
    """True when the side that just moved would mate next move if the other side passed."""
    if b.is_check():
        return False
    x = b.copy(stack=False)
    x.push(chess.Move.null())
    for m in x.legal_moves:
        if x.gives_check(m):
            x.push(m)
            mate = x.is_checkmate()
            x.pop()
            if mate:
                return True
    return False


def no_way_out(b, s, me):
    """True when the piece on s, whose side is to move, can be taken and loses material wherever it goes."""
    if not loose(b, s, me):
        return False
    for m in b.legal_moves:
        if m.from_square == s:
            x = b.copy(stack=False)
            x.push(m)
            if worth(b, m.to_square) >= worth(b, s) - 1 or not loose(x, m.to_square, me):
                return False
    return True


def held(b, s, me):
    """True when the enemy piece on s can't move without giving up its king or something bigger behind it."""
    if b.is_pinned(not me, s):
        return True
    for a in b.attackers(me, s):
        if b.piece_type_at(a) in SLIDER:
            for q in chess.SquareSet(chess.ray(a, s)) & b.occupied_co[not me]:
                if s in between(a, q) and not between(s, q) & b.occupied and worth(b, q) > max(worth(b, s), worth(b, a)):
                    return True
    return False


def passed(b, s, me):
    """True for a pawn on its last two ranks before the queening square with no enemy pawn in its way."""
    up = 1 if me == chess.WHITE else -1
    f, r = chess.square_file(s), chess.square_rank(s)
    return (r if up == 1 else 7 - r) >= 5 and not any(
        abs(chess.square_file(p) - f) <= 1 and (chess.square_rank(p) - r) * up > 0 for p in b.pieces(chess.PAWN, not me))


def pattern(b, line, mating=False):
    """The tactic the side to move has in this line, as a key of SAY in docs/index.html. 'other' when none fits.
    mating is for a forced mate that is longer than the line."""
    boards, me, them = [b.copy(stack=False)], b.turn, not b.turn
    for m in line[:9]:
        if m not in boards[-1].legal_moves:
            break
        boards.append(boards[-1].copy(stack=False))
        boards[-1].push(m)
    end, n = boards[-1], len(boards) - 1
    moves = line[:n]
    if end.is_checkmate() and end.turn == them:
        k, (home, front) = end.king(them), (0, 1) if them == chess.WHITE else (7, 6)
        shut_in = all(end.color_at(s) == them for s in end.attacks(k) if chess.square_rank(s) == front)
        along = any(end.piece_type_at(s) in (chess.ROOK, chess.QUEEN) and chess.square_rank(s) == home for s in end.checkers())
        return 'backrank' if chess.square_rank(k) == home and shut_in and along else 'mate'
    if mating:
        return 'mate'
    if any(m.promotion for m in moves[::2]):
        return 'promotion'
    gain = [(1 if x.is_en_passant(m) else worth(x, m.to_square)) + (VALUE[m.promotion] - 1 if m.promotion else 0) for x, m in zip(boards, moves)]
    best, j, i = 0, None, 0
    while i < n:                                                  # captures in a row on one square are one exchange
        if not gain[i]:
            i += 1
            continue
        s, k, net = moves[i].to_square, i, 0
        while k < n and gain[k] and moves[k].to_square == s:
            net += gain[k] * (-1 if k % 2 else 1)
            k += 1
        if k == n and n % 2:                                      # the line stops here, but they may take back
            net -= swap(end, s)
        if net > best and i + i % 2 < k:
            best, j = net, i + i % 2                              # the first capture there by the side to move
        i = k
    if best < 3 and any(
            boards[i].piece_type_at(moves[i].from_square) == chess.PAWN and not gain[i] and passed(boards[i + 1], moves[i].to_square, me)
            and all(m.to_square != moves[i].to_square for m in moves[i + 1::2]) for i in range(0, n, 2)):
        return 'promotion'                                        # a passed pawn gets close to queening and stays alive
    return 'other' if j is None else reason(boards, moves, gain, j, me, best < 2)


def reason(boards, moves, gain, j, me, small):
    """Why the piece that is taken at move j was lost."""
    them, s, b, last = not me, moves[j].to_square, boards[0], boards[j]
    small = small or last.piece_type_at(s) in (chess.PAWN, None)
    where, at = {j: s}, s                                         # where that piece stood before each move
    for i in range(j - 1, -1, -1):
        if i % 2 and moves[i].to_square == at:
            at = moves[i].from_square
        where[i] = at
    guards = last.attackers(them, s)
    if guards and all(last.is_pinned(them, d) and s not in last.pin(them, d) for d in guards):
        return 'pin'                                              # everything that protects it is pinned
    for i in range(j - 2, -1, -2):                                # from the last move before it back to the first
        post, frm, to, sq = boards[i + 1], moves[i].from_square, moves[i].to_square, where[i + 1]
        if post.is_check() and to not in post.checkers():
            return 'discovered'
        hits = {q for q in post.attacks(to) if post.color_at(q) == them and post.piece_type_at(q) != chess.PAWN
                and (worth(post, q) > worth(post, to) or not post.attackers(them, q))}
        if sq in hits and not small and len(hits) + mate_threat(post) >= 2:
            return 'fork'
        if any(post.piece_type_at(p) in SLIDER and p != to and frm in between(p, sq) for p in post.attackers(me, sq)):
            return 'discovered'
        if (moves[j].from_square == to and post.piece_type_at(to) in SLIDER and i + 2 == j
                and any(post.color_at(q) == them and worth(post, q) >= worth(last, s) and q != sq for q in between(to, s))):
            return 'skewer'
    if s == where[0] and loose(b, s, me) and not small:
        return 'hanging'                                          # it could be taken from the start
    for i in range(j - 2, -1, -2):
        pre, post, after, to, sq, reply = boards[i], boards[i + 1], boards[i + 2], moves[i].to_square, where[i + 1], moves[i + 1]
        if not small and held(post, sq, me):
            return 'pin'
        if sq == s and reply.from_square != s and post.piece_type_at(moves[j].from_square) in SLIDER and reply.from_square in between(moves[j].from_square, s):
            return 'pin'                                          # the piece in front of it stepped away
        if gain[i] and where[i] == s and s in pre.attacks(to) and not (small and gain[i] == 1):
            return 'defender'                                     # its guard was taken
        guard = post.piece_type_at(reply.from_square)
        if (sq == s and reply.from_square != s and s in post.attacks(reply.from_square) and s not in after.attacks(reply.to_square)
                and (reply.to_square == to or post.is_check()) and not (small and guard == chess.PAWN)):
            return 'king' if guard == chess.KING and reply.to_square != to else 'defender'      # its guard was lured away
        if not small and no_way_out(post, sq, me):
            return 'trapped'
        new = {q for q in chess.SquareSet(post.occupied_co[them]) if loose(post, q, me) and not loose(pre, q, me)}
        if sq in new and len(new) + mate_threat(post) >= 2:
            return 'fork'                                         # two new threats at once
        if post.is_check() and reply.to_square == s and not gain[i + 1]:
            return 'king'                                         # it had to step in front of its king
    if sum(boards[i + 1].is_check() for i in range(0, j, 2)) >= 2:
        return 'king'
    if small:
        return 'pawn'
    if loose(b, where[0], me) or any(where[i + 1] == s and loose(boards[i + 1], s, me) for i in range(0, j, 2)):
        return 'hanging'                                          # attacked later, and there was no time to save it
    return 'other'
