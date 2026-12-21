"""Twiddle Storm: UG land-aura ramp + land-untap cyclers ≠ Dimir Control."""

from __future__ import annotations

from collections import Counter

from pauper_meta.classify import classify_deck


def _sodeq_twiddle(**extra: int) -> Counter[str]:
    """Sodeq 2026-12-20 Challenge #2 shell (DB list, not the screenshot labels)."""
    base = Counter(
        {
            "Brainstorm": 4,
            "Candy Trail": 1,
            "Deep Analysis": 2,
            "Esper Sojourners": 4,
            "Fertile Ground": 4,
            "Land Grant": 4,
            "Lórien Revealed": 4,
            "Make It So": 4,
            "Overgrowth": 1,
            "Preordain": 4,
            "Reaping the Graves": 2,
            "Rimewood Falls": 4,
            "Snow-Covered Forest": 3,
            "Snow-Covered Island": 1,
            "Stream of Thought": 2,
            "Tangled Islet": 1,
            "Twitch": 3,
            "Utopia Sprawl": 4,
            "Vizier of Tumbling Sands": 4,
            "Wild Growth": 4,
        }
    )
    base.update(extra)
    return base


def _ritual_sinkhole_no_twitch() -> Counter[str]:
    """RitualSinkhole 2026-12-14: same core without Twitch (Vizier + Sojourners)."""
    return Counter(
        {
            "Brainstorm": 4,
            "Deep Analysis": 3,
            "Esper Sojourners": 4,
            "Fallaji Archaeologist": 4,
            "Fertile Ground": 4,
            "Land Grant": 4,
            "Lórien Revealed": 3,
            "Make It So": 4,
            "Pop Quiz": 1,
            "Reaping the Graves": 3,
            "Snap": 3,
            "Snow-Covered Forest": 4,
            "Snow-Covered Island": 1,
            "Stream of Thought": 2,
            "Tangled Islet": 4,
            "Utopia Sprawl": 4,
            "Vizier of Tumbling Sands": 4,
            "Wild Growth": 4,
        }
    )


def _dimir_control() -> Counter[str]:
    return Counter(
        {
            "Counterspell": 4,
            "Brainstorm": 4,
            "Murmuring Mystic": 2,
            "Snuff Out": 4,
            "Cast Down": 2,
            "Baleful Strix": 4,
            "Preordain": 4,
            "Island": 10,
            "Swamp": 4,
            "Contaminated Aquifer": 4,
        }
    )


def test_sodeq_is_twiddle_storm_not_dimir_control() -> None:
    result = classify_deck(_sodeq_twiddle())
    assert result.archetype == "Twiddle Storm"


def test_ritual_sinkhole_without_twitch_is_twiddle_storm() -> None:
    result = classify_deck(_ritual_sinkhole_no_twitch())
    assert result.archetype == "Twiddle Storm"


def test_view_of_tumbling_sands_counts_as_untap_cycler() -> None:
    """View is the instant cycler; stored lists used Vizier, but View is equivalent."""
    counts = _sodeq_twiddle()
    counts["Vizier of Tumbling Sands"] = 0
    counts["Twitch"] = 0
    counts["View of Tumbling Sands"] = 4
    # Esper Sojourners ×4 still meets the cycler floor with View.
    result = classify_deck(counts)
    assert result.archetype == "Twiddle Storm"


def test_dimir_control_stays_dimir() -> None:
    assert classify_deck(_dimir_control()).archetype == "Dimir Control"


def test_izzet_control_stays_izzet() -> None:
    counts = Counter(
        {
            "Counterspell": 4,
            "Brainstorm": 4,
            "Murmuring Mystic": 3,
            "Skred": 4,
            "Galvanic Discharge": 4,
            "Breath Weapon": 2,
            "Preordain": 4,
            "Snow-Covered Island": 10,
            "Snow-Covered Mountain": 3,
            "Volatile Fjord": 4,
        }
    )
    assert classify_deck(counts).archetype == "Izzet Control"


def test_grixis_control_stays_grixis() -> None:
    counts = _dimir_control()
    counts.update({"Skred": 4, "Mountain": 2, "Island": 8, "Swamp": 2})
    assert classify_deck(counts).archetype == "Grixis Control"


def test_cycle_storm_stays_cycle_storm() -> None:
    counts = Counter(
        {
            "Lotus Petal": 4,
            "Dark Ritual": 4,
            "Songs of the Damned": 4,
            "Cabal Ritual": 3,
            "Drannith Stinger": 4,
            "Drannith Healer": 4,
            "Street Wraith": 4,
            "Reaping the Graves": 4,
            "Barren Moor": 4,
        }
    )
    assert classify_deck(counts).archetype == "Cycle Storm"


def test_turbo_fog_stays_turbo_fog() -> None:
    counts = Counter(
        {
            "Moment's Peace": 4,
            "Weather the Storm": 4,
            "Tangle": 3,
            "Fog": 1,
            "Respite": 1,
            "Stream of Thought": 2,
            "Growth Spiral": 4,
            "Arcane Denial": 4,
            "Island": 8,
            "Forest": 6,
        }
    )
    assert classify_deck(counts).archetype == "Turbo Fog"


def test_gruul_ramp_with_utopia_sprawl_is_not_twiddle() -> None:
    counts = Counter(
        {
            "Annoyed Altisaur": 4,
            "Board the Weatherlight": 3,
            "Writhing Chrysalis": 4,
            "Malevolent Rumble": 4,
            "Avenging Hunter": 3,
            "Arbor Elf": 4,
            "Utopia Sprawl": 4,
            "Forest": 16,
            "Mountain": 6,
        }
    )
    result = classify_deck(counts)
    assert result.archetype == "Gruul Ramp"
    assert result.archetype != "Twiddle Storm"


def test_high_tide_without_ramp_cyclers_stays_dimir_control() -> None:
    """High Tide currently falls through to Dimir Control; must not become Twiddle."""
    counts = Counter(
        {
            "High Tide": 4,
            "Brainstorm": 4,
            "Preordain": 4,
            "Deep Analysis": 2,
            "Counterspell": 2,
            "Ponder": 4,
            "Island": 18,
        }
    )
    result = classify_deck(counts)
    assert result.archetype != "Twiddle Storm"
    assert result.archetype == "Dimir Control"


def test_ramp_without_untap_cyclers_is_not_twiddle() -> None:
    counts = Counter(
        {
            "Utopia Sprawl": 4,
            "Wild Growth": 4,
            "Fertile Ground": 4,
            "Land Grant": 4,
            "Forest": 16,
            "Arbor Elf": 4,
        }
    )
    assert classify_deck(counts).archetype != "Twiddle Storm"


def test_untap_cyclers_without_ramp_are_not_twiddle() -> None:
    counts = Counter(
        {
            "Twitch": 4,
            "Vizier of Tumbling Sands": 4,
            "Esper Sojourners": 4,
            "Brainstorm": 4,
            "Deep Analysis": 2,
            "Island": 16,
        }
    )
    assert classify_deck(counts).archetype != "Twiddle Storm"
