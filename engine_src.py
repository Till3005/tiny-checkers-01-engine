# Checkers engine, English draughts (OpenSpiel dialect), for tiny-checkers-01.
# Fixed node budget alpha-beta — deterministic, no wall clock.
import json, os, sys, urllib.request, urllib.error

ENV = os.environ.get("MAKEFUN_ENV_URL")
FILES = "abcdefgh"

# ---- geometry ---------------------------------------------------------------
# index i (0..31): rank r = i//4 (0=rank1), file f = (i%4)*2 + r%2  (0..7)
# black men move toward increasing rank; white toward decreasing rank.
def rc(i):
    r = i // 4
    return r, (i % 4) * 2 + r % 2

IDX = {}
for i in range(32):
    IDX[rc(i)] = i

def sqname(i):
    r, f = rc(i)
    return FILES[f] + str(r + 1)

# for each square, for each of 4 directions (dr,df): (step_idx, jump_idx, mid_idx)
DIRS = ((1, -1), (1, 1), (-1, -1), (-1, 1))
STEP = []
JUMP = []
for i in range(32):
    r, f = rc(i)
    st = []
    jp = []
    for dr, df in DIRS:
        s = IDX.get((r + dr, f + df), -1)
        j = IDX.get((r + 2 * dr, f + 2 * df), -1)
        st.append(s)
        jp.append((j, s) if j >= 0 and s >= 0 else (-1, -1))
    STEP.append(st)
    JUMP.append(jp)

# piece encoding: 1 black man, 2 black king, 3 white man, 4 white king; 0 empty
# black moves first and moves toward rank 8 (dirs 0,1). white toward rank 1 (dirs 2,3).

def gen_captures(bd, side, start=None):
    """generate complete capture sequences for side (0 black, 1 white).
    returns list of move tuples (path of indices). side 0=black."""
    mine = (1, 2) if side == 0 else (3, 4)
    enemy = (3, 4) if side == 0 else (1, 2)
    fwd = (0, 1) if side == 0 else (2, 3)
    out = []

    def jumps(bd, pos, path, king, captured):
        """extend capture sequence from pos; bd is working copy"""
        dirs = range(4) if king else fwd
        found = False
        for d in dirs:
            j, mid = JUMP[pos][d]
            if j < 0:
                continue
            if bd[mid] in enemy and bd[j] == 0 and j not in captured:
                # cannot reuse landing of a prior jump in same sequence is fine;
                # jumped pieces are removed as jumped, so emulate: treat mid captured
                bd2 = bd[:]
                bd2[j] = bd2[pos]
                bd2[pos] = 0
                bd2[mid] = 0
                # crowning ends the move
                r = j // 4
                cr = (side == 0 and r == 7) or (side == 1 and r == 0)
                if not king and cr:
                    out.append(path + [j])
                    found = True
                    continue
                before = len(out)
                cont = jumps(bd2, j, path + [j], king, captured | {mid})
                if not cont:
                    out.append(path + [j])
                found = True
        return found

    starts = [start] if start is not None else range(32)
    for pos in starts:
        p = bd[pos]
        if p not in mine:
            continue
        king = p in (2, 4)
        # check at least one jump exists before diving
        dirs = range(4) if king else fwd
        for d in dirs:
            j, mid = JUMP[pos][d]
            if j >= 0 and bd[mid] in enemy and bd[j] == 0:
                jumps(bd, pos, [pos], king, set())
                break
    return out

def gen_moves(bd, side):
    """all legal moves: captures if any, else quiet steps. move = tuple of indices."""
    caps = gen_captures(bd, side)
    if caps:
        return [tuple(m) for m in caps]
    mine = (1, 2) if side == 0 else (3, 4)
    fwd = (0, 1) if side == 0 else (2, 3)
    out = []
    for pos in range(32):
        p = bd[pos]
        if p not in mine:
            continue
        king = p in (2, 4)
        dirs = range(4) if king else fwd
        for d in dirs:
            s = STEP[pos][d]
            if s >= 0 and bd[s] == 0:
                out.append((pos, s))
    return out

