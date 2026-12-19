"""Mapeig strArea (TheMealDB) -> cca3 (REST Countries): taula manual, gentilici i nom del país."""
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import structlog
from pymongo import UpdateOne
from pymongo.asynchronous.database import AsyncDatabase

from app.ingestion.models import AREA_COUNTRY_MAP, COUNTRIES, MEALS, MappingMethod

logger = structlog.get_logger(__name__)

# Àrees de TheMealDB que no coincideixen amb el gentilici de REST Countries, o que són ambigües.
# Una àrea amb una tupla buida es deixa sense país expressament (no és una cuina nacional).
# Clau en minúscules; el valor són codis ISO alpha-3.
MANUAL_AREA_MAP: dict[str, tuple[str, ...]] = {
    # Noms antics o amb errors tipogràfics a TheMealDB
    "argentinian": ("ARG",),
    "slovakian": ("SVK",),
    "venezulan": ("VEN",),
    # Gentilicis compartits per més d'un país: la recepta compta per a tots
    "dominican": ("DMA", "DOM"),
    "congolese": ("COD", "COG"),
    "channel islander": ("GGY", "JEY"),
    # Gentilicis poc habituals que la v5 de REST Countries podria escriure diferent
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
    # No és cap país
    "unknown": (),
}


@dataclass
class AreaMapping:
    """Resultat del mapeig: països de cada àrea (i com s'ha trobat) i àrees que no s'han pogut mapar."""

    mapped: dict[str, list[tuple[str, MappingMethod]]] = field(default_factory=dict)
    unmapped: list[str] = field(default_factory=list)


def map_areas(areas: Iterable[str], countries: Mapping[str, Mapping[str, Any]]) -> AreaMapping:
    """Assigna països a cada àrea, sense distingir majúscules, en aquest ordre:

    1. la taula manual (`MANUAL_AREA_MAP`);
    2. el gentilici del país (`Italian` -> ITA); un gentilici compartit dona tots els països que el tenen;
    3. el nom del país, comú o oficial (`France` -> FRA): TheMealDB també fa servir noms de país com a àrea.

    `countries` és `{cca3: {"demonym", "name_common", "name_official"}}`. Els codis manuals que no són a
    `countries` s'ignoren (encara no hi ha dades o el país ha canviat).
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
    """Recalcula `area_country_map` a partir de les àrees de `meals` i dels gentilicis i noms de `countries` (idempotent).

    Es crida en arrencar l'API i en acabar l'ETL de qualsevol de les dues fonts: el mapeig depèn de totes dues.
    Primer s'escriuen les parelles vàlides i després s'esborren les que ja no ho són, de manera que
    una consulta concurrent mai veu la col·lecció buida.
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
