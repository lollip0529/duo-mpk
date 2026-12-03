"""Build the Duos Blind preset, AUTO books, give-mpk.txt, and hotbar.nbt.

Run: python duos_blind.py
"""
import contextlib
import io
import os
import struct

import mpk


TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


def read_nbt(buf):
    pos = 0

    def r(fmt):
        nonlocal pos
        sz = struct.calcsize(fmt)
        val = struct.unpack_from(fmt, buf, pos)
        pos += sz
        return val[0] if len(val) == 1 else val

    def rstr():
        nonlocal pos
        n = r('>H')
        s = buf[pos:pos + n].decode('utf-8')
        pos += n
        return s

    def rpayload(t):
        nonlocal pos
        if t == TAG_BYTE:
            return (t, r('>b'))
        if t == TAG_SHORT:
            return (t, r('>h'))
        if t == TAG_INT:
            return (t, r('>i'))
        if t == TAG_LONG:
            return (t, r('>q'))
        if t == TAG_FLOAT:
            return (t, r('>f'))
        if t == TAG_DOUBLE:
            return (t, r('>d'))
        if t == TAG_BYTE_ARRAY:
            n = r('>i')
            b = buf[pos:pos + n]
            pos += n
            return (t, b)
        if t == TAG_STRING:
            return (t, rstr())
        if t == TAG_LIST:
            et = r('>B')
            n = r('>i')
            return (t, (et, [rpayload(et) for _ in range(n)]))
        if t == TAG_COMPOUND:
            entries = []
            while True:
                ct = r('>B')
                if ct == TAG_END:
                    break
                name = rstr()
                entries.append((name, rpayload(ct)))
            return (t, entries)
        if t == TAG_INT_ARRAY:
            n = r('>i')
            return (t, [r('>i') for _ in range(n)])
        if t == TAG_LONG_ARRAY:
            n = r('>i')
            return (t, [r('>q') for _ in range(n)])
        raise ValueError(f'unknown nbt tag {t}')

    root_type = r('>B')
    root_name = rstr()
    return root_name, rpayload(root_type)


def write_nbt(root_name, root_node):
    out = bytearray()

    def wstr(s):
        b = s.encode('utf-8')
        out.extend(struct.pack('>H', len(b)))
        out.extend(b)

    def wpayload(node):
        t, v = node
        if t == TAG_BYTE:
            out.extend(struct.pack('>b', v))
        elif t == TAG_SHORT:
            out.extend(struct.pack('>h', v))
        elif t == TAG_INT:
            out.extend(struct.pack('>i', v))
        elif t == TAG_LONG:
            out.extend(struct.pack('>q', v))
        elif t == TAG_FLOAT:
            out.extend(struct.pack('>f', v))
        elif t == TAG_DOUBLE:
            out.extend(struct.pack('>d', v))
        elif t == TAG_BYTE_ARRAY:
            out.extend(struct.pack('>i', len(v)))
            out.extend(v)
        elif t == TAG_STRING:
            wstr(v)
        elif t == TAG_LIST:
            et, items = v
            out.extend(struct.pack('>Bi', et, len(items)))
            for it in items:
                wpayload(it)
        elif t == TAG_COMPOUND:
            for k, val in v:
                out.extend(struct.pack('>B', val[0]))
                wstr(k)
                wpayload(val)
            out.append(TAG_END)
        elif t == TAG_INT_ARRAY:
            out.extend(struct.pack('>i', len(v)))
            for x in v:
                out.extend(struct.pack('>i', x))
        elif t == TAG_LONG_ARRAY:
            out.extend(struct.pack('>i', len(v)))
            for x in v:
                out.extend(struct.pack('>q', x))
        else:
            raise ValueError(f'unknown nbt tag {t}')

    out.append(root_node[0])
    wstr(root_name)
    wpayload(root_node)
    return bytes(out)


def nbt_compound(fields):
    return (TAG_COMPOUND, list(fields))


def nbt_list(elem_type, items):
    return (TAG_LIST, (elem_type, list(items)))


def nbt_byte(v):
    return (TAG_BYTE, v)


def nbt_int(v):
    return (TAG_INT, v)


def nbt_str(v):
    return (TAG_STRING, v)


def compound_get(comp, key):
    for k, v in comp[1]:
        if k == key:
            return v
    return None


def compound_set(comp, key, val):
    entries = comp[1]
    for i, (k, _) in enumerate(entries):
        if k == key:
            entries[i] = (key, val)
            return
    entries.append((key, val))


def build_duos_post_bastion_commands():
    return [
        "scoreboard players set !m pk 3",
        "execute as @a store result score @s pk run data get entity @e[limit=1,sort=random] UUID[0]",
        "execute as @a run scoreboard players operation @s pk %= !m pk",
        "effect clear @a fire_resistance",
        "effect give @a fire_resistance 120",
        "effect give @a[scores={pk=1}] fire_resistance 150",
        "effect give @a[scores={pk=2}] fire_resistance 180",
        "execute as @a store result score @s pk run data get entity @e[limit=1,sort=random] UUID[1]",
        "execute as @a run scoreboard players operation @s pk %= !m pk",
        "replaceitem entity @a[scores={pk=0}] armor.head golden_helmet",
        "replaceitem entity @a[scores={pk=1}] armor.chest golden_chestplate",
        "replaceitem entity @a[scores={pk=2}] armor.legs golden_leggings",
        "item replace entity @a[scores={pk=0}] armor.head with golden_helmet",
        "item replace entity @a[scores={pk=1}] armor.chest with golden_chestplate",
        "item replace entity @a[scores={pk=2}] armor.legs with golden_leggings",
        "scoreboard players set !m pk 10",
        "execute as @a store result score @s pk run data get entity @e[limit=1,sort=random] UUID[2]",
        "execute as @a run scoreboard players operation @s pk %= !m pk",
        "replaceitem entity @a[scores={pk=1..}] armor.feet iron_boots{Enchantments:[{id:soul_speed,lvl:1}]}",
        "replaceitem entity @a[scores={pk=3..}] armor.feet iron_boots{Enchantments:[{id:soul_speed,lvl:2}]}",
        "replaceitem entity @a[scores={pk=6..}] armor.feet iron_boots{Enchantments:[{id:soul_speed,lvl:3}]}",
        "item replace entity @a[scores={pk=1..}] armor.feet with iron_boots{Enchantments:[{id:soul_speed,lvl:1}]}",
        "item replace entity @a[scores={pk=3..}] armor.feet with iron_boots{Enchantments:[{id:soul_speed,lvl:2}]}",
        "item replace entity @a[scores={pk=6..}] armor.feet with iron_boots{Enchantments:[{id:soul_speed,lvl:3}]}",
    ]


