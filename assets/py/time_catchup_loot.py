"""January Plane of Time catch-up loot from SecretsOTheP/quests#199.

Class catch-up, themed gear, and elemental armor are separate rolls.
A kill can drop the boss's normal loot and succeed on more than one bonus roll.
"""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP
from html import unescape

from enrich_raid_loot_tables import parse_tables, pretty_pct

CLASS_ORDER = (
    "WAR",
    "CLR",
    "PAL",
    "RNG",
    "SHD",
    "DRU",
    "MNK",
    "BRD",
    "ROG",
    "SHM",
    "NEC",
    "WIZ",
    "MAG",
    "ENC",
    "BST",
)

CATCHUP_POOLS: dict[str, dict] = {
    "priest": {
        "label": "Priest catch-up",
        "items": [26867, 24576, 21893],
    },
    "caster": {
        "label": "Caster catch-up",
        "items": [26897, 26748, 27407, 29198],
    },
    "tank": {
        "label": "Tank catch-up",
        "items": [13680, 6512, 13690],
    },
    "melee": {
        "label": "Pure melee catch-up",
        "items": [27991, 24647, 25220],
    },
    "hybrid": {
        "label": "Hybrid catch-up",
        "items": [26739, 27989, 24696],
    },
}

THEME_POOLS: dict[str, dict] = {
    "water": {
        "label": "Water gear",
        "items": [24774, 27272, 22990, 10945, 16605, 27994, 9488, 10654],
    },
    "earth": {
        "label": "Earth gear",
        "items": [16158, 15002, 20621, 24879, 11402, 24695, 10137, 24585],
    },
    "fire": {
        "label": "Fire gear",
        "items": [20507, 15814, 12082, 7767],
    },
    "undead": {
        "label": "Undead ring gear",
        "items": [
            7770, 24576, 19082, 27815, 15806, 10127, 10241, 15804, 24647,
            19079, 15844, 8773, 26087, 9485, 11019, 9463, 4118, 27407, 9469,
            9436, 13684, 20623, 26865, 21866, 22982, 15843, 15873, 5975,
        ],
    },
    "zek": {
        "label": "Tier 3 Zek gear",
        "items": [
            26739, 7770, 19082, 22907, 15872, 9485, 22879, 7768, 9436,
            25228, 5797, 7771, 9483, 5975, 27989,
        ],
    },
    "torch": {
        "label": "Torch of Lxvanvom",
        "items": [21893],
    },
    "arbitor": {
        "label": "Mystical Arbitor gear",
        "items": [27290, 15840, 3223],
    },
    "terris": {
        "label": "Terris Thule gear",
        "items": [10127, 15844, 11019, 9463, 13684],
    },
    "saryrn": {
        "label": "Saryrn gear",
        "items": [15806, 26087, 4118, 27407, 22982, 15843],
    },
    "xegony": {
        "label": "Xegony event gear",
        "items": [2630, 9959, 22889, 10231, 15871, 9480, 15841, 20896, 27986, 24587, 27273, 24569],
    },
    "armor": {
        "label": "Elemental armor",
        "items": [
            16362, 16364, 16365, 16366, 16367, 16368, 16369, 16370, 16371,
            16372, 16373, 16374, 16376, 16378, 16379, 16380, 16381, 16382,
            16383, 16385, 16386, 16387, 16388, 16389,
        ],
    },
}

# npc_id -> (catch-up pool, percent)
CATCHUP_ASSIGNMENTS: dict[int, tuple[str, int]] = {
    223018: ("caster", 8),
    223029: ("melee", 8),
    223032: ("tank", 8),
    223037: ("priest", 8),
    223044: ("hybrid", 8),
    223072: ("melee", 12),
    223073: ("hybrid", 12),
    223074: ("tank", 12),
    223075: ("caster", 12),
    223076: ("priest", 12),
    223083: ("tank", 15),
    223084: ("melee", 15),
    223090: ("caster", 15),
    223091: ("priest", 15),
    223096: ("hybrid", 15),
    223097: ("tank", 15),
    223101: ("caster", 15),
    223105: ("melee", 15),
    223108: ("hybrid", 15),
    223109: ("tank", 15),
    223115: ("caster", 15),
    223116: ("priest", 15),
    223123: ("priest", 15),
    223124: ("melee", 15),
    223131: ("caster", 15),
    223132: ("hybrid", 15),
}

