"""Banned-card signatures must not win after the ban date."""

from __future__ import annotations

from collections import Counter

from pauper_meta.bans import archetype_banned_on, card_banned_on
from pauper_meta.classify import classify_deck


def _owl1013_jund_wildfire() -> Counter[str]:
    """Owl1013 2026-12-30 Challenge 16, 3rd place (DB deck 58767907)."""
    return Counter(
        {
            "Ichor Wellspring": 4,
            "Lembas": 2,
            "Nihil Spellbomb": 4,
            "Tithing Blade": 1,
            "Makeshift Munitions": 1,
            "Cast Down": 2,
            "Eviscerator's Insight": 2,
            "Fanatical Offering": 4,
            "Terminate": 2,
            "Krark-Clan Shaman": 2,
            "Nyxborn Hydra": 1,
            "Refurbished Familiar": 4,
            "Writhing Chrysalis": 4,
            "Drossforge Bridge": 4,
            "Forest": 2,
            "Mountain": 1,
            "Slagwoods Bridge": 4,
            "Swamp": 3,
            "Twisted Landscape": 3,
            "Vault of Whispers": 4,
            "Call Damage Control": 2,
            "Cleansing Wildfire": 4,
        }
    )


def _preban_broodscale() -> Counter[str]:
    return Counter(
        {
            "Basking Broodscale": 4,
            "Sadistic Glee": 4,
            "Malevolent Rumble": 4,
            "Writhing Chrysalis": 4,
            "Ichor Wellspring": 3,
            "Forest": 8,
            "Swamp": 6,
        }
    )


def test_broodscale_banned_on_and_after_2025_03_31() -> None:
    assert card_banned_on("Basking Broodscale", "2025-03-30") is False
    assert card_banned_on("Basking Broodscale", "2025-03-31") is True
    assert archetype_banned_on("Broodscale Combo", "2026-12-30") is True
    assert archetype_banned_on("Broodscale Combo", "2025-03-01") is False


def test_owl1013_third_place_is_jund_affinity_not_broodscale() -> None:
    result = classify_deck(_owl1013_jund_wildfire(), event_date="2026-12-30")
    assert result.archetype != "Broodscale Combo"
    assert result.archetype != "Jund Control"
    assert result.archetype == "Jund Affinity"


def test_postban_list_with_broodscale_is_not_published_as_combo() -> None:
    counts = _owl1013_jund_wildfire()
    counts["Basking Broodscale"] = 2
    result = classify_deck(counts, event_date="2026-12-30")
    assert result.archetype != "Broodscale Combo"


def test_preban_broodscale_signature_can_still_win() -> None:
    result = classify_deck(_preban_broodscale(), event_date="2025-03-01")
    assert result.archetype == "Broodscale Combo"


def test_wellspring_chrysalis_shell_without_broodscale_is_not_combo() -> None:
    """The old signature scored Wellspring + Chrysalis and never required Broodscale."""
    counts = Counter(
        {
            "Writhing Chrysalis": 4,
            "Ichor Wellspring": 4,
            "Malevolent Rumble": 4,
            "Forest": 10,
            "Mountain": 6,
        }
    )
    result = classify_deck(counts, event_date="2026-12-30")
    assert result.archetype != "Broodscale Combo"


def test_deadly_dispute_does_not_score_after_ban() -> None:
    assert card_banned_on("Deadly Dispute", "2026-12-30") is True
    assert card_banned_on("Kuldotha Rebirth", "2026-12-30") is True
    assert card_banned_on("High Tide", "2025-11-09") is False
    assert card_banned_on("High Tide", "2025-11-10") is True
    assert card_banned_on("Seeker of Skybreak", "2026-06-28") is False
    assert card_banned_on("Seeker of Skybreak", "2026-06-29") is True
