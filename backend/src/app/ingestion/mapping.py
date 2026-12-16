"""Mapeig strArea (TheMealDB) -> cca3 (REST Countries): per gentilici + taula d'excepcions manuals."""
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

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


def map_areas(areas: Iterable[str], demonyms: Mapping[str, str | None]) -> AreaMapping:
    """Assigna països a cada àrea: primer la taula manual i, si no hi és, el gentilici (sense distingir majúscules).

    `demonyms` és `{cca3: gentilici}`. Un gentilici compartit dona tots els països que el tenen.
    Els codis manuals que no existeixen a `countries` s'ignoren (encara no hi ha dades o el país ha canviat).
    """
    by_demonym: dict[str, list[str]] = {}
    for cca3, demonym in demonyms.items():
        if demonym:
            by_demonym.setdefault(demonym.strip().casefold(), []).append(cca3)

    result = AreaMapping()
    for area in sorted(set(areas)):
        key = area.strip().casefold()
        if key in MANUAL_AREA_MAP:
            pairs = [(cca3, "manual") for cca3 in MANUAL_AREA_MAP[key] if cca3 in demonyms]
        else:
            pairs = [(cca3, "demonym") for cca3 in sorted(by_demonym.get(key, []))]
        if pairs:
            result.mapped[area] = pairs  # type: ignore[assignment]
        else:
            result.unmapped.append(area)
    return result


async def rebuild_area_map(db: AsyncDatabase, now: datetime) -> AreaMapping:
    """Recalcula `area_country_map` a partir de les àrees de `meals` i dels gentilicis de `countries` (idempotent).

    Es crida en acabar l'ETL de qualsevol de les dues fonts: el mapeig depèn de totes dues.
    Primer s'escriuen les parelles vàlides i després s'esborren les que ja no ho són, de manera que
    una consulta concurrent mai veu la col·lecció buida.
    """
    areas = [a for a in await db[MEALS].distinct("area") if isinstance(a, str) and a.strip()]
    demonyms = {doc["_id"]: doc.get("demonym") async for doc in db[COUNTRIES].find({}, {"demonym": 1})}
    mapping = map_areas(areas, demonyms)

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
