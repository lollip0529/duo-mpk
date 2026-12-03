"""Build the Duos Bastion-Fort preset barrel and AUTO command script."""
import math

import duos_blind as db
import mpk


def _build_probe_rings():
    by_radius = {}
    for rx in range(-3, 3):
        for rz in range(-3, 3):
            cx, cz = 432 * rx + 216, 432 * rz + 216
            radius = int(round(math.hypot(cx, cz)))
            yaw = round(math.degrees(math.atan2(-cx, cz)), 2)
            by_radius.setdefault(radius, []).append(yaw)
    return tuple((r, tuple(yaws)) for r, yaws in sorted(by_radius.items()))


PROBE_RINGS = _build_probe_rings()


GOOD_GAP_EDITS = (
    ((5, 10, 7), "minecraft:dirt"),
    ((6, 11, 7), "minecraft:dirt"),
    ((6, 11, 8), "minecraft:dirt"),
    ((7, 7, 6), "minecraft:dirt"),
    ((7, 8, 5), "minecraft:dirt"),
    ((7, 7, 5), "minecraft:air"),
    ((7, 11, 6), "minecraft:air"),
)

SPAWN_LOCAL = (6, 6, 6)

WALL_BASE_FINGERPRINT = (
    ((12, 4, 13), "chest"),
    ((12, 12, 3), "blackstone_stairs"),
    ((13, 12, 3), "blackstone_stairs"),
    ((13, 13, 4), "blackstone_stairs"),
)

STABLES_ROTATIONS = (
    (0, 270, "COUNTERCLOCKWISE_90", (-16, -1, 16), (-18, -1, 47), (-18, -1, 15), (0, 0, -15, 15, 23, 0), -90),
    (90, 0, "NONE", (-16, -1, -16), (-47, -1, -18), (-15, -1, -18), (0, 0, 0, 15, 23, 15), 0),
    (180, 90, "CLOCKWISE_90", (16, -1, -16), (18, -1, -47), (18, -1, -15), (-15, 0, 0, 0, 23, 15), 90),
    (270, 180, "CLOCKWISE_180", (16, -1, 16), (47, -1, 18), (15, -1, 18), (-15, 0, -15, 0, 23, 0), 180),
)

HOUSING_SPAWN_LOCAL = (5, 4, 11)

HOUSING_EDITS = (
    ((5, 3, 11), (5, 3, 11), "minecraft:dirt"),
    ((3, 4, 11), (4, 4, 11), "minecraft:dirt"),
    ((4, 6, 10), (4, 6, 10), "minecraft:dirt"),
    ((3, 8, 11), (3, 8, 11), "minecraft:dirt"),
    ((3, 3, 11), (4, 3, 11), "minecraft:air"),
    ((3, 5, 11), (3, 5, 11), "minecraft:air"),
    ((4, 4, 10), (4, 4, 10), "minecraft:air"),
    ((4, 6, 11), (4, 6, 11), "minecraft:air"),
    ((5, 5, 11), (5, 5, 11), "minecraft:air"),
    ((6, 3, 11), (6, 5, 11), "minecraft:air"),
    ((6, 3, 12), (6, 3, 12), "minecraft:air"),
    ((7, 4, 11), (7, 4, 11), "minecraft:air"),
    ((4, 6, 14), (4, 6, 15), "minecraft:air"),
    ((4, 7, 14), (4, 7, 14), "minecraft:air"),
    ((4, 7, 6), (4, 8, 6), "minecraft:air"),
)

HOUSING_FINGERPRINT = (
    ((2, 4, 5), "chest"),
    ((3, 4, 5), "chest"),
    ((14, 13, 5), "blackstone_stairs"),
    ((14, 14, 6), "blackstone_stairs"),
)

HOUSING_ROTATIONS = (
    (0, 90, (-1, 0, 18), 180),
    (90, 180, (-18, 0, -1), -90),
    (180, 270, (1, 0, -18), 0),
    (270, 0, (18, 0, 1), 90),
)

TREASURE_SPAWN_LOCAL = (13, 1, 7)

TREASURE_EDITS = (
    ((11, 2, 6), "minecraft:dirt"),
    ((12, 3, 5), "minecraft:dirt"),
    ((13, 3, 6), "minecraft:dirt"),
    ((12, 4, 6), "minecraft:dirt"),
    ((13, 1, 7), "minecraft:polished_blackstone_bricks"),
    ((13, 2, 7), "minecraft:air"),
    ((13, 3, 7), "minecraft:air"),
)

TREASURE_ROTATIONS = (
    (0, 90, (25, 53, -36), 0),
    (90, 180, (36, 53, 25), 90),
    (180, 270, (-25, 53, 36), 180),
    (270, 0, (-36, 53, -25), -90),
)

BRIDGE_SPAWN_LOCAL = (13, 14, 13)

BRIDGE_EDITS = (
    ((13, 14, 13), (13, 14, 13), "minecraft:basalt"),
    ((13, 15, 13), (13, 16, 13), "minecraft:air"),
    ((12, 14, 12), (12, 14, 12), "minecraft:gravel"),
    ((12, 15, 12), (12, 15, 12), "minecraft:air"),
    ((12, 16, 12), (12, 16, 12), "minecraft:dirt"),
    ((11, 14, 10), (11, 16, 10), "minecraft:air"),
    ((11, 16, 11), (11, 16, 11), "minecraft:air"),
)

BRIDGE_FINGERPRINT = (
    ((11, 17, 17), "lantern"),
    ((11, 18, 17), "chain"),
    ((10, 22, 20), "lantern"),
    ((9, 48, 4), "chest"),
)