def _trilat_block(d):
    two_d = 2 * d
    add_pos = d * d + d
    sub_neg = d * d - d
    cmds = [
        "scoreboard players operation $$D2 db = $$D db",
        "scoreboard players operation $$D2 db *= $$D db",
        "scoreboard players operation $$t db = $$dE db",
        "scoreboard players operation $$t db *= $$dE db",
        "scoreboard players operation $$oxE db = $$D2 db",
        "scoreboard players operation $$oxE db -= $$t db",
        f"scoreboard players add $$oxE db {add_pos}",
        f"scoreboard players operation $$oxE db /= ~{two_d} db",
        "scoreboard players operation $$t db = $$dW db",
        "scoreboard players operation $$t db *= $$dW db",
        "scoreboard players operation $$oxW db = $$t db",
        "scoreboard players operation $$oxW db -= $$D2 db",
        f"scoreboard players remove $$oxW db {sub_neg}",
        f"scoreboard players operation $$oxW db /= ~{two_d} db",
        "scoreboard players operation $$t db = $$dS db",
        "scoreboard players operation $$t db *= $$dS db",
        "scoreboard players operation $$ozS db = $$D2 db",
        "scoreboard players operation $$ozS db -= $$t db",
        f"scoreboard players add $$ozS db {add_pos}",
        f"scoreboard players operation $$ozS db /= ~{two_d} db",
        "scoreboard players operation $$t db = $$dN db",
        "scoreboard players operation $$t db *= $$dN db",
        "scoreboard players operation $$ozN db = $$t db",
        "scoreboard players operation $$ozN db -= $$D2 db",
        f"scoreboard players remove $$ozN db {sub_neg}",
        f"scoreboard players operation $$ozN db /= ~{two_d} db",
        "scoreboard players set $$be db 2000000000",
    ]
    for ox_var in ("$$oxE", "$$oxW"):
        for oz_var in ("$$ozS", "$$ozN"):
            cmds += [
                f"scoreboard players operation $$e db = {ox_var} db",
                f"scoreboard players operation $$e db *= {ox_var} db",
                f"scoreboard players operation $$t db = {oz_var} db",
                f"scoreboard players operation $$t db *= {oz_var} db",
                "scoreboard players operation $$e db += $$t db",
                "scoreboard players operation $$e db -= $$D2 db",
                "execute if score $$e db matches ..-1 run scoreboard players operation $$e db *= ~-1 db",
                "execute if score $$e db < $$be db run scoreboard players operation $$be db = $$e db",
                f"execute if score $$e db = $$be db run scoreboard players operation $$ox db = {ox_var} db",
                f"execute if score $$e db = $$be db run scoreboard players operation $$oz db = {oz_var} db",
            ]
    return cmds


def _locate_list(tag, prefix, d, loc_cmd):
    p = f"execute as @e[tag={tag},limit=1] at @s {prefix}".rstrip()
    return [
        f"{p} store result score $$D db run {loc_cmd}",
        f"{p} positioned ~{d} ~ ~ store result score $$dE db run {loc_cmd}",
        f"{p} positioned ~-{d} ~ ~ store result score $$dW db run {loc_cmd}",
        f"{p} positioned ~ ~ ~{d} store result score $$dS db run {loc_cmd}",
        f"{p} positioned ~ ~ ~-{d} store result score $$dN db run {loc_cmd}",
    ]