# Thematic rolls are 25%. Armor on the elemental and phase 2 bosses is a second roll.
THEME_ASSIGNMENTS: dict[int, tuple[str, ...]] = {
    223037: ("water", "armor"),
    223032: ("arbitor", "armor"),
    223018: ("fire", "armor"),
    223029: ("undead",),
    223044: ("xegony", "armor"),
    223075: ("xegony", "armor"),
    223072: ("earth", "armor"),
    223074: ("saryrn", "armor"),
    223073: ("saryrn", "armor"),
    223076: ("terris", "armor"),
    223084: ("zek",),
    223083: ("zek",),
    223090: ("torch",),
    223091: ("torch",),
    223096: ("zek",),
    223097: ("zek",),
    223101: ("armor",),
    223105: ("armor",),
    223109: ("zek",),
    223108: ("zek",),
    223115: ("armor",),
    223116: ("armor",),
    223124: ("armor",),
    223123: ("armor",),
    223132: ("armor",),
    223131: ("armor",),
}

BLADE_OF_WAR = 25989
BLADE_NPCS = {223083, 223084, 223096, 223097, 223108, 223109}

# Phase 3 named bosses, in the wave order the raid pulls.
PHASE3_ORDER = [
    223084,
    223083,
    223090,
    223091,
    223096,
    223097,
    223101,
    223105,
    223109,
    223108,
    223115,
    223116,
    223124,
    223123,
    223132,
    223131,
]
PHASE3_STRATEGY = "/strategy/plane_of_time#phase-3"
PENDING_PREFIX = "time-"

FACTS_RE = re.compile(
    r"<dd>Level (\d+)\s*</dd>\s*<dd>([^<]+)</dd>\s*<dd>([^<]+)</dd>",
    re.S,
)
HP_RE = re.compile(r"Has ([0-9,]+) hitpoints")
TITLE_RE = re.compile(r'property="og:title" content="([^"]+)"')
ITEM_TITLE_RE = re.compile(r'property="og:title" content="([^"]+)"')
ITEM_DESC_RE = re.compile(r'property="og:description" content="([^"]*)"', re.S)

FULL_CLASS = {
    "WARRIOR": "WAR",
    "CLERIC": "CLR",
    "PALADIN": "PAL",
    "RANGER": "RNG",
    "SHADOWKNIGHT": "SHD",
    "SHADOW": "SHD",
    "DRUID": "DRU",
    "MONK": "MNK",
    "BARD": "BRD",
    "ROGUE": "ROG",
    "SHAMAN": "SHM",
    "NECROMANCER": "NEC",
    "WIZARD": "WIZ",
    "MAGICIAN": "MAG",
    "ENCHANTER": "ENC",
    "BEASTLORD": "BST",
}


def bonus_item_ids() -> set[int]:
    ids = {BLADE_OF_WAR}
    for pool in CATCHUP_POOLS.values():
        ids.update(pool["items"])
    for pool in THEME_POOLS.values():
        ids.update(pool["items"])
    return ids


def table_signature(table: dict) -> frozenset[int]:
    return frozenset(item["id"] for item in table.get("items", []))


def is_pending_table(table: dict) -> bool:
    return str(table.get("id", "")).startswith(PENDING_PREFIX)


def boss_slug(name: str) -> str:
    cleaned = unescape(name).replace("`", " ").replace("'", " ").replace("’", " ")
    return re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")


def roll_percent(value: float) -> float | int:
    tenths = Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if tenths == tenths.to_integral_value():
        return int(tenths)
    return float(tenths)


def global_chance(probability: int, count: int) -> float | int:
    return roll_percent(probability / count)


def table_chance(count: int) -> float | int:
    return roll_percent(100 / count)


def parse_summary_probability(summary: str) -> float:
    match = re.match(r"\s*([\d.]+)%", summary or "")
    if not match:
        return -1
    return float(match.group(1))


def parse_classes(text: str) -> list[str]:
    raw = text.split("Races:")[0].strip()
    tokens = re.split(r"[\s,/]+", raw.upper())
    tokens = [token for token in tokens if token and token not in {"CLASSES:", "CLASS:"}]
    if not tokens or tokens == ["NONE"]:
        return []
    if "ALL" in tokens and len(tokens) == 1:
        return ["ALL"]
    mapped = []
    for token in tokens:
        code = token if token in CLASS_ORDER else FULL_CLASS.get(token)
        if code and code not in mapped:
            mapped.append(code)
    order = {code: index for index, code in enumerate(CLASS_ORDER)}
    return sorted(mapped, key=lambda code: order[code])


