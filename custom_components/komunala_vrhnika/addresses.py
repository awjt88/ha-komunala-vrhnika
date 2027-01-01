"""Find the collection routes of an address in KPV's free-text street lists."""

import re
import unicodedata

# "Betajnova", "Tržaška cesta (od hiše 46 dalje)", "BEVKE (7, 7A)", "VRHNIKA (Čuža, Na klancu)"
ITEM = re.compile(r"([^,()]+)(?:\(([^()]*)\))?")
HOUSE = re.compile(r"(\d+)\s*([a-z]?)")


def key(name: str) -> str:
    """Ignore case, accents, spaces and dots: KPV writes "Cesta 6.maja", people type "trzaska"."""
    return "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if c.isalnum())


def house(number: str) -> tuple[int, str]:
    match = HOUSE.fullmatch(number.strip().lower())
    if not match:
        raise ValueError(number)
    return int(match[1]), match[2]


def _items(area: str):
    """Yield (street or settlement, house numbers or None for all of them)."""
    for text, inner in ITEM.findall(area):
        name = text.strip(" :").rsplit(":", 1)[-1].strip()
        if not name:
            continue
        if re.search(r"hiš|^\s*\d", inner):
            yield name, inner.lower()
        elif inner and inner != "del":  # a settlement followed by its streets
            yield from ((street.strip(), None) for street in inner.split(",") if street.strip())
        else:
            yield name, None


def _has_house(houses: str, number: tuple[int, str]) -> bool:
    if limits := re.search(r"od\D*(\d+)(?:\s*do\s*(\d+)([a-z]?))?", houses):
        first, last, letter = limits.groups()
        # "do 45" includes 45a, "do 19b" stops at 19b
        return (int(first), "") <= number <= ((int(last), letter or "z") if last else (10**6, ""))
    return number in {(int(n), letter) for n, letter in HOUSE.findall(houses)}


def streets(schedule: dict) -> list[str]:
    """Every street and settlement in the schedule, once."""
    names: dict[str, str] = {}
    for routes in schedule.values():
        for route in routes.values():
            for name, _ in _items(route["area"]):
                names.setdefault(key(name), name.title() if name.isupper() else name)
    return sorted(names.values(), key=lambda n: n.translate(str.maketrans("ČŠŽčšž", "CSZcsz")))


def find_routes(schedule: dict, street: str, number: str) -> dict[str, list[str]]:
    """Return the possible routes per bin. Several, when KPV lists the street on more than one."""
    wanted, at = key(street), house(number)
    found = {}
    for kind, routes in schedule.items():
        listed, whole = [], []
        for name, route in routes.items():
            for item, houses in _items(route["area"]):
                if key(item) != wanted:
                    continue
                if houses is None:
                    whole.append(name)
                elif _has_house(houses, at):
                    listed.append(name)
        # A listed house number is an exception to the route of the whole street.
        found[kind] = list(dict.fromkeys(listed or whole))
    return found