BRIDGE_ROTATIONS = (
    (0, (2, 24, -16), -45),
    (90, (16, 24, 2), 45),
    (180, (-2, 24, 16), 135),
    (270, (-16, 24, -2), -135),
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
    raise ValueError(f"invalid rotation {deg}")


def _guard(cond, cmds):
    out = []
    for c in cmds:
        if c.startswith("execute "):
            out.append(c.replace("execute ", f"execute {cond} ", 1))
        else:
            out.append(f"execute {cond} run {c}")
    return out


def _append_locate_variants(cmds, key, tag, prefix_119, prefix_116, d, struct_name):
    cmds.append(f"data modify storage db {key} set value []")
    for s in db._locate_list(tag, prefix_119, d, f"locate structure {struct_name}"):
        cmds.append(f'data modify storage db {key} append value "{mpk.escape(s, "d")}"')
    for idx, s in enumerate(db._locate_list(tag, prefix_116, d, f"locate {struct_name}")):
        cmds.append(f'execute if score ?L1 pk matches 0 run data modify storage db {key}[{idx}] set value "{mpk.escape(s, "d")}"')
    cap = "_".join(part.title() for part in struct_name.split("_"))
    for idx, s in enumerate(db._locate_list(tag, prefix_116, d, f"locate {cap}")):
        cmds.append(f'execute if score ?L2 pk matches 0 run data modify storage db {key}[{idx}] set value "{mpk.escape(s, "d")}"')


def _wait_box_loaded(cmds, tag, x1, z1, x2, z2, extra_cond=""):
    cond = f"{extra_cond} " if extra_cond else ""
    cmds += [
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$ld db 0",
        f"execute {cond}if score ?A pk matches 0 at @e[tag={tag}] unless blocks ~{x1} 0 ~{z1} ~{x1} 0 ~{z1} ~{x1} 0 ~{z1} all run scoreboard players set $$ld db 1",
        f"execute {cond}if score ?A pk matches 0 at @e[tag={tag}] unless blocks ~{x2} 0 ~{z1} ~{x2} 0 ~{z1} ~{x2} 0 ~{z1} all run scoreboard players set $$ld db 1",
        f"execute {cond}if score ?A pk matches 0 at @e[tag={tag}] unless blocks ~{x1} 0 ~{z2} ~{x1} 0 ~{z2} ~{x1} 0 ~{z2} all run scoreboard players set $$ld db 1",
        f"execute {cond}if score ?A pk matches 0 at @e[tag={tag}] unless blocks ~{x2} 0 ~{z2} ~{x2} 0 ~{z2} ~{x2} 0 ~{z2} all run scoreboard players set $$ld db 1",
        "execute if score $$ld db matches 1 run data merge storage pk {H:1}",
        "execute if score $$ld db matches 1 run data modify storage pk I[0] set from storage db J2",
    ]


def build_duos_bastion_fort_gear_commands():
    return [
        "execute unless entity @a[tag=DL] run tag @a[sort=arbitrary,limit=1] add DL",
        "execute unless entity @a[tag=DW] run tag @a[tag=!DL,sort=arbitrary,limit=1] add DW",
        "scoreboard players set !m pk 3",
        "execute as @a[tag=DL] store result score @s pk run data get entity @e[limit=1,sort=random] UUID[0]",
        "execute as @a[tag=DL] run scoreboard players operation @s pk %= !m pk",
        "effect clear @a fire_resistance",
        "effect clear @a[tag=DW] fire_resistance",
        "effect give @a[tag=DL] fire_resistance 120",
        "effect give @a[tag=DL,scores={pk=1}] fire_resistance 150",
        "effect give @a[tag=DL,scores={pk=2}] fire_resistance 180",
        "execute as @a[tag=DL] store result score @s pk run data get entity @e[limit=1,sort=random] UUID[1]",
        "execute as @a[tag=DL] run scoreboard players operation @s pk %= !m pk",
        "replaceitem entity @a[tag=DL,scores={pk=0}] armor.head golden_helmet",
        "replaceitem entity @a[tag=DL,scores={pk=1}] armor.chest golden_chestplate",
        "replaceitem entity @a[tag=DL,scores={pk=2}] armor.legs golden_leggings",
        "item replace entity @a[tag=DL,scores={pk=0}] armor.head with golden_helmet",
        "item replace entity @a[tag=DL,scores={pk=1}] armor.chest with golden_chestplate",
        "item replace entity @a[tag=DL,scores={pk=2}] armor.legs with golden_leggings",
        "scoreboard players set !m pk 10",
        "execute as @a[tag=DL] store result score @s pk run data get entity @e[limit=1,sort=random] UUID[2]",
        "execute as @a[tag=DL] run scoreboard players operation @s pk %= !m pk",
        "replaceitem entity @a[tag=DL,scores={pk=1..}] armor.feet iron_boots{Enchantments:[{id:soul_speed,lvl:1}]}",
        "replaceitem entity @a[tag=DL,scores={pk=3..}] armor.feet iron_boots{Enchantments:[{id:soul_speed,lvl:2}]}",
        "replaceitem entity @a[tag=DL,scores={pk=6..}] armor.feet iron_boots{Enchantments:[{id:soul_speed,lvl:3}]}",
        "item replace entity @a[tag=DL,scores={pk=1..}] armor.feet with iron_boots{Enchantments:[{id:soul_speed,lvl:1}]}",
        "item replace entity @a[tag=DL,scores={pk=3..}] armor.feet with iron_boots{Enchantments:[{id:soul_speed,lvl:2}]}",
        "item replace entity @a[tag=DL,scores={pk=6..}] armor.feet with iron_boots{Enchantments:[{id:soul_speed,lvl:3}]}",
        "replaceitem entity @a[tag=DW] weapon.offhand shield",
        "item replace entity @a[tag=DW] weapon.offhand with shield",
    ]


def _walk_entity_steps(cmds, tag, extra_cond=""):
    cond = f"{extra_cond} " if extra_cond else ""
    cmds += [
        "data modify storage db J1 set from storage pk I[0]",
        "scoreboard players set $$st db 0",
    ]
    for axis, var, step in (
        ("x", "$$wx", 256), ("x", "$$wx", -256),
        ("x", "$$wx", 64), ("x", "$$wx", -64),
        ("x", "$$wx", 16), ("x", "$$wx", -16),
        ("z", "$$wz", 256), ("z", "$$wz", -256),
        ("z", "$$wz", 64), ("z", "$$wz", -64),
        ("z", "$$wz", 16), ("z", "$$wz", -16),
    ):
        c_step = f"{step}.." if step > 0 else f"..{step}"
        dx = f"~{step}" if axis == "x" else "~"
        dz = f"~{step}" if axis == "z" else "~"
        op = f"remove {var} db {step}" if step > 0 else f"add {var} db {-step}"
        cmds += [
            f"execute {cond}if score $$st db matches 0 if score {var} db matches {c_step} at @e[tag={tag}] run forceload add {dx} {dz}",
            f"execute {cond}if score $$st db matches 0 if score {var} db matches {c_step} at @e[tag={tag}] run tp @e[tag={tag}] {dx} ~ {dz}",
            f"execute {cond}if score $$st db matches 0 if score {var} db matches {c_step} run scoreboard players set $$st db 2",
            f"execute {cond}if score $$st db matches 2 run scoreboard players {op}",
            f"execute {cond}if score $$st db matches 2 run scoreboard players set $$st db 1",
        ]
    cmds += [
        "data modify storage db J2 set from storage pk I[0]",
        f"execute {cond}if score ?A pk matches 0 unless entity @e[tag={tag}] run data merge storage pk {{H:1}}",
        f"execute {cond}if score ?A pk matches 0 unless entity @e[tag={tag}] run data modify storage pk I[0] set from storage db J2",
        f"execute {cond}if score $$st db matches 1 run data modify storage pk I[0] set from storage db J1",
    ]


def build_duos_bastion_fort_commands():
    cmds = [
        'tellraw @a [{"text":"[Duos Bastion-Fort] ","color":"gold","bold":true},{"text":"Searching for a bastion + fortress pair (<17 chunks)...","color":"yellow"}]',
        "execute unless entity @a[tag=DL] run tag @a[sort=arbitrary,limit=1] add DL",
        "execute unless entity @a[tag=DW] run tag @a[tag=!DL,sort=arbitrary,limit=1] add DW",
        "gamemode creative @a",
        "effect give @a resistance 20 9 true",
        "scoreboard objectives add db dummy",
        "scoreboard objectives add dbx dummy",
        "scoreboard objectives add dbz dummy",
        "scoreboard objectives add dfx dummy",
        "scoreboard objectives add dfz dummy",
        "scoreboard objectives add dbs dummy",
        "scoreboard players set ~16 db 16",
        "scoreboard players set ~32 db 32",
        "scoreboard players set ~40 db 40",
        "scoreboard players set ~64 db 64",
        "scoreboard players set ~-1 db -1",
        "scoreboard players set $$found db 0",
        "scoreboard players set $$btype db -1",
        "scoreboard players set $$rot db -1",
    ]

    for r_idx, (radius, _) in enumerate(PROBE_RINGS):
        _append_locate_variants(cmds, f"lb{r_idx}", "DF", f"positioned ^ ^ ^{radius}", f"positioned ^ ^ ^{radius}", 32, "bastion_remnant")
        _append_locate_variants(cmds, f"lf{r_idx}", "DF", f"positioned ^ ^ ^{radius}", f"positioned ^ ^ ^{radius}", 32, "fortress")
    _append_locate_variants(cmds, "lbm", "DM", "", "positioned ~8 ~ ~8", 16, "bastion_remnant")
    _append_locate_variants(cmds, "lff", "DFM", "", "positioned ~8 ~ ~8", 16, "fortress")

    cmds += [
        "execute in the_nether run forceload add -1 -1 0 0",
        "data modify storage db J0 set from storage pk I[0]",
        "scoreboard players set $$ld db 0",
        "execute if score ?A pk matches 0 in the_nether unless blocks -1 0 -1 -1 0 -1 -1 0 -1 all run scoreboard players set $$ld db 1",
        "execute if score ?A pk matches 0 in the_nether unless blocks 0 0 -1 0 0 -1 0 0 -1 all run scoreboard players set $$ld db 1",
        "execute if score ?A pk matches 0 in the_nether unless blocks -1 0 0 -1 0 0 -1 0 0 all run scoreboard players set $$ld db 1",
        "execute if score ?A pk matches 0 in the_nether unless blocks 0 0 0 0 0 0 0 0 0 all run scoreboard players set $$ld db 1",
        "execute if score $$ld db matches 1 run data merge storage pk {H:1}",
        "execute if score $$ld db matches 1 run data modify storage pk I[0] set from storage db J0",
    ]

    for r_idx, (_, yaws) in enumerate(PROBE_RINGS):
        for yaw in yaws:
            cmds.append(f"execute in the_nether run summon armor_stand 0 128 0 {{Tags:[DP,DR{r_idx}],Marker:1b,Invisible:1b,Rotation:[{yaw}f,0f]}}")

    cmds += [
        "scoreboard players set $$pc db 0",
        "data modify storage db J0 set from storage pk I[0]",
        "tag @e[tag=DP,tag=!DD,limit=1] add DF",
    ]
    for r_idx, (radius, _) in enumerate(PROBE_RINGS):
        cmds.append(f"execute as @e[tag=DF,tag=DR{r_idx}] at @s run tp @s ^ ^ ^{radius / 1000:.3f}")
    cmds += [
        "execute as @e[tag=DF] store result score $$px db run data get entity @s Pos[0] 1000",
        "execute as @e[tag=DF] store result score $$pz db run data get entity @s Pos[2] 1000",
        "execute as @e[tag=DF] at @s run tp @s 0 128 0",
    ]
    for r_idx in range(len(PROBE_RINGS)):
        for i in range(5):
            cmds.append(f"execute if entity @e[tag=DF,tag=DR{r_idx}] run data modify storage pk I[0] insert 1 from storage db lb{r_idx}[{i}]")
    cmds += db._trilat_block(32)
    cmds += [
        "scoreboard players operation $$bx db = $$px db",
        "scoreboard players operation $$bx db += $$ox db",
        "scoreboard players operation $$bz db = $$pz db",
        "scoreboard players operation $$bz db += $$oz db",
        "execute if score ?O pk matches 0 run scoreboard players add $$bx db 8",
        "execute if score ?O pk matches 0 run scoreboard players add $$bz db 8",
        "scoreboard players operation $$bx db /= ~16 db",
        "scoreboard players operation $$bx db *= ~16 db",
        "scoreboard players operation $$bz db /= ~16 db",
        "scoreboard players operation $$bz db *= ~16 db",
        "scoreboard players operation $$lim db = $$D db",
        "scoreboard players add $$lim db 16",
        "scoreboard players operation $$lim db *= ~40 db",
        "execute if score $$dE db matches 1.. unless score $$be db > $$lim db run scoreboard players operation @e[tag=DF] dbx = $$bx db",
        "execute if score $$dE db matches 1.. unless score $$be db > $$lim db run scoreboard players operation @e[tag=DF] dbz = $$bz db",
        "execute if score $$dE db matches 1.. unless score $$be db > $$lim db run tag @e[tag=DF] add DBH",
    ]
    for r_idx in range(len(PROBE_RINGS)):
        for i in range(5):
            cmds.append(f"execute if entity @e[tag=DF,tag=DR{r_idx}] run data modify storage pk I[0] insert 1 from storage db lf{r_idx}[{i}]")
    cmds += db._trilat_block(32)
    cmds += [
        "scoreboard players operation $$fx db = $$px db",
        "scoreboard players operation $$fx db += $$ox db",
        "scoreboard players operation $$fz db = $$pz db",
        "scoreboard players operation $$fz db += $$oz db",
        "execute if score ?O pk matches 0 run scoreboard players add $$fx db 8",
        "execute if score ?O pk matches 0 run scoreboard players add $$fz db 8",
        "scoreboard players operation $$fx db /= ~16 db",
        "scoreboard players operation $$fx db *= ~16 db",
        "scoreboard players operation $$fz db /= ~16 db",
        "scoreboard players operation $$fz db *= ~16 db",
        "scoreboard players operation $$lim db = $$D db",
        "scoreboard players add $$lim db 16",
        "scoreboard players operation $$lim db *= ~40 db",
        "execute if score $$dE db matches 1.. unless score $$be db > $$lim db run scoreboard players operation @e[tag=DF] dfx = $$fx db",
        "execute if score $$dE db matches 1.. unless score $$be db > $$lim db run scoreboard players operation @e[tag=DF] dfz = $$fz db",
        "execute if score $$dE db matches 1.. unless score $$be db > $$lim db run tag @e[tag=DF] add DFH",
        "tag @e[tag=DF] add DD",
        "tag @e[tag=DF] remove DF",
        "scoreboard players add $$pc db 1",
        "execute if score $$pc db matches 6.. if entity @e[tag=DP,tag=!DD] run data merge storage pk {H:1}",
        "execute if score $$pc db matches 6.. run scoreboard players set $$pc db 0",
        "execute if entity @e[tag=DP,tag=!DD] run data modify storage pk I[0] set from storage db J0",
        "data merge storage pk {H:1}",
    ]

    cmds += [
        "data modify storage db J0 set from storage pk I[0]",
        "tag @e[tag=DP,tag=DFH,tag=!DFU,limit=1] add DF",
        "scoreboard players operation $$FX db = @e[tag=DF,limit=1] dfx",
        "scoreboard players operation $$FZ db = @e[tag=DF,limit=1] dfz",
        "tag @e[tag=DF] add DFU",
        "tag @e[tag=DF] remove DF",
        "execute as @e[tag=DP,tag=DFH,tag=!DFU] run scoreboard players operation @s db = @s dfx",
        "execute as @e[tag=DP,tag=DFH,tag=!DFU] run scoreboard players operation @s db -= $$FX db",
        "execute as @e[tag=DP,tag=DFH,tag=!DFU,scores={db=-32..32}] run tag @s add DDX",
        "execute as @e[tag=DDX] run scoreboard players operation @s db = @s dfz",
        "execute as @e[tag=DDX] run scoreboard players operation @s db -= $$FZ db",
        "tag @e[tag=DDX,scores={db=-32..32}] remove DFH",
        "tag @e[tag=DDX] remove DDX",
        "execute if entity @e[tag=DP,tag=DFH,tag=!DFU] run data modify storage pk I[0] set from storage db J0",
    ]

    cmds += [
        "data modify storage db J0 set from storage pk I[0]",
        "scoreboard players set $$hb db 0",
        "execute if entity @e[tag=DP,tag=DBH] run scoreboard players set $$hb db 1",
        "execute if score $$hb db matches 1 run tag @e[tag=DP,tag=DBH,limit=1] add DF",
        "execute if score $$hb db matches 1 run scoreboard players operation $$BX db = @e[tag=DF,limit=1] dbx",
        "execute if score $$hb db matches 1 run scoreboard players operation $$BZ db = @e[tag=DF,limit=1] dbz",
        "tag @e[tag=DF] remove DBH",
        "tag @e[tag=DF] remove DF",
        "execute if score $$hb db matches 1 as @e[tag=DP,tag=DBH] run scoreboard players operation @s db = @s dbx",
        "execute if score $$hb db matches 1 as @e[tag=DP,tag=DBH] run scoreboard players operation @s db -= $$BX db",
        "execute if score $$hb db matches 1 as @e[tag=DP,tag=DBH,scores={db=-32..32}] run tag @s add DDX",
        "execute if score $$hb db matches 1 as @e[tag=DDX] run scoreboard players operation @s db = @s dbz",
        "execute if score $$hb db matches 1 as @e[tag=DDX] run scoreboard players operation @s db -= $$BZ db",
        "tag @e[tag=DDX,scores={db=-32..32}] remove DBH",
        "tag @e[tag=DDX] remove DDX",
        "execute if score $$hb db matches 1 run scoreboard players operation $$r2 db = $$BX db",
        "execute if score $$hb db matches 1 run scoreboard players operation $$r2 db /= ~16 db",
        "execute if score $$hb db matches 1 run scoreboard players operation $$r2 db *= $$r2 db",
        "execute if score $$hb db matches 1 run scoreboard players operation $$t db = $$BZ db",
        "execute if score $$hb db matches 1 run scoreboard players operation $$t db /= ~16 db",
        "execute if score $$hb db matches 1 run scoreboard players operation $$t db *= $$t db",
        "execute if score $$hb db matches 1 run scoreboard players operation $$r2 db += $$t db",
        "execute if score $$hb db matches 1 as @e[tag=DP,tag=DFU] run scoreboard players operation @s db = @s dfx",
        "execute if score $$hb db matches 1 as @e[tag=DP,tag=DFU] run scoreboard players operation @s db -= $$BX db",
        "execute if score $$hb db matches 1 as @e[tag=DP,tag=DFU,scores={db=-288..288}] run tag @s add DDX",
        "execute if score $$hb db matches 1 as @e[tag=DDX] run scoreboard players operation @s db = @s dfz",
        "execute if score $$hb db matches 1 as @e[tag=DDX] run scoreboard players operation @s db -= $$BZ db",
        "execute if score $$hb db matches 1 as @e[tag=DDX,scores={db=-288..288}] run tag @s add DM0",
        "tag @e[tag=DDX] remove DDX",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s db = @s dfx",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s db -= $$BX db",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s db *= @s db",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s dbs = @s dfz",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s dbs -= $$BZ db",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s dbs *= @s dbs",
        "execute if score $$hb db matches 1 as @e[tag=DM0] run scoreboard players operation @s db += @s dbs",
        "tag @e[tag=DM0,scores={db=..82944}] add DM1",
        "tag @e[tag=DM0] remove DM0",
        "data modify storage db J1 set from storage pk I[0]",
        "execute if entity @e[tag=DM1] run tag @e[tag=DM1,limit=1] add DF1",
        "execute if entity @e[tag=DF1] in the_nether run summon armor_stand 0 128 0 {Tags:[DC,DCN],Marker:1b,Invisible:1b}",
        "execute if entity @e[tag=DF1] run scoreboard players operation @e[tag=DCN] dbx = $$BX db",
        "execute if entity @e[tag=DF1] run scoreboard players operation @e[tag=DCN] dbz = $$BZ db",
        "execute if entity @e[tag=DF1] run scoreboard players operation @e[tag=DCN] dfx = @e[tag=DF1,limit=1] dfx",
        "execute if entity @e[tag=DF1] run scoreboard players operation @e[tag=DCN] dfz = @e[tag=DF1,limit=1] dfz",
        "execute if entity @e[tag=DF1] run scoreboard players operation @e[tag=DCN] dbs = $$r2 db",
        "tag @e[tag=DCN] remove DCN",
        "tag @e[tag=DF1] remove DM1",
        "tag @e[tag=DF1] remove DF1",
        "execute if entity @e[tag=DM1] run data modify storage pk I[0] set from storage db J1",
        "execute if entity @e[tag=DP,tag=DBH] run data modify storage pk I[0] set from storage db J0",
        "kill @e[tag=DP]",
        "data merge storage pk {H:1}",
    ]

    cmds += [
        "data modify storage db J0 set from storage pk I[0]",
        "scoreboard players set $$hasc db 0",
        "scoreboard players set $$near db 0",
        "scoreboard players set $$sfound db 0",
        "execute if entity @e[tag=DC] run scoreboard players set $$hasc db 1",
        "scoreboard players set $$min db 2000000000",
        "execute if score $$hasc db matches 1 as @e[tag=DC] run scoreboard players operation $$min db < @s dbs",
        "execute if score $$hasc db matches 1 as @e[tag=DC] if score @s dbs = $$min db run tag @s add DF",
        "execute if score $$hasc db matches 1 run tag @e[tag=DF,limit=1] add DF1",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$BX db = @e[tag=DF1,limit=1] dbx",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$BZ db = @e[tag=DF1,limit=1] dbz",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$FX db = @e[tag=DF1,limit=1] dfx",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$FZ db = @e[tag=DF1,limit=1] dfz",
        "kill @e[tag=DF1]",
        "tag @e[tag=DF] remove DF",
        "kill @e[tag=DM]",
        "kill @e[tag=DFM]",
        "kill @e[tag=DS]",
        "execute if score $$hasc db matches 1 in the_nether run summon armor_stand 0 32 0 {Tags:[DM],Marker:1b,Invisible:1b}",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$wx db = $$BX db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$wz db = $$BZ db",
        "scoreboard players set $$ref db 0",
    ]

    _walk_entity_steps(cmds, "DM", extra_cond="if score $$hasc db matches 1")

    cmds += [
        "execute if score $$hasc db matches 1 if score $$ref db matches ..1 run data modify storage pk I[0] insert 1 from storage db lbm[0]",
        "scoreboard players set $$needr db 0",
        "execute if score $$hasc db matches 1 if score $$ref db matches ..1 if score $$D db matches 1.. run scoreboard players set $$needr db 1",
        "scoreboard players add $$ref db 1",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lbm[1]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lbm[2]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lbm[3]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lbm[4]",
    ]
    cmds += _guard("if score $$needr db matches 1", db._trilat_block(16))
    cmds += [
        "execute if score $$needr db matches 1 run scoreboard players operation $$lim db = $$D db",
        "execute if score $$needr db matches 1 run scoreboard players add $$lim db 16",
        "execute if score $$needr db matches 1 run scoreboard players operation $$lim db *= ~40 db",
        "execute if score $$needr db matches 1 if score $$be db > $$lim db run scoreboard players set $$needr db 0",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db = $$ox db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db = $$oz db",
        "execute if score $$needr db matches 1 run scoreboard players add $$wx db 8",
        "execute if score $$needr db matches 1 run scoreboard players add $$wz db 8",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db /= ~16 db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db *= ~16 db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db /= ~16 db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db *= ~16 db",
        "scoreboard players set $$jm db 0",
        "execute if score $$needr db matches 1 unless score $$wx db matches 0 run scoreboard players set $$jm db 1",
        "execute if score $$needr db matches 1 unless score $$wz db matches 0 run scoreboard players set $$jm db 1",
        "execute if score $$jm db matches 1 run data modify storage pk I[0] set from storage db J1",
    ]

    cmds += [
        "execute if score $$hasc db matches 1 store result score BX db run data get entity @e[tag=DM,limit=1] Pos[0] 1",
        "execute if score $$hasc db matches 1 store result score BZ db run data get entity @e[tag=DM,limit=1] Pos[2] 1",
        "execute if score $$hasc db matches 1 at @e[tag=DM] run summon armor_stand ~ ~96 ~ {Tags:[DFM],Marker:1b,Invisible:1b}",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$wx db = $$FX db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$wx db -= BX db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$wz db = $$FZ db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$wz db -= BZ db",
        "scoreboard players set $$fref db 0",
    ]

    _walk_entity_steps(cmds, "DFM", extra_cond="if score $$hasc db matches 1")

    cmds += [
        "execute if score $$hasc db matches 1 if score $$fref db matches 0 run data modify storage pk I[0] insert 1 from storage db lff[0]",
        "scoreboard players set $$needr db 0",
        "execute if score $$hasc db matches 1 if score $$fref db matches 0 if score $$D db matches 1.. run scoreboard players set $$needr db 1",
        "scoreboard players set $$fref db 1",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lff[1]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lff[2]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lff[3]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db lff[4]",
    ]
    cmds += _guard("if score $$needr db matches 1", db._trilat_block(16))
    cmds += [
        "execute if score $$needr db matches 1 run scoreboard players operation $$lim db = $$D db",
        "execute if score $$needr db matches 1 run scoreboard players add $$lim db 16",
        "execute if score $$needr db matches 1 run scoreboard players operation $$lim db *= ~40 db",
        "execute if score $$needr db matches 1 if score $$be db > $$lim db run scoreboard players set $$needr db 0",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db = $$ox db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db = $$oz db",
        "execute if score $$needr db matches 1 run scoreboard players add $$wx db 8",
        "execute if score $$needr db matches 1 run scoreboard players add $$wz db 8",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db /= ~16 db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db *= ~16 db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db /= ~16 db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db *= ~16 db",
        "scoreboard players set $$jm db 0",
        "execute if score $$needr db matches 1 unless score $$wx db matches 0 run scoreboard players set $$jm db 1",
        "execute if score $$needr db matches 1 unless score $$wz db matches 0 run scoreboard players set $$jm db 1",
        "execute if score $$jm db matches 1 run data modify storage pk I[0] set from storage db J1",
    ]

    cmds += [
        "execute if score $$hasc db matches 1 store result score FX db run data get entity @e[tag=DFM,limit=1] Pos[0] 1",
        "execute if score $$hasc db matches 1 store result score FZ db run data get entity @e[tag=DFM,limit=1] Pos[2] 1",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$dx db = FX db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$dx db -= BX db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$dz db = FZ db",
        "execute if score $$hasc db matches 1 run scoreboard players operation $$dz db -= BZ db",
        "scoreboard players set $$d2 db 2000000000",
        "execute if score $$hasc db matches 1 if score $$dx db matches -271..271 if score $$dz db matches -271..271 run scoreboard players operation $$d2 db = $$dx db",
        "execute if score $$hasc db matches 1 if score $$dx db matches -271..271 if score $$dz db matches -271..271 run scoreboard players operation $$d2 db *= $$dx db",
        "execute if score $$hasc db matches 1 if score $$dx db matches -271..271 if score $$dz db matches -271..271 run scoreboard players operation $$t db = $$dz db",
        "execute if score $$hasc db matches 1 if score $$dx db matches -271..271 if score $$dz db matches -271..271 run scoreboard players operation $$t db *= $$dz db",
        "execute if score $$hasc db matches 1 if score $$dx db matches -271..271 if score $$dz db matches -271..271 run scoreboard players operation $$d2 db += $$t db",
        "execute if score $$hasc db matches 1 if score $$d2 db matches ..73983 run scoreboard players set $$near db 1",
        "scoreboard players set FC db 0",
    ]
    for c in range(1, 17):
        cmds.append(f"execute if score $$near db matches 1 if score $$d2 db matches {c * c * 256}.. run scoreboard players set FC db {c}")

    cmds += [
        "execute if score $$near db matches 1 at @e[tag=DFM] run forceload add ~-16 ~-16 ~15 ~15",
        "execute if score $$near db matches 1 at @e[tag=DFM] run tp @e[tag=DFM] ~-16 ~ ~-16",
        "data modify storage db J2 set from storage pk I[0]",
        "execute if score $$near db matches 1 if score ?A pk matches 0 unless entity @e[tag=DFM] run data merge storage pk {H:1}",
        "execute if score $$near db matches 1 if score ?A pk matches 0 unless entity @e[tag=DFM] run data modify storage pk I[0] set from storage db J2",
        "scoreboard players set $$sn db 0",
        "scoreboard players set $$sdir db 0",
        "scoreboard players set $$slen db 1",
        "scoreboard players set $$scnt db 0",
        "scoreboard players set $$sturn db 0",
        "data modify storage db J1 set from storage pk I[0]",
        "execute if score $$near db matches 1 at @e[tag=DFM] run forceload add ~0 ~0 ~31 ~31",
    ]
    _wait_box_loaded(cmds, "DFM", 0, 0, 31, 31, extra_cond="if score $$near db matches 1")
    cmds += [
        "scoreboard players set $$half db 0",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$hit db 0",
        "execute if score $$near db matches 1 if score $$half db matches 0 at @e[tag=DFM] store result score $$hit db run clone ~0 48 ~0 ~31 111 ~15 ~0 160 ~0 filtered minecraft:spawner",
        "execute if score $$near db matches 1 if score $$half db matches 0 if score $$hit db matches 1.. at @e[tag=DFM] run fill ~0 160 ~0 ~31 223 ~15 air replace minecraft:spawner",
        "execute if score $$near db matches 1 if score $$half db matches 1 at @e[tag=DFM] store result score $$hit db run clone ~0 48 ~16 ~31 111 ~31 ~0 160 ~16 filtered minecraft:spawner",
        "execute if score $$near db matches 1 if score $$half db matches 1 if score $$hit db matches 1.. at @e[tag=DFM] run fill ~0 160 ~16 ~31 223 ~31 air replace minecraft:spawner",
        "execute if score $$near db matches 1 if score $$half db matches 0 if score $$hit db matches 1.. at @e[tag=DFM] run summon armor_stand ~0 48 ~0 {Tags:[DS],Marker:1b,Invisible:1b}",
        "execute if score $$near db matches 1 if score $$half db matches 1 if score $$hit db matches 1.. at @e[tag=DFM] run summon armor_stand ~0 48 ~16 {Tags:[DS],Marker:1b,Invisible:1b}",
    ]

    for step in (16, 8, 4, 2, 1):
        hi = step - 1
        cmds += [
            f"execute at @e[tag=DS] store result score $$c db run clone ~0 ~0 ~0 ~{hi} ~63 ~15 ~0 160 ~0 filtered minecraft:spawner",
            f"execute if score $$c db matches 1.. at @e[tag=DS] run fill ~0 160 ~0 ~{hi} 223 ~15 air replace minecraft:spawner",
            f"execute if score $$c db matches 0 at @e[tag=DS] run tp @e[tag=DS] ~{step} ~ ~",
        ]
    for step in (8, 4, 2, 1):
        hi = step - 1
        cmds += [
            f"execute at @e[tag=DS] store result score $$c db run clone ~0 ~0 ~0 ~0 ~63 ~{hi} ~0 160 ~0 filtered minecraft:spawner",
            f"execute if score $$c db matches 1.. at @e[tag=DS] run fill ~0 160 ~0 ~0 223 ~{hi} air replace minecraft:spawner",
            f"execute if score $$c db matches 0 at @e[tag=DS] run tp @e[tag=DS] ~ ~ ~{step}",
        ]
    for step in (32, 16, 8, 4, 2):
        hi = step - 1
        top = 160 + hi
        cmds += [
            f"execute at @e[tag=DS] store result score $$c db run clone ~0 ~0 ~0 ~0 ~{hi} ~0 ~0 160 ~0 filtered minecraft:spawner",
            f"execute if score $$c db matches 1.. at @e[tag=DS] run fill ~0 160 ~0 ~0 {top} ~0 air replace minecraft:spawner",
            f"execute if score $$c db matches 0 at @e[tag=DS] run tp @e[tag=DS] ~ ~{step} ~",
        ]

    cmds += [
        "execute at @e[tag=DS] unless block ~ ~ ~ minecraft:spawner run tp @e[tag=DS] ~ ~1 ~",
        "scoreboard players set $$v db 0",
        'execute at @e[tag=DS] if block ~ ~ ~ minecraft:spawner if data block ~ ~ ~ {SpawnData:{id:"minecraft:blaze"}} run scoreboard players set $$v db 1',
        'execute at @e[tag=DS] if block ~ ~ ~ minecraft:spawner if data block ~ ~ ~ {SpawnData:{entity:{id:"minecraft:blaze"}}} run scoreboard players set $$v db 1',
        "execute at @e[tag=DS] unless block ~ ~-1 ~ minecraft:nether_bricks run scoreboard players set $$v db 0",
        "execute at @e[tag=DS] unless block ~ ~1 ~ air run scoreboard players set $$v db 0",
        "execute at @e[tag=DS] store result score $$occ db if blocks ~-2 ~ ~-2 ~2 ~2 ~2 ~-2 ~ ~-2 masked",
        "execute if score $$occ db matches 56.. run scoreboard players set $$v db 0",
        "execute if score $$v db matches 1 run scoreboard players set $$sfound db 1",
        "execute if score $$v db matches 0 run kill @e[tag=DS]",
        "scoreboard players add $$half db 1",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$half db matches 1 run data modify storage pk I[0] set from storage db J2",
        "scoreboard players add $$sn db 1",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 0 at @e[tag=DFM] run forceload add ~32 ~0 ~63 ~31",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 1 at @e[tag=DFM] run forceload add ~0 ~32 ~31 ~63",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 2 at @e[tag=DFM] run forceload add ~-32 ~0 ~-1 ~31",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 3 at @e[tag=DFM] run forceload add ~0 ~-32 ~31 ~-1",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 0 at @e[tag=DFM] run tp @e[tag=DFM] ~32 ~ ~",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 1 at @e[tag=DFM] run tp @e[tag=DFM] ~ ~ ~32",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 2 at @e[tag=DFM] run tp @e[tag=DFM] ~-32 ~ ~",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 3 at @e[tag=DFM] run tp @e[tag=DFM] ~ ~ ~-32",
        "data modify storage db J2 set from storage pk I[0]",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score ?A pk matches 0 unless entity @e[tag=DFM] run data merge storage pk {H:1}",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score ?A pk matches 0 unless entity @e[tag=DFM] run data modify storage pk I[0] set from storage db J2",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 0 at @e[tag=DFM] run forceload remove ~-32 ~0 ~-1 ~31",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 1 at @e[tag=DFM] run forceload remove ~0 ~-32 ~31 ~-1",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 2 at @e[tag=DFM] run forceload remove ~32 ~0 ~63 ~31",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 3 at @e[tag=DFM] run forceload remove ~0 ~32 ~31 ~63",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 at @e[tag=DM] run forceload add ~ ~",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 in the_nether run forceload add -1 -1 0 0",
        "scoreboard players add $$scnt db 1",
        "scoreboard players set $$chg db 0",
        "execute if score $$scnt db = $$slen db run scoreboard players set $$chg db 1",
        "execute if score $$chg db matches 1 run scoreboard players set $$scnt db 0",
        "execute if score $$chg db matches 1 run scoreboard players add $$sdir db 1",
        "execute if score $$sdir db matches 4 run scoreboard players set $$sdir db 0",
        "execute if score $$chg db matches 1 run scoreboard players add $$sturn db 1",
        "execute if score $$sturn db matches 2 run scoreboard players set $$sturn db 0",
        "execute if score $$chg db matches 1 if score $$sturn db matches 0 run scoreboard players add $$slen db 1",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 run data merge storage pk {H:1}",
        "execute if score $$near db matches 1 if score $$sfound db matches 0 if score $$sn db matches ..48 run data modify storage pk I[0] set from storage db J1",
        "execute if score $$near db matches 1 if score $$sfound db matches 1 run scoreboard players set $$found db 1",
        "execute if score $$found db matches 0 run kill @e[tag=DFM]",
        "execute if score $$found db matches 0 run kill @e[tag=DM]",
        "execute if score $$found db matches 0 run kill @e[tag=DS]",
        "execute if score $$found db matches 0 in the_nether run forceload remove all",
        "execute if score $$found db matches 0 in the_nether run forceload add -1 -1 0 0",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$ld db 0",
        "execute if score $$found db matches 0 if score ?A pk matches 0 in the_nether unless blocks -1 0 -1 -1 0 -1 -1 0 -1 all run scoreboard players set $$ld db 1",
        "execute if score $$found db matches 0 if score ?A pk matches 0 in the_nether unless blocks 0 0 0 0 0 0 0 0 0 all run scoreboard players set $$ld db 1",
        "execute if score $$ld db matches 1 run data merge storage pk {H:1}",
        "execute if score $$ld db matches 1 run data modify storage pk I[0] set from storage db J2",
        "execute if score $$found db matches 0 if entity @e[tag=DC] run data merge storage pk {H:1}",
        "execute if score $$found db matches 0 if entity @e[tag=DC] run data modify storage pk I[0] set from storage db J0",
    ]

    cmds += [
        "kill @e[tag=DC]",
        "kill @e[tag=DFM]",
        'execute if score $$found db matches 0 run tellraw @a [{"text":"[Duos Bastion-Fort] ","color":"gold","bold":true},{"text":"No bastion + fortress pair within 17 chunks found!","color":"red"}]',
    ]

    cmds.append("execute if score $$found db matches 1 at @e[tag=DS] run forceload add ~-16 ~-16 ~16 ~16")
    _wait_box_loaded(cmds, "DS", -16, -16, 16, 16, extra_cond="if score $$found db matches 1")
    cmds += [
        "scoreboard players set $$fdir db -1",
        "execute if score $$found db matches 1 at @e[tag=DS] if block ~-3 ~1 ~ nether_brick_fence if block ~3 ~ ~ air run scoreboard players set $$fdir db 0",
        "execute if score $$found db matches 1 at @e[tag=DS] if block ~3 ~1 ~ nether_brick_fence if block ~-3 ~ ~ air run scoreboard players set $$fdir db 1",
        "execute if score $$found db matches 1 at @e[tag=DS] if block ~ ~1 ~-3 nether_brick_fence if block ~ ~ ~3 air run scoreboard players set $$fdir db 2",
        "execute if score $$found db matches 1 at @e[tag=DS] if block ~ ~1 ~3 nether_brick_fence if block ~ ~ ~-3 air run scoreboard players set $$fdir db 3",
        "execute if score $$fdir db matches 0 at @e[tag=DS] run fill ~-2 ~-1 ~-2 ~4 ~-1 ~2 air replace nether_bricks",
        "execute if score $$fdir db matches 0 at @e[tag=DS] run fill ~2 ~ ~-2 ~3 ~ ~2 air replace nether_bricks",
        "execute if score $$fdir db matches 1 at @e[tag=DS] run fill ~-4 ~-1 ~-2 ~2 ~-1 ~2 air replace nether_bricks",
        "execute if score $$fdir db matches 1 at @e[tag=DS] run fill ~-3 ~ ~-2 ~-2 ~ ~2 air replace nether_bricks",
        "execute if score $$fdir db matches 2 at @e[tag=DS] run fill ~-2 ~-1 ~-2 ~2 ~-1 ~4 air replace nether_bricks",
        "execute if score $$fdir db matches 2 at @e[tag=DS] run fill ~-2 ~ ~2 ~2 ~ ~3 air replace nether_bricks",
        "execute if score $$fdir db matches 3 at @e[tag=DS] run fill ~-2 ~-1 ~-4 ~2 ~-1 ~2 air replace nether_bricks",
        "execute if score $$fdir db matches 3 at @e[tag=DS] run fill ~-2 ~ ~-3 ~2 ~ ~-2 air replace nether_bricks",
        "execute if score $$found db matches 1 if score $$fdir db matches -1 at @e[tag=DS] run fill ~-2 ~-1 ~-2 ~2 ~-1 ~2 air replace nether_bricks",
        "execute if score $$found db matches 1 if score $$fdir db matches -1 at @e[tag=DS] run setblock ~2 ~-2 ~ nether_bricks",
        "execute if score $$found db matches 1 if score $$fdir db matches -1 at @e[tag=DS] run fill ~2 ~-1 ~ ~2 ~ ~ air",
        "execute if score $$found db matches 1 at @e[tag=DS] run setblock ~ ~-1 ~ nether_bricks",
        "execute if score $$fdir db matches 0 at @e[tag=DS] positioned ~3.5 ~-1 ~.5 facing entity @e[tag=DS,limit=1] feet run tp @a[tag=DW] ~ ~ ~ ~ 0",
        "execute if score $$fdir db matches 1 at @e[tag=DS] positioned ~-2.5 ~-1 ~.5 facing entity @e[tag=DS,limit=1] feet run tp @a[tag=DW] ~ ~ ~ ~ 0",
        "execute if score $$fdir db matches 2 at @e[tag=DS] positioned ~.5 ~-1 ~3.5 facing entity @e[tag=DS,limit=1] feet run tp @a[tag=DW] ~ ~ ~ ~ 0",
        "execute if score $$fdir db matches 3 at @e[tag=DS] positioned ~.5 ~-1 ~-2.5 facing entity @e[tag=DS,limit=1] feet run tp @a[tag=DW] ~ ~ ~ ~ 0",
        "execute if score $$found db matches 1 if score $$fdir db matches -1 at @e[tag=DS] positioned ~2.5 ~-1 ~.5 facing entity @e[tag=DS,limit=1] feet run tp @a[tag=DW] ~ ~ ~ ~ 0",
        "execute if score $$found db matches 1 store result score SX db run data get entity @e[tag=DS,limit=1] Pos[0] 1",
        "execute if score $$found db matches 1 store result score SY db run data get entity @e[tag=DS,limit=1] Pos[1] 1",
        "execute if score $$found db matches 1 store result score SZ db run data get entity @e[tag=DS,limit=1] Pos[2] 1",
    ]

    cmds.append("execute if score $$found db matches 1 at @e[tag=DM] run forceload add ~-48 ~-48 ~47 ~47")
    _wait_box_loaded(cmds, "DM", -48, -48, 47, 47, extra_cond="if score $$found db matches 1")

    for rot_idx, (bdeg, _, _, wb_rel, _, _, _, _) in enumerate(STABLES_ROTATIONS):
        checks = []
        for lp, blk in WALL_BASE_FINGERPRINT:
            rx, ry, rz = _rot(lp, bdeg)
            ox, oy, oz = wb_rel[0] + rx, wb_rel[1] + ry, wb_rel[2] + rz
            checks.append(f"if block ~{ox} ~{oy} ~{oz} {blk}")
        cond = " ".join(checks)
        cmds.append(f"execute if score $$found db matches 1 at @e[tag=DM] {cond} run scoreboard players set $$rot db {rot_idx}")
        cmds.append(f"execute if score $$found db matches 1 at @e[tag=DM] {cond} run scoreboard players set $$btype db 1")

    for rot_idx, (_, wb_deg, wb_rel, _) in enumerate(HOUSING_ROTATIONS):
        checks = []
        for lp, blk in HOUSING_FINGERPRINT:
            rx, ry, rz = _rot(lp, wb_deg)
            ox, oy, oz = wb_rel[0] + rx, wb_rel[1] + ry, wb_rel[2] + rz
            checks.append(f"if block ~{ox} ~{oy} ~{oz} {blk}")
        cond = " ".join(checks)
        cmds.append(f"execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] {cond} run scoreboard players set $$rot db {rot_idx}")
        cmds.append(f"execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] {cond} run scoreboard players set $$btype db 2")

    for rot_idx, (bdeg, tw_deg, tw_rel, _) in enumerate(TREASURE_ROTATIONS):
        sp = _rot((18, 7, 26), bdeg)
        ch = _rot((18, 8, 26), bdeg)
        l1 = _rot((12, 0, 2), tw_deg)
        l2 = _rot((12, 0, 11), tw_deg)
        cond = (
            f"if block ~{sp[0]} ~{sp[1]} ~{sp[2]} spawner "
            f"if block ~{ch[0]} ~{ch[1]} ~{ch[2]} chain "
            f"if block ~{tw_rel[0] + l1[0]} ~{tw_rel[1] + l1[1]} ~{tw_rel[2] + l1[2]} lantern "
            f"if block ~{tw_rel[0] + l2[0]} ~{tw_rel[1] + l2[1]} ~{tw_rel[2] + l2[2]} lantern"
        )
        cmds.append(f"execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] {cond} run scoreboard players set $$rot db {rot_idx}")
        cmds.append(f"execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] {cond} run scoreboard players set $$btype db 3")

    for rot_idx, (bdeg, _, _) in enumerate(BRIDGE_ROTATIONS):
        checks = []
        for lp, blk in BRIDGE_FINGERPRINT:
            rx, ry, rz = _rot(lp, bdeg)
            checks.append(f"if block ~{rx} ~{ry} ~{rz} {blk}")
        cond = " ".join(checks)
        cmds.append(f"execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] {cond} run scoreboard players set $$rot db {rot_idx}")
        cmds.append(f"execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] {cond} run scoreboard players set $$btype db 4")

    for rot_idx, (_, _, _, _, lw_rel, rw_rel, _, _) in enumerate(STABLES_ROTATIONS):
        for rel in (lw_rel, rw_rel):
            cmds.append(
                f"execute if score $$btype db matches 1 if score $$rot db matches {rot_idx} at @e[tag=DM] run summon armor_stand ~{rel[0]} ~{rel[1]} ~{rel[2]} {{Tags:[DGAP],Marker:1b,Invisible:1b}}"
            )

    cmds += [
        "tag @e[tag=DGAP,sort=random,limit=1] add DSPAWN",
        "kill @e[tag=DGAP,tag=!DSPAWN]",
        "execute if score $$btype db matches 1 at @e[tag=DSPAWN] run setblock ~ ~-1 ~ air",
    ]
    for rot_idx, (_, _, sw_rot_name, _, _, _, _, _) in enumerate(STABLES_ROTATIONS):
        cmds.append(
            f'execute if score $$btype db matches 1 if score $$rot db matches {rot_idx} at @e[tag=DSPAWN] run setblock ~ ~-2 ~ structure_block{{mode:"LOAD",name:"minecraft:bastion/hoglin_stable/walls/side_wall_1",rotation:"{sw_rot_name}",posY:2,ignoreEntities:1b}}'
        )
    cmds += [
        "execute if score $$btype db matches 1 at @e[tag=DSPAWN] run setblock ~ ~-1 ~ redstone_block",
        "execute if score $$btype db matches 1 run data merge storage pk {H:1}",
        "execute if score $$btype db matches 1 at @e[tag=DSPAWN] run setblock ~ ~-1 ~ blackstone",
        "execute if score $$btype db matches 1 at @e[tag=DSPAWN] run setblock ~ ~-2 ~ blackstone",
    ]

    for rot_idx, (_, sw_deg, _, _, _, _, jbox, lead_yaw) in enumerate(STABLES_ROTATIONS):
        x1, y1, z1, x2, y2, z2 = jbox
        cmds.append(
            f"execute if score $$btype db matches 1 if score $$rot db matches {rot_idx} at @e[tag=DSPAWN] run fill ~{x1} ~{y1} ~{z1} ~{x2} ~{y2} ~{z2} polished_blackstone_bricks replace jigsaw"
        )
        for lp, bid in GOOD_GAP_EDITS:
            rx, ry, rz = _rot(lp, sw_deg)
            short_bid = bid.replace("minecraft:", "")
            cmds.append(
                f"execute if score $$btype db matches 1 if score $$rot db matches {rot_idx} at @e[tag=DSPAWN] run setblock ~{rx} ~{ry} ~{rz} {short_bid}"
            )
        sx, sy, sz = _rot(SPAWN_LOCAL, sw_deg)
        tx, ty, tz = f"{sx + 0.5:g}", sy + 1, f"{sz + 0.5:g}"
        cmds.append(
            f"execute if score $$btype db matches 1 if score $$rot db matches {rot_idx} at @e[tag=DSPAWN] run tp @a[tag=DL] ~{tx} ~{ty} ~{tz} {lead_yaw} 0"
        )

    for rot_idx, (_, wb_deg, wb_rel, lead_yaw) in enumerate(HOUSING_ROTATIONS):
        cmds.append(
            f"execute if score $$btype db matches 2 if score $$rot db matches {rot_idx} at @e[tag=DM] run summon armor_stand ~{wb_rel[0]} ~{wb_rel[1]} ~{wb_rel[2]} {{Tags:[DHWB],Marker:1b,Invisible:1b}}"
        )
        for p1, p2, bid in HOUSING_EDITS:
            short_bid = bid.replace("minecraft:", "")
            r1 = _rot(p1, wb_deg)
            if p1 == p2:
                cmds.append(
                    f"execute if score $$btype db matches 2 if score $$rot db matches {rot_idx} at @e[tag=DHWB] run setblock ~{r1[0]} ~{r1[1]} ~{r1[2]} {short_bid}"
                )
            else:
                r2 = _rot(p2, wb_deg)
                cmds.append(
                    f"execute if score $$btype db matches 2 if score $$rot db matches {rot_idx} at @e[tag=DHWB] run fill ~{r1[0]} ~{r1[1]} ~{r1[2]} ~{r2[0]} ~{r2[1]} ~{r2[2]} {short_bid}"
                )
        sx, sy, sz = _rot(HOUSING_SPAWN_LOCAL, wb_deg)
        tx, ty, tz = f"{sx + 0.5:g}", sy + 1, f"{sz + 0.5:g}"
        cmds.append(
            f"execute if score $$btype db matches 2 if score $$rot db matches {rot_idx} at @e[tag=DHWB] run tp @a[tag=DL] ~{tx} ~{ty} ~{tz} {lead_yaw} 0"
        )

    for rot_idx, (_, tw_deg, tw_rel, lead_yaw) in enumerate(TREASURE_ROTATIONS):
        cmds.append(
            f"execute if score $$btype db matches 3 if score $$rot db matches {rot_idx} at @e[tag=DM] run summon armor_stand ~{tw_rel[0]} ~{tw_rel[1]} ~{tw_rel[2]} {{Tags:[DTW],Marker:1b,Invisible:1b}}"
        )
        for lp, bid in TREASURE_EDITS:
            rx, ry, rz = _rot(lp, tw_deg)
            short_bid = bid.replace("minecraft:", "")
            cmds.append(
                f"execute if score $$btype db matches 3 if score $$rot db matches {rot_idx} at @e[tag=DTW] run setblock ~{rx} ~{ry} ~{rz} {short_bid}"
            )
        sx, sy, sz = _rot(TREASURE_SPAWN_LOCAL, tw_deg)
        tx, ty, tz = f"{sx + 0.5:g}", sy + 1, f"{sz + 0.5:g}"
        cmds.append(
            f"execute if score $$btype db matches 3 if score $$rot db matches {rot_idx} at @e[tag=DTW] run tp @a[tag=DL] ~{tx} ~{ty} ~{tz} {lead_yaw} 0"
        )

    for rot_idx, (bdeg, lr_rel, lead_yaw) in enumerate(BRIDGE_ROTATIONS):
        cmds.append(
            f"execute if score $$btype db matches 4 if score $$rot db matches {rot_idx} at @e[tag=DM] run summon armor_stand ~{lr_rel[0]} ~{lr_rel[1]} ~{lr_rel[2]} {{Tags:[DBR],Marker:1b,Invisible:1b}}"
        )
        for p1, p2, bid in BRIDGE_EDITS:
            short_bid = bid.replace("minecraft:", "")
            r1 = _rot(p1, bdeg)
            if p1 == p2:
                cmds.append(
                    f"execute if score $$btype db matches 4 if score $$rot db matches {rot_idx} at @e[tag=DBR] run setblock ~{r1[0]} ~{r1[1]} ~{r1[2]} {short_bid}"
                )
            else:
                r2 = _rot(p2, bdeg)
                cmds.append(
                    f"execute if score $$btype db matches 4 if score $$rot db matches {rot_idx} at @e[tag=DBR] run fill ~{r1[0]} ~{r1[1]} ~{r1[2]} ~{r2[0]} ~{r2[1]} ~{r2[2]} {short_bid}"
                )
        sx, sy, sz = _rot(BRIDGE_SPAWN_LOCAL, bdeg)
        tx, ty, tz = f"{sx + 0.5:g}", sy + 1, f"{sz + 0.5:g}"
        cmds.append(
            f"execute if score $$btype db matches 4 if score $$rot db matches {rot_idx} at @e[tag=DBR] run tp @a[tag=DL] ~{tx} ~{ty} ~{tz} {lead_yaw} 0"
        )

    cmds += [
        'execute if score $$btype db matches 1 run tellraw @a [{"text":"[Duos] ","color":"gold"},{"text":"Stables: ","color":"green"},{"score":{"name":"BX","objective":"db"}}," ",{"score":{"name":"BZ","objective":"db"}}]',
        'execute if score $$btype db matches 2 run tellraw @a [{"text":"[Duos] ","color":"gold"},{"text":"Housing: ","color":"green"},{"score":{"name":"BX","objective":"db"}}," ",{"score":{"name":"BZ","objective":"db"}}]',
        'execute if score $$btype db matches 3 run tellraw @a [{"text":"[Duos] ","color":"gold"},{"text":"Treasure: ","color":"green"},{"score":{"name":"BX","objective":"db"}}," ",{"score":{"name":"BZ","objective":"db"}}]',
        'execute if score $$btype db matches 4 run tellraw @a [{"text":"[Duos] ","color":"gold"},{"text":"Bridge: ","color":"green"},{"score":{"name":"BX","objective":"db"}}," ",{"score":{"name":"BZ","objective":"db"}}]',
        "execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] run fill ~-1 ~25 ~-1 ~1 ~25 ~1 blackstone",
        "execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] run fill ~-1 ~26 ~-1 ~1 ~28 ~1 air",
        "execute if score $$found db matches 1 if score $$btype db matches -1 at @e[tag=DM] run tp @a[tag=DL] ~.5 ~26 ~.5",
        'execute if score $$found db matches 1 if score $$btype db matches -1 run tellraw @a [{"text":"[Duos] ","color":"gold"},{"text":"Other bastion: ","color":"yellow"},{"score":{"name":"BX","objective":"db"}}," ",{"score":{"name":"BZ","objective":"db"}}]',
        'execute if score $$found db matches 1 run tellraw @a ["Spawner: ",{"score":{"name":"SX","objective":"db"}}," ",{"score":{"name":"SY","objective":"db"}}," ",{"score":{"name":"SZ","objective":"db"}}," (",{"score":{"name":"FC","objective":"db"}},"c)"]',
        "effect clear @a resistance",
        'execute if data storage pk {T:["minecraft:grass_block"]} run gamemode creative @a',
        'execute if data storage pk {T:["minecraft:iron_sword"]} run gamemode survival @a',
        'execute if data storage pk {T:["minecraft:map"]} run gamemode adventure @a',
        'execute if data storage pk {T:["minecraft:ender_eye"]} run gamemode spectator @a',
        "kill @e[tag=DM]",
        "kill @e[tag=DFM]",
        "kill @e[tag=DS]",
        "kill @e[tag=DGAP]",
        "kill @e[tag=DSPAWN]",
        "kill @e[tag=DHWB]",
        "kill @e[tag=DTW]",
        "kill @e[tag=DBR]",
        "kill @e[tag=DC]",
        "kill @e[tag=DP]",
        "execute in the_nether run forceload remove all",
        "scoreboard objectives remove db",
        "scoreboard objectives remove dbx",
        "scoreboard objectives remove dbz",
        "scoreboard objectives remove dfx",
        "scoreboard objectives remove dfz",
        "scoreboard objectives remove dbs",
    ]
    for r_idx in range(len(PROBE_RINGS)):
        cmds.append(f"data remove storage db lb{r_idx}")
        cmds.append(f"data remove storage db lf{r_idx}")
    cmds += [
        "data remove storage db lbm",
        "data remove storage db lff",
        "data remove storage db J0",
        "data remove storage db J1",
        "data remove storage db J2",
    ]
    return cmds


def build_duos_bastion_fort_barrel():
    lead_hotbar = [
        db._make_item(0, "minecraft:iron_axe", 1, damage=0),
        db._make_item(1, "minecraft:iron_pickaxe", 1, damage=0),
        db._make_item(2, "minecraft:iron_shovel", 1, damage=0),
        db._make_item(3, "minecraft:oak_boat", 1),
        db._make_item(4, "minecraft:soul_sand", 64),
        db._make_item(5, "minecraft:gravel", 64),
        db._make_item(6, "minecraft:splash_potion", 1, potion="minecraft:fire_resistance"),
        db._make_item(7, "minecraft:ender_pearl", 16),
        db._make_item(8, "minecraft:cooked_salmon", 5),
        db._make_item(9, "minecraft:flint_and_steel", 1, damage=0),
    ]
    lead_inner = [
        db._make_item(0, "minecraft:obsidian", 22),
        db._make_item(1, "minecraft:ender_pearl", 8),
        db._make_item(2, "minecraft:cooked_cod", 2),
        db._make_item(3, "minecraft:splash_potion", 1, potion="minecraft:fire_resistance"),
        db._make_item(4, "minecraft:potion", 1, potion="minecraft:fire_resistance"),
        db._make_item(5, "minecraft:string", 64),
        db._make_item(6, "minecraft:crafting_table", 1),
        db._make_item(7, "minecraft:stick", 2),
        db._make_item(8, "minecraft:oak_planks", 18),
        db._make_item(9, "minecraft:lava_bucket", 1),
        db._make_item(10, "minecraft:nether_bricks", 64),
        db._make_item(11, "minecraft:crying_obsidian", 24),
        db._make_item(12, "minecraft:glowstone_dust", 48),
    ]

    wing_hotbar = [
        db._make_item(0, "minecraft:stone_axe", 1, damage=0),
        db._make_item(1, "minecraft:stone_pickaxe", 1, damage=0),
        db._make_item(2, "minecraft:stone_shovel", 1, damage=0),
        db._make_item(3, "minecraft:oak_boat", 1),
        db._make_item(4, "minecraft:netherrack", 12),
        db._make_item(5, "minecraft:lava_bucket", 1),
    ]
    wing_inner = [
        db._make_item(0, "minecraft:blaze_rod", 4),
        db._make_item(1, "minecraft:oak_planks", 38),
        db._make_item(2, "minecraft:cooked_porkchop", 3),
        db._make_item(3, "minecraft:cooked_mutton", 2),
        db._make_item(4, "minecraft:cooked_beef", 3),
        db._make_item(5, "minecraft:nether_bricks", 37),
        db._make_item(6, "minecraft:gravel", 4),
    ]

    barrel_items = [
        db._make_player_container(0, "minecraft:chest", "Lead", lead_hotbar),
        db._make_player_container(1, "minecraft:white_shulker_box", "Lead", lead_inner),
        db._make_player_container(2, "minecraft:chest", "Wing", wing_hotbar),
        db._make_player_container(3, "minecraft:white_shulker_box", "Wing", wing_inner),
        db._make_item(4, "minecraft:iron_sword"),
        db._make_item(5, "minecraft:golden_helmet"),
        db._make_book_item(6, "AUTO", "Give Lead post-bastion gear and Wing offhand shield", build_duos_bastion_fort_gear_commands()),
        db._make_book_item(7, "AUTO", "Find bastion + fortress (<17c), prep bastion & blaze spawner, spawn Lead & Wing", build_duos_bastion_fort_commands()),
    ]

    return db.nbt_compound([
        ("id", db.nbt_str("minecraft:barrel")),
        ("Count", db.nbt_byte(1)),
        ("tag", db.nbt_compound([
            ("RepairCost", db.nbt_int(0)),
            ("BlockEntityTag", db.nbt_compound([
                ("Items", db.nbt_list(db.TAG_COMPOUND, barrel_items)),
                ("id", db.nbt_str("minecraft:barrel")),
                ("CustomName", db.nbt_str('{"text":"Duos Bastion-Fort"}')),
            ])),
            ("display", db.nbt_compound([
                ("Lore", db.nbt_list(db.TAG_STRING, [db.nbt_str('"(+NBT)"')])),
                ("Name", db.nbt_str('{"text":"Duos Bastion-Fort"}')),
            ])),
        ])),
    ])
