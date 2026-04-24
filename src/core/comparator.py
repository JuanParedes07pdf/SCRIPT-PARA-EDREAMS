"""Compara las cotizaciones eDreams vs. aerolínea y marca desviaciones."""
from __future__ import annotations

from typing import Iterable

from src.core.models import Comparison, Quote


def build_comparisons(
    edreams_quotes: Iterable[Quote],
    airline_quotes: Iterable[Quote],
    threshold_usd: float,
) -> list[Comparison]:
    """Cruza por (route_id, airline_code). Devuelve una fila por par hallado."""
    by_key_edreams = {(q.route_id, q.airline_code): q for q in edreams_quotes}
    by_key_airline = {(q.route_id, q.airline_code): q for q in airline_quotes}

    results: list[Comparison] = []
    for key, eq in by_key_edreams.items():
        aq = by_key_airline.get(key)
        if aq is None:
            continue
        diff = round(aq.price_usd - eq.price_usd, 2)
        pct = round((diff / eq.price_usd) * 100, 2) if eq.price_usd else 0.0
        if diff > 0:
            cheaper = "edreams"
        elif diff < 0:
            cheaper = "airline"
        else:
            cheaper = "tie"
        results.append(
            Comparison(
                route_id=eq.route_id,
                origin=eq.origin,
                destination=eq.destination,
                depart_date=eq.depart_date,
                return_date=eq.return_date,
                airline_code=eq.airline_code,
                airline_name=eq.airline_name,
                edreams_price_usd=eq.price_usd,
                airline_price_usd=aq.price_usd,
                diff_usd=diff,
                diff_pct=pct,
                flagged=abs(diff) >= threshold_usd,
                cheaper_on=cheaper,
                scraped_at=eq.scraped_at,
            )
        )
    return results
