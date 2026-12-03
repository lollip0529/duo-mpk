"""End-to-end verification tests for Duos Bastion-Fort (Stables good gap).

Run: python -m unittest test_duos_bastion_fort.py -v
"""
import gzip
import math
import os
import random
import re
import unittest
import zipfile

import duos_bastion_fort as dbf
import duos_blind
from spu_sim import Entity, World, norm_block

MC_1161_JAR = (
    r'C:\Users\User\AppData\Roaming\PrismLauncher\libraries'
    r'\com\mojang\minecraft\1.16.1\minecraft-1.16.1-client.jar'
)


def _rot(pos, deg):
    x, y, z = pos
    if deg == 0:
        return (x, y, z)
    if deg == 90:
        return (-z, y, x)
    if deg == 180:
        return (-x, y, -z)
    if deg == 270:
        return (z, y, -x)
    raise ValueError(deg)


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _load_side_wall_1():
    if os.path.exists(MC_1161_JAR):
        with zipfile.ZipFile(MC_1161_JAR) as zf:
            raw = gzip.decompress(zf.read('data/minecraft/structures/bastion/hoglin_stable/walls/side_wall_1.nbt'))
        _, root = duos_blind.read_nbt(raw)
        pal = [duos_blind.compound_get(p, 'Name')[1] for p in duos_blind.compound_get(root, 'palette')[1][1]]
        return {
            tuple(x[1] for x in duos_blind.compound_get(b, 'pos')[1][1]): pal[duos_blind.compound_get(b, 'state')[1]]
            for b in duos_blind.compound_get(root, 'blocks')[1][1]
        }
    blocks = {(6, 6, 6): 'minecraft:blackstone', (7, 7, 5): 'minecraft:blackstone', (7, 11, 6): 'minecraft:blackstone'}
    for pos in ((0, 0, 15), (15, 0, 15), (12, 1, 7), (7, 4, 8), (7, 11, 4), (8, 11, 5), (8, 11, 6), (0, 23, 0)):
        blocks[pos] = 'minecraft:jigsaw'
    return blocks


SIDE_WALL_1_BLOCKS = _load_side_wall_1()

ROT_NAME_TO_DEG = {
    'NONE': 0,
    'CLOCKWISE_90': 90,
    'CLOCKWISE_180': 180,
    'COUNTERCLOCKWISE_90': 270,
}


