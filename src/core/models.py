"""Modelos de datos compartidos por scrapers, comparador y exportadores."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date
from typing import Optional


@dataclass
class Quote:
    """Cotización de una ruta en una fuente concreta (eDreams o aerolínea)."""
    route_id: str
    origin: str
    destination: str
    depart_date: str
    return_date: Optional[str]
    airline_code: str
    airline_name: str
    source: str                # "edreams" | "airline"
    price_usd: float
    currency: str = "USD"
    stops: int = 0
    fare_class: str = "ECONOMY"
    scraped_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Comparison:
    """Diferencia entre eDreams y la web oficial de la aerolínea."""
    route_id: str
    origin: str
    destination: str
    depart_date: str
    return_date: Optional[str]
    airline_code: str
    airline_name: str
    edreams_price_usd: float
    airline_price_usd: float
    diff_usd: float            # airline - edreams (positivo = eDreams más barato)
    diff_pct: float
    flagged: bool              # True si |diff_usd| >= umbral
    cheaper_on: str            # "edreams" | "airline" | "tie"
    scraped_at: str
