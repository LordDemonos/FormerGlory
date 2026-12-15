"""Fill PQDI loot-table ids for the January Time catch-up rolls.

The bonus tables are published from the quest SQL before PQDI has scraped
them. This checks the affected NPC pages and replaces a pending table id
when PQDI shows the same set of items. It also turns item links back on
when a previously missing item page appears.

Exits 0 when PQDI has nothing new. The workflow opens a PR only if the
catalog changed.
"""

from __future__ import annotations

import argparse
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
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            if response.status != 200:
                return None
            body = response.read().decode("utf-8", "replace")
        time.sleep(delay)
        return body
    except urllib.error.HTTPError as error:
        if error.code == 404:
            time.sleep(delay)
            return None
        raise
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def sync_catalog(catalog: dict, delay: float) -> list[str]:
    notes: list[str] = []
    seen_items: dict[int, bool | None] = {}
    bosses = [boss for boss in loot.iter_bosses(catalog) if any(loot.is_pending_table(table) for table in boss.get("tables", []))]
    for boss in bosses:
        html = fetch(f"https://www.pqdi.cc/npc/{boss['npc_id']}", delay)
        if not html:
            notes.append(f"{boss['name']}: PQDI NPC page could not be read")
            continue
        pqdi_tables = parse_tables(html)
        for table in boss.get("tables", []):
            if not loot.is_pending_table(table):
                continue
            chosen = loot.adopt_pqdi_table(table, pqdi_tables)
            if chosen is None:
                notes.append(f"{boss['name']}: {table['label']} is not on PQDI yet")
            else:
                notes.append(f"{boss['name']}: {table['label']} linked to PQDI table {chosen['id']}")

    for boss in loot.iter_bosses(catalog):
        for table in boss.get("tables", []):
            for item in table.get("items", []):
                if item.get("pqdi") is not False:
                    continue
                item_id = item["id"]
                if item_id not in seen_items:
                    page = fetch(f"https://www.pqdi.cc/item/{item_id}", delay)
                    seen_items[item_id] = page is not None
                if not seen_items[item_id]:
                    continue
                item.pop("pqdi", None)
                notes.append(f"PQDI item page is up for {item['name']} ({item_id})")
    return notes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--delay", type=float, default=0.2)
    args = parser.parse_args()

    original = CATALOG.read_text(encoding="utf-8")
    catalog = json.loads(original)
    pending = sum(1 for boss in loot.iter_bosses(catalog) for table in boss.get("tables", []) if loot.is_pending_table(table))
    unlinked = sum(
        1
        for boss in loot.iter_bosses(catalog)
        for table in boss.get("tables", [])
        for item in table.get("items", [])
        if item.get("pqdi") is False
    )
    if pending == 0 and unlinked == 0:
        report = "No Time catch-up tables are waiting on PQDI.\n"
        print(report.strip())
        if args.report:
            args.report.write_text(report, encoding="utf-8")
        return

    try:
        notes = sync_catalog(catalog, args.delay)
    except urllib.error.URLError as error:
        raise SystemExit(f"PQDI request failed: {error}") from error

    updated = json.dumps(catalog, indent=2, ensure_ascii=True) + "\n"
    changed = updated != original
    if changed and not args.dry_run:
        CATALOG.write_text(updated, encoding="utf-8", newline="\n")

    lines = ["## Time catch-up PQDI check", ""]
    if not notes:
        lines.append("PQDI did not match any pending tables.")
    else:
        lines.extend(f"- {note}" for note in notes)
    lines.append("")
    lines.append("Catalog updated." if changed else "No catalog changes.")
    report = "\n".join(lines) + "\n"
    print(report)
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    if changed and args.dry_run:
        print("Dry run: catalog was not written.")


if __name__ == "__main__":
    main()
