"""KMZ/KML -> chainage-named alignment points."""
from __future__ import annotations

import math
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from dpr.models import AlignmentPoint, Chainage, Document
from dpr.normalize.chainage import parse_chainage

EARTH_R_M = 6_371_000.0
_NS = re.compile(r"^\{.*?\}")


def _tag(el: ET.Element) -> str:
    return _NS.sub("", el.tag)


def _load_root(path: Path) -> ET.Element:
    if path.suffix.lower() == ".kmz":
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            return ET.fromstring(z.read(name))
    return ET.parse(path).getroot()


def read_kml(doc: Document) -> list[AlignmentPoint]:
    """Placemarks whose name parses as a chainage.

    Raises:
        StopIteration: KMZ without a KML file.
        ET.ParseError: malformed XML.
    """
    pts = []
    for pm in _load_root(Path(doc.path)).iter():
        if _tag(pm) != "Placemark":
            continue
        name = next((e.text for e in pm.iter() if _tag(e) == "name" and e.text), "")
        coord = next((e.text for e in pm.iter() if _tag(e) == "coordinates" and e.text), None)
        ch = parse_chainage(name or "")
        if not ch or not coord:
            continue
        try:
            lon, lat = (float(x) for x in coord.strip().split(",")[:2])
        except ValueError:
            continue
        pts.append(AlignmentPoint(chainage=Chainage(metres=ch.metres, raw=name.strip(), system="design"),
                                  lon=lon, lat=lat))
    return pts


def haversine_m(a: AlignmentPoint, b: AlignmentPoint) -> float:
    """Great-circle distance between two points in metres."""
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dphi, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R_M * math.asin(math.sqrt(h))
