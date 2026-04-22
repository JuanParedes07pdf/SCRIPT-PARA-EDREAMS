from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


class FlightOffer(BaseModel):
    source: str                          # "edreams" | "LA" | "AA" | ...
    source_name: str                     # "eDreams" | "LATAM" | "American" | ...
    origin: str
    destination: str
    carrier: str                         # IATA code de la aerolínea operadora
    carrier_name: str
    price_usd: float
    currency_original: str = "USD"
    price_original: Optional[float] = None
    depart_date: date
    return_date: Optional[date] = None
    stops: int = 0
    duration_min: Optional[int] = None
    flight_number: Optional[str] = None
    fare_class: Optional[str] = None
    scraped_at: datetime = Field(default_factory=datetime.utcnow)
    url: Optional[str] = None


class PriceComparison(BaseModel):
    origin: str
    destination: str
    carrier: str
    carrier_name: str
    depart_date: date
    return_date: Optional[date]
    edreams_price_usd: float
    airline_price_usd: float
    diff_usd: float                      # edreams - airline (positivo = edreams más caro)
    diff_pct: float
    matches_threshold: bool
    edreams_url: Optional[str] = None
    airline_url: Optional[str] = None
    observed_at: datetime = Field(default_factory=datetime.utcnow)
