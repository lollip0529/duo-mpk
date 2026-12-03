"""Minimal Minecraft SPU emulator for testing MPK and Duos Blind scripts."""
import copy
import math
import random
import re

def parse_snbt_list(s):
    i, n = 0, len(s)

    def skip_ws():
        nonlocal i
        while i < n and s[i] in ' \t\r\n':
            i += 1

    def parse_val():
        nonlocal i
        skip_ws()
        if s[i] == '[':
            i += 1
            arr = []
            skip_ws()
            while i < n and s[i] != ']':
                arr.append(parse_val())
                skip_ws()
                if i < n and s[i] == ',':
                    i += 1
                    skip_ws()
            assert s[i] == ']'
            i += 1
            return arr
        if s[i] == '"':
            i += 1
            chars = []
            while i < n and s[i] != '"':
                if s[i] == '\\':
                    i += 1
                chars.append(s[i])
                i += 1
            assert s[i] == '"'
            i += 1
            return ''.join(chars)
        raise ValueError(f'unexpected char at {i}: {s[i:i+20]}')

    return parse_val()


def parse_coord(tok, base):
    return base + (float(tok[1:]) if len(tok) > 1 else 0.0) if tok.startswith('~') else float(tok)


def in_range(val, spec):
    if val is None:
        return False
    if '..' not in spec:
        return val == int(spec)
    lo_s, hi_s = spec.split('..', 1)
    return (int(lo_s) if lo_s else -2**31) <= val <= (int(hi_s) if hi_s else 2**31 - 1)


def norm_block(name):
    return name if name.startswith('minecraft:') else f'minecraft:{name}'


class Entity:
    _next_id = 1

    def __init__(self, etype, dim, x, y, z, yaw=0.0, pitch=0.0, name=None, tags=None, nbt=None):
        self.uid = Entity._next_id
        Entity._next_id += 1
        self.etype = etype
        self.dim = dim
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.yaw = float(yaw)
        self.pitch = float(pitch)
        self.name = name or f'e_{self.uid}'
        self.tags = set(tags or [])
        self.nbt = copy.deepcopy(nbt or {})
        self.gamemode = 'creative'
        self.inventory = []
        self.portal_cooldown = 0
        self.effects = {}
        self.alive = True


