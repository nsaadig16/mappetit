"""strArea (TheMealDB) -> cca3 (REST Countries) mapping: manual table, demonym and country name."""
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import structlog
from pymongo import UpdateOne
from pymongo.asynchronous.database import AsyncDatabase

from app.ingestion.models import AREA_COUNTRY_MAP, COUNTRIES, MEALS, MappingMethod

logger = structlog.get_logger(__name__)

# TheMealDB areas that do not match the REST Countries demonym, or that are ambiguous.
# An area with an empty tuple is deliberately left without a country (it is not a national cuisine).
# Lowercase key; the value is ISO alpha-3 codes.
MANUAL_AREA_MAP: dict[str, tuple[str, ...]] = {
    # Old names or typos in TheMealDB
    "argentinian": ("ARG",),
    "slovakian": ("SVK",),
    "venezulan": ("VEN",),
    # Demonyms shared by more than one country: the recipe counts for all of them
    "dominican": ("DMA", "DOM"),
    "congolese": ("COD", "COG"),
    "channel islander": ("GGY", "JEY"),
    # Unusual demonyms that REST Countries v5 might spell differently
    "american": ("USA",),
    "british": ("GBR",),
    "dutch": ("NLD",),
    "filipino": ("PHL",),
    "emirati": ("ARE",),
    "hong konger": ("HKG",),
    "kirghiz": ("KGZ",),
    "tadzhik": ("TJK",),
    "motswana": ("BWA",),
    "mosotho": ("LSO",),
    "ni-vanuatu": ("VUT",),
    "cape verdian": ("CPV",),
    "maldivan": ("MDV",),
    "burkinabe": ("BFA",),
    "icelander": ("ISL",),
    "surinamer": ("SUR",),
    "djibouti": ("DJI",),
    "gibraltar": ("GIB",),
    # Not a country
    "unknown": (),
}


@dataclass
class AreaMapping:
    """Result of the mapping: countries of each area (and how it was found) and areas that could not be mapped."""

    mapped: dict[str, list[tuple[str, MappingMethod]]] = field(default_factory=dict)
    unmapped: list[str] = field(default_factory=list)


def map_areas(areas: Iterable[str], countries: Mapping[str, Mapping[str, Any]]) -> AreaMapping:
    """Assigns countries to each area, case-insensitively, in this order:

    1. the manual table (`MANUAL_AREA_MAP`);
    2. the country's demonym (`Italian` -> ITA); a shared demonym gives all the countries that have it;
    3. the country's name, common or official (`France` -> FRA): TheMealDB also uses country names as areas.

    `countries` is `{cca3: {"demonym", "name_common", "name_official"}}`. Manual codes that are not in
    `countries` are ignored (there is no data yet or the country has changed).
    """
    by_demonym: dict[str, list[str]] = {}
    by_name: dict[str, list[str]] = {}
    for cca3, doc in countries.items():
        if doc.get("demonym"):
            by_demonym.setdefault(doc["demonym"].strip().casefold(), []).append(cca3)
        for field_name in ("name_common", "name_official"):
            name = doc.get(field_name)
            if name and cca3 not in by_name.get(name.strip().casefold(), []):
                by_name.setdefault(name.strip().casefold(), []).append(cca3)

    result = AreaMapping()
    for area in sorted(set(areas)):
        key = area.strip().casefold()
        pairs: list[tuple[str, MappingMethod]]
        if key in MANUAL_AREA_MAP:
            pairs = [(cca3, "manual") for cca3 in MANUAL_AREA_MAP[key] if cca3 in countries]
        elif key in by_demonym:
            pairs = [(cca3, "demonym") for cca3 in sorted(by_demonym[key])]
        else:
            pairs = [(cca3, "name") for cca3 in sorted(by_name.get(key, []))]
        if pairs:
            result.mapped[area] = pairs
        else:
            result.unmapped.append(area)
    return result


async def rebuild_area_map(db: AsyncDatabase, now: datetime) -> AreaMapping:
    """Recomputes `area_country_map` from the areas of `meals` and the demonyms and names of `countries` (idempotent).

    It is called when the API starts and when the ETL of either source finishes: the mapping depends on both.
    The valid pairs are written first and the ones no longer valid are deleted afterwards, so that
    a concurrent query never sees the collection empty.
    """
    areas = [a for a in await db[MEALS].distinct("area") if isinstance(a, str) and a.strip()]
    names = {"demonym": 1, "name_common": 1, "name_official": 1}
    countries = {doc["_id"]: doc async for doc in db[COUNTRIES].find({}, names)}
    mapping = map_areas(areas, countries)

    pairs = [(area, cca3, method) for area, codes in mapping.mapped.items() for cca3, method in codes]
    if pairs:
        await db[AREA_COUNTRY_MAP].bulk_write(
            [
                UpdateOne(
                    {"area": area, "cca3": cca3},
                    {"$set": {"method": method, "updated_at": now}},
                    upsert=True,
                )
                for area, cca3, method in pairs
            ],
            ordered=False,
        )
        stale = {"$nor": [{"area": area, "cca3": cca3} for area, cca3, _ in pairs]}
    else:
        stale = {}
    await db[AREA_COUNTRY_MAP].delete_many(stale)

    logger.info(
        "area_map_rebuilt",
        areas=len(areas),
        mapped=len(mapping.mapped),
        pairs=len(pairs),
        unmapped=mapping.unmapped,
    )
    return mapping
