"""Unit tests for the January Time catch-up loot tables. No network."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import time_catchup_loot as loot  # noqa: E402

NPC_HTML = """
<meta property="og:title" content="A Ferocious Warboar :: NPC :: PQDI">
<dd>Level 70 </dd>
<dd>War Boar</dd>
<dd>Warrior</dd>
Has 180,000 hitpoints
<div class="card mb-4">
  <div>(id: 22799) potime phase 3</div>
  <h5>With a probability of 15% - 0 to 1 drops</h5>
  <a href="/item/16373">Elemental Greaves Mold</a> 13.0% (1.95% Global)
</div>
"""


def dummy_items() -> dict[int, dict]:
    items = {
        item_id: {"name": f"Item {item_id}", "classes": ["ALL"], "lore": True, "nodrop": True}
        for item_id in loot.bonus_item_ids()
    }
    items[16373] = {"name": "Elemental Greaves Mold", "classes": ["WAR"], "lore": True, "nodrop": True}
    return items


def catalog_with(npc_ids: list[int]) -> dict:
    bosses = [
        {"id": f"boss-{npc_id}", "name": f"Boss {npc_id}", "npc_id": npc_id, "tables": []}
        for npc_id in npc_ids
    ]
    bosses.append({"id": "avatar-of-the-elements", "npc_id": 223134, "name": "Avatar of the Elements", "tables": []})
    return {"expansions": [{"zones": [{"name": "Plane of Time", "bosses": bosses}]}]}


class TimeCatchupTests(unittest.TestCase):
    def test_roll_chances(self):
        self.assertEqual(loot.global_chance(8, 3), 2.7)
        self.assertEqual(loot.table_chance(3), 33.3)
        self.assertEqual(loot.global_chance(15, 4), 3.8)
        self.assertEqual(loot.table_chance(4), 25)
        self.assertEqual(loot.global_chance(25, 28), 0.9)
        self.assertEqual(loot.global_chance(25, 24), 1)
        self.assertEqual(loot.global_chance(25, 1), 25)
        self.assertEqual(loot.global_chance(25, 4), 6.3)

    def test_assignments_cover_the_same_bosses(self):
        self.assertEqual(set(loot.CATCHUP_ASSIGNMENTS), set(loot.THEME_ASSIGNMENTS))
        self.assertEqual(len(loot.CATCHUP_ASSIGNMENTS), 26)
        self.assertTrue(set(loot.PHASE3_ORDER) <= set(loot.CATCHUP_ASSIGNMENTS))
        self.assertEqual(len(loot.THEME_POOLS["armor"]["items"]), 24)

    def test_rythor_has_no_armor_and_anar_has_two_themes(self):
        self.assertEqual(loot.THEME_ASSIGNMENTS[223029], ("undead",))
        self.assertEqual(loot.THEME_ASSIGNMENTS[223037], ("water", "armor"))
        self.assertNotIn(223029, loot.BLADE_NPCS)
        self.assertIn(223083, loot.BLADE_NPCS)

    def test_install_is_idempotent_and_marks_new_rows(self):
        present = list(loot.CATCHUP_ASSIGNMENTS)
        catalog = catalog_with(present)
        items = dummy_items()
        first = loot.install_catchup(catalog, items, {})
        self.assertTrue(any(note.startswith("Boss 223018") for note in first))
        kazrok = next(boss for boss in catalog["expansions"][0]["zones"][0]["bosses"] if boss["npc_id"] == 223018)
        labels = [table["label"] for table in kazrok["tables"]]
        self.assertEqual(labels, ["Caster catch-up", "Fire gear", "Elemental armor"])
        self.assertTrue(all(item["new"] for table in kazrok["tables"] for item in table["items"]))
        self.assertEqual(kazrok["tables"][0]["items"][0]["chance"], 2)
        again = loot.install_catchup(catalog, items, {})
        self.assertEqual(again, [])
        self.assertEqual(len(kazrok["tables"]), 3)

    def test_phase3_boss_lands_before_avatar(self):
        present = [npc_id for npc_id in loot.CATCHUP_ASSIGNMENTS if npc_id != 223084]
        catalog = catalog_with(present)
        loot.install_catchup(catalog, dummy_items(), {223084: NPC_HTML})
        bosses = catalog["expansions"][0]["zones"][0]["bosses"]
        ids = [boss["npc_id"] for boss in bosses]
        self.assertEqual(ids[ids.index(223084) + 1], 223134)
        warboar = bosses[ids.index(223084)]
        self.assertEqual(warboar["id"], "a-ferocious-warboar")
        self.assertEqual(loot.boss_slug("Xeroan Xi`Geruonask"), "xeroan-xi-geruonask")
        self.assertEqual(loot.boss_slug("Kraksmaal Fir`Dethsin"), "kraksmaal-fir-dethsin")
        self.assertEqual(loot.boss_slug("Dersool Fal`Giersnaol"), "dersool-fal-giersnaol")
        self.assertEqual(warboar["level"], 70)
        self.assertEqual(warboar["hp"], "180,000")
        self.assertEqual(warboar["class"], "War Boar Warrior")
        self.assertEqual(warboar["strategy"], loot.PHASE3_STRATEGY)
        self.assertEqual(warboar["tables"][0]["label"], "Phase 3")
        self.assertFalse(warboar["tables"][0]["items"][0].get("new"))
        self.assertEqual(warboar["tables"][1]["label"], "Pure melee catch-up")
        self.assertEqual(warboar["tables"][2]["label"], "Tier 3 Zek gear")
        self.assertEqual(warboar["tables"][3]["id"], "time-blade-of-war")
        self.assertTrue(warboar["tables"][3]["independent"])

    def test_pending_table_adopts_the_matching_pqdi_roll(self):
        pending = {
            "id": "time-catchup-priest-8",
            "label": "Priest catch-up",
            "summary": "8% · 0 to 1 drops",
            "new": True,
            "items": [
                {"id": 1, "name": "One", "chance": 2.7, "table_chance": 33.3, "new": True},
                {"id": 2, "name": "Two", "chance": 2.7, "table_chance": 33.3, "new": True},
                {"id": 3, "name": "Three", "chance": 2.7, "table_chance": 33.3, "new": True},
            ],
        }
        pqdi_tables = [
            {
                "id": "900",
                "label": "PQ Jan Time Catch-up - Priest",
                "summary": "12% · 0 to 1 drops",
                "independent": False,
                "items": [
                    {"id": 1, "name": "One", "chance": 4, "table_chance": 33.3},
                    {"id": 2, "name": "Two", "chance": 4, "table_chance": 33.3},
                    {"id": 3, "name": "Three", "chance": 4, "table_chance": 33.3},
                ],
            },
            {
                "id": "901",
                "label": "PQ Jan Time Catch-up - Priest",
                "summary": "8% · 0 to 1 drops",
                "independent": False,
                "items": [
                    {"id": 1, "name": "One", "chance": 2.66, "table_chance": 33.33},
                    {"id": 2, "name": "Two", "chance": 2.66, "table_chance": 33.33},
                    {"id": 3, "name": "Three", "chance": 2.66, "table_chance": 33.33},
                ],
            },
        ]
        chosen = loot.adopt_pqdi_table(pending, pqdi_tables)
        self.assertEqual(chosen["id"], "901")
        self.assertEqual(pending["id"], "901")
        self.assertEqual(pending["label"], "Priest catch-up")
        self.assertEqual(pending["items"][0]["chance"], 2.7)
        self.assertTrue(pending["items"][0]["new"])
        self.assertTrue(loot.is_pending_table({"id": "time-theme-fire-25"}))
        self.assertFalse(loot.is_pending_table(pending))


if __name__ == "__main__":
    unittest.main()
