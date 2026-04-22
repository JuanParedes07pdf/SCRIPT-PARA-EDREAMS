"""Genera comparaciones precio-por-precio entre eDreams y la web oficial."""

from __future__ import annotations

from typing import Iterable, List

from .models import FlightOffer, PriceComparison


def compare(
    edreams_offers: Iterable[FlightOffer],
    airline_offers: Iterable[FlightOffer],
    *,
    threshold_usd: float = 30.0,
) -> List[PriceComparison]:
    ed_by_key = {
        (o.origin, o.destination, o.carrier, o.depart_date, o.return_date): o
        for o in edreams_offers
    }
    out: list[PriceComparison] = []
    for a in airline_offers:
        key = (a.origin, a.destination, a.carrier, a.depart_date, a.return_date)
        ed = ed_by_key.get(key)
        if ed is None:
            continue
        diff = ed.price_usd - a.price_usd
        diff_pct = (diff / a.price_usd) * 100.0 if a.price_usd else 0.0
        out.append(
            PriceComparison(
                origin=a.origin,
                destination=a.destination,
                carrier=a.carrier,
                carrier_name=a.carrier_name,
                depart_date=a.depart_date,
                return_date=a.return_date,
                edreams_price_usd=round(ed.price_usd, 2),
                airline_price_usd=round(a.price_usd, 2),
                diff_usd=round(diff, 2),
                diff_pct=round(diff_pct, 2),
                matches_threshold=abs(diff) >= threshold_usd,
                edreams_url=ed.url,
                airline_url=a.url,
            )
        )
    # Ordena por mayor diferencia absoluta
    out.sort(key=lambda c: abs(c.diff_usd), reverse=True)
    return out
