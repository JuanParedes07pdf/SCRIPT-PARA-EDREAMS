"""Catálogo simple de aerolíneas y sus webs oficiales de búsqueda."""

CARRIER_INFO = {
    "LA": {
        "name": "LATAM",
        "site": "https://www.latamairlines.com",
        "search_url": (
            "https://www.latamairlines.com/pe/es/ofertas-vuelos"
            "?origin={origin}&destination={destination}"
            "&outbound={depart}T12:00:00.000Z&inbound={return_}T12:00:00.000Z"
            "&adt=1&chd=0&inf=0&trip=RT&cabin=Economy&redemption=false&sort=RECOMMENDED"
        ),
    },
    "AA": {
        "name": "American Airlines",
        "site": "https://www.aa.com",
        "search_url": (
            "https://www.aa.com/booking/find-flights"
            "?slices=[{{\"orig\":\"{origin}\",\"dest\":\"{destination}\",\"departDate\":\"{depart}\"}},"
            "{{\"orig\":\"{destination}\",\"dest\":\"{origin}\",\"departDate\":\"{return_}\"}}]"
            "&passengers=[{{\"type\":\"adult\",\"count\":1}}]&tripType=roundTrip"
        ),
    },
    "CM": {
        "name": "Copa Airlines",
        "site": "https://www.copaair.com",
        "search_url": (
            "https://www.copaair.com/es-pe/reservas/seleccion-vuelo/"
            "?fromCity={origin}&toCity={destination}"
            "&departureDate={depart}&returnDate={return_}"
            "&adults=1&children=0&infants=0&travelClass=COACH"
        ),
    },
    "AV": {
        "name": "Avianca",
        "site": "https://www.avianca.com",
        "search_url": (
            "https://www.avianca.com/es/booking/select/"
            "?from={origin}&to={destination}"
            "&departure={depart}&return={return_}"
            "&adt=1&chd=0&inf=0&class=Economy&tripType=RT"
        ),
    },
    "AM": {
        "name": "Aeroméxico",
        "site": "https://www.aeromexico.com",
        "search_url": (
            "https://www.aeromexico.com/es-pe/booking/select/"
            "?origin={origin}&destination={destination}"
            "&departure={depart}&return={return_}&adults=1&kids=0&infants=0"
        ),
    },
    "IB": {
        "name": "Iberia",
        "site": "https://www.iberia.com",
        "search_url": (
            "https://www.iberia.com/es/buscador-vuelos/"
            "?origin={origin}&destination={destination}"
            "&departure={depart}&return={return_}&adults=1&children=0&infants=0&cabin=ECONOMY"
        ),
    },
    "AF": {
        "name": "Air France",
        "site": "https://www.airfrance.com",
        "search_url": (
            "https://wwws.airfrance.com/search/offers/?bookingFlow=LEISURE"
            "&pax=1:0:0:0:0&cabinClass=ECONOMY"
            "&activeConnection=0"
            "&connections=FROM:{origin};TO:{destination};DATE:{depart}T00:00:00,"
            "FROM:{destination};TO:{origin};DATE:{return_}T00:00:00"
        ),
    },
    "DL": {
        "name": "Delta",
        "site": "https://www.delta.com",
        "search_url": (
            "https://www.delta.com/flight-search/book-a-flight"
            "?tripType=ROUND_TRIP&priceSchedule=PRICE"
            "&fromCity={origin}&toCity={destination}"
            "&departureDate={depart}&returnDate={return_}&paxCount=1"
        ),
    },
    "AR": {
        "name": "Aerolíneas Argentinas",
        "site": "https://www.aerolineas.com.ar",
        "search_url": (
            "https://www.aerolineas.com.ar/es-ar/flightoffers?"
            "adt=1&inf=0&chd=0&flex=false&cabinClass=Economy"
            "&flightType=ROUND_TRIP&leg={origin}-{destination}-{depart}&leg={destination}-{origin}-{return_}"
        ),
    },
    "H2": {
        "name": "Sky Airline",
        "site": "https://www.skyairline.com",
        "search_url": (
            "https://www.skyairline.com/pe/booking/flights"
            "?origin={origin}&destination={destination}"
            "&departure={depart}&return={return_}&adults=1&kids=0&infants=0"
        ),
    },
    "JA": {
        "name": "JetSMART",
        "site": "https://jetsmart.com",
        "search_url": (
            "https://jetsmart.com/pe/es/"
            "?origin={origin}&destination={destination}"
            "&departure={depart}&return={return_}&adults=1&children=0&infants=0"
        ),
    },
}


def get_carrier(code: str) -> dict:
    return CARRIER_INFO.get(code, {"name": code, "site": "", "search_url": ""})