def apply(bd, move, side):
    """play move path on a copy of bd; returns new list. handles captures+crowning."""
    bd = bd[:]
    a = move[0]
    z = move[-1]
    p = bd[a]
    bd[a] = 0
    # remove jumped pieces: for each consecutive pair jumping (distance 2 ranks)
    for k in range(len(move) - 1):
        u, v = move[k], move[k + 1]
        ru, fu = rc(u)
        rv, fv = rc(v)
        if abs(rv - ru) == 2:
            mid = IDX[(ru + rv) // 2, ] if False else IDX.get(((ru + rv) // 2, (fu + fv) // 2), -1)
            if mid >= 0:
                bd[mid] = 0
    # crown
    r = z // 4
    if p == 1 and r == 7:
        p = 2
    elif p == 3 and r == 0:
        p = 4
    bd[z] = p
    return bd

def parse(pos):
    """env position string -> (bd list of 32 ints, side 0/1, ncp)"""
    parts = pos.split()
    s = parts[0]
    mp = {'.': 0, 'b': 1, 'B': 2, 'w': 3, 'W': 4}
    bd = [mp[c] for c in s]
    return bd, 0 if parts[1] == 'b' else 1, int(parts[2]) if len(parts) > 2 else 0

def m2s(move):
    return ''.join(sqname(i) for i in move)

# ---- evaluation -------------------------------------------------------------
# rank bonus tables indexed by rank 0..7, from the piece's own perspective handled by side
MAN_ADV = (0, 8, 14, 22, 32, 45, 60, 0)   # advancement bonus by rank reached (rank1=0)
CENTER = (0, 1, 2, 3, 3, 2, 1, 0)         # file centrality

def evaluate(bd, side):
    """score from `side`'s perspective, centipawns-ish."""
    sm = 0
    for pos in range(32):
        p = bd[pos]
        if not p:
            continue
        r, f = rc(pos)
        black = p in (1, 2)
        # rank from that piece's own home side
        rr = r if black else 7 - r
        if p == 1 or p == 3:
            v = 100 + MAN_ADV[rr] + 2 * CENTER[f]
            # back-rank guard: a man on its home rank keeps the king row safe early
            if rr == 0:
                v += 12
        else:
            v = 320 + 3 * CENTER[f] + 2 * (3 - abs(3 - r) if r < 4 else 3 - abs(4 - r))
        sm += v if black == (side == 0) else -v
    return sm

# ---- search -----------------------------------------------------------------
TT = {}
NODES = 0
NCP0 = 0
NODE_BUDGET = int(os.environ.get('CHK_NODES') or '60000')
MAXD = 30

def search(bd, side, alpha, beta, depth, ply, ncp=0):
    global NODES
    NODES += 1
    if NODES >= NODE_BUDGET:
        raise TimeoutError()
    key = (tuple(bd), side)
    ent = TT.get(key)
    if ent and ent[1] >= depth:
        v, d, fl, bm = ent
        if fl == 0:
            return v, bm
        if fl == 1 and v >= beta:
            return v, bm
        if fl == 2 and v <= alpha:
            return v, bm
    if ncp >= 40:
        return 0, None
    if depth <= 0:
        # quiescence: if captures exist, extend
        caps = gen_captures(bd, side)
        if not caps:
            return evaluate(bd, side), None
        best = -10**9
        bm = None
        for m in caps:
            nb = apply(bd, m, side)
            v, _ = search(nb, 1 - side, -beta, -alpha, 0, ply + 1, 0)
            v = -v
            if v > best:
                best, bm = v, tuple(m)
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
        return best, bm
    moves = gen_moves(bd, side)
    if not moves:
        return -100000 + ply, None   # no legal move: loss
    # order: captures (len>2 or rank jump) first, TT move first
    tm = ent[3] if ent else None
    def keyf(m):
        cap = len(m) > 2 or abs((m[1] // 4) - (m[0] // 4)) == 2 if len(m) > 1 else False
        return (m == tm, cap, len(m))
    moves.sort(key=keyf, reverse=True)
    best = -10**9
    bm = moves[0]
    a0 = alpha
    for m in moves:
        nb = apply(bd, m, side)
        isc = any(abs((m[k+1] // 4) - (m[k] // 4)) == 2 for k in range(len(m) - 1))
        v, _ = search(nb, 1 - side, -beta, -alpha, depth - 1, ply + 1, 0 if isc else ncp + 1)
        v = -v
        if v > best:
            best, bm = v, m
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    fl = 0 if best > a0 and best < beta else (1 if best >= beta else 2)
    TT[key] = (best, depth, fl, bm)
    if len(TT) > 200000:
        TT.clear()
    return best, bm

def pick(bd, side, legal_env):
    """choose a move among env-legal move strings; iterative deepening within node budget."""
    global NODES
    legal = gen_moves(bd, side)
    if len(legal) == 1:
        return m2s(legal[0])
    NODES = 0
    bestmove = None
    try:
        for depth in range(1, MAXD):
            v, bm = search(bd, side, -10**9, 10**9, depth, 0, NCP0)
            if bm:
                bestmove = bm
            if NODES >= NODE_BUDGET:
                break
    except TimeoutError:
        pass
    if bestmove is None:
        bestmove = legal[0]
    s = m2s(bestmove)
    # safety: if our move string isn't in env's legal list, fall back to first env move
    if legal_env and s not in legal_env:
        # try matching by set equality of endpoints sequence
        for m in legal:
            if m2s(m) in legal_env and m == bestmove:
                return m2s(m)
        return legal_env[0]
    return s

# ---- env client -------------------------------------------------------------
def post(path, body):
    req = urllib.request.Request(ENV + path, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        sys.exit(f"{path}: HTTP {e.code} {e.read().decode(errors='replace')}")

def main():
    while True:
        g = post("/game", {})
        if g.get("status") == "done":
            break
        if g.get("status") == "over":
            continue
        bd, side, ncp = parse(g["position"])
        mv = pick(bd, side, g.get("legal_moves") or [])
        post("/move", {"game": g["game"], "move": mv})

if __name__ == "__main__" and os.environ.get("CHK_TEST") != "1":
    if ENV:
        main()
