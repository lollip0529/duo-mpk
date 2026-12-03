"""End-to-end verification tests for MPK + Duos Blind.

Run: python -m unittest test_duos_blind.py -v
"""
import contextlib
import io
import math
import os
import random
import unittest

import duos_blind
import mpk
from spu_sim import Entity, World, parse_snbt_list

def _load_spu_programs(w):
    w.storage['pg']['~']['G'] = parse_snbt_list(mpk.GIVE_ITEMS_PROGRAM)
    w.storage['pg']['~']['Z'] = parse_snbt_list(mpk.UTIL_PROGRAMS)


class TestDuosBlind(unittest.TestCase):
    def test_command_block_length_and_pages(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mpk.give_mpk()
        give_cmd = buf.getvalue().strip()
        self.assertLessEqual(len(give_cmd), 32500)
        self.assertLessEqual(len(mpk.build_mpk_phase0_command()), 32500)

        for cmd in duos_blind.build_duos_blind_commands():
            self.assertLessEqual(len(cmd), 256, f'page too long ({len(cmd)}): {cmd}')
        for cmd in duos_blind.build_duos_post_bastion_commands():
            self.assertLessEqual(len(cmd), 256)

    def test_hotbar_nbt_contents_and_roundtrip(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hotbar.nbt')
        with open(path, 'rb') as f:
            raw = f.read()
        root_name, root = duos_blind.read_nbt(raw)
        self.assertEqual(duos_blind.write_nbt(root_name, root), raw)

        hb0 = duos_blind.compound_get(root, '0')[1][1]
        # Existing slots preserved
        self.assertEqual(duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(hb0[0], 'tag'), 'display'), 'Name')[1], '{"text":"Nether Enter"}')
        self.assertEqual(duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(hb0[5], 'tag'), 'display'), 'Name')[1], '{"text":"End Enter"}')
        self.assertEqual(duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(hb0[7], 'tag'), 'display'), 'Name')[1], '{"text":"Extras"}')

        # Slot 6 is Duos Blind barrel
        barrel = hb0[6]
        self.assertEqual(duos_blind.compound_get(barrel, 'id')[1], 'minecraft:barrel')
        btag = duos_blind.compound_get(barrel, 'tag')
        self.assertEqual(duos_blind.compound_get(duos_blind.compound_get(btag, 'display'), 'Name')[1], '{"text":"Duos Blind"}')
        items = duos_blind.compound_get(duos_blind.compound_get(btag, 'BlockEntityTag'), 'Items')[1][1]
        self.assertEqual(len(items), 8)
        names = [
            duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(it, 'tag'), 'display'), 'Name')[1]
            for it in items[:4]
        ]
        self.assertEqual(names, ['{"text":"doogile"}', '{"text":"doogile"}', '{"text":"bbiddd"}', '{"text":"bbiddd"}'])

        # Slot 8 command block matches mpk.py
        mpk_cmd = duos_blind.compound_get(duos_blind.compound_get(duos_blind.compound_get(hb0[8], 'tag'), 'BlockEntityTag'), 'Command')[1]
        self.assertEqual(mpk_cmd, mpk.build_mpk_phase0_command())

    def test_per_player_inventory_routing_both_name_formats(self):
        w = World()
        _load_spu_programs(w)
        w.add_forceload('overworld', 0, 0)
        # Both players standing on the EXACT same block (stress-tests spectator isolation!)
        p_doog = Entity('player', 'overworld', 2.0, 64.0, 2.0, name='doogile')
        p_bbid = Entity('player', 'overworld', 2.0, 64.0, 2.0, name='bbiddd')
        p_doog.inventory = [{'id': 'minecraft:dirt', 'Count': 1}]
        p_bbid.inventory = [{'id': 'minecraft:stone', 'Count': 1}]
        w.entities.extend([p_doog, p_bbid])

        # Test display.Name for doogile and BlockEntityTag.CustomName (CTRL+pick-block) for bbiddd
        barrel_items = [
            {
                'Slot': 0, 'id': 'minecraft:chest', 'Count': 1,
                'tag': {
                    'display': {'Name': '{"text":"doogile"}'},
                    'BlockEntityTag': {'Items': [{'Slot': 0, 'id': 'minecraft:iron_axe', 'Count': 1}]},
                },
            },
            {
                'Slot': 1, 'id': 'minecraft:white_shulker_box', 'Count': 1,
                'tag': {
                    'BlockEntityTag': {
                        'CustomName': '{"text":"doogile"}',
                        'Items': [
                            {'Slot': 0, 'id': 'minecraft:obsidian', 'Count': 22},
                            {'Slot': 1, 'id': 'minecraft:soul_sand', 'Count': 64},
                        ],
                    },
                },
            },
            {
                'Slot': 2, 'id': 'minecraft:chest', 'Count': 1,
                'tag': {
                    'BlockEntityTag': {
                        'CustomName': '{"text":"bbiddd"}',
                        'Items': [{'Slot': 0, 'id': 'minecraft:ender_pearl', 'Count': 16}],
                    },
                },
            },
            {
                'Slot': 3, 'id': 'minecraft:white_shulker_box', 'Count': 1,
                'tag': {
                    'display': {'Name': '{"text":"bbiddd"}'},
                    'BlockEntityTag': {
                        'Items': [
                            {'Slot': 0, 'id': 'minecraft:blaze_rod', 'Count': 7},
                            {'Slot': 1, 'id': 'minecraft:crossbow', 'Count': 1},
                        ],
                    },
                },
            },
            {'Slot': 4, 'id': 'minecraft:iron_sword', 'Count': 1},
        ]
        w.entities.append(Entity('item', 'overworld', 5.0, 64.0, 2.0, nbt={
            'Item': {'id': 'minecraft:barrel', 'Count': 1, 'tag': {'BlockEntityTag': {'Items': barrel_items}}}
        }))

        # Run MAIN_PROGRAM from barrel unpacking through item delivery + gamemode
        main_seqs = parse_snbt_list(mpk.MAIN_PROGRAM)
        # Skip bootstrap/version-detect lines that reference C/V/tuff/mud
        seq0 = [c for c in main_seqs[0] if not any(c.startswith(p) for p in ('data modify storage pg', 'execute at @e[tag=V]', 'execute at @e[tag=C]', 'kill @e[tag=C]', 'execute store success score ?'))]
        # Only run up through gamemode (before AUTO/cleanup)
        w.storage['pk']['I'] = [seq0] + main_seqs[1:5] + [main_seqs[12]]
        w.run_spu()

        doog_ids = [it['id'] for it in p_doog.inventory]
        bbid_ids = [it['id'] for it in p_bbid.inventory]
        self.assertEqual(doog_ids[0], 'minecraft:iron_axe')
        self.assertEqual(set(doog_ids), {'minecraft:iron_axe', 'minecraft:obsidian', 'minecraft:soul_sand'})
        self.assertEqual(bbid_ids[0], 'minecraft:ender_pearl')
        self.assertEqual(set(bbid_ids), {'minecraft:ender_pearl', 'minecraft:blaze_rod', 'minecraft:crossbow'})
        self.assertEqual(p_doog.gamemode, 'survival')
        self.assertEqual(p_bbid.gamemode, 'survival')

    def test_solo_preset_inventory_unchanged(self):
        w = World()
        _load_spu_programs(w)
        w.add_forceload('overworld', 0, 0)
        p = Entity('player', 'overworld', 2.0, 64.0, 2.0, name='SoloPlayer')
        p.inventory = [{'id': 'minecraft:dirt', 'Count': 1}]
        w.entities.append(p)
        barrel_items = [
            {
                'Slot': 0, 'id': 'minecraft:chest', 'Count': 1,
                'tag': {'BlockEntityTag': {'Items': [{'Slot': 0, 'id': 'minecraft:iron_pickaxe', 'Count': 1}]}},
            },
            {
                'Slot': 1, 'id': 'minecraft:white_shulker_box', 'Count': 1,
                'tag': {'BlockEntityTag': {'Items': [
                    {'Slot': 0, 'id': 'minecraft:gravel', 'Count': 64},
                    {'Slot': 1, 'id': 'minecraft:string', 'Count': 32},
                ]}},
            },
            {'Slot': 2, 'id': 'minecraft:iron_sword', 'Count': 1},
        ]
        w.entities.append(Entity('item', 'overworld', 5.0, 64.0, 2.0, nbt={
            'Item': {'id': 'minecraft:barrel', 'Count': 1, 'tag': {'BlockEntityTag': {'Items': barrel_items}}}
        }))
        main_seqs = parse_snbt_list(mpk.MAIN_PROGRAM)
        seq0 = [c for c in main_seqs[0] if not any(c.startswith(p) for p in ('data modify storage pg', 'execute at @e[tag=V]', 'execute at @e[tag=C]', 'kill @e[tag=C]', 'execute store success score ?'))]
        w.storage['pk']['I'] = [seq0] + main_seqs[1:5] + [main_seqs[12]]
        w.run_spu()
        ids = [it['id'] for it in p.inventory]
        self.assertEqual(ids[0], 'minecraft:iron_pickaxe')
        self.assertEqual(set(ids), {'minecraft:iron_pickaxe', 'minecraft:gravel', 'minecraft:string'})
        self.assertEqual(p.gamemode, 'survival')

    def _run_duos_blind(self, forts, spawners, players=('doogile', 'bbiddd'), version='1.16',
                        async_chunks=False, lava_ocean=False, overworld_surface_y=70,
                        overworld_ocean=False, cave_exit_y=None):
        w = World(forts=forts, spawners=spawners, version=version, async_chunks=async_chunks,
                  lava_ocean=lava_ocean, overworld_surface_y=overworld_surface_y,
                  overworld_ocean=overworld_ocean, cave_exit_y=cave_exit_y)
        _load_spu_programs(w)
        w.storage['pk']['T'] = ['minecraft:iron_sword']
        p_map = {}
        for nm in players:
            p = Entity('player', 'overworld', 0.0, 64.0, 0.0, name=nm)
            w.entities.append(p)
            p_map[nm] = p
        w.storage['pk']['I'] = [duos_blind.build_duos_blind_commands()]
        w.run_spu()
        return w, p_map

    def _assert_portal_and_players(self, w, p_map, spawner_xyz):
        sx, sy, sz = spawner_xyz
        # Blaze spawner itself must be untouched
        self.assertEqual(w.get_block('the_nether', sx, sy, sz), 'minecraft:spawner')
        # Portal blocks must exist near spawner
        portal_blocks = [(x, y, z) for (d, x, y, z), b in w.blocks.items() if d == 'the_nether' and b == 'minecraft:nether_portal']
        self.assertEqual(len(portal_blocks), 6, 'expected 2x3 lit nether portal')
        # No cloned spawner residue above roof
        roof_spawners = [(x, y, z) for (d, x, y, z), b in w.blocks.items() if d == 'the_nether' and b == 'minecraft:spawner' and y >= 128]
        self.assertEqual(roof_spawners, [])
        # Forceloads cleaned up
        self.assertEqual(w.forceloaded['the_nether'], set())
        # No leftover armor stands
        leftover = [e for e in w.entities if e.alive and e.etype == 'armor_stand']
        self.assertEqual(leftover, [])

        px = min(x for x, _, _ in portal_blocks)
        py = min(y for _, y, _ in portal_blocks)
        pz = portal_blocks[0][2]
        self.assertLessEqual(math.hypot(px - sx, pz - sz), 12.0)

        if 'bbiddd' in p_map:
            pb = p_map['bbiddd']
            self.assertEqual(pb.dim, 'overworld')
            self.assertAlmostEqual(pb.x, (px + 0.5) * 8, delta=48)
            self.assertAlmostEqual(pb.z, (pz + 0.5) * 8, delta=48)
            self.assertEqual(pb.gamemode, 'survival')

        if 'doogile' in p_map:
            pd = p_map['doogile']
            self.assertEqual(pd.dim, 'the_nether')
            self.assertAlmostEqual(pd.x, px + 0.5, delta=0.1)
            self.assertAlmostEqual(pd.y, py, delta=0.1)
            self.assertAlmostEqual(pd.z, pz + 1.5, delta=0.1)
            # Standing on solid block, air at feet & head, clear of portal
            self.assertNotIn(w.get_block('the_nether', pd.x, pd.y - 1, pd.z), ('minecraft:air', 'minecraft:lava'))
            self.assertEqual(w.get_block('the_nether', pd.x, pd.y, pd.z), 'minecraft:air')
            self.assertEqual(w.get_block('the_nether', pd.x, pd.y + 1, pd.z), 'minecraft:air')
            self.assertEqual(pd.gamemode, 'survival')

    def test_prefers_ring1_over_closer_non_ring1(self):
        # Fortress A at (48, 48) [r=68, NOT ring 1], Fortress B at (192, -160) [r=250, ring 1!]
        forts = [(48, 48), (192, -160)]
        spawners = [
            {'x': 60, 'y': 66, 'z': 55, 'mob': 'minecraft:blaze'},
            {'x': 225, 'y': 72, 'z': -130, 'mob': 'minecraft:blaze'},
        ]
        w, p_map = self._run_duos_blind(forts, spawners)
        self._assert_portal_and_players(w, p_map, (225, 72, -130))

    def test_skips_zero_spawner_and_magma_spawner_and_buried_spawner(self):
        # Ring-1 fortress 1 has magma cube spawner + buried blaze spawner (both invalid!)
        # Ring-1 fortress 2 has valid blaze spawner (in negative coords, high Y=98)
        forts = [(208, 144), (-224, -128)]
        spawners = [
            {'x': 210, 'y': 64, 'z': 150, 'mob': 'minecraft:magma_cube'},
            {'x': 240, 'y': 68, 'z': 180, 'mob': 'minecraft:blaze', 'buried': True},
            {'x': -175, 'y': 98, 'z': -85, 'mob': 'minecraft:blaze'},
        ]
        w, p_map = self._run_duos_blind(forts, spawners)
        self._assert_portal_and_players(w, p_map, (-175, 98, -85))

    def test_outer_fallback_when_no_ring1_fortress(self):
        forts = [(480, 128), (-512, -320)]
        spawners = [{'x': 515, 'y': 62, 'z': 155, 'mob': 'minecraft:blaze'}]
        w, p_map = self._run_duos_blind(forts, spawners)
        self._assert_portal_and_players(w, p_map, (515, 62, 155))

    def test_lava_ocean_safety_platform(self):
        forts = [(-176, 176)]
        spawners = [{'x': -165, 'y': 58, 'z': 190, 'mob': 'minecraft:blaze', 'walkway_dir': None}]
        w, p_map = self._run_duos_blind(forts, spawners, lava_ocean=True)
        self._assert_portal_and_players(w, p_map, (-165, 58, 190))

    def test_async_chunks_and_119_nbt_and_locate(self):
        forts = [(160, -192)]
        spawners = [{'x': 198, 'y': 75, 'z': -170, 'mob': 'minecraft:blaze', 'v18_nbt': True}]
        w, p_map = self._run_duos_blind(forts, spawners, version='1.19', async_chunks=True)
        self._assert_portal_and_players(w, p_map, (198, 75, -170))

    def test_single_player_online_variants_never_hang(self):
        forts = [(208, 128)]
        spawners = [{'x': 220, 'y': 65, 'z': 140, 'mob': 'minecraft:blaze'}]
        for players in (('bbiddd',), ('doogile',), ('other',)):
            w, p_map = self._run_duos_blind(forts, spawners, players=players)
            self._assert_portal_and_players(w, p_map, (220, 65, 140))

    def test_end_to_end_from_hotbar_nbt_barrel(self):
        def nbt_to_py(node):
            t, v = node
            if t == duos_blind.TAG_COMPOUND:
                return {k: nbt_to_py(val) for k, val in v}
            if t == duos_blind.TAG_LIST:
                return [nbt_to_py(x) for x in v[1]]
            return v

        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hotbar.nbt')
        with open(path, 'rb') as f:
            _, root = duos_blind.read_nbt(f.read())
        hb0 = duos_blind.compound_get(root, '0')[1][1]
        barrel_py = nbt_to_py(hb0[6])

        w = World(
            forts=[(-208, 176), (32, -32)],
            spawners=[
                {'x': 40, 'y': 64, 'z': -20, 'mob': 'minecraft:blaze'},
                {'x': -185, 'y': 70, 'z': 205, 'mob': 'minecraft:blaze'},
            ],
        )
        _load_spu_programs(w)
        w.add_forceload('overworld', 0, 0)
        p_doog = Entity('player', 'overworld', 1.0, 64.0, 1.0, name='doogile')
        p_bbid = Entity('player', 'overworld', 1.0, 64.0, 1.0, name='bbiddd')
        w.entities.extend([p_doog, p_bbid])
        w.entities.append(Entity('item', 'overworld', 5.0, 64.0, 1.0, nbt={'Item': barrel_py}))

        main_seqs = parse_snbt_list(mpk.MAIN_PROGRAM)
        seq0 = [c for c in main_seqs[0] if not any(c.startswith(p) for p in ('data modify storage pg', 'execute at @e[tag=V]', 'execute at @e[tag=C]', 'kill @e[tag=C]', 'execute store success score ?'))]
        # Run unpack -> per-player items -> gamemode -> AUTO books -> cleanup
        w.storage['pk']['I'] = [seq0] + main_seqs[1:5] + [main_seqs[12], main_seqs[13], main_seqs[14]]
        w.run_spu()

        def total_count(inv, item_id):
            return sum(it['Count'] for it in inv if it['id'] == item_id)

        self.assertEqual(total_count(p_doog.inventory, 'minecraft:blaze_rod'), 6)
        self.assertEqual(total_count(p_doog.inventory, 'minecraft:ender_pearl'), 20)
        self.assertEqual(total_count(p_bbid.inventory, 'minecraft:blaze_rod'), 1)
        bbid_ids = {it['id'] for it in p_bbid.inventory}
        for req in ('minecraft:stone_axe', 'minecraft:stone_pickaxe', 'minecraft:stone_shovel',
                    'minecraft:shield', 'minecraft:gravel', 'minecraft:soul_sand', 'minecraft:cooked_salmon'):
            self.assertIn(req, bbid_ids)
        self._assert_portal_and_players(w, {'doogile': p_doog, 'bbiddd': p_bbid}, (-185, 70, 205))

    def test_forces_overworld_surface_from_cave_exit(self):
        forts = [(208, 128)]
        spawners = [{'x': 220, 'y': 65, 'z': 140, 'mob': 'minecraft:blaze'}]
        w, p_map = self._run_duos_blind(forts, spawners, overworld_surface_y=70, cave_exit_y=25)
        self._assert_portal_and_players(w, p_map, (220, 65, 140))
        pb = p_map['bbiddd']
        self.assertEqual(pb.y, 70.0)
        self.assertNotIn(w.get_block('overworld', pb.x, pb.y - 1, pb.z), ('minecraft:air', 'minecraft:water', 'minecraft:lava'))
        self.assertEqual(w.get_block('overworld', pb.x, pb.y, pb.z), 'minecraft:air')
        ow_portals = [(x, y, z) for (d, x, y, z), b in w.blocks.items() if d == 'overworld' and b == 'minecraft:nether_portal']
        self.assertEqual(len(ow_portals), 6)
        self.assertTrue(all(y >= 70 for _, y, _ in ow_portals))

    def test_forces_overworld_surface_over_ocean(self):
        forts = [(208, 128)]
        spawners = [{'x': 220, 'y': 65, 'z': 140, 'mob': 'minecraft:blaze'}]
        w, p_map = self._run_duos_blind(forts, spawners, overworld_ocean=True, cave_exit_y=30)
        self._assert_portal_and_players(w, p_map, (220, 65, 140))
        pb = p_map['bbiddd']
        self.assertEqual(pb.y, 73.0)
        self.assertNotIn(w.get_block('overworld', pb.x, pb.y - 1, pb.z), ('minecraft:air', 'minecraft:water', 'minecraft:lava'))
        ow_portals = [(x, y, z) for (d, x, y, z), b in w.blocks.items() if d == 'overworld' and b == 'minecraft:nether_portal']
        self.assertEqual(len(ow_portals), 6)
        self.assertTrue(all(y >= 73 for _, y, _ in ow_portals))

    def test_randomized_seeds_ring1_preference(self):
        rng = random.Random(2026)
        for seed_i in range(25):
            forts = []
            for rx in range(-2, 2):
                for rz in range(-2, 2):
                    if rng.random() < 0.45:
                        forts.append(((rx * 27 + rng.randint(0, 22)) * 16, (rz * 27 + rng.randint(0, 22)) * 16))
            if not forts:
                forts = [(208, 160)]
            spawners = []
            for fx, fz in forts:
                sx = fx + rng.randint(-60, 60)
                sy = rng.randint(52, 88)
                sz = fz + rng.randint(-60, 60)
                spawners.append({'x': sx, 'y': sy, 'z': sz, 'mob': 'minecraft:blaze'})
            w, p_map = self._run_duos_blind(forts, spawners)
            portal_blocks = [(x, y, z) for (d, x, y, z), b in w.blocks.items() if d == 'the_nether' and b == 'minecraft:nether_portal']
            self.assertEqual(len(portal_blocks), 6, f'seed {seed_i}: no portal built')
            px, pz = portal_blocks[0][0], portal_blocks[0][2]
            matched = min(spawners, key=lambda s: math.hypot(s['x'] - px, s['z'] - pz))
            self._assert_portal_and_players(w, p_map, (matched['x'], matched['y'], matched['z']))
            # If any fortress was cleanly inside first ring, verify matched spawner came from a first-ring fortress
            ring1_forts = [(fx, fz) for fx, fz in forts if 160**2 <= fx*fx + fz*fz <= 352**2]
            if ring1_forts:
                chosen_fort = min(forts, key=lambda f: math.hypot(f[0] - matched['x'], f[1] - matched['z']))
                r2 = chosen_fort[0]**2 + chosen_fort[1]**2
                self.assertTrue(25600 <= r2 <= 123904, f'seed {seed_i}: picked non-ring1 {chosen_fort} when ring1 {ring1_forts} existed')


if __name__ == '__main__':
    unittest.main()
