"""Pauper ban windows used by the archetype classifier.

Dates are the Wizards announcement dates (effective immediately for tabletop;
Magic Online follows shortly after). A card is illegal on and after
``banned_from`` and before ``banned_until`` when an unban exists.

High Tide was trial-unbanned on 2025-03-31 and banned again on 2025-11-10.
"""

from __future__ import annotations

from datetime import date, datetime

# card -> tuple of (banned_from inclusive, banned_until exclusive or None)
# Sources:
# - Basking Broodscale, Deadly Dispute, Kuldotha Rebirth: 2025-03-31
#   https://magic.wizards.com/en/news/announcements/banned-and-restricted-announcement-march-31-2025
# - High Tide reban: 2025-11-10
#   https://magic.wizards.com/en/news/announcements/banned-and-restricted-november-10-2025
# - Seeker of Skybreak: 2026-06-29
# - Official Pauper list (checked 2026-12): Basking Broodscale remains banned.
PAUPER_BAN_WINDOWS: dict[str, tuple[tuple[str, str | None], ...]] = {
    "Basking Broodscale": (("2025-03-31", None),),
    "Deadly Dispute": (("2025-03-31", None),),
    "Kuldotha Rebirth": (("2025-03-31", None),),
    "Sojourner's Companion": (("2021-09-08", None),),
    "All That Glitters": (("2024-05-13", None),),
    "High Tide": (("2025-11-10", None),),
    "Seeker of Skybreak": (("2026-06-29", None),),
    "Cranial Plating": (("2008-12-01", None),),
    "Cranial Ram": (("2024-06-06", None),),
    "Monastery Swiftspear": (("2023-12-04", None),),
    "Gush": (("2019-05-20", None),),
    "Daze": (("2019-05-20", None),),
    "Gitaxian Probe": (("2019-05-20", None),),
    "Frantic Search": (("2011-06-20", None),),
}

# Archetypes that exist only while their defining card is legal.
# After the ban date the signature must not win, even if the stored list
# still contains the card (data error).
ARCHETYPE_DEFINING_CARDS: dict[str, tuple[str, ...]] = {
    "Broodscale Combo": ("Basking Broodscale",),
}


def parse_event_date(value: date | datetime | str | None) -> date | None:
    """Parse an event start / holding date. None stays None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    return date.fromisoformat(text[:10])


def card_banned_on(card: str, event_date: date | datetime | str | None) -> bool:
    """True when ``card`` is banned in Pauper on ``event_date``.

    ``event_date is None`` means the current format: every window that is
    still open (no until-date, or until-date in the future relative to the
    latest known ban) is treated as banned. Callers that know the event date
    should pass it.
    """
    windows = PAUPER_BAN_WINDOWS.get(card)
    if not windows:
        return False
    day = parse_event_date(event_date)
    if day is None:
        # Current-format default: banned if any window has no end date.
        return any(until is None for _start, until in windows)
    for start, until in windows:
        start_d = date.fromisoformat(start)
        if day < start_d:
            continue
        if until is None or day < date.fromisoformat(until):
            return True
    return False


def archetype_banned_on(
    archetype: str, event_date: date | datetime | str | None
) -> bool:
    """True when every defining card of ``archetype`` is banned on that date."""
    cards = ARCHETYPE_DEFINING_CARDS.get(archetype)
    if not cards:
        return False
    return all(card_banned_on(card, event_date) for card in cards)


def list_contains_banned_defining_card(
    archetype: str,
    counts: dict[str, int] | None,
    event_date: date | datetime | str | None,
) -> bool:
    """True when the list still contains a defining card that is banned that day."""
    cards = ARCHETYPE_DEFINING_CARDS.get(archetype)
    if not cards or not counts:
        return False
    return any(
        counts.get(card, 0) > 0 and card_banned_on(card, event_date) for card in cards
    )