def parse_item_page(html: str) -> dict:
    title = ITEM_TITLE_RE.search(html)
    desc = ITEM_DESC_RE.search(html)
    if not title or not desc:
        raise ValueError("PQDI item page is missing its title or description")
    name = unescape(title.group(1)).split("::", 1)[0].strip()
    description = unescape(desc.group(1))
    class_match = re.search(r"Classes:\s*([^\n]+)", description)
    payload = {
        "name": name,
        "classes": parse_classes(class_match.group(1)) if class_match else [],
    }
    if re.search(r"\bLORE\b", description):
        payload["lore"] = True
    if re.search(r"\bNODROP\b", description):
        payload["nodrop"] = True
    return payload


def parse_npc_facts(html: str) -> dict:
    title = TITLE_RE.search(html)
    facts = FACTS_RE.search(html)
    hp = HP_RE.search(html)
    if not title or not facts or not hp:
        raise ValueError("PQDI NPC page is missing its name, level, or hitpoints")
    name = unescape(title.group(1)).split("::", 1)[0].strip()
    race = " ".join(facts.group(2).split())
    klass = " ".join(facts.group(3).split())
    return {
        "name": name,
        "level": int(facts.group(1)),
        "hp": hp.group(1),
        "class": f"{race} {klass}".strip(),
        "id": boss_slug(name),
    }


def friendly_label(label: str) -> str:
    if label.lower().startswith("potime phase 3"):
        return "Phase 3"
    return label


def item_record(item_id: int, meta: dict, chance: float | int, within_table: float | int, *, is_new: bool) -> dict:
    record = {
        "id": item_id,
        "name": meta["name"],
        "chance": chance,
        "classes": list(meta.get("classes") or []),
        "table_chance": within_table,
    }
    for key in ("lore", "nodrop", "retired"):
        if meta.get(key):
            record[key] = True
    if meta.get("kind"):
        record["kind"] = meta["kind"]
    if meta.get("pqdi") is False:
        record["pqdi"] = False
    if is_new:
        record["new"] = True
    return record


def weighted_table(table_id: str, label: str, item_ids: list[int], probability: int, items: dict[int, dict]) -> dict:
    within = table_chance(len(item_ids))
    return {
        "id": table_id,
        "label": label,
        "summary": f"{probability}% · 0 to 1 drops",
        "new": True,
        "items": [
            item_record(
                item_id,
                items[item_id],
                global_chance(probability, len(item_ids)),
                within,
                is_new=True,
            )
            for item_id in item_ids
        ],
    }


def blade_table(items: dict[int, dict]) -> dict:
    return {
        "id": "time-blade-of-war",
        "label": "Blade of War",
        "summary": "100% · 0 to 1 drops",
        "independent": True,
        "new": True,
        "items": [
            item_record(BLADE_OF_WAR, items[BLADE_OF_WAR], 10.5, 10.5, is_new=True),
        ],
    }


def bonus_tables(npc_id: int, items: dict[int, dict]) -> list[dict]:
    pool_name, probability = CATCHUP_ASSIGNMENTS[npc_id]
    pool = CATCHUP_POOLS[pool_name]
    tables = [
        weighted_table(
            f"time-catchup-{pool_name}-{probability}",
            pool["label"],
            pool["items"],
            probability,
            items,
        )
    ]
    for theme_name in THEME_ASSIGNMENTS[npc_id]:
        theme = THEME_POOLS[theme_name]
        tables.append(
            weighted_table(
                f"time-theme-{theme_name}-25",
                theme["label"],
                theme["items"],
                25,
                items,
            )
        )
    if npc_id in BLADE_NPCS:
        tables.append(blade_table(items))
    return tables


def existing_tables(html: str, items: dict[int, dict]) -> list[dict]:
    tables = []
    for parsed in parse_tables(html):
        table = {
            "id": parsed["id"],
            "label": friendly_label(parsed["label"]),
            "summary": parsed["summary"],
            "items": [
                item_record(
                    entry["id"],
                    items[entry["id"]],
                    pretty_pct(float(entry["chance"])),
                    pretty_pct(float(entry["table_chance"])),
                    is_new=False,
                )
                for entry in parsed["items"]
            ],
        }
        if parsed.get("independent"):
            table["independent"] = True
        tables.append(table)
    return tables


