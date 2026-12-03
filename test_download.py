"""One-time check. Can this computer download the games, and how fast is Stockfish on it?"""
import datetime as dt
import io
import json
import os
import shutil
import time
import urllib.error
import urllib.request

import chess
import chess.engine
import chess.pgn

CC, LI = os.environ['CHESSCOM_USER'], os.environ['LICHESS_USER']
now = dt.datetime.now(dt.timezone.utc)
result = {'tested': now.strftime('%Y-%m-%d %H:%M UTC'), 'where': 'GitHub' if os.environ.get('GITHUB_ACTIONS') else 'local'}


def get(name, url):
    t = time.time()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'daily-chess/1.0'})
        with urllib.request.urlopen(req, timeout=60) as r:
            status, body = r.status, r.read().decode('utf-8')
    except urllib.error.HTTPError as e:
        status, body = e.code, ''
    except Exception as e:
        status, body = type(e).__name__, ''
    result[name] = {'status': status, 'bytes': len(body), 'seconds': round(time.time() - t, 2)}
    return body if status == 200 else ''


base = f'https://api.chess.com/pub/player/{CC}/games'
months = json.loads(get('chesscom_list', base + '/archives') or '{"archives": []}')['archives']
games = json.loads(get('chesscom_month', f'{base}/{now:%Y/%m}') or '{"games": []}')['games']
result['chesscom_month'].update(games=len(games), with_clocks=sum('%clk' in g.get('pgn', '') for g in games),
                                newest=max((dt.datetime.fromtimestamp(g['end_time'], dt.timezone.utc).strftime('%m-%d %H:%M UTC') for g in games), default=''))
result['chesscom_list']['months'] = len(months)
text = get('lichess', f'https://lichess.org/api/games/user/{LI}?max=3&perfType=rapid&clocks=true')
result['lichess']['games'] = text.count('[Event "')

engine = os.environ.get('STOCKFISH_PATH') or shutil.which('stockfish') or '/usr/games/stockfish'
pgn = games[-1]['pgn'] if games else text.split('[Event "')[1].join(['[Event "', '']) if text else ''
if pgn and os.path.exists(engine):
    eng, t, n = chess.engine.SimpleEngine.popen_uci(engine), time.time(), 0
    eng.configure({'Threads': os.cpu_count() or 1})
    game = chess.pgn.read_game(io.StringIO(pgn))
    board = game.board()
    for mv in game.mainline_moves():
        eng.analyse(board, chess.engine.Limit(depth=16))
        board.push(mv)
        n += 1
    result['stockfish'] = {'name': eng.id.get('name'), 'cpus': os.cpu_count(), 'half_moves': n, 'seconds_for_one_game': round(time.time() - t, 1)}
    eng.quit()

ok = result['chesscom_month']['status'] == 200 and result['lichess']['status'] == 200
result['verdict'] = 'both downloads work' if ok else 'a download failed'
with open('result.json', 'w') as f:
    json.dump(result, f, indent=2)
print(json.dumps(result, indent=2))
