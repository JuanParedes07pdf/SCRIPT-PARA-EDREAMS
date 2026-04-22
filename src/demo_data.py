"""Generador de datos demo reproducibles.

Sirve para dos cosas:
1. Probar el pipeline extremo a extremo (Excel + dashboard) cuando las
   páginas bloquean el scraper.
2. Semilla de datos para la demo inicial del dashboard.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import List, Tuple

from .carriers import get_carrier
from .models import FlightOffer

# Precios base plausibles (USD) por ruta según benchmarks públicos 2024-2025.
BASE_PRICES = {
    ("LIM", "MIA"): 520,
    ("LIM", "MEX"): 480,
    ("LIM", "MAD"): 880,
    ("LIM", "SCL"): 220,
    ("LIM", "BOG"): 260,
    ("LIM", "PTY"): 310,
    ("LIM", "EZE"): 390,
    ("LIM", "JFK"): 640,
}


def generate_demo_data(
    routes: list[dict],
    depart: date,
    return_: date,
    *,
    seed: int = 42,
) -> Tuple[List[FlightOffer], List[FlightOffer]]:
    rng = random.Random(seed)
    edreams: list[FlightOffer] = []
    airlines: list[FlightOffer] = []

    for r in routes:
        base = BASE_PRICES.get((r["origin"], r["destination"]), 500)
        for carrier in r["carriers"]:
            info = get_carrier(carrier)
            # Precio oficial aerolínea con ligera variación por aerolínea
            airline_price = round(base * rng.uniform(0.92, 1.12), 2)
            # eDreams normalmente aplica un pequeño markup o descuento;
            # introducimos casos con >=30 USD y otros sin diferencia relevante.
            delta = rng.choice([
                rng.uniform(30, 85),     # eDreams más caro (relevante)
                rng.uniform(-80, -30),   # eDreams más barato (relevante)
                rng.uniform(-15, 15),    # diferencia no relevante
            ])
            edreams_price = round(max(80.0, airline_price + delta), 2)

            airlines.append(FlightOffer(
                source=carrier,
                source_name=info["name"],
                origin=r["origin"],
                destination=r["destination"],
                carrier=carrier,
                carrier_name=info["name"],
                price_usd=airline_price,
                depart_date=depart,
                return_date=return_,
                stops=rng.choice([0, 1, 1]),
                duration_min=rng.randint(300, 900),
                url=info.get("site"),
            ))
            edreams.append(FlightOffer(
                source="edreams",
                source_name="eDreams",
                origin=r["origin"],
                destination=r["destination"],
                carrier=carrier,
                carrier_name=info["name"],
                price_usd=edreams_price,
                depart_date=depart,
                return_date=return_,
                stops=rng.choice([0, 1, 1]),
                duration_min=rng.randint(300, 900),
                url="https://www.edreams.pe/",
            ))
    return edreams, airlines