def _has_same_items(boss: dict, table: dict) -> bool:
    signature = table_signature(table)
    return any(table_signature(existing) == signature for existing in boss.get("tables", []))


def _insert_phase3(bosses: list[dict], boss: dict) -> None:
    for index, existing in enumerate(bosses):
        if existing.get("id") == "avatar-of-the-elements":
            bosses.insert(index, boss)
            return
    bosses.append(boss)


def install_catchup(catalog: dict, items: dict[int, dict], npc_pages: dict[int, str]) -> list[str]:
    """Add the bonus rolls. Existing bosses keep their current tables."""
    zone = None
    for expansion in catalog.get("expansions", []):
        for candidate in expansion.get("zones", []):
            if candidate.get("name") == "Plane of Time":
                zone = candidate
                break
    if zone is None:
        raise ValueError("Plane of Time is missing from raid_loot.json")

    by_npc = {boss["npc_id"]: boss for boss in zone["bosses"]}
    notes: list[str] = []
    for npc_id in PHASE3_ORDER:
        if npc_id in by_npc:
            continue
        html = npc_pages.get(npc_id)
        if not html:
            raise ValueError(f"missing PQDI page for phase 3 npc {npc_id}")
        facts = parse_npc_facts(html)
        boss = {
            "id": facts["id"],
            "name": facts["name"],
            "npc_id": npc_id,
            "level": facts["level"],
            "hp": facts["hp"],
            "class": facts["class"],
            "strategy": PHASE3_STRATEGY,
            "tables": existing_tables(html, items),
        }
        if not boss["tables"]:
            raise ValueError(f"PQDI has no loot tables for {facts['name']} ({npc_id})")
        _insert_phase3(zone["bosses"], boss)
        by_npc[npc_id] = boss
        notes.append(f"Added {facts['name']}")

    for npc_id in CATCHUP_ASSIGNMENTS:
        boss = by_npc.get(npc_id)
        if boss is None:
            raise ValueError(f"raid loot has no boss for npc {npc_id}")
        added = 0
        for table in bonus_tables(npc_id, items):
            if _has_same_items(boss, table):
                continue
            boss.setdefault("tables", []).append(table)
            added += 1
        if added:
            notes.append(f"{boss['name']}: {added} bonus table{'s' if added != 1 else ''}")
    return notes


def adopt_pqdi_table(pending: dict, pqdi_tables: list[dict]) -> dict | None:
    signature = table_signature(pending)
    matches = [table for table in pqdi_tables if table_signature(table) == signature]
    if not matches:
        return None
    target = parse_summary_probability(pending.get("summary", ""))
    chosen = min(matches, key=lambda table: abs(parse_summary_probability(table["summary"]) - target))
    pending["id"] = chosen["id"]
    pending["summary"] = chosen["summary"]
    if chosen.get("independent"):
        pending["independent"] = True
    else:
        pending.pop("independent", None)
    by_id = {item["id"]: item for item in chosen["items"]}
    for item in pending["items"]:
        source = by_id.get(item["id"])
        if source is None:
            continue
        item["chance"] = pretty_pct(float(source["chance"]))
        item["table_chance"] = pretty_pct(float(source["table_chance"]))
        if source.get("name"):
            item["name"] = source["name"]
    return chosen


def iter_bosses(catalog: dict):
    for expansion in catalog.get("expansions", []):
        for zone in expansion.get("zones", []):
            for boss in zone.get("bosses", []):
                yield boss


def index_items(catalog: dict) -> dict[int, dict]:
    grouped: dict[int, list[dict]] = {}
    for boss in iter_bosses(catalog):
        for table in boss.get("tables", []):
            for item in table.get("items", []):
                grouped.setdefault(item["id"], []).append(item)

    index: dict[int, dict] = {}
    for item_id, rows in grouped.items():
        class_rows = [tuple(row.get("classes") or []) for row in rows if row.get("classes")]
        classes: list[str] = []
        if class_rows:
            classes = list(max(set(class_rows), key=class_rows.count))
        entry: dict = {"name": rows[0]["name"], "classes": classes}
        for key in ("lore", "nodrop", "retired"):
            if any(row.get(key) for row in rows):
                entry[key] = True
        kinds = [row["kind"] for row in rows if row.get("kind")]
        if kinds:
            entry["kind"] = max(set(kinds), key=kinds.count)
        if any(row.get("pqdi") is False for row in rows):
            entry["pqdi"] = False
        index[item_id] = entry
    return index
