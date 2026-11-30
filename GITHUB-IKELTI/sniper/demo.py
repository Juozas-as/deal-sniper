from .models import Listing


def demo_items() -> list[Listing]:
    """Explicit fictional dataset, isolated with a demo comparison namespace."""
    items = []
    for i, price in enumerate([35000, 36000, 35500, 36500, 37000, 35200, 35800, 36200, 19000]):
        items.append(
            Listing(
                source="manual",
                source_id=f"DEMO-phone-{i}",
                category="phones",
                title=f"[DEMO] iPhone 13 128GB #{i + 1}",
                price_cents=price,
                url=f"https://example.com/demo/phone/{i}",
                location="Vilnius" if i % 2 else "Kaunas",
                brand="Apple",
                model="iPhone 13",
                variant="128GB",
                comparison_key="demo:iphone13:128",
                description="IŠGALVOTI duomenys sąsajai patikrinti. Viskas veikia.",
                condition="working",
                details_complete=True,
                metadata={"demo": True},
            )
        )
    items.append(
        Listing(
            source="manual",
            source_id="DEMO-car",
            category="cars",
            title="[DEMO] Toyota Auris 2014",
            price_cents=390000,
            url="https://example.com/demo/car",
            location="Klaipėda",
            brand="Toyota",
            model="Auris",
            year=2014,
            mileage=190000,
            fuel="benzinas",
            gearbox="mechanine",
            description="IŠGALVOTAS skelbimas. Reikia diagnostikos.",
        )
    )
    return items
