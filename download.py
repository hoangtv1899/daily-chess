"""Find games that are not on the page yet. Uses only the Python standard library.

Writes new.json for analyse.py. If a site cannot be reached, the page says so.
"""
import datetime as dt
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'docs', 'data.json')
NEW = os.path.join(HERE, 'new.json')
DONE = re.compile(r'(1-0|0-1|1/2-1/2)$')
VERSION = 15     # raise when analyse.py adds new fields; older games are then brought up to date


class SiteError(Exception):
    pass


def load_data():
    if not os.path.exists(DATA):
        return {'problems': {}, 'games': []}
    with open(DATA, encoding='utf-8') as f:
        return json.load(f)


def save_data(data):
    """One game per line, so each update is a small change."""
    row = lambda o: json.dumps(o, separators=(',', ':'), ensure_ascii=False)
    data['games'].sort(key=lambda g: g['at'])
    with open(DATA + '.tmp', 'w', encoding='utf-8') as f:
        f.write('{"problems":' + row(data['problems']) + ',"games":[\n'
                + ',\n'.join(row(g) for g in data['games']) + '\n]}\n')
    os.replace(DATA + '.tmp', DATA)


def get(url, tries=3):
    for left in range(tries - 1, -1, -1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'daily-chess/1.0'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode('utf-8')
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise SiteError(f'HTTP {e.code}')
            why, wait = f'HTTP {e.code}', (60 if e.code == 429 else 5)     # 429 = asked to slow down
        except (OSError, http.client.HTTPException) as e:
            why, wait = str(e), 5
        if not left:
            raise SiteError(why)
        time.sleep(wait)


def lichess(cfg, start):
    query = urllib.parse.urlencode({'since': int(start * 1000), 'perfType': ','.join(cfg['speeds']),
                                    'rated': 'true', 'clocks': 'true', 'sort': 'dateAsc'})
    text = get(f"https://lichess.org/api/games/user/{urllib.parse.quote(cfg['lichess'])}?{query}")
    games = [g.strip() for g in re.split(r'(?m)^(?=\[Event ")', text) if g.strip()]
    return [{'id': 'l-' + re.search(r'\[GameId "(\w+)"\]', g).group(1), 'site': 'Lichess', 'pgn': g}
            for g in games if '[Variant "Standard"]' in g]


def chesscom(cfg, start):
    base = f"https://api.chess.com/pub/player/{urllib.parse.quote(cfg['chesscom'].lower())}/games"
    first, now, out = dt.datetime.fromtimestamp(start, dt.timezone.utc), dt.datetime.now(dt.timezone.utc), []
    year, month = first.year, first.month
    while (year, month) <= (now.year, now.month):
        for g in json.loads(get(f'{base}/{year}/{month:02d}'))['games']:
            if (g.get('rules') == 'chess' and g.get('time_class') in cfg['speeds'] and g.get('rated')
                    and g.get('pgn') and g.get('end_time', 0) >= start):
                out.append({'id': 'c-' + g['url'].rsplit('/', 1)[-1], 'site': 'Chess.com', 'pgn': g['pgn'].strip()})
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def complete(find, cfg, start, known):
    """All games since start. A download can end too early without an error, so when a game that is already on the page is
    missing, it is tried again. After the third time the rest has to wait for the next run."""
    for left in (2, 1, 0):
        games = find(cfg, start)
        whole, missing = all(DONE.search(g['pgn']) for g in games), known - {g['id'] for g in games}
        if whole and not missing:
            break
        print(f'The download ended too early, {len(missing)} of {len(known)} known games are missing')
        if left:
            time.sleep(20)
    if not whole:
        raise SiteError('the download was cut short')
    return games


def main():
    with open(os.path.join(HERE, 'settings.json'), encoding='utf-8') as f:
        cfg = json.load(f)
    data, zone = load_data(), ZoneInfo(cfg['timezone'])
    since = dt.datetime.strptime(cfg['since'], '%Y-%m-%d').replace(tzinfo=zone).timestamp()
    known, new, problems = {g['id'] for g in data['games']}, [], {}
    old = {g['id']: g['at'] for g in data['games'] if g.get('v', 1) < VERSION}
    for key, site, find in (('lichess', 'Lichess', lichess), ('chesscom', 'Chess.com', chesscom)):
        if not cfg.get(key):
            continue
        newest = max((g['at'] for g in data['games'] if g['site'] == site), default=0)
        try:
            start = max(since, newest - 3 * 86400)
            stale = [at for gid, at in old.items() if any(g['id'] == gid and g['site'] == site for g in data['games'])]
            start = min([start] + [max(since, at - 86400) for at in stale])              # never before the first day
            games = complete(find, cfg, start, {g['id'] for g in data['games'] if g['site'] == site and g['at'] >= start})
            new += [dict(g, upgrade=True) if g['id'] in old else g for g in games if g['id'] not in known or g['id'] in old]
        except (SiteError, KeyError, TypeError, ValueError, AttributeError) as e:
            problems[site] = data['problems'].get(site) or dt.datetime.now(zone).strftime('%Y-%m-%d')
            print(f'{site}: could not download ({e})')
    with open(NEW, 'w', encoding='utf-8') as f:
        json.dump(new, f)
    if problems != data['problems']:
        data['problems'] = problems
        save_data(data)
    print(f'{len(new)} new games')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f'new={len(new)}\n')


if __name__ == '__main__':
    main()