class BastionWorld(World):
    """World subclass adding bastion_remnant /locate and structure_block LOAD."""

    def __init__(self, bastions=None, forts=None, **kwargs):
        super().__init__(forts=forts, **kwargs)
        self.bastions = list(bastions or [])
        self.structure_loads = []
        if self.version == '1.19':
            self.set_score('?O', 'pk', 0)

    def place_stables_wall_base(self, bx, bz, bdeg):
        wb = _rot((-16, -1, 16), bdeg)
        origin = (bx + wb[0], 32 + wb[1], bz + wb[2])
        for lp, bid in (
            ((12, 4, 13), 'minecraft:chest'),
            ((12, 12, 3), 'minecraft:blackstone_stairs'),
            ((13, 12, 3), 'minecraft:blackstone_stairs'),
            ((13, 13, 4), 'minecraft:blackstone_stairs'),
            ((14, 14, 5), 'minecraft:blackstone'),
            ((12, 15, 6), 'minecraft:blackstone_stairs'),
        ):
            rp = _rot(lp, bdeg)
            wp = _add(origin, rp)
            self.set_block('the_nether', wp[0], wp[1], wp[2], bid)

    def place_housing_wall_base(self, bx, bz, bdeg):
        wb_rel = _rot((-1, 0, 18), bdeg)
        wb_deg = (bdeg + 90) % 360
        origin = (bx + wb_rel[0], 32 + wb_rel[1], bz + wb_rel[2])
        for lp, bid in (
            ((2, 4, 5), 'minecraft:chest'),
            ((3, 4, 5), 'minecraft:chest'),
            ((14, 13, 5), 'minecraft:blackstone_stairs'),
            ((14, 14, 6), 'minecraft:blackstone_stairs'),
            ((5, 4, 11), 'minecraft:cracked_polished_blackstone_bricks'),
            ((5, 5, 11), 'minecraft:cracked_polished_blackstone_bricks'),
            ((5, 3, 11), 'minecraft:gold_block'),
            ((6, 3, 11), 'minecraft:gold_block'),
            ((6, 3, 12), 'minecraft:gold_block'),
            ((7, 4, 11), 'minecraft:gold_block'),
            ((4, 6, 14), 'minecraft:blackstone'),
            ((4, 6, 15), 'minecraft:blackstone'),
            ((4, 7, 14), 'minecraft:blackstone'),
            ((4, 7, 6), 'minecraft:blackstone'),
            ((4, 8, 6), 'minecraft:blackstone'),
        ):
            wp = _add(origin, _rot(lp, wb_deg))
            self.set_block('the_nether', wp[0], wp[1], wp[2], bid)

    def place_treasure_pieces(self, bx, bz, bdeg):
        sp = _rot((18, 7, 26), bdeg)
        ch = _rot((18, 8, 26), bdeg)
        self.set_block('the_nether', bx + sp[0], 32 + sp[1], bz + sp[2], 'minecraft:spawner')
        self.set_block('the_nether', bx + ch[0], 32 + ch[1], bz + ch[2], 'minecraft:chain')
        tw_rel = _rot((25, 53, -36), bdeg)
        tw_deg = (bdeg + 90) % 360
        origin = (bx + tw_rel[0], 32 + tw_rel[1], bz + tw_rel[2])
        for lp, bid in (
            ((12, 0, 2), 'minecraft:lantern'),
            ((12, 0, 11), 'minecraft:lantern'),
            ((13, 1, 7), 'minecraft:air'),
            ((13, 2, 7), 'minecraft:polished_blackstone_bricks'),
            ((11, 2, 6), 'minecraft:polished_blackstone_bricks'),
            ((12, 3, 5), 'minecraft:polished_blackstone_bricks'),
        ):
            wp = _add(origin, _rot(lp, tw_deg))
            self.set_block('the_nether', wp[0], wp[1], wp[2], bid)

    def place_bridge_pieces(self, bx, bz, bdeg):
        for lp, bid in (
            ((11, 17, 17), 'minecraft:lantern'),
            ((11, 18, 17), 'minecraft:chain'),
            ((10, 22, 20), 'minecraft:lantern'),
            ((9, 48, 4), 'minecraft:chest'),
        ):
            rp = _rot(lp, bdeg)
            self.set_block('the_nether', bx + rp[0], 32 + rp[1], bz + rp[2], bid)
        lr_rel = _rot((2, 24, -16), bdeg)
        origin = (bx + lr_rel[0], 32 + lr_rel[1], bz + lr_rel[2])
        for lp, bid in (
            ((13, 14, 13), 'minecraft:basalt'),
            ((13, 15, 13), 'minecraft:basalt'),
            ((12, 14, 12), 'minecraft:basalt'),
            ((12, 15, 12), 'minecraft:basalt'),
            ((11, 14, 10), 'minecraft:polished_blackstone_bricks'),
            ((11, 15, 10), 'minecraft:polished_blackstone_bricks'),
            ((11, 16, 10), 'minecraft:polished_blackstone_bricks'),
            ((11, 16, 11), 'minecraft:polished_blackstone_bricks'),
        ):
            wp = _add(origin, _rot(lp, bdeg))
            self.set_block('the_nether', wp[0], wp[1], wp[2], bid)

    def place_bridge_platform_spawner(self, sx, sy, sz, front=(1, 0), v18_nbt=False):
        fx, fz = front
        rx, rz = -fz, fx
        dim = 'the_nether'

        def pt(df, dy, ds):
            return (sx + fx * df + rx * ds, sy + dy, sz + fz * df + rz * ds)

        for df in range(-2, 4):
            for ds in range(-2, 3):
                self.set_block(dim, *pt(df, -2, ds), 'minecraft:nether_bricks')
        for df in (4, 5):
            for ds in (-2, 2):
                self.set_block(dim, *pt(df, -2, ds), 'minecraft:nether_bricks')
        for df in range(-2, 3):
            for ds in range(-2, 3):
                self.set_block(dim, *pt(df, -1, ds), 'minecraft:nether_bricks')
        for df in (3, 4, 5):
            for ds in (-2, 2):
                self.set_block(dim, *pt(df, -1, ds), 'minecraft:nether_bricks')
        for ds in range(-3, 4):
            self.set_block(dim, *pt(-3, 0, ds), 'minecraft:nether_bricks')
            self.set_block(dim, *pt(-3, 1, ds), 'minecraft:nether_brick_fence')
        for df in range(-3, 3):
            for ds in (-3, 3):
                self.set_block(dim, *pt(df, 0, ds), 'minecraft:nether_bricks')
                self.set_block(dim, *pt(df, 1, ds), 'minecraft:nether_brick_fence')
        for df in (2, 3):
            for ds in (-2, 2):
                self.set_block(dim, *pt(df, 0, ds), 'minecraft:nether_bricks')
        for ds in (-2, 2):
            self.set_block(dim, *pt(2, 1, ds), 'minecraft:nether_brick_fence')
        for ds in range(-2, 3):
            self.set_block(dim, *pt(-3, 2, ds), 'minecraft:nether_brick_fence')
        for ds in range(-1, 2):
            self.set_block(dim, *pt(-3, 3, ds), 'minecraft:nether_brick_fence')
        self.set_block(dim, sx, sy, sz, 'minecraft:spawner')
        self.block_nbt[(dim, sx, sy, sz)] = (
            {'SpawnData': {'entity': {'id': 'minecraft:blaze'}}}
            if v18_nbt else {'SpawnData': {'id': 'minecraft:blaze'}}
        )

    def fill_bad_gap(self, bx, bz, bdeg):
        sw_deg = (bdeg + 270) % 360
        for rel in ((-18, -1, 47), (-18, -1, 15)):
            orig = _add((bx, 32, bz), _rot(rel, bdeg))
            for lp in ((6, 6, 6), (6, 7, 6), (5, 10, 7), (7, 7, 5)):
                wp = _add(orig, _rot(lp, sw_deg))
                self.set_block('the_nether', wp[0], wp[1], wp[2], 'minecraft:netherrack')

    def _locate_points(self, pts, ctx, off):
        if not pts:
            return 0
        if self.version == '1.19':
            return min(int(math.floor(math.hypot(px + off - ctx['x'], pz + off - ctx['z']))) for px, pz in pts)
        by_reg = {}
        for px, pz in pts:
            by_reg.setdefault(((px >> 4) // 27, (pz >> 4) // 27), []).append((px, pz))
        rx0 = (int(math.floor(ctx['x'])) >> 4) // 27
        rz0 = (int(math.floor(ctx['z'])) >> 4) // 27
        for r in range(16):
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if abs(dx) != r and abs(dz) != r:
                        continue
                    hits = by_reg.get((rx0 + dx, rz0 + dz))
                    if hits:
                        return min(int(math.floor(math.hypot(px + off - ctx['x'], pz + off - ctx['z']))) for px, pz in hits)
        return min(int(math.floor(math.hypot(px + off - ctx['x'], pz + off - ctx['z']))) for px, pz in pts)

    def _exec_locate(self, cmd, ctx):
        if ctx['dim'] != 'the_nether':
            return 0
        fort_cmds = {'1.16': 'locate fortress', '1.15': 'locate Fortress', '1.19': 'locate structure fortress'}
        bast_cmds = {'1.16': 'locate bastion_remnant', '1.15': 'locate Bastion_Remnant', '1.19': 'locate structure bastion_remnant'}
        off = 8 if self.version != '1.19' else 0
        if cmd == fort_cmds.get(self.version):
            return self._locate_points(self.forts, ctx, off)
        if cmd == bast_cmds.get(self.version):
            return self._locate_points(self.bastions, ctx, off)
        return 0

    def _exec_setblock(self, cmd, ctx):
        toks = self._tokenize(cmd)
        x, y, z = self._apply_pos(toks[1], toks[2], toks[3], ctx)
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        blk_raw = toks[4]
        blk = blk_raw.split('{', 1)[0]
        if blk == 'structure_block':
            nbt = {}
            for key in ('mode', 'name', 'rotation'):
                m = re.search(rf'{key}:"([^"]+)"', blk_raw)
                if m:
                    nbt[key] = m.group(1)
            for key in ('posX', 'posY', 'posZ'):
                m = re.search(rf'{key}:(-?\d+)', blk_raw)
                nbt[key] = int(m.group(1)) if m else 0
            nbt['powered'] = 0
            self.set_block(ctx['dim'], ix, iy, iz, 'minecraft:structure_block', nbt)
            return 1
        res = super()._exec_setblock(cmd, ctx)
        if blk == 'redstone_block':
            for dx, dy, dz in ((0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
                skey = (ctx['dim'], ix + dx, iy + dy, iz + dz)
                if self.blocks.get(skey) == 'minecraft:structure_block':
                    snbt = self.block_nbt.get(skey, {})
                    if snbt.get('mode') == 'LOAD' and not snbt.get('powered'):
                        snbt['powered'] = 1
                        self._load_structure(ctx['dim'], skey[1] + snbt['posX'], skey[2] + snbt['posY'], skey[3] + snbt['posZ'], snbt)
        return res

    def _load_structure(self, dim, ox, oy, oz, snbt):
        name = snbt.get('name', '')
        rot_name = snbt.get('rotation', 'NONE')
        deg = ROT_NAME_TO_DEG[rot_name]
        assert name == 'minecraft:bastion/hoglin_stable/walls/side_wall_1', f'unexpected structure {name}'
        self.structure_loads.append((dim, ox, oy, oz, rot_name))
        for lp, bid in SIDE_WALL_1_BLOCKS.items():
            rp = _rot(lp, deg)
            self.set_block(dim, ox + rp[0], oy + rp[1], oz + rp[2], norm_block(bid))


def _expected_side_coords(bx, bz, bdeg):
    sw_deg = (bdeg + 270) % 360
    out = {}
    for side, rel in (('left', (-18, -1, 47)), ('right', (-18, -1, 15))):
        orig = _add((bx, 32, bz), _rot(rel, bdeg))
        spawn_blk = _add(orig, _rot((6, 6, 6), sw_deg))
        edits = {
            _add(orig, _rot(lp, sw_deg)): bid
            for lp, bid in dbf.GOOD_GAP_EDITS
        }
        out[side] = {
            'origin': orig,
            'spawn': (spawn_blk[0] + 0.5, spawn_blk[1] + 1.0, spawn_blk[2] + 0.5),
            'floor': spawn_blk,
            'edits': edits,
            'sw_deg': sw_deg,
        }
    return out


def _expected_housing_coords(bx, bz, bdeg):
    wb_rel = _rot((-1, 0, 18), bdeg)
    wb_deg = (bdeg + 90) % 360
    orig = _add((bx, 32, bz), wb_rel)
    spawn_blk = _add(orig, _rot(dbf.HOUSING_SPAWN_LOCAL, wb_deg))
    edits = {}
    for p1, p2, bid in dbf.HOUSING_EDITS:
        xs = range(min(p1[0], p2[0]), max(p1[0], p2[0]) + 1)
        ys = range(min(p1[1], p2[1]), max(p1[1], p2[1]) + 1)
        zs = range(min(p1[2], p2[2]), max(p1[2], p2[2]) + 1)
        for lx in xs:
            for ly in ys:
                for lz in zs:
                    edits[_add(orig, _rot((lx, ly, lz), wb_deg))] = bid
    return {
        'origin': orig,
        'spawn': (spawn_blk[0] + 0.5, spawn_blk[1] + 1.0, spawn_blk[2] + 0.5),
        'floor': spawn_blk,
        'edits': edits,
    }


def _expected_treasure_coords(bx, bz, bdeg):
    tw_rel = _rot((25, 53, -36), bdeg)
    tw_deg = (bdeg + 90) % 360
    orig = _add((bx, 32, bz), tw_rel)
    spawn_blk = _add(orig, _rot(dbf.TREASURE_SPAWN_LOCAL, tw_deg))
    edits = {
        _add(orig, _rot(lp, tw_deg)): bid
        for lp, bid in dbf.TREASURE_EDITS
    }
    return {
        'origin': orig,
        'spawn': (spawn_blk[0] + 0.5, spawn_blk[1] + 1.0, spawn_blk[2] + 0.5),
        'floor': spawn_blk,
        'edits': edits,
    }


def _expected_bridge_coords(bx, bz, bdeg):
    lr_rel = _rot((2, 24, -16), bdeg)
    orig = _add((bx, 32, bz), lr_rel)
    spawn_blk = _add(orig, _rot(dbf.BRIDGE_SPAWN_LOCAL, bdeg))
    edits = {}
    for p1, p2, bid in dbf.BRIDGE_EDITS:
        xs = range(min(p1[0], p2[0]), max(p1[0], p2[0]) + 1)
        ys = range(min(p1[1], p2[1]), max(p1[1], p2[1]) + 1)
        zs = range(min(p1[2], p2[2]), max(p1[2], p2[2]) + 1)
        for lx in xs:
            for ly in ys:
                for lz in zs:
                    edits[_add(orig, _rot((lx, ly, lz), bdeg))] = bid
    return {
        'origin': orig,
        'spawn': (spawn_blk[0] + 0.5, spawn_blk[1] + 1.0, spawn_blk[2] + 0.5),
        'floor': spawn_blk,
        'edits': edits,
    }


class TestDuosBastionFort(unittest.TestCase):
    def test_command_page_lengths(self):
        cmds = dbf.build_duos_bastion_fort_commands()
        self.assertGreater(len(cmds), 50)
        for cmd in cmds:
            self.assertLessEqual(len(cmd), 256, f'page too long ({len(cmd)}): {cmd}')

    def test_rot180_matches_reference_world_coordinates(self):
        sides = _expected_side_coords(0, 0, 180)
        left_d = sides['left']['floor']
        right_d = sides['right']['floor']
        self.assertEqual((left_d[0], left_d[1] + 96, left_d[2]), (12, 133, -41))
        self.assertEqual((right_d[0], right_d[1] + 96, right_d[2]), (12, 133, -9))

        left_dirt = sorted((p[0], p[1] + 96, p[2]) for p, b in sides['left']['edits'].items() if b == 'minecraft:dirt')
        left_air = sorted((p[0], p[1] + 96, p[2]) for p, b in sides['left']['edits'].items() if b == 'minecraft:air')
        self.assertEqual(left_dirt, [
            (10, 138, -41),
            (11, 137, -42),
            (11, 138, -41),
            (12, 134, -40),
            (13, 135, -40),
        ])
        self.assertEqual(left_air, [
            (12, 138, -40),
            (13, 134, -40),
        ])

    def _run_case(self, bastions, forts, stables_specs=(), housing_specs=(), treasure_specs=(), bridge_specs=(), spawner_specs=None, version='1.16', async_chunks=False, seed=0):
        random.seed(seed)
        w = BastionWorld(bastions=bastions, forts=forts, version=version, async_chunks=async_chunks)
        for bx, bz, bdeg in stables_specs:
            w.place_stables_wall_base(bx, bz, bdeg)
            w.fill_bad_gap(bx, bz, bdeg)
        for bx, bz, bdeg in housing_specs:
            w.place_housing_wall_base(bx, bz, bdeg)
        for bx, bz, bdeg in treasure_specs:
            w.place_treasure_pieces(bx, bz, bdeg)
        for bx, bz, bdeg in bridge_specs:
            w.place_bridge_pieces(bx, bz, bdeg)
        if spawner_specs is None:
            for fx, fz in forts:
                w.place_bridge_platform_spawner(fx + 6, 77, fz + 6, front=(1, 0), v18_nbt=(version == '1.19'))
        else:
            for sp in spawner_specs:
                w.place_bridge_platform_spawner(**sp)
        p_lead = Entity('player', 'overworld', 0.0, 64.0, 0.0, name='LeadHost')
        p_wing = Entity('player', 'overworld', 2.0, 64.0, 0.0, name='WingJoiner')
        w.entities.extend([p_lead, p_wing])
        w.storage['pk']['T'] = ['minecraft:iron_sword']
        w.storage['pk']['I'] = [dbf.build_duos_bastion_fort_commands()]
        w.run_spu()
        return w, p_lead, p_wing

    def test_bridge_rot180_matches_reference_world_coordinates(self):
        info = _expected_bridge_coords(0, 0, 180)
        d = info['floor']
        self.assertEqual((d[0], d[1] + 96, d[2]), (-15, 166, 3))
        dirt = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:dirt')
        gravel = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:gravel')
        air = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:air')
        self.assertEqual(dirt, [(-14, 168, 4)])
        self.assertEqual(gravel, [(-14, 166, 4)])
        self.assertEqual(air, [
            (-15, 167, 3),
            (-15, 168, 3),
            (-14, 167, 4),
            (-13, 166, 6),
            (-13, 167, 6),
            (-13, 168, 5),
            (-13, 168, 6),
        ])

    def test_all_four_bridge_rotations_apply_edits_and_spawn(self):
        cases = [
            (0, 192, 160, 288, 224),
            (90, -240, 192, -160, 272),
            (180, -192, -208, -112, -288),
            (270, 224, -192, 320, -112),
        ]
        for bdeg, bx, bz, fx, fz in cases:
            with self.subTest(bdeg=bdeg, bx=bx, bz=bz):
                w, lead, _ = self._run_case(
                    bastions=[(bx, bz)],
                    forts=[(fx, fz)],
                    bridge_specs=[(bx, bz, bdeg)],
                    seed=40 + bdeg,
                )
                self.assertEqual(lead.dim, 'the_nether')
                self.assertEqual(lead.gamemode, 'survival')
                self.assertEqual(w.structure_loads, [])
                info = _expected_bridge_coords(bx, bz, bdeg)
                self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])
                self.assertEqual(w.get_block('the_nether', *info['floor']), 'minecraft:basalt')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 1, info['floor'][2]), 'minecraft:air')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 2, info['floor'][2]), 'minecraft:air')
                for pos, expected_bid in info['edits'].items():
                    self.assertEqual(w.get_block('the_nether', *pos), expected_bid, f'mismatch at {pos}')
                self.assertEqual([e for e in w.entities if e.alive and e.etype != 'player'], [])
                self.assertEqual(w.forceloaded['the_nether'], set())
                self.assertTrue(any('Bridge' in m for m in w.messages))

    def test_bridge_119_async_chunks(self):
        bx, bz, bdeg = -192, 208, 0
        w, lead, _ = self._run_case(
            bastions=[(bx, bz)],
            forts=[(bx + 176, bz - 64)],
            bridge_specs=[(bx, bz, bdeg)],
            version='1.19',
            async_chunks=True,
        )
        info = _expected_bridge_coords(bx, bz, bdeg)
        self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])

    def test_treasure_rot180_matches_reference_world_coordinates(self):
        info = _expected_treasure_coords(0, 0, 180)
        d = info['floor']
        self.assertEqual((d[0], d[1] + 96, d[2]), (-18, 182, 23))
        dirt = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:dirt')
        air = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:air')
        self.assertEqual(dirt, [
            (-20, 184, 24),
            (-19, 183, 25),
            (-19, 184, 23),
            (-19, 185, 24),
        ])
        self.assertEqual(air, [
            (-18, 183, 23),
            (-18, 184, 23),
        ])

    def test_all_four_treasure_rotations_apply_edits_and_spawn(self):
        cases = [
            (0, 192, 160, 288, 224),
            (90, -240, 192, -160, 272),
            (180, -192, -208, -112, -288),
            (270, 224, -192, 320, -112),
        ]
        for bdeg, bx, bz, fx, fz in cases:
            with self.subTest(bdeg=bdeg, bx=bx, bz=bz):
                w, lead, _ = self._run_case(
                    bastions=[(bx, bz)],
                    forts=[(fx, fz)],
                    treasure_specs=[(bx, bz, bdeg)],
                    seed=30 + bdeg,
                )
                self.assertEqual(lead.dim, 'the_nether')
                self.assertEqual(lead.gamemode, 'survival')
                self.assertEqual(w.structure_loads, [])
                info = _expected_treasure_coords(bx, bz, bdeg)
                self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])
                self.assertEqual(w.get_block('the_nether', *info['floor']), 'minecraft:polished_blackstone_bricks')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 1, info['floor'][2]), 'minecraft:air')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 2, info['floor'][2]), 'minecraft:air')
                for pos, expected_bid in info['edits'].items():
                    self.assertEqual(w.get_block('the_nether', *pos), expected_bid, f'mismatch at {pos}')
                self.assertEqual([e for e in w.entities if e.alive and e.etype != 'player'], [])
                self.assertEqual(w.forceloaded['the_nether'], set())
                self.assertTrue(any('Treasure' in m for m in w.messages))

    def test_treasure_119_async_chunks(self):
        bx, bz, bdeg = 176, -224, 180
        w, lead, _ = self._run_case(
            bastions=[(bx, bz)],
            forts=[(bx + 144, bz + 112)],
            treasure_specs=[(bx, bz, bdeg)],
            version='1.19',
            async_chunks=True,
        )
        info = _expected_treasure_coords(bx, bz, bdeg)
        self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])

    def test_housing_rot180_matches_reference_world_coordinates(self):
        info = _expected_housing_coords(0, 0, 180)
        d = info['floor']
        self.assertEqual((d[0], d[1] + 96, d[2]), (12, 132, -23))
        dirt = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:dirt')
        air = sorted((p[0], p[1] + 96, p[2]) for p, b in info['edits'].items() if b == 'minecraft:air')
        self.assertEqual(dirt, [
            (11, 134, -22),
            (12, 131, -23),
            (12, 132, -22),
            (12, 132, -21),
            (12, 136, -21),
        ])
        self.assertEqual(air, [
            (7, 135, -22),
            (7, 136, -22),
            (11, 132, -22),
            (12, 131, -24),
            (12, 131, -22),
            (12, 131, -21),
            (12, 132, -25),
            (12, 132, -24),
            (12, 133, -24),
            (12, 133, -23),
            (12, 133, -21),
            (12, 134, -22),
            (13, 131, -24),
            (15, 134, -22),
            (15, 135, -22),
            (16, 134, -22),
        ])

    def test_all_four_housing_rotations_apply_edits_and_spawn(self):
        cases = [
            (0, 192, 160, 288, 224),
            (90, -240, 192, -160, 272),
            (180, -192, -208, -112, -288),
            (270, 224, -192, 320, -112),
        ]
        for bdeg, bx, bz, fx, fz in cases:
            with self.subTest(bdeg=bdeg, bx=bx, bz=bz):
                w, lead, _ = self._run_case(
                    bastions=[(bx, bz)],
                    forts=[(fx, fz)],
                    housing_specs=[(bx, bz, bdeg)],
                    seed=20 + bdeg,
                )
                self.assertEqual(lead.dim, 'the_nether')
                self.assertEqual(lead.gamemode, 'survival')
                self.assertEqual(w.structure_loads, [])
                info = _expected_housing_coords(bx, bz, bdeg)
                self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])
                self.assertEqual(w.get_block('the_nether', *info['floor']), 'minecraft:cracked_polished_blackstone_bricks')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 1, info['floor'][2]), 'minecraft:air')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 2, info['floor'][2]), 'minecraft:air')
                for pos, expected_bid in info['edits'].items():
                    self.assertEqual(w.get_block('the_nether', *pos), expected_bid, f'mismatch at {pos}')
                self.assertEqual([e for e in w.entities if e.alive and e.etype != 'player'], [])
                self.assertEqual(w.forceloaded['the_nether'], set())
                self.assertTrue(any('Housing' in m for m in w.messages))

    def test_housing_119_async_chunks(self):
        bx, bz, bdeg = -208, -176, 90
        w, lead, _ = self._run_case(
            bastions=[(bx, bz)],
            forts=[(bx - 160, bz + 96)],
            housing_specs=[(bx, bz, bdeg)],
            version='1.19',
            async_chunks=True,
        )
        info = _expected_housing_coords(bx, bz, bdeg)
        self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])

    def test_all_four_stables_rotations_force_paste_and_spawn(self):
        cases = [
            (0, 192, 160, 288, 224),
            (90, -240, 192, -160, 272),
            (180, -192, -208, -112, -288),
            (270, 224, -192, 320, -112),
        ]
        for bdeg, bx, bz, fx, fz in cases:
            with self.subTest(bdeg=bdeg, bx=bx, bz=bz):
                w, lead, wing = self._run_case(
                    bastions=[(bx, bz)],
                    forts=[(fx, fz)],
                    stables_specs=[(bx, bz, bdeg)],
                    seed=10 + bdeg,
                )
                self.assertEqual(lead.dim, 'the_nether')
                self.assertEqual(lead.gamemode, 'survival')
                self.assertEqual(len(w.structure_loads), 1)
                sides = _expected_side_coords(bx, bz, bdeg)
                matched = None
                for name, info in sides.items():
                    if (lead.x, lead.y, lead.z) == info['spawn']:
                        matched = name
                        break
                self.assertIsNotNone(matched, f'Lead at {(lead.x, lead.y, lead.z)} not on either diamond spawn')
                info = sides[matched]
                self.assertEqual(w.get_block('the_nether', *info['floor']), 'minecraft:blackstone')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 1, info['floor'][2]), 'minecraft:air')
                self.assertEqual(w.get_block('the_nether', info['floor'][0], info['floor'][1] + 2, info['floor'][2]), 'minecraft:air')
                for pos, expected_bid in info['edits'].items():
                    self.assertEqual(w.get_block('the_nether', *pos), expected_bid, f'mismatch at {pos}')
                for (_, x, y, z), bid in w.blocks.items():
                    self.assertNotIn(bid, ('minecraft:jigsaw', 'minecraft:structure_block', 'minecraft:redstone_block'))
                self.assertEqual([e for e in w.entities if e.alive and e.etype != 'player'], [])
                self.assertEqual(w.forceloaded['the_nether'], set())

    def test_spawns_on_both_left_and_right_diamond_blocks(self):
        bx, bz, bdeg = 176, -160, 180
        sides = _expected_side_coords(bx, bz, bdeg)
        seen = set()
        for seed in range(25):
            _, lead, _ = self._run_case(
                bastions=[(bx, bz)],
                forts=[(bx + 160, bz)],
                stables_specs=[(bx, bz, bdeg)],
                seed=seed,
            )
            for name, info in sides.items():
                if (lead.x, lead.y, lead.z) == info['spawn']:
                    seen.add(name)
        self.assertEqual(seen, {'left', 'right'})

    def test_rejects_pair_17_chunks_or_more_and_picks_closer_pair(self):
        w, lead, _ = self._run_case(
            bastions=[(160, 160), (-560, 160)],
            forts=[(432, 160), (-768, 160)],
            stables_specs=[(160, 160, 0), (-560, 160, 90)],
            seed=42,
        )
        sides = _expected_side_coords(-560, 160, 90)
        self.assertIn((lead.x, lead.y, lead.z), {sides['left']['spawn'], sides['right']['spawn']})

    def test_all_pairs_too_far_reports_failure(self):
        w, lead, _ = self._run_case(
            bastions=[(160, 160)],
            forts=[(448, 160)],
            stables_specs=[(160, 160, 0)],
        )
        self.assertEqual(w.structure_loads, [])
        self.assertTrue(any('17 chunks' in m for m in w.messages), f'expected failure msg, got {w.messages}')

    def test_non_stables_bastion_not_modified(self):
        w, lead, _ = self._run_case(
            bastions=[(192, 160)],
            forts=[(320, 160)],
            stables_specs=[],
        )
        self.assertEqual(w.structure_loads, [])
        self.assertEqual(lead.dim, 'the_nether')
        self.assertTrue(any('Other bastion' in m for m in w.messages), f'expected unsupported msg, got {w.messages}')

    def test_119_async_chunk_loading(self):
        bx, bz, bdeg = -208, 224, 270
        w, lead, _ = self._run_case(
            bastions=[(bx, bz)],
            forts=[(bx + 192, bz - 64)],
            stables_specs=[(bx, bz, bdeg)],
            version='1.19',
            async_chunks=True,
            seed=7,
        )
        sides = _expected_side_coords(bx, bz, bdeg)
        self.assertIn((lead.x, lead.y, lead.z), {sides['left']['spawn'], sides['right']['spawn']})

    def test_randomized_nether_region_grids(self):
        rng = random.Random(2026)
        for trial in range(15):
            bastions, forts, stables = [], [], []
            for rx in range(-2, 2):
                for rz in range(-2, 2):
                    cx = rx * 27 + rng.randint(0, 22)
                    cz = rz * 27 + rng.randint(0, 22)
                    if rng.random() < 0.6:
                        bastions.append((cx * 16, cz * 16))
                        stables.append((cx * 16, cz * 16, rng.choice((0, 90, 180, 270))))
                    else:
                        forts.append((cx * 16, cz * 16))
            if not bastions or not forts:
                continue
            valid = {
                (bx, bz): bdeg
                for bx, bz, bdeg in stables
                if min(int(math.floor(math.hypot(fx - bx, fz - bz))) for fx, fz in forts) < 272
            }
            if not valid:
                continue
            with self.subTest(trial=trial):
                w, lead, _ = self._run_case(bastions=bastions, forts=forts, stables_specs=stables, seed=trial)
                all_valid_spawns = set()
                for (bx, bz), bdeg in valid.items():
                    sides = _expected_side_coords(bx, bz, bdeg)
                    all_valid_spawns.add(sides['left']['spawn'])
                    all_valid_spawns.add(sides['right']['spawn'])
                self.assertIn((lead.x, lead.y, lead.z), all_valid_spawns)

    def test_barrel_structure_and_items(self):
        barrel = dbf.build_duos_bastion_fort_barrel()
        self.assertEqual(duos_blind.compound_get(barrel, 'id')[1], 'minecraft:barrel')
        btag = duos_blind.compound_get(barrel, 'tag')
        self.assertEqual(
            duos_blind.compound_get(duos_blind.compound_get(btag, 'display'), 'Name')[1],
            '{"text":"Duos Bastion-Fort"}',
        )
        items = duos_blind.compound_get(duos_blind.compound_get(btag, 'BlockEntityTag'), 'Items')[1][1]
        self.assertEqual(len(items), 8)
        names = [
            duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(it, 'tag'), 'display'), 'Name')[1]
            for it in items[:4]
        ]
        self.assertEqual(names, ['{"text":"Lead"}', '{"text":"Lead"}', '{"text":"Wing"}', '{"text":"Wing"}'])

        def _slot_map(container):
            sub = duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(container, 'tag'), 'BlockEntityTag'), 'Items')[1][1]
            return [
                (duos_blind.compound_get(s, 'Slot')[1], duos_blind.compound_get(s, 'id')[1], duos_blind.compound_get(s, 'Count')[1])
                for s in sub
            ]

        self.assertEqual(_slot_map(items[0]), [
            (0, 'minecraft:iron_axe', 1),
            (1, 'minecraft:iron_pickaxe', 1),
            (2, 'minecraft:iron_shovel', 1),
            (3, 'minecraft:oak_boat', 1),
            (4, 'minecraft:soul_sand', 64),
            (5, 'minecraft:gravel', 64),
            (6, 'minecraft:splash_potion', 1),
            (7, 'minecraft:ender_pearl', 16),
            (8, 'minecraft:cooked_salmon', 5),
            (9, 'minecraft:flint_and_steel', 1),
        ])
        self.assertEqual(_slot_map(items[1]), [
            (0, 'minecraft:obsidian', 22),
            (1, 'minecraft:ender_pearl', 8),
            (2, 'minecraft:cooked_cod', 2),
            (3, 'minecraft:splash_potion', 1),
            (4, 'minecraft:potion', 1),
            (5, 'minecraft:string', 64),
            (6, 'minecraft:crafting_table', 1),
            (7, 'minecraft:stick', 2),
            (8, 'minecraft:oak_planks', 18),
            (9, 'minecraft:lava_bucket', 1),
            (10, 'minecraft:nether_bricks', 64),
            (11, 'minecraft:crying_obsidian', 24),
            (12, 'minecraft:glowstone_dust', 48),
        ])
        self.assertEqual(_slot_map(items[2]), [
            (0, 'minecraft:stone_axe', 1),
            (1, 'minecraft:stone_pickaxe', 1),
            (2, 'minecraft:stone_shovel', 1),
            (3, 'minecraft:oak_boat', 1),
            (4, 'minecraft:netherrack', 12),
            (5, 'minecraft:lava_bucket', 1),
        ])
        self.assertEqual(_slot_map(items[3]), [
            (0, 'minecraft:blaze_rod', 4),
            (1, 'minecraft:oak_planks', 38),
            (2, 'minecraft:cooked_porkchop', 3),
            (3, 'minecraft:cooked_mutton', 2),
            (4, 'minecraft:cooked_beef', 3),
            (5, 'minecraft:nether_bricks', 37),
            (6, 'minecraft:gravel', 4),
        ])

    def test_gear_book_applies_post_bastion_only_to_lead_and_shield_to_wing(self):
        cmds = dbf.build_duos_bastion_fort_gear_commands()
        for c in cmds:
            self.assertLessEqual(len(c), 256, f'gear page too long ({len(c)}): {c}')
        self.assertTrue(any('effect give @a[tag=DL' in c and 'fire_resistance' in c for c in cmds))
        self.assertFalse(any('effect give @a ' in c for c in cmds))
        self.assertTrue(any('effect clear @a[tag=DW] fire_resistance' in c for c in cmds))
        self.assertTrue(any('replaceitem entity @a[tag=DW] weapon.offhand shield' in c for c in cmds))
        self.assertTrue(any('item replace entity @a[tag=DW] weapon.offhand with shield' in c for c in cmds))

    def test_wing_blaze_spawner_mined_and_spawn_all_four_orientations(self):
        for front in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            with self.subTest(front=front):
                bx, bz = 192, 160
                fx, fz = 304, 224
                sx, sy, sz = fx + 8, 77, fz + 8
                w, lead, wing = self._run_case(
                    bastions=[(bx, bz)],
                    forts=[(fx, fz)],
                    housing_specs=[(bx, bz, 0)],
                    spawner_specs=[{'sx': sx, 'sy': sy, 'sz': sz, 'front': front}],
                )
                dfx, dfz = front
                rx, rz = -dfz, dfx
                pt = lambda df, dy, ds: (sx + dfx * df + rx * ds, sy + dy, sz + dfz * df + rz * ds)

                self.assertEqual(w.get_block('the_nether', sx, sy, sz), 'minecraft:spawner')
                self.assertEqual(w.get_block('the_nether', sx, sy - 1, sz), 'minecraft:nether_bricks')
                for df in range(-2, 5):
                    for ds in range(-2, 3):
                        if (df, ds) == (0, 0):
                            continue
                        self.assertEqual(w.get_block('the_nether', *pt(df, -1, ds)), 'minecraft:air', f'not mined at {(df, -1, ds)}')
                for ds in (-2, 2):
                    self.assertEqual(w.get_block('the_nether', *pt(5, -1, ds)), 'minecraft:nether_bricks')
                for df in (2, 3):
                    for ds in (-2, 2):
                        self.assertEqual(w.get_block('the_nether', *pt(df, 0, ds)), 'minecraft:air')
                self.assertEqual(w.get_block('the_nether', *pt(-3, 0, 0)), 'minecraft:nether_bricks')
                self.assertEqual(w.get_block('the_nether', *pt(-3, 1, 0)), 'minecraft:nether_brick_fence')
                self.assertEqual(w.get_block('the_nether', *pt(3, -2, 0)), 'minecraft:nether_bricks')

                wx, wy, wz = pt(3, -1, 0)
                self.assertEqual(wing.dim, 'the_nether')
                self.assertEqual((wing.x, wing.y, wing.z), (wx + 0.5, float(wy), wz + 0.5))
                self.assertEqual(wing.gamemode, 'survival')

                h_info = _expected_housing_coords(bx, bz, 0)
                self.assertEqual((lead.x, lead.y, lead.z), h_info['spawn'])

    def test_skips_fortress_without_valid_blaze_spawner(self):
        w, lead, wing = self._run_case(
            bastions=[(160, 160), (-560, 160)],
            forts=[(288, 160), (-720, 160)],
            stables_specs=[(160, 160, 0), (-560, 160, 90)],
            spawner_specs=[{'sx': -712, 'sy': 74, 'sz': 168, 'front': (0, -1)}],
            seed=11,
        )
        sides = _expected_side_coords(-560, 160, 90)
        self.assertIn((lead.x, lead.y, lead.z), {sides['left']['spawn'], sides['right']['spawn']})
        self.assertEqual((wing.x, wing.y, wing.z), (-711.5, 73.0, 165.5))

    def test_116_nw_bias_finds_south_fortress_pair(self):
        w, lead, wing = self._run_case(
            bastions=[(320, -96), (-608, -656)],
            forts=[(224, 16), (-304, -832)],
            treasure_specs=[(320, -96, 0), (-608, -656, 0)],
            spawner_specs=[
                {'sx': 230, 'sy': 74, 'sz': 22, 'front': (1, 0)},
                {'sx': -298, 'sy': 74, 'sz': -826, 'front': (1, 0)},
            ],
            seed=11,
        )
        info = _expected_treasure_coords(320, -96, 0)
        self.assertEqual((lead.x, lead.y, lead.z), info['spawn'])
        self.assertEqual((wing.x, wing.y, wing.z), (233.5, 73.0, 22.5))
        self.assertTrue(any('Treasure' in m for m in w.messages))


if __name__ == '__main__':
    unittest.main()
