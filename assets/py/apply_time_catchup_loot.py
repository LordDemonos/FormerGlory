"""Add the January Time catch-up rolls to _data/raid_loot.json.

Checks PQDI item pages for the new drops. Bosses that are not on the loot
page yet are filled from their current PQDI NPC page, then the bonus rolls
are appended. Safe to re-run.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import time_catchup_loot as loot  # noqa: E402
from enrich_raid_loot_tables import parse_tables  # noqa: E402

ROOT = HERE.parents[1]
CATALOG = ROOT / "_data" / "raid_loot.json"
USER_AGENT = "FormerGloryTimeCatchup/1.0 (+https://formerglory.lol)"


def fetch(url: str, delay: float) -> str | None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                if response.status != 200:
                    return None
                body = response.read().decode("utf-8", "replace")
            time.sleep(delay)
            return body
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            last_error = error
            time.sleep(1.5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    items = loot.index_items(catalog)
    present = {boss["npc_id"] for boss in loot.iter_bosses(catalog)}
    missing_npcs = [npc_id for npc_id in loot.PHASE3_ORDER if npc_id not in present]
    pages: dict[int, str] = {}
    for npc_id in missing_npcs:
        print(f"NPC {npc_id}")
        html = fetch(f"https://www.pqdi.cc/npc/{npc_id}", 0.12)
        if not html:
            raise SystemExit(f"PQDI has no NPC page for {npc_id}")
        pages[npc_id] = html

    needed = set(loot.bonus_item_ids())
    for html in pages.values():
        for table in parse_tables(html):
            needed.update(entry["id"] for entry in table["items"])

    confirmed: set[int] = set()
    for item_id in sorted(needed - set(items)):
        print(f"Item {item_id}")
        html = fetch(f"https://www.pqdi.cc/item/{item_id}", 0.12)
        if not html:
            raise SystemExit(f"PQDI has no item page for {item_id}, and it is not already in the catalog")
        items[item_id] = loot.parse_item_page(html)
        confirmed.add(item_id)

    missing_links: list[str] = []
    for item_id in sorted(loot.bonus_item_ids() - confirmed):
        html = fetch(f"https://www.pqdi.cc/item/{item_id}", 0.08)
        meta = items[item_id]
        if html is None:
            meta["pqdi"] = False
            missing_links.append(f"{item_id} {meta['name']}")
            print(f"No PQDI item page yet: {item_id} {meta['name']}")
        else:
            meta.pop("pqdi", None)

    notes = loot.install_catchup(catalog, items, pages)
    CATALOG.write_text(json.dumps(catalog, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")
    print(f"Updated {CATALOG}")
    for note in notes:
        print(note)
    if missing_links:
        print("Item pages still missing:")
        for line in missing_links:
            print(f"  {line}")
    else:
        print("Every new drop has a PQDI item page.")


if __name__ == "__main__":
    main()