class World:
    def __init__(self, forts=None, spawners=None, version='1.16', async_chunks=False, lava_ocean=False,
                 overworld_surface_y=70, overworld_ocean=False, cave_exit_y=None):
        self.forts = list(forts or [])
        self.blocks, self.block_nbt, self.entities, self.scores = {}, {}, [], {}
        self.storage = {'pk': {}, 'pg': {'~': {}}, 'db': {}}
        self.forceloaded = {'overworld': set(), 'the_nether': set(), 'the_end': set()}
        self.chunk_load_tick = {'overworld': {}, 'the_nether': {}, 'the_end': {}}
        self.version, self.async_chunks, self.lava_ocean = version, async_chunks, lava_ocean
        self.overworld_surface_y, self.overworld_ocean, self.cave_exit_y = overworld_surface_y, overworld_ocean, cave_exit_y
        self.tick, self.messages = 0, []

        if async_chunks:
            self.set_score('?A', 'pk', 0)
        if version == '1.16':
            self.set_score('?L1', 'pk', 0)
        elif version == '1.15':
            self.set_score('?L2', 'pk', 0)

        for sp in (spawners or []):
            self.place_spawner(**sp)

    def place_spawner(self, x, y, z, mob='minecraft:blaze', buried=False, walkway_dir=(1, 0), on_bricks=True, v18_nbt=False):
        dim = 'the_nether'
        if on_bricks:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    self.set_block(dim, x + dx, y - 1, z + dz, 'minecraft:nether_bricks')
        self.set_block(dim, x, y, z, 'minecraft:spawner')
        if v18_nbt:
            self.block_nbt[(dim, x, y, z)] = {'SpawnData': {'entity': {'id': mob}}}
        else:
            self.block_nbt[(dim, x, y, z)] = {'SpawnData': {'id': mob}}
        if buried:
            for dx in range(-2, 3):
                for dy in range(0, 3):
                    for dz in range(-2, 3):
                        if (dx, dy, dz) != (0, 0, 0):
                            self.set_block(dim, x + dx, y + dy, z + dz, 'minecraft:netherrack')
        elif not self.lava_ocean and walkway_dir is not None:
            wx, wz = walkway_dir
            for dist in range(4, 11):
                for w in range(-2, 3):
                    bx = x + wx * dist + wz * w
                    bz = z + wz * dist + wx * w
                    self.set_block(dim, bx, y - 4, bz, 'minecraft:nether_bricks')

    def set_block(self, dim, x, y, z, block_id, nbt=None):
        key = (dim, int(math.floor(x)), int(math.floor(y)), int(math.floor(z)))
        block_id = norm_block(block_id)
        if block_id == 'minecraft:air':
            if dim == 'overworld' and int(math.floor(y)) < self.overworld_surface_y:
                self.blocks[key] = 'minecraft:air'
            else:
                self.blocks.pop(key, None)
            self.block_nbt.pop(key, None)
        else:
            self.blocks[key] = block_id
            if nbt is not None:
                self.block_nbt[key] = copy.deepcopy(nbt)
            elif block_id != 'minecraft:spawner':
                self.block_nbt.pop(key, None)

    def get_block(self, dim, x, y, z):
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        key = (dim, ix, iy, iz)
        if key in self.blocks:
            return self.blocks[key]
        if dim == 'the_nether' and iy == 0:
            return 'minecraft:bedrock'
        if dim == 'the_nether' and self.lava_ocean and iy <= 31:
            return 'minecraft:lava'
        if dim == 'overworld':
            if self.overworld_ocean:
                return 'minecraft:water' if iy <= 62 else 'minecraft:air'
            if iy == self.overworld_surface_y - 1:
                return 'minecraft:grass_block'
            if iy < self.overworld_surface_y - 1:
                return 'minecraft:stone'
        return 'minecraft:air'

    def chunk_loaded(self, dim, x, z):
        cx, cz = int(math.floor(x)) >> 4, int(math.floor(z)) >> 4
        if (cx, cz) not in self.forceloaded[dim]:
            for e in self.entities:
                if e.alive and e.etype == 'player' and e.dim == dim:
                    pcx, pcz = int(math.floor(e.x)) >> 4, int(math.floor(e.z)) >> 4
                    if abs(pcx - cx) <= 4 and abs(pcz - cz) <= 4:
                        return True
            return False
        if not self.async_chunks:
            return True
        ready = self.chunk_load_tick[dim].get((cx, cz), 0)
        return self.tick >= ready

    def add_forceload(self, dim, x1, z1, x2=None, z2=None):
        if x2 is None:
            x2, z2 = x1, z1
        cx1, cz1 = int(math.floor(min(x1, x2))) >> 4, int(math.floor(min(z1, z2))) >> 4
        cx2, cz2 = int(math.floor(max(x1, x2))) >> 4, int(math.floor(max(z1, z2))) >> 4
        for cx in range(cx1, cx2 + 1):
            for cz in range(cz1, cz2 + 1):
                if (cx, cz) not in self.forceloaded[dim]:
                    self.forceloaded[dim].add((cx, cz))
                    self.chunk_load_tick[dim][(cx, cz)] = self.tick + (2 if self.async_chunks else 0)

    def remove_forceload(self, dim, x1=None, z1=None, x2=None, z2=None):
        if x1 is None:
            self.forceloaded[dim].clear()
            return
        if x2 is None:
            x2, z2 = x1, z1
        cx1, cz1 = int(math.floor(min(x1, x2))) >> 4, int(math.floor(min(z1, z2))) >> 4
        cx2, cz2 = int(math.floor(max(x1, x2))) >> 4, int(math.floor(max(z1, z2))) >> 4
        for cx in range(cx1, cx2 + 1):
            for cz in range(cz1, cz2 + 1):
                self.forceloaded[dim].discard((cx, cz))

    def set_score(self, target, obj, val):
        self.scores.setdefault(obj, {})[target] = int(val)

    def get_score(self, target, obj):
        return self.scores.get(obj, {}).get(target)

    def get_storage(self, ns, path):
        cur = self.storage.setdefault(ns, {})
        if not path:
            return cur
        for part in self._split_path(path):
            if isinstance(part, int):
                if not isinstance(cur, list):
                    return None
                if part < 0:
                    part = len(cur) + part
                if part < 0 or part >= len(cur):
                    return None
                cur = cur[part]
            elif part == '[]':
                if isinstance(cur, list) and len(cur) > 0:
                    return cur
                return None
            else:
                if not isinstance(cur, dict) or part not in cur:
                    return None
                cur = cur[part]
        return cur

    def _split_path(self, path):
        tokens = []
        i = 0
        while i < len(path):
            if path[i] == '.':
                i += 1
            elif path[i] == '[':
                j = path.index(']', i)
                inner = path[i + 1:j]
                if inner == '':
                    tokens.append('[]')
                elif inner.startswith('{'):
                    tokens.append(inner)
                else:
                    tokens.append(int(inner))
                i = j + 1
            else:
                j = i
                while j < len(path) and path[j] not in '.[':
                    j += 1
                tokens.append(path[i:j])
                i = j
        return tokens

    def set_storage(self, ns, path, val):
        parts = self._split_path(path)
        cur = self.storage.setdefault(ns, {})
        for p in parts[:-1]:
            if isinstance(p, int):
                cur = cur[p]
            else:
                cur = cur.setdefault(p, {})
        last = parts[-1]
        if isinstance(last, int):
            cur[last] = copy.deepcopy(val)
        else:
            cur[last] = copy.deepcopy(val)

    def remove_storage(self, ns, path):
        parts = self._split_path(path)
        cur = self.storage.setdefault(ns, {})
        for p in parts[:-1]:
            if isinstance(p, int):
                if not isinstance(cur, list) or abs(p) >= len(cur) and p >= 0:
                    return
                cur = cur[p]
            else:
                if not isinstance(cur, dict) or p not in cur:
                    return
                cur = cur[p]
        last = parts[-1]
        if last == '[]':
            if isinstance(cur, list):
                cur.clear()
        elif isinstance(last, int):
            if isinstance(cur, list) and -len(cur) <= last < len(cur):
                cur.pop(last)
        elif isinstance(cur, dict):
            cur.pop(last, None)

    def select_entities(self, sel, ctx):
        if sel == '@s':
            return [ctx['as']] if ctx['as'] and ctx['as'].alive else []
        m = re.match(r'^(@[pears])(?:\[(.*)\])?$', sel)
        if not m:
            return [e for e in self.entities if e.alive and e.etype == 'player' and e.name == sel]
        kind, args_s = m.group(1), m.group(2)
        cands = [e for e in self.entities if e.alive]
        if kind in ('@p', '@a', '@r'):
            cands = [e for e in cands if e.etype == 'player']
        else:
            # Non-player entities must be in loaded chunks!
            cands = [e for e in cands if e.etype == 'player' or self.chunk_loaded(e.dim, e.x, e.z)]

        dim_restricted = False
        limit = 1 if kind in ('@p', '@r') else None
        sort_mode = 'nearest' if kind == '@p' else ('random' if kind == '@r' else 'arbitrary')

        if args_s:
            for part in self._split_sel_args(args_s):
                k, v = part.split('=', 1)
                if k == 'tag':
                    if v.startswith('!'):
                        cands = [e for e in cands if v[1:] not in e.tags]
                    else:
                        cands = [e for e in cands if v in e.tags]
                elif k == 'name':
                    if v.startswith('!'):
                        cands = [e for e in cands if e.name != v[1:]]
                    else:
                        cands = [e for e in cands if e.name == v]
                elif k == 'type':
                    cands = [e for e in cands if e.etype == v]
                elif k == 'gamemode':
                    if v.startswith('!'):
                        cands = [e for e in cands if e.gamemode != v[1:]]
                    else:
                        cands = [e for e in cands if e.gamemode == v]
                elif k == 'limit':
                    limit = int(v)
                elif k == 'sort':
                    sort_mode = v
                elif k == 'x':
                    dim_restricted = True
                elif k == 'distance':
                    dim_restricted = True
                    lo_s, hi_s = v.split('..')
                    lo = float(lo_s) if lo_s else 0.0
                    hi = float(hi_s) if hi_s else 1e9
                    cands = [
                        e for e in cands
                        if e.dim == ctx['dim']
                        and lo <= math.sqrt((e.x - ctx['x'])**2 + (e.y - ctx['y'])**2 + (e.z - ctx['z'])**2) <= hi
                    ]
                elif k == 'scores':
                    inner = v[1:-1]
                    for sp in inner.split(','):
                        obj, rng = sp.split('=')
                        cands = [e for e in cands if in_range(self.get_score(e.name, obj), rng)]
                elif k == 'nbt':
                    cands = [e for e in cands if self._match_entity_nbt(e, v)]

        if dim_restricted or kind == '@p':
            cands = [e for e in cands if e.dim == ctx['dim']]

        if sort_mode == 'nearest':
            cands.sort(key=lambda e: (e.x - ctx['x'])**2 + (e.y - ctx['y'])**2 + (e.z - ctx['z'])**2)
        elif sort_mode == 'random':
            random.shuffle(cands)

        if limit is not None:
            cands = cands[:limit]
        return cands

    def _split_sel_args(self, s):
        parts = []
        depth = 0
        in_q = None
        cur = []
        for ch in s:
            if in_q:
                cur.append(ch)
                if ch == in_q:
                    in_q = None
            else:
                if ch in ('"', "'"):
                    in_q = ch
                    cur.append(ch)
                elif ch in '{[':
                    depth += 1
                    cur.append(ch)
                elif ch in '}]':
                    depth -= 1
                    cur.append(ch)
                elif ch == ',' and depth == 0:
                    parts.append(''.join(cur))
                    cur = []
                else:
                    cur.append(ch)
        if cur:
            parts.append(''.join(cur))
        return parts

    def _match_entity_nbt(self, e, nbt_str):
        if nbt_str == '{PortalCooldown:0}':
            return e.portal_cooldown == 0
        m = re.match(r'^\{Item:\{id:"([^"]+)"\}\}$', nbt_str)
        if m:
            return e.nbt.get('Item', {}).get('id') == m.group(1)
        m = re.match(r'^\{Item:\{tag:\{display:\{Name:\'(.+)\'\}\}\}\}$', nbt_str)
        if m:
            return e.nbt.get('Item', {}).get('tag', {}).get('display', {}).get('Name') == m.group(1)
        m = re.match(r'^\{Item:\{tag:\{BlockEntityTag:\{CustomName:\'(.+)\'\}\}\}\}$', nbt_str)
        if m:
            return e.nbt.get('Item', {}).get('tag', {}).get('BlockEntityTag', {}).get('CustomName') == m.group(1)
        return False

    def tick_world(self):
        self.tick += 1
        # Simulate player item pickup & portal transitions
        for p in [e for e in self.entities if e.alive and e.etype == 'player']:
            if p.gamemode != 'spectator':
                for it in [e for e in self.entities if e.alive and e.etype == 'item' and e.dim == p.dim]:
                    if math.hypot(it.x - p.x, it.z - p.z) <= 1.5 and abs(it.y - p.y) <= 1.5:
                        p.inventory.append(copy.deepcopy(it.nbt['Item']))
                        it.alive = False
            blk = self.get_block(p.dim, p.x, p.y, p.z)
            if blk == 'minecraft:end_portal':
                p.dim, p.x, p.y, p.z = 'the_end', 100.5, 49.0, 0.5
            elif blk == 'minecraft:nether_portal':
                if p.portal_cooldown == 0 and p.gamemode == 'creative':
                    if p.dim == 'the_nether':
                        p.dim = 'overworld'
                        p.x *= 8.0
                        p.z *= 8.0
                        if self.cave_exit_y is not None:
                            p.y = float(self.cave_exit_y)
                            ox, oy, oz = int(math.floor(p.x)), int(self.cave_exit_y), int(math.floor(p.z))
                            for px in range(ox - 1, ox + 3):
                                for py in range(oy - 1, oy + 4):
                                    is_inner = (ox <= px <= ox + 1 and oy <= py <= oy + 2)
                                    self.set_block('overworld', px, py, oz, 'minecraft:nether_portal' if is_inner else 'minecraft:obsidian')
                        p.portal_cooldown = 10
                    else:
                        p.dim = 'the_nether'
                        p.x /= 8.0
                        p.z /= 8.0
                        p.portal_cooldown = 10
            elif p.portal_cooldown > 0:
                p.portal_cooldown -= 1

    def run_spu(self, max_ticks=500, max_cmds_per_tick=5000):
        total_cmds = 0
        for _ in range(max_ticks):
            self.tick_world()
            self.remove_storage('pk', 'H')
            cmds_this_tick = 0
            while True:
                I = self.get_storage('pk', 'I')
                if not I:
                    return total_cmds
                if not I[0]:
                    I.pop(0)
                    continue
                cmd = I[0][0]
                ctx = {'dim': 'overworld', 'x': 3.0, 'y': 0.0, 'z': 0.0, 'yaw': 0.0, 'pitch': 0.0, 'as': None}
                self.exec_cmd(cmd, ctx)
                total_cmds += 1
                cmds_this_tick += 1
                # SPU post-command steps:
                I = self.get_storage('pk', 'I')
                if I and I[0]:
                    I[0].pop(0)
                halted = self.get_storage('pk', 'H') is not None
                if I and not I[0]:
                    I.pop(0)
                if halted or not I:
                    break
                if cmds_this_tick >= max_cmds_per_tick:
                    raise RuntimeError(f'Infinite loop in single tick at cmd: {cmd}')
        raise RuntimeError(f'SPU did not finish within {max_ticks} ticks (remaining I[0]={self.get_storage("pk", "I")[0][:3]})')

    def exec_cmd(self, cmd, ctx):
        cmd = cmd.strip()
        if not cmd or cmd == '-' or cmd.startswith('#'):
            return 0
        if cmd.startswith('execute '):
            return self._exec_execute(cmd[len('execute '):], ctx)
        if cmd.startswith('tellraw ') or cmd.startswith('say ') or cmd.startswith('gamerule ') or cmd.startswith('difficulty '):
            self.messages.append(cmd)
            return 1
        if cmd.startswith('effect '):
            return 1
        if cmd.startswith('replaceitem ') or cmd.startswith('item '):
            return 1
        if cmd.startswith('gamemode '):
            _, mode, sel = cmd.split(None, 2)
            for e in self.select_entities(sel, ctx):
                e.gamemode = mode
            return 1
        if cmd.startswith('clear '):
            _, sel = cmd.split(None, 1)
            for e in self.select_entities(sel, ctx):
                e.inventory.clear()
            return 1
        if cmd.startswith('kill '):
            _, sel = cmd.split(None, 1)
            for e in self.select_entities(sel, ctx):
                e.alive = False
            return 1
        if cmd.startswith('tag '):
            _, sel, op, tg = cmd.split(None, 3)
            for e in self.select_entities(sel, ctx):
                if op == 'add':
                    e.tags.add(tg)
                elif op == 'remove':
                    e.tags.discard(tg)
            return 1
        if cmd.startswith('scoreboard '):
            return self._exec_scoreboard(cmd, ctx)
        if cmd.startswith('data '):
            return self._exec_data(cmd, ctx)
        if cmd.startswith('forceload '):
            parts = cmd.split()
            if parts[1] == 'add':
                x1 = parse_coord(parts[2], ctx['x'])
                z1 = parse_coord(parts[3], ctx['z'])
                if len(parts) >= 6:
                    x2 = parse_coord(parts[4], ctx['x'])
                    z2 = parse_coord(parts[5], ctx['z'])
                    self.add_forceload(ctx['dim'], x1, z1, x2, z2)
                else:
                    self.add_forceload(ctx['dim'], x1, z1)
            elif parts[1] == 'remove':
                if parts[2] == 'all':
                    self.remove_forceload(ctx['dim'])
                elif len(parts) >= 6:
                    self.remove_forceload(ctx['dim'], parse_coord(parts[2], ctx['x']), parse_coord(parts[3], ctx['z']),
                                          parse_coord(parts[4], ctx['x']), parse_coord(parts[5], ctx['z']))
                else:
                    self.remove_forceload(ctx['dim'], parse_coord(parts[2], ctx['x']), parse_coord(parts[3], ctx['z']))
            return 1
        if cmd.startswith('summon '):
            return self._exec_summon(cmd, ctx)
        if cmd.startswith('tp '):
            return self._exec_tp(cmd, ctx)
        if cmd.startswith('locate '):
            return self._exec_locate(cmd, ctx)
        if cmd.startswith('clone '):
            return self._exec_clone(cmd, ctx)
        if cmd.startswith('fill '):
            return self._exec_fill(cmd, ctx)
        if cmd.startswith('spreadplayers '):
            toks = cmd.split()
            cx, cz = parse_coord(toks[1], ctx['x']), parse_coord(toks[2], ctx['z'])
            max_r = float(toks[4])
            targets = self.select_entities(toks[6], ctx)
            if not targets or (ctx['dim'] == 'overworld' and self.overworld_ocean):
                return 0
            rng = random.Random(int(cx * 31 + cz * 17))
            for e in targets:
                e.x = math.floor(cx + rng.uniform(-max_r, max_r)) + 0.5
                e.z = math.floor(cz + rng.uniform(-max_r, max_r)) + 0.5
                e.y = float(self.overworld_surface_y)
            return len(targets)
        if cmd.startswith('setblock '):
            return self._exec_setblock(cmd, ctx)
        raise NotImplementedError(f'Unhandled command: {cmd}')

    def _exec_execute(self, rest, ctx):
        # Tokenize preserving quotes and braces
        toks = self._tokenize(rest)
        return self._run_execute_tokens(toks, 0, [ctx], None)

    def _tokenize(self, s):
        toks = []
        i = 0
        n = len(s)
        while i < n:
            while i < n and s[i] == ' ':
                i += 1
            if i >= n:
                break
            start = i
            depth = 0
            in_q = None
            while i < n:
                ch = s[i]
                if in_q:
                    if ch == '\\':
                        i += 2
                        continue
                    if ch == in_q:
                        in_q = None
                else:
                    if ch in ('"', "'"):
                        in_q = ch
                    elif ch in '{[':
                        depth += 1
                    elif ch in '}]':
                        depth -= 1
                    elif ch == ' ' and depth == 0:
                        break
                i += 1
            toks.append(s[start:i])
        return toks

    def _run_execute_tokens(self, toks, idx, ctxs, store_cb):
        while idx < len(toks):
            t = toks[idx]
            if t == 'run':
                sub = ' '.join(toks[idx + 1:])
                last = 0
                for c in ctxs:
                    res = self.exec_cmd(sub, c)
                    if store_cb:
                        store_cb(c, res)
                    last = res
                return last
            if t == 'in':
                ctxs = [dict(c, dim=toks[idx + 1]) for c in ctxs]
                idx += 2
            elif t == 'as':
                sel = toks[idx + 1]
                ctxs = [dict(c, **{'as': e}) for c in ctxs for e in self.select_entities(sel, c)]
                idx += 2
            elif t == 'at':
                sel = toks[idx + 1]
                ctxs = [dict(c, dim=e.dim, x=e.x, y=e.y, z=e.z, yaw=e.yaw, pitch=e.pitch) for c in ctxs for e in self.select_entities(sel, c)]
                idx += 2
            elif t == 'align':
                axes = toks[idx + 1]
                ctxs = [dict(c, x=float(math.floor(c['x'])) if 'x' in axes else c['x'], y=float(math.floor(c['y'])) if 'y' in axes else c['y'], z=float(math.floor(c['z'])) if 'z' in axes else c['z']) for c in ctxs]
                idx += 2
            elif t == 'positioned':
                tx, ty, tz = toks[idx + 1:idx + 4]
                ctxs = [dict(c, **dict(zip(('x', 'y', 'z'), self._apply_pos(tx, ty, tz, c)))) for c in ctxs]
                idx += 4
            elif t == 'facing':
                assert toks[idx + 1] == 'entity'
                sel = toks[idx + 2]
                ctxs = [dict(c, yaw=math.degrees(math.atan2(-(e.x - c['x']), e.z - c['z'])), pitch=0.0) for c in ctxs for e in self.select_entities(sel, c)]
                idx += 4
            elif t == 'store':
                mode, kind = toks[idx + 1], toks[idx + 2]
                if kind == 'score':
                    target, obj = toks[idx + 3], toks[idx + 4]
                    def make_cb(m, tgt, o):
                        def cb(c, res):
                            val = (1 if res > 0 else 0) if m == 'success' else int(res)
                            for nm in ([c['as'].name] if tgt == '@s' else [tgt]):
                                self.set_score(nm, o, val)
                        return cb
                    store_cb = make_cb(mode, target, obj)
                    idx += 5
                else:
                    ns, path = toks[idx + 3], toks[idx + 4]
                    store_cb = (lambda n, p: (lambda c, res: self.set_storage(n, p, int(res))))(ns, path)
                    idx += 7
            elif t in ('if', 'unless'):
                neg = (t == 'unless')
                sub = toks[idx + 1]
                if sub == 'score':
                    tgt, obj, op = toks[idx + 2], toks[idx + 3], toks[idx + 4]
                    if op == 'matches':
                        rng = toks[idx + 5]
                        idx += 6
                        ctxs = [c for c in ctxs if in_range(self.get_score(c['as'].name if tgt == '@s' else tgt, obj), rng) != neg]
                    else:
                        tgt2, obj2 = toks[idx + 5], toks[idx + 6]
                        idx += 7
                        def cmp_sc(c):
                            v1 = self.get_score(c['as'].name if tgt == '@s' else tgt, obj)
                            v2 = self.get_score(c['as'].name if tgt2 == '@s' else tgt2, obj2)
                            if v1 is None or v2 is None:
                                return False
                            return (v1 == v2) if op == '=' else ((v1 < v2) if op == '<' else (v1 > v2))
                        ctxs = [c for c in ctxs if cmp_sc(c) != neg]
                elif sub == 'entity':
                    sel = toks[idx + 2]
                    idx += 3
                    ctxs = [c for c in ctxs if (len(self.select_entities(sel, c)) > 0) != neg]
                elif sub == 'data':
                    kind = toks[idx + 2]
                    if kind == 'storage':
                        ns, path = toks[idx + 3], toks[idx + 4]
                        idx += 5
                        ctxs = [c for c in ctxs if self._check_storage_data(ns, path) != neg]
                    elif kind == 'block':
                        bx, by, bz, pat = toks[idx + 3:idx + 7]
                        idx += 7
                        def chk_bnbt(c):
                            px, py, pz = self._apply_pos(bx, by, bz, c)
                            return self._match_block_nbt(self.block_nbt.get((c['dim'], int(math.floor(px)), int(math.floor(py)), int(math.floor(pz))), {}), pat)
                        ctxs = [c for c in ctxs if chk_bnbt(c) != neg]
                elif sub == 'block':
                    bx, by, bz, blk = toks[idx + 2:idx + 6]
                    idx += 6
                    want = norm_block(blk)
                    ctxs = [c for c in ctxs if (self.get_block(c['dim'], *self._apply_pos(bx, by, bz, c)) == want) != neg]
                elif sub == 'blocks':
                    args = toks[idx + 2:idx + 12]
                    idx += 12
                    mode = args[9]
                    new_ctxs = []
                    for c in ctxs:
                        ok, cnt = self._compare_blocks(c, args, mode)
                        if idx == len(toks) and store_cb:
                            store_cb(c, cnt if ok else 0)
                        if ok != neg:
                            new_ctxs.append(c)
                    ctxs = new_ctxs
                else:
                    raise NotImplementedError(f'execute if {sub}')
            else:
                raise NotImplementedError(f'execute subcommand: {t} in {toks}')
        return len(ctxs)

    def _compare_blocks(self, c, args, mode):
        x1, y1, z1 = self._apply_pos(args[0], args[1], args[2], c)
        x2, y2, z2 = self._apply_pos(args[3], args[4], args[5], c)
        dx, dy, dz = self._apply_pos(args[6], args[7], args[8], c)
        ix1, ix2 = sorted((int(math.floor(x1)), int(math.floor(x2))))
        iy1, iy2 = sorted((int(math.floor(y1)), int(math.floor(y2))))
        iz1, iz2 = sorted((int(math.floor(z1)), int(math.floor(z2))))
        idx_, idy_, idz_ = int(math.floor(dx)), int(math.floor(dy)), int(math.floor(dz))
        if not (self.chunk_loaded(c['dim'], ix1, iz1) and self.chunk_loaded(c['dim'], ix2, iz2) and self.chunk_loaded(c['dim'], idx_, idz_)):
            return False, 0
        cnt = 0
        for xx in range(ix1, ix2 + 1):
            for yy in range(iy1, iy2 + 1):
                for zz in range(iz1, iz2 + 1):
                    b1 = self.get_block(c['dim'], xx, yy, zz)
                    if mode == 'masked' and b1 == 'minecraft:air':
                        continue
                    if b1 != self.get_block(c['dim'], idx_ + (xx - ix1), idy_ + (yy - iy1), idz_ + (zz - iz1)):
                        return False, 0
                    cnt += 1
        return True, cnt

    def _apply_pos(self, tx, ty, tz, ctx):
        if tx.startswith('^'):
            lx = float(tx[1:] or 0)
            ly = float(ty[1:] or 0)
            lz = float(tz[1:] or 0)
            rad = math.radians(ctx['yaw'])
            # Minecraft forward vector for pitch=0: (-sin(yaw), 0, cos(yaw))
            fx, fz = -math.sin(rad), math.cos(rad)
            rx, rz = math.cos(rad), math.sin(rad)
            return ctx['x'] + fx * lz + rx * lx, ctx['y'] + ly, ctx['z'] + fz * lz + rz * lx
        return parse_coord(tx, ctx['x']), parse_coord(ty, ctx['y']), parse_coord(tz, ctx['z'])

    def _check_storage_data(self, ns, path):
        if path.startswith('{T:["') and path.endswith('"]}'):
            want = path[5:-3]
            return want in (self.storage.get(ns, {}).get('T') or [])
        if '[{Slot:-1}]' in path:
            base = path.replace('[{Slot:-1}]', '')
            val = self.get_storage(ns, base)
            return isinstance(val, list) and any(isinstance(x, dict) and x.get('Slot') == -1 for x in val)
        val = self.get_storage(ns, path)
        return val is not None

    def _match_block_nbt(self, bnbt, pat):
        if pat == '{SpawnData:{id:"minecraft:blaze"}}':
            return bnbt.get('SpawnData', {}).get('id') == 'minecraft:blaze'
        if pat == '{SpawnData:{entity:{id:"minecraft:blaze"}}}':
            return bnbt.get('SpawnData', {}).get('entity', {}).get('id') == 'minecraft:blaze'
        return False

    def _exec_scoreboard(self, cmd, ctx):
        parts = cmd.split()
        if parts[1] == 'objectives':
            if parts[2] == 'add':
                self.scores.setdefault(parts[3], {})
            elif parts[2] == 'remove':
                self.scores.pop(parts[3], None)
            return 1
        assert parts[1] == 'players'
        op = parts[2]
        if op == 'get':
            return self.get_score(self._resolve_score_targets(parts[3], ctx)[0], parts[4]) or 0
        if op == 'set':
            for t in self._resolve_score_targets(parts[3], ctx): self.set_score(t, parts[4], int(parts[5]))
        elif op == 'add':
            for t in self._resolve_score_targets(parts[3], ctx): self.set_score(t, parts[4], (self.get_score(t, parts[4]) or 0) + int(parts[5]))
        elif op == 'remove':
            for t in self._resolve_score_targets(parts[3], ctx): self.set_score(t, parts[4], (self.get_score(t, parts[4]) or 0) - int(parts[5]))
        elif op == 'reset':
            self.scores.get(parts[4], {}).clear() if parts[3] == '*' else self.scores.get(parts[4], {}).pop(parts[3], None)
        elif op == 'operation':
            t1s = self._resolve_score_targets(parts[3], ctx)
            o1, sym = parts[4], parts[5]
            t2s = self._resolve_score_targets(parts[6], ctx)
            o2 = parts[7]
            for t1 in t1s:
                for t2 in t2s:
                    v2 = self.get_score(t2, o2)
                    if v2 is None:
                        continue
                    v1 = self.get_score(t1, o1) or 0
                    if sym == '=': v1 = v2
                    elif sym == '+=': v1 += v2
                    elif sym == '-=': v1 -= v2
                    elif sym == '*=': v1 *= v2
                    elif sym == '/=': v1 = v1 // v2
                    elif sym == '%=': v1 = v1 % v2
                    elif sym == '<': v1 = min(v1, v2)
                    elif sym == '>': v1 = max(v1, v2)
                    self.set_score(t1, o1, v1)
        return 1

    def _resolve_score_targets(self, tok, ctx):
        if tok.startswith('@'):
            return [e.name for e in self.select_entities(tok, ctx)]
        return [tok]

    def _exec_data(self, cmd, ctx):
        if cmd.startswith('data merge storage '):
            rest = cmd[len('data merge storage '):]
            ns, val_s = rest.split(None, 1)
            if val_s == '{H:1}':
                self.storage.setdefault(ns, {})['H'] = 1
            elif val_s == '{T:[],C:[],CD:[],CB:[]}':
                self.storage.setdefault(ns, {}).update({'T': [], 'C': [], 'CD': [], 'CB': []})
            return 1
        if cmd.startswith('data remove storage '):
            _, _, _, ns, path = cmd.split(None, 4)
            self.remove_storage(ns, path)
            return 1
        if cmd.startswith('data get entity '):
            parts = cmd.split()
            es = self.select_entities(parts[3], ctx)
            if not es:
                return 0
            e = es[0]
            path = parts[4]
            scale = float(parts[5]) if len(parts) > 5 else 1.0
            if path == 'Pos[0]': return int(math.floor(e.x * scale))
            if path == 'Pos[1]': return int(math.floor(e.y * scale))
            if path == 'Pos[2]': return int(math.floor(e.z * scale))
            if path.startswith('UUID['): return random.randint(-100000, 100000)
            return 0
        if cmd.startswith('data modify '):
            return self._exec_data_modify(cmd[len('data modify '):], ctx)
        raise NotImplementedError(cmd)

    def _exec_data_modify(self, rest, ctx):
        toks = self._tokenize(rest)
        dst_kind = toks[0]
        if dst_kind == 'storage':
            ns, path, action = toks[1], toks[2], toks[3]
            ins_idx = int(toks[4]) if action == 'insert' else None
            idx = 5 if action == 'insert' else 4
            if toks[idx] == 'value':
                raw = ' '.join(toks[idx + 1:])
                if raw == '[]': val = []
                elif raw == '[{Slot:0b}]': val = [{'Slot': 0}]
                elif raw.startswith('[{id:"lingering_potion"'): val = [{'id': 'minecraft:lingering_potion', 'Count': 1, 'tag': {}}]
                elif raw.startswith('"') and raw.endswith('"'): val = raw[1:-1].replace('\\"', '"').replace('\\\\', '\\')
                else: raise NotImplementedError(f'value: {raw}')
            elif toks[idx] == 'from' and toks[idx + 1] == 'storage':
                val = copy.deepcopy(self.get_storage(toks[idx + 2], toks[idx + 3]))
            elif toks[idx] == 'from' and toks[idx + 1] == 'entity':
                es = self.select_entities(toks[idx + 2], ctx)
                if not es: return 0
                val = self._get_entity_path(es[0], toks[idx + 3])
                if val is None: return 0
            else:
                raise NotImplementedError(rest)
            if action == 'set': self.set_storage(ns, path, val)
            elif action == 'merge':
                cur = self.get_storage(ns, path)
                if isinstance(cur, dict) and isinstance(val, dict): cur.update(copy.deepcopy(val))
            elif action == 'append':
                arr = self.get_storage(ns, path)
                self.set_storage(ns, path, [val]) if arr is None else arr.append(copy.deepcopy(val))
            elif action == 'prepend':
                arr = self.get_storage(ns, path)
                self.set_storage(ns, path, [val]) if arr is None else arr.insert(0, copy.deepcopy(val))
            elif action == 'insert':
                self.get_storage(ns, path).insert(ins_idx, copy.deepcopy(val))
            return 1
        if dst_kind == 'entity':
            for e in self.select_entities(toks[1], ctx):
                e.nbt['Item']['tag']['BlockEntityTag']['Items'].append({'Slot': -1})
            return 1
        if dst_kind == 'block':
            px, py, pz = self._apply_pos(toks[1], toks[2], toks[3], ctx)
            key = (ctx['dim'], int(math.floor(px)), int(math.floor(py)), int(math.floor(pz)))
            self.block_nbt.setdefault(key, {})['Items'] = copy.deepcopy(self.get_storage(toks[8], toks[9]))
            return 1
        raise NotImplementedError(rest)

    def _get_entity_path(self, e, path):
        if path == 'Item': return copy.deepcopy(e.nbt.get('Item'))
        if path == 'Item.id': return e.nbt.get('Item', {}).get('id')
        if path == 'Item.tag.BlockEntityTag.Items': return copy.deepcopy(e.nbt.get('Item', {}).get('tag', {}).get('BlockEntityTag', {}).get('Items'))
        if path == 'Item.tag.pages': return copy.deepcopy(e.nbt.get('Item', {}).get('tag', {}).get('pages'))
        return None

    def _exec_summon(self, cmd, ctx):
        toks = self._tokenize(cmd)
        x, y, z = self._apply_pos(toks[2], toks[3], toks[4], ctx)
        nbt_s = toks[5] if len(toks) > 5 else '{}'
        mt = re.search(r'Tags:\[([^\]]+)\]', nbt_s)
        mr = re.search(r'Rotation:\[([-\d.]+)f', nbt_s)
        tags = [t.strip().strip('"\'') for t in mt.group(1).split(',')] if mt else []
        self.entities.append(Entity(toks[1], ctx['dim'], x, y, z, yaw=float(mr.group(1)) if mr else 0.0, tags=tags))
        return 1

    def _exec_tp(self, cmd, ctx):
        toks = self._tokenize(cmd)
        nx, ny, nz = self._apply_pos(toks[2], toks[3], toks[4], ctx)
        yaw = (ctx['yaw'] if toks[5] == '~' else float(toks[5])) if len(toks) >= 6 else None
        for e in self.select_entities(toks[1], ctx):
            e.dim, e.x, e.y, e.z = ctx['dim'], nx, ny, nz
            if yaw is not None: e.yaw = yaw
        return 1

    def _exec_locate(self, cmd, ctx):
        expected = {'1.16': 'locate fortress', '1.15': 'locate Fortress', '1.19': 'locate structure fortress'}
        if cmd != expected.get(self.version) or ctx['dim'] != 'the_nether' or not self.forts:
            return 0
        return min(int(math.floor(math.hypot(fx - ctx['x'], fz - ctx['z']))) for fx, fz in self.forts)

    def _exec_clone(self, cmd, ctx):
        toks = cmd.split()
        x1, y1, z1 = self._apply_pos(toks[1], toks[2], toks[3], ctx)
        x2, y2, z2 = self._apply_pos(toks[4], toks[5], toks[6], ctx)
        dx, dy, dz = self._apply_pos(toks[7], toks[8], toks[9], ctx)
        ix1, ix2 = sorted((int(math.floor(x1)), int(math.floor(x2))))
        iy1, iy2 = sorted((int(math.floor(y1)), int(math.floor(y2))))
        iz1, iz2 = sorted((int(math.floor(z1)), int(math.floor(z2))))
        idx_, idy_, idz_ = int(math.floor(dx)), int(math.floor(dy)), int(math.floor(dz))
        vol = (ix2 - ix1 + 1) * (iy2 - iy1 + 1) * (iz2 - iz1 + 1)
        assert vol <= 32768, f'clone volume {vol} > 32768'
        assert self.chunk_loaded(ctx['dim'], ix1, iz1) and self.chunk_loaded(ctx['dim'], ix2, iz2), 'clone from unloaded chunk'
        flt = norm_block(toks[11]) if len(toks) > 11 and toks[10] == 'filtered' else None
        cnt = 0
        for (dim, bx, by, bz), bid in list(self.blocks.items()):
            if dim == ctx['dim'] and ix1 <= bx <= ix2 and iy1 <= by <= iy2 and iz1 <= bz <= iz2:
                if flt is None or bid == flt:
                    nx, ny, nz = idx_ + (bx - ix1), idy_ + (by - iy1), idz_ + (bz - iz1)
                    if self.get_block(dim, nx, ny, nz) != bid:
                        self.set_block(dim, nx, ny, nz, bid, self.block_nbt.get((dim, bx, by, bz)))
                        cnt += 1
        return cnt

    def _exec_fill(self, cmd, ctx):
        toks = cmd.split()
        x1, y1, z1 = self._apply_pos(toks[1], toks[2], toks[3], ctx)
        x2, y2, z2 = self._apply_pos(toks[4], toks[5], toks[6], ctx)
        blk = norm_block(toks[7])
        rep = norm_block(toks[9]) if len(toks) >= 10 and toks[8] == 'replace' else None
        ix1, ix2 = sorted((int(math.floor(x1)), int(math.floor(x2))))
        iy1, iy2 = sorted((int(math.floor(y1)), int(math.floor(y2))))
        iz1, iz2 = sorted((int(math.floor(z1)), int(math.floor(z2))))
        for xx in range(ix1, ix2 + 1):
            for yy in range(iy1, iy2 + 1):
                for zz in range(iz1, iz2 + 1):
                    if rep is None or self.get_block(ctx['dim'], xx, yy, zz) == rep:
                        self.set_block(ctx['dim'], xx, yy, zz, blk)
        return 1

    def _exec_setblock(self, cmd, ctx):
        toks = self._tokenize(cmd)
        x, y, z = self._apply_pos(toks[1], toks[2], toks[3], ctx)
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        blk_raw = toks[4]
        mode = toks[5] if len(toks) > 5 else 'replace'
        blk = blk_raw.split('{', 1)[0]
        if blk == 'air' and mode == 'destroy':
            key = (ctx['dim'], ix, iy, iz)
            old_blk = self.get_block(ctx['dim'], ix, iy, iz)
            old_nbt = self.block_nbt.get(key, {})
            if old_blk == 'minecraft:chest':
                cname = old_nbt.get('CustomName')
                self.entities.append(Entity('item', ctx['dim'], ix + 0.5, iy + 0.5, iz + 0.5,
                                            nbt={'Item': {'id': 'minecraft:chest', 'tag': {'display': {'Name': cname}}}}))
                for it in (old_nbt.get('Items') or []):
                    if it.get('Slot') == -1:
                        continue
                    self.entities.append(Entity('item', ctx['dim'], ix + 0.5, iy + 0.5, iz + 0.5, nbt={'Item': copy.deepcopy(it)}))
            self.set_block(ctx['dim'], ix, iy, iz, 'minecraft:air')
            return 1
        if blk == 'fire':
            if self._is_valid_portal_frame(ctx['dim'], ix, iy, iz):
                for px in (ix, ix + 1):
                    for py in (iy, iy + 1, iy + 2):
                        self.set_block(ctx['dim'], px, py, iz, 'minecraft:nether_portal')
            else:
                self.set_block(ctx['dim'], ix, iy, iz, 'minecraft:fire')
            return 1
        m = re.search(r"CustomName:'([^']+)'", blk_raw) if '{CustomName:' in blk_raw else None
        self.set_block(ctx['dim'], ix, iy, iz, blk, {'CustomName': m.group(1)} if m else {})
        return 1

    def _is_valid_portal_frame(self, dim, ix, iy, iz):
        gb = lambda x, y: self.get_block(dim, x, y, iz)
        return (
            all(gb(px, iy - 1) == 'minecraft:obsidian' and gb(px, iy + 3) == 'minecraft:obsidian' for px in range(ix - 1, ix + 3))
            and all(gb(ix - 1, py) == 'minecraft:obsidian' and gb(ix + 2, py) == 'minecraft:obsidian'
                    and gb(ix, py) == 'minecraft:air' and gb(ix + 1, py) == 'minecraft:air' for py in range(iy, iy + 3))
        )