def build_duos_blind_commands():
    cmds = [
        'tellraw @a [{"text":"[Duos Blind] ","color":"gold","bold":true},{"text":"Searching for a valid blaze spawner (preferring first ring)...","color":"yellow"}]',
        "execute unless entity @a[tag=DL] run tag @a[sort=arbitrary,limit=1] add DL",
        "execute unless entity @a[tag=DW] run tag @a[tag=!DL,sort=arbitrary,limit=1] add DW",
        "gamemode creative @a",
        "effect give @a resistance 20 9 true",
        "scoreboard objectives add db dummy",
        "scoreboard objectives add dbx dummy",
        "scoreboard objectives add dbz dummy",
        "scoreboard objectives add dbs dummy",
        "scoreboard players set ~16 db 16",
        "scoreboard players set ~32 db 32",
        "scoreboard players set ~40 db 40",
        "scoreboard players set ~64 db 64",
        "scoreboard players set ~-1 db -1",
        "scoreboard players set $$found db 0",
        "data remove storage db l32",
        "data remove storage db l16",
    ]

    for key, tag, prefix, d in (
        ("l32", "DF", "positioned ^ ^ ^240", 32),
        ("l16", "DM", "", 16),
    ):
        cmds.append(f"data modify storage db {key} set value []")
        for s in _locate_list(tag, prefix, d, "locate structure fortress"):
            cmds.append(f'data modify storage db {key} append value "{mpk.escape(s, "d")}"')
        for idx, s in enumerate(_locate_list(tag, prefix, d, "locate fortress")):
            cmds.append(f'execute if score ?L1 pk matches 0 run data modify storage db {key}[{idx}] set value "{mpk.escape(s, "d")}"')
        for idx, s in enumerate(_locate_list(tag, prefix, d, "locate Fortress")):
            cmds.append(f'execute if score ?L2 pk matches 0 run data modify storage db {key}[{idx}] set value "{mpk.escape(s, "d")}"')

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

    for angle in range(0, 360, 45):
        cmds.append(f"execute in the_nether run summon armor_stand 0 128 0 {{Tags:[DP],Marker:1b,Invisible:1b,Rotation:[{angle}f,0f]}}")

    cmds += [
        "data modify storage db J0 set from storage pk I[0]",
        "tag @e[tag=DP,tag=!DD,limit=1] add DF",
        "data modify storage pk I[0] insert 1 from storage db l32[0]",
        "data modify storage pk I[0] insert 1 from storage db l32[1]",
        "data modify storage pk I[0] insert 1 from storage db l32[2]",
        "data modify storage pk I[0] insert 1 from storage db l32[3]",
        "data modify storage pk I[0] insert 1 from storage db l32[4]",
    ]
    cmds += _trilat_block(32)
    cmds += [
        "execute as @e[tag=DF] at @s run tp @s ^ ^ ^.240",
        "execute as @e[tag=DF] store result score $$px db run data get entity @s Pos[0] 1000",
        "execute as @e[tag=DF] store result score $$pz db run data get entity @s Pos[2] 1000",
        "execute as @e[tag=DF] run tp @s 0 128 0",
        "scoreboard players operation $$fx db = $$px db",
        "scoreboard players operation $$fx db += $$ox db",
        "scoreboard players operation $$fz db = $$pz db",
        "scoreboard players operation $$fz db += $$oz db",
        "scoreboard players operation $$fx db /= ~16 db",
        "scoreboard players operation $$fx db *= ~16 db",
        "scoreboard players operation $$fz db /= ~16 db",
        "scoreboard players operation $$fz db *= ~16 db",
        "scoreboard players operation @e[tag=DF] dbx = $$fx db",
        "scoreboard players operation @e[tag=DF] dbz = $$fz db",
        "scoreboard players operation $$r2 db = $$fx db",
        "scoreboard players operation $$r2 db *= $$fx db",
        "scoreboard players operation $$t db = $$fz db",
        "scoreboard players operation $$t db *= $$fz db",
        "scoreboard players operation $$r2 db += $$t db",
        "scoreboard players operation $$sc db = $$r2 db",
        "scoreboard players remove $$sc db 57600",
        "execute if score $$sc db matches ..-1 run scoreboard players operation $$sc db *= ~-1 db",
        "execute unless score $$r2 db matches 25600..123904 run scoreboard players add $$sc db 1000000",
        "scoreboard players operation $$lim db = $$D db",
        "scoreboard players add $$lim db 16",
        "scoreboard players operation $$lim db *= ~40 db",
        "execute if score $$be db > $$lim db run scoreboard players add $$sc db 10000000",
        "scoreboard players operation @e[tag=DF] dbs = $$sc db",
        "tag @e[tag=DF] add DD",
        "tag @e[tag=DF] remove DF",
        "execute if entity @e[tag=DP,tag=!DD] run data modify storage pk I[0] set from storage db J0",
    ]

    cmds += [
        "data modify storage db J0 set from storage pk I[0]",
        "scoreboard players set $$min db 2000000000",
        "execute as @e[tag=DP] run scoreboard players operation $$min db < @s dbs",
        "execute as @e[tag=DP] if score @s dbs = $$min db run tag @s add DF",
        "tag @e[tag=DF,limit=1] add DF1",
        "scoreboard players operation $$FX db = @e[tag=DF1,limit=1] dbx",
        "scoreboard players operation $$FZ db = @e[tag=DF1,limit=1] dbz",
        "kill @e[tag=DF1]",
        "tag @e[tag=DF] remove DF",
        "execute as @e[tag=DP] run scoreboard players operation @s db = @s dbx",
        "execute as @e[tag=DP] run scoreboard players operation @s db -= $$FX db",
        "execute as @e[tag=DP,scores={db=-48..48}] run tag @s add DDX",
        "execute as @e[tag=DDX] run scoreboard players operation @s db = @s dbz",
        "execute as @e[tag=DDX] run scoreboard players operation @s db -= $$FZ db",
        "kill @e[tag=DDX,scores={db=-48..48}]",
        "tag @e[tag=DDX] remove DDX",
        "kill @e[tag=DM]",
        "execute in the_nether run summon armor_stand 0 128 0 {Tags:[DM],Marker:1b,Invisible:1b}",
        "scoreboard players operation $$wx db = $$FX db",
        "scoreboard players operation $$wz db = $$FZ db",
        "scoreboard players set $$ref db 0",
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
        cond = f"{step}.." if step > 0 else f"..{step}"
        dx = f"~{step}" if axis == "x" else "~"
        dz = f"~{step}" if axis == "z" else "~"
        op = f"remove {var} db {step}" if step > 0 else f"add {var} db {-step}"
        cmds += [
            f"execute if score $$st db matches 0 if score {var} db matches {cond} at @e[tag=DM] run forceload add {dx} {dz}",
            f"execute if score $$st db matches 0 if score {var} db matches {cond} at @e[tag=DM] run tp @e[tag=DM] {dx} ~ {dz}",
            f"execute if score $$st db matches 0 if score {var} db matches {cond} run scoreboard players {op}",
            f"execute if score $$st db matches 0 unless score {var} db matches {cond} run scoreboard players set $$tmp db 0",
        ]
        cmds.pop()
        cmds.pop()
        cmds += [
            f"execute if score $$st db matches 0 if score {var} db matches {cond} run scoreboard players set $$st db 1",
            f"execute if score $$st db matches 1 if score {var} db matches {cond} run scoreboard players {op}",
        ]
        cmds.pop()
        cmds.pop()
        cmds += [
            f"execute if score $$st db matches 0 if score {var} db matches {cond} run scoreboard players set $$st db 2",
            f"execute if score $$st db matches 2 run scoreboard players {op}",
            "execute if score $$st db matches 2 run scoreboard players set $$st db 1",
        ]

    cmds += [
        "data modify storage db J2 set from storage pk I[0]",
        "execute if score ?A pk matches 0 unless entity @e[tag=DM] run data merge storage pk {H:1}",
        "execute if score ?A pk matches 0 unless entity @e[tag=DM] run data modify storage pk I[0] set from storage db J2",
        "execute if score $$st db matches 1 run data modify storage pk I[0] set from storage db J1",
        "execute if score $$ref db matches 0 run data modify storage pk I[0] insert 1 from storage db l16[0]",
        "scoreboard players set $$needr db 0",
        "execute if score $$ref db matches 0 if score $$D db matches 17.. run scoreboard players set $$needr db 1",
        "scoreboard players set $$ref db 1",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db l16[1]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db l16[2]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db l16[3]",
        "execute if score $$needr db matches 1 run data modify storage pk I[0] insert 1 from storage db l16[4]",
    ]
    cmds += [f"execute if score $$needr db matches 1 run {c}" if not c.startswith("execute ") else c.replace("execute ", "execute if score $$needr db matches 1 ", 1) for c in _trilat_block(16)]
    cmds += [
        "execute if score $$needr db matches 1 run scoreboard players operation $$wx db = $$ox db",
        "execute if score $$needr db matches 1 run scoreboard players operation $$wz db = $$oz db",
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
        "execute at @e[tag=DM] run forceload add ~-16 ~-16 ~15 ~15",
        "execute at @e[tag=DM] run tp @e[tag=DM] ~-16 ~ ~-16",
        "data modify storage db J2 set from storage pk I[0]",
        "execute if score ?A pk matches 0 unless entity @e[tag=DM] run data merge storage pk {H:1}",
        "execute if score ?A pk matches 0 unless entity @e[tag=DM] run data modify storage pk I[0] set from storage db J2",
        "scoreboard players set $$sn db 0",
        "scoreboard players set $$sdir db 0",
        "scoreboard players set $$slen db 1",
        "scoreboard players set $$scnt db 0",
        "scoreboard players set $$sturn db 0",
        "data modify storage db J1 set from storage pk I[0]",
        "execute at @e[tag=DM] run forceload add ~0 ~0 ~31 ~31",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$ld db 0",
        "execute if score ?A pk matches 0 at @e[tag=DM] unless blocks ~0 0 ~0 ~0 0 ~0 ~0 0 ~0 all run scoreboard players set $$ld db 1",
        "execute if score ?A pk matches 0 at @e[tag=DM] unless blocks ~31 0 ~0 ~31 0 ~0 ~31 0 ~0 all run scoreboard players set $$ld db 1",
        "execute if score ?A pk matches 0 at @e[tag=DM] unless blocks ~0 0 ~31 ~0 0 ~31 ~0 0 ~31 all run scoreboard players set $$ld db 1",
        "execute if score ?A pk matches 0 at @e[tag=DM] unless blocks ~31 0 ~31 ~31 0 ~31 ~31 0 ~31 all run scoreboard players set $$ld db 1",
        "execute if score $$ld db matches 1 run data merge storage pk {H:1}",
        "execute if score $$ld db matches 1 run data modify storage pk I[0] set from storage db J2",
        "scoreboard players set $$half db 0",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$hit db 0",
        "execute if score $$half db matches 0 at @e[tag=DM] store result score $$hit db run clone ~0 48 ~0 ~31 111 ~15 ~0 160 ~0 filtered minecraft:spawner",
        "execute if score $$half db matches 0 if score $$hit db matches 1.. at @e[tag=DM] run fill ~0 160 ~0 ~31 223 ~15 air replace minecraft:spawner",
        "execute if score $$half db matches 1 at @e[tag=DM] store result score $$hit db run clone ~0 48 ~16 ~31 111 ~31 ~0 160 ~16 filtered minecraft:spawner",
        "execute if score $$half db matches 1 if score $$hit db matches 1.. at @e[tag=DM] run fill ~0 160 ~16 ~31 223 ~31 air replace minecraft:spawner",
        "execute if score $$half db matches 0 if score $$hit db matches 1.. at @e[tag=DM] run summon armor_stand ~0 48 ~0 {Tags:[DS],Marker:1b,Invisible:1b}",
        "execute if score $$half db matches 1 if score $$hit db matches 1.. at @e[tag=DM] run summon armor_stand ~0 48 ~16 {Tags:[DS],Marker:1b,Invisible:1b}",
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
        "execute if score $$v db matches 1 run scoreboard players set $$found db 1",
        "execute if score $$v db matches 0 run kill @e[tag=DS]",
        "scoreboard players add $$half db 1",
        "execute if score $$found db matches 0 if score $$half db matches 1 run data modify storage pk I[0] set from storage db J2",
    ]

    cmds += [
        "scoreboard players add $$sn db 1",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 0 at @e[tag=DM] run forceload add ~32 ~0 ~63 ~31",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 1 at @e[tag=DM] run forceload add ~0 ~32 ~31 ~63",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 2 at @e[tag=DM] run forceload add ~-32 ~0 ~-1 ~31",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 3 at @e[tag=DM] run forceload add ~0 ~-32 ~31 ~-1",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 0 at @e[tag=DM] run tp @e[tag=DM] ~32 ~ ~",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 1 at @e[tag=DM] run tp @e[tag=DM] ~ ~ ~32",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 2 at @e[tag=DM] run tp @e[tag=DM] ~-32 ~ ~",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 3 at @e[tag=DM] run tp @e[tag=DM] ~ ~ ~-32",
        "data modify storage db J2 set from storage pk I[0]",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score ?A pk matches 0 unless entity @e[tag=DM] run data merge storage pk {H:1}",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score ?A pk matches 0 unless entity @e[tag=DM] run data modify storage pk I[0] set from storage db J2",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 0 at @e[tag=DM] run forceload remove ~-32 ~0 ~-1 ~31",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 1 at @e[tag=DM] run forceload remove ~0 ~-32 ~31 ~-1",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 2 at @e[tag=DM] run forceload remove ~32 ~0 ~63 ~31",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 if score $$sdir db matches 3 at @e[tag=DM] run forceload remove ~0 ~32 ~31 ~63",
        "execute if score $$found db matches 0 in the_nether run forceload add -1 -1 0 0",
        "scoreboard players add $$scnt db 1",
        "scoreboard players set $$chg db 0",
        "execute if score $$scnt db = $$slen db run scoreboard players set $$chg db 1",
        "execute if score $$chg db matches 1 run scoreboard players set $$scnt db 0",
        "execute if score $$chg db matches 1 run scoreboard players add $$sdir db 1",
        "execute if score $$sdir db matches 4 run scoreboard players set $$sdir db 0",
        "execute if score $$chg db matches 1 run scoreboard players add $$sturn db 1",
        "execute if score $$sturn db matches 2 run scoreboard players set $$sturn db 0",
        "execute if score $$chg db matches 1 if score $$sturn db matches 0 run scoreboard players add $$slen db 1",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 run data merge storage pk {H:1}",
        "execute if score $$found db matches 0 if score $$sn db matches ..48 run data modify storage pk I[0] set from storage db J1",
        "execute if score $$found db matches 0 run kill @e[tag=DM]",
        "execute if score $$found db matches 0 in the_nether run forceload remove all",
        "execute if score $$found db matches 0 in the_nether run forceload add -1 -1 0 0",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$ld db 0",
        "execute if score $$found db matches 0 if score ?A pk matches 0 in the_nether unless blocks -1 0 -1 -1 0 -1 -1 0 -1 all run scoreboard players set $$ld db 1",
        "execute if score $$found db matches 0 if score ?A pk matches 0 in the_nether unless blocks 0 0 0 0 0 0 0 0 0 all run scoreboard players set $$ld db 1",
        "execute if score $$ld db matches 1 run data merge storage pk {H:1}",
        "execute if score $$ld db matches 1 run data modify storage pk I[0] set from storage db J2",
        "execute if score $$found db matches 0 if entity @e[tag=DP] run data merge storage pk {H:1}",
        "execute if score $$found db matches 0 if entity @e[tag=DP] run data modify storage pk I[0] set from storage db J0",
    ]

    cmds += [
        "kill @e[tag=DP]",
        "kill @e[tag=DM]",
        'execute if score $$found db matches 0 run tellraw @a [{"text":"[Duos Blind] ","color":"gold","bold":true},{"text":"No valid blaze spawner found nearby!","color":"red"}]',
        "execute if score $$found db matches 1 at @e[tag=DS] run forceload add ~-16 ~-16 ~16 ~16",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players set $$ld db 0",
        "execute if score $$found db matches 1 if score ?A pk matches 0 at @e[tag=DS] unless blocks ~-16 0 ~-16 ~-16 0 ~-16 ~-16 0 ~-16 all run scoreboard players set $$ld db 1",
        "execute if score $$found db matches 1 if score ?A pk matches 0 at @e[tag=DS] unless blocks ~16 0 ~-16 ~16 0 ~-16 ~16 0 ~-16 all run scoreboard players set $$ld db 1",
        "execute if score $$found db matches 1 if score ?A pk matches 0 at @e[tag=DS] unless blocks ~-16 0 ~16 ~-16 0 ~16 ~-16 0 ~16 all run scoreboard players set $$ld db 1",
        "execute if score $$found db matches 1 if score ?A pk matches 0 at @e[tag=DS] unless blocks ~16 0 ~16 ~16 0 ~16 ~16 0 ~16 all run scoreboard players set $$ld db 1",
        "execute if score $$ld db matches 1 run data merge storage pk {H:1}",
        "execute if score $$ld db matches 1 run data modify storage pk I[0] set from storage db J2",
    ]

    for ox, oz in ((6, 0), (-7, 0), (0, 6), (0, -7), (5, 5), (-6, 5), (5, -6), (-6, -6)):
        cmds.append(f"execute if score $$found db matches 1 at @e[tag=DS] run summon armor_stand ~{ox} ~1 ~{oz} {{Tags:[DC],Marker:1b,Invisible:1b}}")

    for _ in range(7):
        cmds.append("execute as @e[tag=DC] at @s if block ~ ~-1 ~ air run tp @s ~ ~-1 ~")

    cmds += [
        "scoreboard players set @e[tag=DC] db 0",
        "execute as @e[tag=DC] at @s if block ~ ~-1 ~ air run scoreboard players add @s db 200",
        "execute as @e[tag=DC] at @s if block ~ ~-1 ~ lava run scoreboard players add @s db 200",
        "execute as @e[tag=DC] at @s if block ~ ~-1 ~ minecraft:nether_bricks run scoreboard players remove @s db 50",
        "execute as @e[tag=DC] at @s if block ~ ~ ~ lava run scoreboard players add @s db 500",
        "execute as @e[tag=DC] at @s if block ~ ~ ~1 lava run scoreboard players add @s db 500",
        "execute as @e[tag=DC] at @s store result score @s dbs if blocks ~-1 ~ ~-1 ~2 ~3 ~1 ~-1 ~ ~-1 masked",
        "execute as @e[tag=DC] run scoreboard players operation @s db += @s dbs",
        "scoreboard players set $$min db 2000000000",
        "execute as @e[tag=DC] run scoreboard players operation $$min db < @s db",
        "execute as @e[tag=DC] if score @s db = $$min db run tag @s add DPB",
        "tag @e[tag=DPB,limit=1] add DPORT",
        "kill @e[tag=DC,tag=!DPORT]",
        "execute at @e[tag=DPORT] run fill ~-1 ~-1 ~-1 ~2 ~-1 ~1 minecraft:nether_bricks replace air",
        "execute at @e[tag=DPORT] run fill ~-1 ~-1 ~-1 ~2 ~-1 ~1 minecraft:nether_bricks replace lava",
        "execute at @e[tag=DPORT] run fill ~-1 ~ ~-1 ~2 ~3 ~1 air",
        "execute at @e[tag=DPORT] run fill ~-1 ~-1 ~ ~2 ~3 ~ minecraft:obsidian",
        "execute at @e[tag=DPORT] run fill ~ ~ ~ ~1 ~2 ~ air",
        "execute if score $$found db matches 1 run gamemode creative @a[tag=DW]",
        "execute if score $$found db matches 1 run gamemode creative @a[tag=DL]",
        "execute if score $$found db matches 1 at @e[tag=DPORT] run tp @a[tag=DW] ~.5 ~.063 ~.5",
        "data merge storage pk {H:1}",
        "scoreboard players set $$wt db 0",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players add $$wt db 1",
        "execute if score $$found db matches 1 if score $$wt db matches ..40 if entity @a[tag=DW] in the_nether unless entity @a[tag=DW,x=0,nbt={PortalCooldown:0}] run data merge storage pk {H:1}",
        "execute if score $$found db matches 1 if score $$wt db matches ..40 if entity @a[tag=DW] in the_nether unless entity @a[tag=DW,x=0,nbt={PortalCooldown:0}] run data modify storage pk I[0] set from storage db J2",
        "execute if score $$found db matches 1 at @e[tag=DPORT] run setblock ~ ~ ~ fire",
        "scoreboard players set $$wt db 0",
        "data modify storage db J2 set from storage pk I[0]",
        "scoreboard players add $$wt db 1",
        "execute if score $$found db matches 1 if score $$wt db matches ..100 in the_nether if entity @a[tag=DW,x=0] run data merge storage pk {H:1}",
        "execute if score $$found db matches 1 if score $$wt db matches ..100 in the_nether if entity @a[tag=DW,x=0] run data modify storage pk I[0] set from storage db J2",
        "scoreboard players set $$sb db 0",
        "execute if score $$found db matches 1 in overworld if entity @a[tag=DW,x=0] run scoreboard players set $$sb db 1",
        "execute if score $$sb db matches 1 at @a[tag=DW] store result score $$sky db if blocks ~0 ~4 ~0 ~0 255 ~0 ~0 ~4 ~0 masked",
        "execute if score $$sb db matches 1 if score $$sky db matches 0 run scoreboard players set $$sb db 0",
        "execute if score $$sb db matches 1 at @a[tag=DW] store result score $$sky db if blocks ~3 ~4 ~0 ~3 255 ~0 ~3 ~4 ~0 masked",
        "execute if score $$sb db matches 1 if score $$sky db matches 0 run scoreboard players set $$sb db 0",
        "execute if score $$sb db matches 1 at @a[tag=DW] store result score $$sky db if blocks ~-3 ~4 ~0 ~-3 255 ~0 ~-3 ~4 ~0 masked",
        "execute if score $$sb db matches 1 if score $$sky db matches 0 run scoreboard players set $$sb db 0",
        "execute if score $$sb db matches 1 at @a[tag=DW] store result score $$sky db if blocks ~0 ~4 ~3 ~0 255 ~3 ~0 ~4 ~3 masked",
        "execute if score $$sb db matches 1 if score $$sky db matches 0 run scoreboard players set $$sb db 0",
        "execute if score $$sb db matches 1 at @a[tag=DW] store result score $$sky db if blocks ~0 ~4 ~-3 ~0 255 ~-3 ~0 ~4 ~-3 masked",
        "execute if score $$sb db matches 1 if score $$sky db matches 0 run scoreboard players set $$sb db 0",
        "execute if score $$sb db matches 1 at @a[tag=DW] run fill ~-16 ~-5 ~-16 ~15 ~10 ~15 air replace nether_portal",
        "execute if score $$sb db matches 1 at @a[tag=DW] run summon armor_stand ~ ~ ~ {Marker:1b,Invisible:1b,Tags:[SP]}",
        "execute if score $$sb db matches 1 at @a[tag=DW] run summon armor_stand ~ ~ ~ {Marker:1b,Invisible:1b,Tags:[SP]}",
        "execute if score $$sb db matches 1 at @e[tag=SP] run summon armor_stand ~ ~ ~ {Marker:1b,Invisible:1b,Tags:[SP]}",
        "execute if score $$sb db matches 1 at @e[tag=SP] run summon armor_stand ~ ~ ~ {Marker:1b,Invisible:1b,Tags:[SP]}",
        "execute if score $$sb db matches 1 at @e[tag=SP] run summon armor_stand ~ ~ ~ {Marker:1b,Invisible:1b,Tags:[SP]}",
        "execute if score $$sb db matches 1 run data merge storage pk {H:1}",
        "scoreboard players set $$sp db 0",
        "execute if score $$sb db matches 1 at @a[tag=DW] store success score $$sp db run spreadplayers ~ ~ 6 24 false @e[tag=SP]",
        "execute if score $$sb db matches 1 run data merge storage pk {H:1}",
        "execute if score $$sb db matches 1 if score $$sp db matches 0 at @a[tag=DW] align xz run fill ~-1 72 ~-1 ~2 72 ~1 minecraft:obsidian",
        "execute if score $$sb db matches 1 if score $$sp db matches 0 at @a[tag=DW] align xz run tp @e[tag=SP] ~.5 73 ~.5",
        "execute if score $$sb db matches 1 as @e[tag=SP] at @s store result score @s db if blocks ~-3 ~ ~-3 ~3 ~4 ~3 ~-3 ~ ~-3 masked",
        "scoreboard players set $$min db 9999",
        "execute if score $$sb db matches 1 as @e[tag=SP] run scoreboard players operation $$min db < @s db",
        "execute if score $$sb db matches 1 as @e[tag=SP] unless score $$min db = @s db run kill @s",
        "tag @e[tag=SP,sort=random,limit=1] add SPP",
        "kill @e[tag=SP,tag=!SPP]",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run fill ~-1 ~-1 ~-1 ~2 ~-1 ~1 minecraft:stone replace air",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run fill ~-1 ~-1 ~-1 ~2 ~-1 ~1 minecraft:stone replace water",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run fill ~-1 ~-1 ~-1 ~2 ~-1 ~1 minecraft:stone replace lava",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run fill ~-1 ~ ~-1 ~2 ~3 ~1 air",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run fill ~-1 ~-1 ~ ~2 ~3 ~ minecraft:obsidian",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run fill ~ ~ ~ ~1 ~2 ~ air",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run setblock ~ ~ ~ fire",
        "execute if score $$sb db matches 1 run data merge storage pk {H:1}",
        "execute if score $$sb db matches 1 at @e[tag=SPP] align xz run tp @a[tag=DW] ~.5 ~ ~1.5",
        "kill @e[tag=SPP]",
        "execute if score $$found db matches 1 at @e[tag=DPORT] positioned ~.5 ~ ~1.5 facing entity @e[tag=DS,limit=1] feet run tp @a[tag=DL] ~ ~ ~ ~ 0",
        "execute if score $$found db matches 1 store result score X db run data get entity @e[tag=DS,limit=1] Pos[0] 1",
        "execute if score $$found db matches 1 store result score Y db run data get entity @e[tag=DS,limit=1] Pos[1] 1",
        "execute if score $$found db matches 1 store result score Z db run data get entity @e[tag=DS,limit=1] Pos[2] 1",
        'execute if score $$found db matches 1 run tellraw @a [{"text":"[Duos] ","color":"gold"},{"text":"Spawner: ","color":"green"},{"score":{"name":"X","objective":"db"}}," ",{"score":{"name":"Y","objective":"db"}}," ",{"score":{"name":"Z","objective":"db"}}]',
        "effect clear @a resistance",
        'execute if data storage pk {T:["minecraft:grass_block"]} run gamemode creative @a',
        'execute if data storage pk {T:["minecraft:iron_sword"]} run gamemode survival @a',
        'execute if data storage pk {T:["minecraft:map"]} run gamemode adventure @a',
        'execute if data storage pk {T:["minecraft:ender_eye"]} run gamemode spectator @a',
        "kill @e[tag=DS]",
        "kill @e[tag=DPORT]",
        "execute in the_nether run forceload remove all",
        "scoreboard objectives remove db",
        "scoreboard objectives remove dbx",
        "scoreboard objectives remove dbz",
        "scoreboard objectives remove dbs",
        "data remove storage db l32",
        "data remove storage db l16",
        "data remove storage db J0",
        "data remove storage db J1",
        "data remove storage db J2",
    ]
    return cmds


def _make_book_item(slot, name, lore, pages, color=None):
    tag_fields = [
        ("display", nbt_compound([
            ("Lore", nbt_list(TAG_STRING, [nbt_str(f'{{"text":"{lore}"}}')])),
            ("Name", nbt_str(f'{{"text":"{name}"}}')),
        ])),
        ("pages", nbt_list(TAG_STRING, [nbt_str(p) for p in pages])),
    ]
    if color is not None:
        tag_fields.append(("CustomPotionColor", nbt_int(color)))
    return nbt_compound([
        ("Slot", nbt_byte(slot)),
        ("id", nbt_str("minecraft:writable_book")),
        ("Count", nbt_byte(1)),
        ("tag", nbt_compound(tag_fields)),
    ])


def _make_item(slot, item_id, count=1, damage=None, potion=None):
    fields = [
        ("Slot", nbt_byte(slot)),
        ("id", nbt_str(item_id)),
        ("Count", nbt_byte(count)),
    ]
    tag_fields = []
    if damage is not None:
        tag_fields.append(("Damage", nbt_int(damage)))
    if potion is not None:
        tag_fields.append(("Potion", nbt_str(potion)))
    if tag_fields:
        fields.append(("tag", nbt_compound(tag_fields)))
    return nbt_compound(fields)


def _make_player_container(slot, container_id, player_name, items):
    name_json = f'{{"text":"{player_name}"}}'
    bet_id = "minecraft:shulker_box" if container_id.endswith("shulker_box") else container_id
    return nbt_compound([
        ("Slot", nbt_byte(slot)),
        ("id", nbt_str(container_id)),
        ("Count", nbt_byte(1)),
        ("tag", nbt_compound([
            ("BlockEntityTag", nbt_compound([
                ("Items", nbt_list(TAG_COMPOUND, items)),
                ("id", nbt_str(bet_id)),
                ("CustomName", nbt_str(name_json)),
            ])),
            ("display", nbt_compound([
                ("Lore", nbt_list(TAG_STRING, [nbt_str('"(+NBT)"')])),
                ("Name", nbt_str(name_json)),
            ])),
        ])),
    ])


def build_duos_blind_barrel():
    lead_hotbar = [
        _make_item(0, "minecraft:iron_axe", 1, damage=0),
        _make_item(1, "minecraft:iron_pickaxe", 1, damage=0),
        _make_item(2, "minecraft:iron_shovel", 1, damage=0),
        _make_item(3, "minecraft:oak_boat", 1),
        _make_item(4, "minecraft:nether_bricks", 64),
        _make_item(5, "minecraft:obsidian", 22),
        _make_item(6, "minecraft:splash_potion", 1, potion="minecraft:fire_resistance"),
        _make_item(7, "minecraft:ender_pearl", 16),
        _make_item(8, "minecraft:cooked_salmon", 5),
        _make_item(9, "minecraft:flint_and_steel", 1, damage=0),
    ]
    lead_inner = [
        _make_item(0, "minecraft:blaze_rod", 6),
        _make_item(1, "minecraft:ender_pearl", 4),
        _make_item(2, "minecraft:gravel", 64),
        _make_item(3, "minecraft:soul_sand", 64),
        _make_item(4, "minecraft:crying_obsidian", 24),
        _make_item(5, "minecraft:glowstone_dust", 48),
        _make_item(6, "minecraft:string", 52),
        _make_item(7, "minecraft:crafting_table", 1),
        _make_item(8, "minecraft:oak_planks", 16),
        _make_item(9, "minecraft:stick", 2),
        _make_item(10, "minecraft:lava_bucket", 1),
        _make_item(11, "minecraft:potion", 1, potion="minecraft:fire_resistance"),
        _make_item(12, "minecraft:cooked_cod", 2),
        _make_item(13, "minecraft:crossbow", 1, damage=0),
        _make_item(14, "minecraft:arrow", 24),
        _make_item(15, "minecraft:oak_log", 14),
    ]

    wing_hotbar = [
        _make_item(0, "minecraft:stone_axe", 1, damage=0),
        _make_item(1, "minecraft:stone_pickaxe", 1, damage=0),
        _make_item(2, "minecraft:stone_shovel", 1, damage=0),
        _make_item(3, "minecraft:oak_boat", 1),
        _make_item(4, "minecraft:gravel", 32),
        _make_item(5, "minecraft:soul_sand", 32),
        _make_item(6, "minecraft:shield", 1, damage=0),
        _make_item(7, "minecraft:ender_pearl", 4),
        _make_item(8, "minecraft:cooked_salmon", 6),
        _make_item(9, "minecraft:blaze_rod", 1),
    ]
    wing_inner = [
        _make_item(0, "minecraft:oak_planks", 16),
        _make_item(1, "minecraft:crafting_table", 1),
        _make_item(2, "minecraft:stick", 4),
        _make_item(3, "minecraft:cooked_cod", 3),
        _make_item(4, "minecraft:nether_bricks", 32),
        _make_item(5, "minecraft:cobblestone", 16),
        _make_item(6, "minecraft:lava_bucket", 1),
    ]

    barrel_items = [
        _make_player_container(0, "minecraft:chest", "Lead", lead_hotbar),
        _make_player_container(1, "minecraft:white_shulker_box", "Lead", lead_inner),
        _make_player_container(2, "minecraft:chest", "Wing", wing_hotbar),
        _make_player_container(3, "minecraft:white_shulker_box", "Wing", wing_inner),
        _make_item(4, "minecraft:iron_sword"),
        _make_item(5, "minecraft:golden_helmet"),
        _make_book_item(6, "AUTO", "Give fire resistance and post-bastion armor to both players", build_duos_post_bastion_commands()),
        _make_book_item(7, "AUTO", "Find valid blaze spawner, build portal, send wing to surface & put lead next to it", build_duos_blind_commands()),
    ]

    return nbt_compound([
        ("id", nbt_str("minecraft:barrel")),
        ("Count", nbt_byte(1)),
        ("tag", nbt_compound([
            ("RepairCost", nbt_int(0)),
            ("BlockEntityTag", nbt_compound([
                ("Items", nbt_list(TAG_COMPOUND, barrel_items)),
                ("id", nbt_str("minecraft:barrel")),
                ("CustomName", nbt_str('{"text":"Duos Blind"}')),
            ])),
            ("display", nbt_compound([
                ("Lore", nbt_list(TAG_STRING, [nbt_str('"(+NBT)"')])),
                ("Name", nbt_str('{"text":"Duos Blind"}')),
            ])),
        ])),
    ])


def build_duos_end_commands():
    return [
        "execute unless entity @a[tag=DL] run tag @a[sort=arbitrary,limit=1] add DL",
        "execute unless entity @a[tag=DW] run tag @a[tag=!DL,sort=arbitrary,limit=1] add DW",
        "execute at @a[tag=DL] run forceload add ~ ~",
        "execute at @a[tag=DL] run summon armor_stand ~ ~1 ~ {Marker:1b,Invisible:1b,Tags:[ZE]}",
        "execute at @a[tag=DL] align xyz run tp @a ~.5 ~ ~.5",
        "execute at @a[tag=DL] run setblock ~ ~ ~ end_portal",
        "data merge storage pk {H:1}",
        "data merge storage pk {H:1}",
        "data merge storage pk {H:1}",
        "execute at @e[tag=ZE] run setblock ~ ~-1 ~ air",
        "kill @e[tag=ZE]",
    ]


def build_duos_end_barrel():
    lead_hotbar = [
        _make_item(0, "minecraft:iron_axe", 1, damage=0),
        _make_item(1, "minecraft:iron_pickaxe", 1, damage=0),
        _make_item(2, "minecraft:iron_shovel", 1, damage=0),
        _make_item(3, "minecraft:oak_boat", 1),
        _make_item(4, "minecraft:nether_bricks", 32),
        _make_item(5, "minecraft:gravel", 32),
        _make_item(6, "minecraft:crying_obsidian", 24),
        _make_item(7, "minecraft:ender_pearl", 6),
        _make_item(8, "minecraft:cooked_salmon", 3),
    ]
    lead_inner = [
        _make_item(0, "minecraft:white_bed", 1),
        _make_item(1, "minecraft:white_bed", 1),
        _make_item(2, "minecraft:white_bed", 1),
        _make_item(3, "minecraft:white_bed", 1),
        _make_item(4, "minecraft:white_bed", 1),
        _make_item(5, "minecraft:white_bed", 1),
        _make_item(6, "minecraft:respawn_anchor", 2),
        _make_item(7, "minecraft:glowstone", 3),
        _make_item(8, "minecraft:arrow", 24),
        _make_item(9, "minecraft:crossbow", 1, damage=0),
        _make_item(10, "minecraft:flint_and_steel", 1, damage=0),
        _make_item(11, "minecraft:soul_sand", 32),
        _make_item(12, "minecraft:obsidian", 2),
        _make_item(13, "minecraft:potion", 1, potion="minecraft:fire_resistance"),
        _make_item(14, "minecraft:string", 3),
        _make_item(15, "minecraft:lava_bucket", 1),
        _make_item(16, "minecraft:crafting_table", 1),
        _make_item(17, "minecraft:stick", 2),
    ]

    wing_hotbar = [
        _make_item(0, "minecraft:stone_axe", 1, damage=0),
        _make_item(1, "minecraft:stone_pickaxe", 1, damage=0),
        _make_item(2, "minecraft:stone_shovel", 1, damage=0),
        _make_item(3, "minecraft:oak_boat", 1),
        _make_item(4, "minecraft:soul_sand", 64),
        _make_item(5, "minecraft:gravel", 64),
        _make_item(6, "minecraft:shield", 1, damage=0),
        _make_item(7, "minecraft:ender_pearl", 8),
        _make_item(8, "minecraft:cooked_salmon", 6),
    ]
    wing_inner = [
        _make_item(0, "minecraft:gravel", 32),
        _make_item(1, "minecraft:soul_sand", 32),
        _make_item(2, "minecraft:oak_planks", 16),
        _make_item(3, "minecraft:crafting_table", 1),
        _make_item(4, "minecraft:nether_bricks", 32),
        _make_item(5, "minecraft:cobblestone", 16),
        _make_item(6, "minecraft:lava_bucket", 1),
        _make_item(7, "minecraft:cooked_cod", 3),
    ]

    force_perch = [
        "data merge entity @e[type=ender_dragon,limit=1] {DragonPhase:2}",
        "say Forcing perch!",
    ]

    barrel_items = [
        _make_player_container(0, "minecraft:chest", "Lead", lead_hotbar),
        _make_player_container(1, "minecraft:white_shulker_box", "Lead", lead_inner),
        _make_player_container(2, "minecraft:chest", "Wing", wing_hotbar),
        _make_player_container(3, "minecraft:white_shulker_box", "Wing", wing_inner),
        _make_item(4, "minecraft:iron_sword"),
        _make_item(5, "minecraft:golden_helmet"),
        _make_book_item(6, "AUTO", "Send both Lead and Wing to the End", build_duos_end_commands()),
        _make_book_item(7, "Force Perch", "Force the dragon to perch", force_perch, color=0xCA0005),
    ]

    return nbt_compound([
        ("id", nbt_str("minecraft:barrel")),
        ("Count", nbt_byte(1)),
        ("tag", nbt_compound([
            ("RepairCost", nbt_int(0)),
            ("BlockEntityTag", nbt_compound([
                ("Items", nbt_list(TAG_COMPOUND, barrel_items)),
                ("id", nbt_str("minecraft:barrel")),
                ("CustomName", nbt_str('{"text":"Duos End"}')),
            ])),
            ("display", nbt_compound([
                ("Lore", nbt_list(TAG_STRING, [nbt_str('"(+NBT)"')])),
                ("Name", nbt_str('{"text":"Duos End"}')),
            ])),
        ])),
    ])


def _make_air_slot():
    return nbt_compound([
        ("id", nbt_str("minecraft:air")),
        ("Count", nbt_byte(1)),
    ])


def rebuild_artifacts(repo_dir=None):
    repo_dir = repo_dir or os.path.dirname(os.path.abspath(__file__))

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mpk.give_mpk()
    give_cmd = buf.getvalue()
    if len(give_cmd.strip()) > 32500:
        raise ValueError(f"give-mpk.txt exceeds 32500 chars: {len(give_cmd.strip())}")
    with open(os.path.join(repo_dir, "give-mpk.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(give_cmd)

    hotbar_path = os.path.join(repo_dir, "hotbar.nbt")
    with open(hotbar_path, "rb") as f:
        root_name, root = read_nbt(f.read())

    import duos_bastion_fort

    hb0 = compound_get(root, "0")[1][1]
    hb0[0] = build_duos_blind_barrel()
    hb0[1] = build_duos_end_barrel()
    hb0[2] = duos_bastion_fort.build_duos_bastion_fort_barrel()
    for i in range(3, 8):
        hb0[i] = _make_air_slot()

    mpk_block_tag = compound_get(hb0[8], "tag")
    mpk_bet = compound_get(mpk_block_tag, "BlockEntityTag")
    compound_set(mpk_bet, "Command", nbt_str(mpk.build_mpk_phase0_command()))

    with open(hotbar_path, "wb") as f:
        f.write(write_nbt(root_name, root))


if __name__ == "__main__":
    rebuild_artifacts()
    cmds = build_duos_blind_commands()
    max_len = max(len(c) for c in cmds)
    print(f"Updated give-mpk.txt and hotbar.nbt (Duos Blind book: {len(cmds)} commands, max len {max_len})")
