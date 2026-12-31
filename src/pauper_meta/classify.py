"""Heuristic archetype classifier (existing-site-ish Pauper names)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime

from .bans import (
    archetype_banned_on,
    card_banned_on,
    list_contains_banned_defining_card,
    parse_event_date,
)

# (canonical_name, weight, signature_cards)
# Weights are additive; highest score wins. Ties → first listed among max.
SIGNATURES: list[tuple[str, list[tuple[str, int]]]] = [
    # Affinity family base score (color via _resolve_affinity_family).
    # Shared artifact-land / sac package; Dimir ≠ Grixis ≠ Esper ≠ Jund.
    (
        "Grixis Affinity",
        [
            ("Reckoner's Bargain", 5),
            ("Deadly Dispute", 3),
            ("Krark-Clan Shaman", 4),
            ("Myr Enforcer", 3),
            ("Sojourner's Companion", 2),
            ("Blood Fountain", 2),
            ("Refurbished Familiar", 3),
            ("Makeshift Munitions", 2),
        ],
    ),
    # Ephemerate family base score (color via _resolve_ephemerate_family).
    # Ephemerate + Mulldrifter + Archaeomancer package; black splash → Esper,
    # otherwise Jeskai (true WRU / non-black shells).
    (
        "Jeskai Ephemerate",
        [
            ("Ephemerate", 5),
            ("Mulldrifter", 3),
            ("Solitary Confinement", 4),
            ("Wall of Roots", 2),
            ("Kenku Artificer", 2),
            ("Sunscape Familiar", 3),
            ("Archaeomancer", 2),
        ],
    ),
    # Control family base score (color via _resolve_control_family).
    # Counter/cantrip/Mystic shell; Dimir ≠ Izzet ≠ Grixis (black ≠ red).
    (
        "Dimir Control",
        [
            ("Counterspell", 2),
            ("Snuff Out", 3),
            ("Gurmag Angler", 3),
            ("Brainstorm", 2),
            ("Spell Pierce", 1),
            ("Murmuring Mystic", 3),
            ("Deep Analysis", 2),
            ("Contaminated Aquifer", 2),
        ],
    ),
    # Faeries family base score (color via _resolve_faeries_family).
    # Dimir / Izzet / Mono-Blue / Grixis share Sprite+Ninja core; black ≠ red.
    (
        "Dimir Faeries",
        [
            ("Ninja of the Deep Hours", 5),
            ("Spellstutter Sprite", 5),
            ("Faerie Seer", 3),
            ("Moon-Cursed Cleric", 2),
            ("Snuff Out", 2),
            ("Counterspell", 2),
        ],
    ),
    (
        "Izzet Faeries",
        [
            ("Ninja of the Deep Hours", 5),
            ("Spellstutter Sprite", 5),
            ("Faerie Seer", 3),
            ("Skred", 3),
            ("Lightning Bolt", 2),
            ("Crimson Fleet Commodore", 2),
            ("Counterspell", 2),
        ],
    ),
    # Madness family base score (color via _resolve_madness_family).
    # Loot + Temper/Imp/Kiss core; Mono-Red ≠ Rakdos ≠ Boros (black/white splash).
    (
        "Mono-Red Madness",
        [
            ("Voldaren Epicure", 3),
            ("Sneaky Snacker", 4),
            ("Grab the Prize", 4),
            ("Highway Robbery", 3),
            ("Faithless Looting", 3),
            ("Galvanic Blast", 2),
            ("Kessig Flamebreather", 3),
        ],
    ),
    (
        "Burn",
        [
            ("Lightning Bolt", 3),
            ("Needle Drop", 4),
            ("Fireblast", 4),
            ("Lava Dart", 3),
            ("Rift Bolt", 3),
            ("Searing Blaze", 2),
            ("Chain Lightning", 2),
        ],
    ),
    (
        "Walls Combo",
        [
            ("Overgrown Battlement", 4),
            ("Axebane Guardian", 5),
            ("Secret Door", 3),
            ("Drift of Phantasms", 3),
            ("Lead the Stampede", 3),
            ("Galvanic Alchemist", 3),
            ("Shield-Wall Sentinel", 2),
            ("Valakut Invoker", 2),
        ],
    ),
    (
        "Bogles",
        [
            ("Slippery Bogle", 5),
            ("Gladecover Scout", 5),
            ("Ethereal Armor", 4),
            ("Rancor", 3),
            ("Ancestral Mask", 4),
            ("Armadillo Cloak", 3),
        ],
    ),
    (
        "Tron",
        [
            ("Urza's Mine", 4),
            ("Urza's Power Plant", 4),
            ("Urza's Tower", 4),
            ("Crop Rotation", 3),
            ("Expedition Map", 3),
            ("Fangren Marauder", 2),
            ("Breath Weapon", 2),
            ("Rolling Hamsphere", 3),
            ("Candy Trail", 2),
        ],
    ),
    (
        "Poison",
        [
            ("Glistener Elf", 4),
            ("Ichorclaw Myr", 4),
            ("Vines of Vastwood", 3),
            ("Might of Old Krosa", 3),
            ("Snakeskin Veil", 2),
            ("Llanowar Augur", 3),
        ],
    ),
    # Terror family base score (color via _resolve_terror_family).
    # Mono-U (Cryptic Serpent) stays U Terror; Gurmag / black removal → UB Terror.
    # Sneaky Snacker alone does not rename (global color exclusion).
    (
        "U Terror",
        [
            ("Tolarian Terror", 4),
            ("Cryptic Serpent", 3),
            ("Gurmag Angler", 3),
            ("Snuff Out", 2),
            ("Troll of Khazad-dum", 4),
            ("Sneaky Snacker", 2),
            ("Brainstorm", 2),
            ("Mental Note", 3),
            ("Thought Scour", 2),
        ],
    ),
    # Broodscale Combo is the Sadistic Glee + Basking Broodscale deck.
    # Basking Broodscale has been banned since 2025-03-31, so this signature
    # must not win on or after that date. The old weights (Wellspring /
    # Chrysalis / Dispute) were matching post-ban Jund Wildfire and Gardens.
    (
        "Broodscale Combo",
        [
            ("Basking Broodscale", 6),
            ("Sadistic Glee", 5),
            ("Malevolent Rumble", 3),
            ("Writhing Chrysalis", 4),
            ("Implement of Combustion", 3),
            ("Ichor Wellspring", 2),
            ("Making of a Masterpiece", 3),
            ("Deadly Dispute", 2),
            ("Experimental Synthesizer", 2),
        ],
    ),
    # Former "Kuldotha Aggro" (Rebirth banned) → split Rally vs Axe.
    # Shared goblin/synth fillers; axis cards decide. Mixed/ambiguous → Rally.
    (
        "Mono Red Rally",
        [
            ("Rally at the Hornburg", 5),
            ("Burning-Tree Emissary", 5),
            ("Goblin Bushwhacker", 3),
            ("Goblin Tomb Raider", 3),
            ("Experimental Synthesizer", 2),
            ("Galvanic Blast", 2),
            ("Voldaren Epicure", 2),
            ("Clockwork Percussionist", 2),
        ],
    ),
    (
        "Mono Red Axe",
        [
            ("Inventor's Axe", 5),
            ("Gingerbrute", 5),
            ("Goblin Tomb Raider", 2),
            ("Goblin Bushwhacker", 2),
            ("Experimental Synthesizer", 2),
            ("Clockwork Percussionist", 2),
            ("Galvanic Blast", 1),
            ("Reckless Lackey", 2),
        ],
    ),
    (
        "Elves",
        [
            ("Quirion Ranger", 3),
            ("Priest of Titania", 4),
            ("Timberwatch Elf", 4),
            ("Lys Alana Huntmaster", 3),
            ("Wellwisher", 2),
            ("Nettle Sentinel", 3),
            ("Jaspera Sentinel", 2),
        ],
    ),
    # True Gates / Caw package only. Squadron Hawk alone must not win:
    # Boros Tribe (Tireless Tribe + Inside Out) and WW Screech also run Hawk.
    (
        "Caw-Gates",
        [
            ("Squadron Hawk", 5),
            ("Basilisk Gate", 4),
            ("Citadel Gate", 3),
            ("Heap Gate", 2),
            ("Sacred Cat", 3),
            ("Guardian of the Guildpact", 3),
            ("Prismari Command", 2),
        ],
    ),
    # Boros Tribe: Tireless Tribe + Inside Out combo (not Caw-Gates, not Madness loot).
    (
        "Boros Tribe",
        [
            ("Tireless Tribe", 5),
            ("Inside Out", 5),
            ("Thrilling Discovery", 3),
            ("Pursue the Past", 3),
            ("Spirit Mascot", 2),
            ("Aurora Eidolon", 2),
            ("Battle Screech", 2),
            ("Faithless Looting", 2),
        ],
    ),
    (
        "Spy Combo",
        [
            ("Mesmeric Fiend", 3),
            ("Hitchclaw Recluse", 2),
            ("Masked Vandal", 2),
            ("Generous Ent", 2),
            ("Lotleth Giant", 3),
            ("Dread Return", 4),
            ("Cabal Ritual", 3),
            ("Songs of the Damned", 4),
        ],
    ),
    # Cycle Storm (true cycling-storm combo): Lotus Petal + Dark Ritual + Songs
    # + Drannith/Street Wraith cyclers + Reaping the Graves. Core gate required.
    # Do NOT include Weather the Storm / fog effects — those are Turbo Fog.
    (
        "Cycle Storm",
        [
            ("Lotus Petal", 4),
            ("Dark Ritual", 4),
            ("Songs of the Damned", 4),
            ("Cabal Ritual", 3),
            ("Drannith Stinger", 3),
            ("Drannith Healer", 3),
            ("Street Wraith", 3),
            ("Reaping the Graves", 4),
            ("Rowan's Grim Search", 2),
            ("Imposing Vantasaur", 2),
            ("Monstrous Carabid", 2),
            ("Horror of the Broken Lands", 2),
        ],
    ),
    # Turbo Fog (UG fog mill): Moment's Peace + Weather the Storm / Tangle / Fog
    # + Stream of Thought. Distinct from Cycle Storm cycling combo.
    # Core gate avoids Poison / proliferate lists that splash Weather the Storm.
    (
        "Turbo Fog",
        [
            ("Moment's Peace", 5),
            ("Weather the Storm", 4),
            ("Tangle", 3),
            ("Fog", 2),
            ("Respite", 2),
            ("Stream of Thought", 3),
            ("Growth Spiral", 2),
            ("Arcane Denial", 2),
            ("Behold the Multiverse", 2),
            ("Embrace the Paradox", 2),
            ("Plunder the Trollshaws", 2),
            ("Accumulated Knowledge", 2),
        ],
    ),
    # Twiddle Storm (UG): Utopia Sprawl / Wild Growth / Fertile Ground / Overgrowth
    # plus land-untap cyclers (Twitch, Vizier/View of Tumbling Sands, Esper Sojourners).
    # Core gate required. Must beat Dimir Control (Brainstorm / Deep Analysis) and
    # Gruul Ramp (Utopia Sprawl) for this shell; do not steal Control / Cycle Storm / Turbo Fog.
    (
        "Twiddle Storm",
        [
            ("Utopia Sprawl", 5),
            ("Wild Growth", 5),
            ("Fertile Ground", 4),
            ("Overgrowth", 3),
            ("Dawn's Reflection", 3),
            ("Land Grant", 3),
            ("Twitch", 5),
            ("Vizier of Tumbling Sands", 5),
            ("View of Tumbling Sands", 5),
            ("Esper Sojourners", 4),
            ("Make It So", 3),
            ("Reaping the Graves", 2),
            ("Stream of Thought", 2),
        ],
    ),
    # Ruby Storm (Kampo-style): Goblin Anarchomancer + Thornscape Familiar (~4+4),
    # Sandstone Needle / Hickory Woodlot, rituals + storm/cantrips.
    # Core gate in classify_deck avoids storage-land-only / generic red false positives.
    # Must outscore Mono-Red Madness (Highway Robbery) and Cycle Storm (Lotus Petal) overlaps.
    (
        "Ruby Storm",
        [
            ("Goblin Anarchomancer", 5),
            ("Thornscape Familiar", 5),
            ("Sandstone Needle", 4),
            ("Hickory Woodlot", 4),
            ("Desperate Ritual", 3),
            ("Seething Song", 3),
            ("Manamorphose", 3),
            ("Glimpse the Impossible", 3),
            ("Twinned Vision", 3),
            ("Seize the Storm", 3),
            ("Wrenn's Resolve", 2),
            ("Geothermal Crevice", 2),
            ("First Day of Class", 2),
            ("Crossover Collaboration", 2),
            ("Big Score", 1),
        ],
    ),
    (
        "Familiars",
        [
            ("Sunscape Familiar", 5),
            ("God-Pharaoh's Faithful", 4),
            ("Snap", 3),
            ("Prohibit", 2),
            ("Archaeomancer", 3),
            ("Ephemerate", 3),
            ("Mulldrifter", 2),
        ],
    ),
    (
        "Gruul Ramp",
        [
            ("Annoyed Altisaur", 4),
            ("Board the Weatherlight", 3),
            ("Writhing Chrysalis", 3),
            ("Malevolent Rumble", 2),
            ("Avenging Hunter", 3),
            ("Arbor Elf", 2),
            ("Utopia Sprawl", 3),
        ],
    ),
    (
        "Mono-Blue Faeries",
        [
            ("Ninja of the Deep Hours", 4),
            ("Spellstutter Sprite", 4),
            ("Faerie Seer", 3),
            ("Moon-Cursed Cleric", 2),
            ("Counterspell", 2),
            ("Spire Golem", 3),
        ],
    ),
    (
        "BG Gardens",
        [
            ("Cuombajj Witches", 4),
            ("Suffocating Fumes", 2),
            ("Spinning Darkness", 3),
            ("Okiba-Gang Shinobi", 3),
            ("Crypt Rats", 3),
            ("Chainer's Edict", 2),
        ],
    ),
    # Former "Glitters" → Hawk family (Boros base; color via _resolve_hawk_variant).
    # Glint Hawk is required to score (see classify_deck). Snacker does not add a color.
    # Refurbished Familiar / Cryogen Relic are splash signals, not signature weights
    # (Familiar also scores Grixis Affinity — Hawk core must win when Glint Hawk is present).
    (
        "Boros Hawk",
        [
            ("Glint Hawk", 6),
            ("Kor Skyfisher", 4),
            ("Lembas", 3),
            ("Prophetic Prism", 3),
            ("Cryogen Relic", 3),
            ("Experimental Synthesizer", 2),
            ("Navigator's Compass", 2),
            ("Melded Moxite", 2),
            ("Thraben Charm", 2),
            ("Cleansing Wildfire", 2),
            ("Dispatch", 2),
            ("Galvanic Blast", 1),
        ],
    ),
]

# Cards that never contribute to color-in-name classification (global).
# Sneaky Snacker is UB but is a loot payoff, not a splash. Vandalblast is often
# a one-of red hate piece that must not rename Mono-Blue / Dimir shells.
_COLOR_NAMING_EXCLUSIONS = frozenset(
    {
        "Sneaky Snacker",
        "Vandalblast",
    }
)


def _has_splash(counts: Counter[str], splash: frozenset[str]) -> bool:
    """True if any splash-signal card is present (excluding global naming exceptions)."""
    return any(
        counts.get(card, 0) > 0
        for card in splash
        if card not in _COLOR_NAMING_EXCLUSIONS
    )


# Non-land splash signals for Hawk color naming.
# Makeshift Munitions is red (not a black splash) — do not put it here.
_HAWK_BLACK_SPLASH = frozenset(
    {
        "Refurbished Familiar",
        "Cast Down",
        "Tithing Blade",
        "Grim Bauble",
        "Blood Fountain",
        "Eviscerator's Insight",
        "Fanatical Offering",
        "Okiba-Gang Shinobi",
        "Thorn of the Black Rose",
        "Nihil Spellbomb",
        "Suffocating Fumes",
        "Mukotai Ambusher",
        "Black Mage's Rod",
        "Oroku Saki, Shredder Rising",
        "Deadly Dispute",
        "Snuff Out",
        "Duress",
        "Mardu Devotee",
        "Omen of the Dead",
        "Reckoner's Bargain",
    }
)
_HAWK_BLUE_SPLASH = frozenset(
    {
        "Cryogen Relic",
        "Thoughtcast",
        "Baleful Strix",
        "Hydroblast",
        "Blue Elemental Blast",
        "Counterspell",
        "Brainstorm",
        "Lorien Revealed",
        "Spell Pierce",
        "Force Spike",
        "Metallic Rebuke",
        "Dream Stalker",
    }
)
_HAWK_GREEN_SPLASH = frozenset(
    {
        "Weather the Storm",
        "Pulse of Murasa",
        "Arbor Elf",
        "Utopia Sprawl",
        "Annoyed Altisaur",
        "Avenging Hunter",
        "Snakeskin Veil",
        "Ram Through",
    }
)
# Non-land red signals. Without these, black splash is Orzhov (WB), not Mardu (WRB).
# Makeshift Munitions / Vandalblast alone must not invent red for naming
# (Munitions is red but excluded here; Vandalblast is in _COLOR_NAMING_EXCLUSIONS).
_HAWK_RED_SPLASH = frozenset(
    {
        "Galvanic Blast",
        "Lightning Bolt",
        "Experimental Synthesizer",
        "Cleansing Wildfire",
        "Krark-Clan Shaman",
        "Torch the Tower",
        "Melded Moxite",
        "Pyroblast",
        "Red Elemental Blast",
        "Cast into the Fire",
        "Gorilla Shaman",
        "Breath Weapon",
        "Chain Lightning",
        "Lava Dart",
        "Reckless Impulse",
        "Wrenn's Resolve",
        "Kuldotha Rebirth",
        "Goblin Tomb Raider",
        "Clockwork Percussionist",
    }
)
_HAWK_FAMILY = frozenset(
    {
        "Boros Hawk",
        "Orzhov Hawk",
        "Mardu Hawk",
        "Jeskai Hawk",
        "4c Hawk",
        "Naya Hawk",
        "5c Hawk",
    }
)

# Ephemerate color naming (mainboard). Snacker / Vandalblast excluded via
# _COLOR_NAMING_EXCLUSIONS. Lands alone do not rename Jeskai → Esper.
_EPHEMERATE_BLACK_SPLASH = frozenset(
    {
        "Baleful Strix",
        "Cast Down",
        "Cut Down",
        "Refurbished Familiar",
        "Crypt Incursion",
        "Suffocating Fumes",
        "Extract a Confession",
        "Snuff Out",
        "Grim Bauble",
        "Tithing Blade",
        "Duress",
        "Arms of Hadar",
        "Chainer's Edict",
        "Nihil Spellbomb",
        "Shadow Prophecy",
        "Thorn of the Black Rose",
        "Drown in Sorrow",
        "Gurmag Angler",
        "Okiba-Gang Shinobi",
        "Blood Fountain",
        "Deadly Dispute",
        "Fanatical Offering",
        "Eviscerator's Insight",
        "Mukotai Ambusher",
        "Agony Warp",
        "Defile",
        "Echoing Decay",
        "Unexpected Fangs",
        "Vampire Sovereign",
        "Omen of the Dead",
    }
)
_EPHEMERATE_FAMILY = frozenset({"Jeskai Ephemerate", "Esper Ephemerate"})

# Control color naming (mainboard). Snacker / Vandalblast excluded via
# _COLOR_NAMING_EXCLUSIONS. Twinned Vision alone must not add red (loot; same
# spirit as Madness). Lands alone do not rename Dimir → Izzet.
# Neither B nor R splash keeps Dimir Control (Mono-Blue High Tide etc. that
# only hit the Control signature stay Dimir rather than inventing Mono-Blue Control).
_CONTROL_BLACK_SPLASH = frozenset(
    {
        "Snuff Out",
        "Cast Down",
        "Gurmag Angler",
        "Baleful Strix",
        "Thorn of the Black Rose",
        "Suffocating Fumes",
        "Extract a Confession",
        "Cut Down",
        "Duress",
        "Unexpected Fangs",
        "Agony Warp",
        "Arms of Hadar",
        "Chainer's Edict",
        "Echoing Decay",
        "Tithing Blade",
        "Okiba-Gang Shinobi",
        "Blood Fountain",
        "Terminate",
        "Defile",
        "Crypt Incursion",
        "Drown in Sorrow",
        "Nihil Spellbomb",
        "Mukotai Ambusher",
        "Accursed Marauder",
    }
)
_CONTROL_RED_SPLASH = frozenset(
    {
        "Skred",
        "Lightning Bolt",
        "Crimson Fleet Commodore",
        "Cast into the Fire",
        "Galvanic Discharge",
        "Suplex",
        "Breath Weapon",
        "Pyroblast",
        "Red Elemental Blast",
        "Fiery Cannonade",
        "Electrickery",
        "Gorilla Shaman",
        "Lava Dart",
        "Chain Lightning",
        "Torch the Tower",
        "Abrade",
        "Sulfurous Blast",
        "Terminate",
        "Fire/Ice",
        "Fire // Ice",
        "Gut Shot",
        "Oliphaunt",
        "Seize the Storm",
        # Twinned Vision intentionally omitted (loot; not a red splash signal).
    }
)
_CONTROL_FAMILY = frozenset({"Dimir Control", "Izzet Control", "Grixis Control"})

# Faeries color naming (mainboard). Snacker / Vandalblast excluded via
# _COLOR_NAMING_EXCLUSIONS (and Vandalblast omitted from the red set below).
_FAERIES_BLACK_SPLASH = frozenset(
    {
        "Snuff Out",
        "Cast Down",
        "Thorn of the Black Rose",
        "Suffocating Fumes",
        "Extract a Confession",
        "Mukotai Ambusher",
        "Agony Warp",
        "Baleful Strix",
        "Arms of Hadar",
        "Gurmag Angler",
        "Cut Down",
        "Okiba-Gang Shinobi",
        "Duress",
        "Chainer's Edict",
        "Echoing Decay",
        "Tithing Blade",
        "Unexpected Fangs",
        "Dihada's Ploy",
        "Mob Lookout",
        "Peppersmoke",
        "Blood Fountain",
        "Refurbished Familiar",
        "Oroku Saki, Shredder Rising",
        "Wekhdu, Midnight Hunter",
        "Troll of Khazad-dum",
        "Troll of Khazad-dûm",
    }
)
_FAERIES_RED_SPLASH = frozenset(
    {
        "Skred",
        "Lightning Bolt",
        "Crimson Fleet Commodore",
        "Cast into the Fire",
        "Galvanic Discharge",
        "Suplex",
        "Fire/Ice",
        "Fire // Ice",
        "Guttersnipe",
        "Oliphaunt",
        "Abandon Attachments",
        "Breath Weapon",
        "Pyroblast",
        "Red Elemental Blast",
        "Fiery Cannonade",
        "Electrickery",
        "Gorilla Shaman",
        "Smash to Smithereens",
        "Lava Dart",
        "Chain Lightning",
    }
)
_FAERIES_FAMILY = frozenset(
    {"Dimir Faeries", "Izzet Faeries", "Mono-Blue Faeries", "Grixis Faeries"}
)

# Affinity artifact lands / bridges (core gate). Basics alone do not count.
_AFFINITY_ARTIFACT_LANDS = frozenset(
    {
        "Seat of the Synod",
        "Vault of Whispers",
        "Great Furnace",
        "Ancient Den",
        "Tree of Tales",
        "Darksteel Citadel",
        "Mistvault Bridge",
        "Drossforge Bridge",
        "Silverbluff Bridge",
        "Rustvale Bridge",
        "Razortide Bridge",
        "Goldmire Bridge",
        "Slagwoods Bridge",
        "Tanglepool Bridge",
        "Darkmoss Bridge",
    }
)

# Affinity color naming (mainboard). Sneaky Snacker alone does not add a color.
_AFFINITY_WHITE_SPLASH = frozenset(
    {
        "Dispatch",
        "Thraben Inspector",
        "Novice Inspector",
        "Leonardo, Big Brother",
        "Ardent Recruit",
        "Thraben Charm",
        "Salt Road Packbeast",
        "Kor Skyfisher",
        "Mardu Devotee",
        "Lunarch Veteran",
        "Palace Sentinels",
        "Darval, Whose Web Protects",
    }
)
_AFFINITY_BLUE_SPLASH = frozenset(
    {
        "Thoughtcast",
        "Cryogen Relic",
        "Gearseeker Serpent",
        "Metallic Rebuke",
        "Hard Evidence",
        "Utrom Monitor",
        "Kenku Artificer",
        "Baleful Strix",
        "Moon-Circuit Hacker",
        "Sewer-veillance Cam",
        "Of One Mind",
        "Lórien Revealed",
        "Lorien Revealed",
        "Counterspell",
        "Abjure",
        "Somber Hoverguard",
        "Network Disruptor",
        "Silver Raven",
        "Reverse Engineer",
        "Ninja of the Deep Hours",
    }
)
_AFFINITY_BLACK_SPLASH = frozenset(
    {
        "Refurbished Familiar",
        "Reckoner's Bargain",
        "Deadly Dispute",
        "Blood Fountain",
        "Cast Down",
        "Fanatical Offering",
        "Toxin Analysis",
        "Eviscerator's Insight",
        "Black Mage's Rod",
        "Gixian Infiltrator",
        "Defile",
        "Tithing Blade",
        "Snuff Out",
        "Troll of Khazad-dum",
        "Troll of Khazad-dûm",
        "Crypt Rats",
        "Drown in Sorrow",
        "Thorn of the Black Rose",
        "Duress",
        "Terminate",
        "Mukotai Ambusher",
        "Cut Down",
    }
)
_AFFINITY_RED_SPLASH = frozenset(
    {
        "Krark-Clan Shaman",
        "Galvanic Blast",
        "Makeshift Munitions",
        "Cleansing Wildfire",
        "Torch the Tower",
        "Lightning Bolt",
        "Experimental Synthesizer",
        "Voldaren Epicure",
        "Pyroblast",
        "Red Elemental Blast",
        "Cast into the Fire",
        "Gorilla Shaman",
        "Breath Weapon",
    }
)
_AFFINITY_GREEN_SPLASH = frozenset(
    {
        "Writhing Chrysalis",
        "Pulse of Murasa",
        "Nyxborn Hydra",
        "Weather the Storm",
        "Avenging Hunter",
        "Heaped Harvest",
        "Sagu Wildling",
        "Moment's Peace",
        "Tangle",
        "Malevolent Rumble",
        "Troublemaker Ouphe",
    }
)

# WUBRG letter → Affinity display name (missing key → "{letters} Affinity").
_AFFINITY_COLOR_NAMES: dict[str, str] = {
    "UBR": "Grixis Affinity",
    "BRG": "Jund Wildfire",
    "UB": "Dimir Affinity",
    "BR": "Rakdos Affinity",
    "WUB": "Esper Affinity",
    "WU": "Azorius Affinity",
    "WUR": "Jeskai Affinity",
    "BG": "Golgari Affinity",
    "B": "Mono-Black Affinity",
    "U": "Mono-Blue Affinity",
    "R": "Mono-Red Affinity",
    "UBG": "Sultai Affinity",
    "URG": "Temur Affinity",
    "WBR": "Mardu Affinity",
    "WBG": "Abzan Affinity",
    "WRG": "Naya Affinity",
    "WUBR": "4c Affinity",
    "UBRG": "4c Affinity",
    "WUBG": "4c Affinity",
    "WURG": "4c Affinity",
    "WBRG": "4c Affinity",
    "WUBRG": "5c Affinity",
    "RG": "Gruul Affinity",
    "WB": "Orzhov Affinity",
    "UR": "Izzet Affinity",
    "WG": "Selesnya Affinity",
    "W": "Mono-White Affinity",
    "G": "Mono-Green Affinity",
}

_AFFINITY_FAMILY = frozenset(_AFFINITY_COLOR_NAMES.values())


def _is_affinity_name(name: str) -> bool:
    return name in _AFFINITY_FAMILY or name.endswith(" Affinity")


# Madness color naming (mainboard). Sneaky Snacker alone does not add U/B
# (same as Hawk / Faeries / Affinity). Hybrid loot cantrips (Twinned Vision /
# Inside Out) do not add blue — they appear in Mono-Red and Boros shells.
_MADNESS_BLACK_SPLASH = frozenset(
    {
        "Alms of the Vein",
        "Kitchen Imp",
        "Vampire's Kiss",
        "Wekhdu, Midnight Hunter",
        "Black Mage's Rod",
        "Raven of Fell Omens",
        "Stinkweed Imp",
        "Lotleth Giant",
        "First-Sphere Gargantua",
        "Dread Return",
        "Dark Withering",
        "Cast Down",
        "Refurbished Familiar",
        "Duress",
        "Vampire Hounds",
        "Unearth",
        "Sovereign's Bite",
        "Snuff Out",
        "Slitherhead",
        "Putrid Goblin",
        "Mukotai Ambusher",
        "Gurmag Angler",
        "Eviscerator's Insight",
        "Entropic Eidolon",
        "Dihada's Ploy",
        "Bone Shards",
        "Thorn of the Black Rose",
        "Extract a Confession",
        "Troll of Khazad-dum",
        "Troll of Khazad-dûm",
        "Crypt Rats",
        "Okiba-Gang Shinobi",
        "Nihil Spellbomb",
        "Bump in the Night",
    }
)
_MADNESS_WHITE_SPLASH = frozenset(
    {
        "Thrilling Discovery",
        "Pursue the Past",
        "Aurora Eidolon",
        "Tireless Tribe",
        "Spirit Mascot",
        "Prismatic Strands",
        "Loran's Escape",
        "Blacksmith's Skill",
        "Thraben Charm",
        "Thraben Inspector",
        "Rally the Peasants",
        "Novice Inspector",
        "Lunarch Veteran",
        "Battle Screech",
        "Sentinel's Eyes",
        "Gods Willing",
        "Shelter",
    }
)
_MADNESS_GREEN_SPLASH = frozenset(
    {
        "Whiteout",
        "Greater Mossdog",
        "Basking Rootwalla",
        "Manamorphose",
        "Snakeskin Veil",
        "Weather the Storm",
    }
)
# WUBRG letter → Madness display name (missing key → "{letters} Madness").
_MADNESS_COLOR_NAMES: dict[str, str] = {
    "R": "Mono-Red Madness",
    "BR": "Rakdos Madness",
    "WR": "Boros Madness",
    "WBR": "Mardu Madness",
    "RG": "Gruul Madness",
    "BRG": "Jund Madness",
    "WRG": "Naya Madness",
    "WUBR": "4c Madness",
    "UBRG": "4c Madness",
    "WUBRG": "5c Madness",
    "UR": "Izzet Madness",
    "UBR": "Grixis Madness",
}
_MADNESS_FAMILY = frozenset(_MADNESS_COLOR_NAMES.values()) | {
    "Madness",
}


def _is_madness_name(name: str) -> bool:
    return name in _MADNESS_FAMILY or name.endswith(" Madness")


# Terror color naming (mainboard). Gurmag and/or black removal → UB Terror.
# Sneaky Snacker alone does not count (global exclusion). Dual lands alone do not.
_TERROR_BLACK_SPLASH = frozenset(
    {
        "Gurmag Angler",
        "Snuff Out",
        "Cast Down",
        "Cut Down",
        "Suffocating Fumes",
        "Unexpected Fangs",
        "Agony Warp",
        "Defile",
        "Echoing Decay",
        "Extract a Confession",
        "Arms of Hadar",
        "Thorn of the Black Rose",
        "Chainer's Edict",
        "Doom Blade",
        "Tragic Slip",
        "Disfigure",
        "Vendetta",
        "Go for the Throat",
        "Eliminate",
        "Feed the Swarm",
        "Duress",
        "Okiba-Gang Shinobi",
        "Dihada's Ploy",
    }
)
_TERROR_FAMILY = frozenset({"U Terror", "UB Terror"})


# Gate lands required for Caw-Gates (Hawk alone is not enough).
_CAW_GATE_LANDS = frozenset(
    {
        "Basilisk Gate",
        "Citadel Gate",
        "Heap Gate",
        "Cliffgate",
        "Sea Gate",
        "Manor Gate",
        "Black Dragon Gate",
        "Gond Gate",
    }
)


@dataclass
class Classification:
    archetype: str
    score: int
    runners_up: list[tuple[str, int]]


def mainboard_counts(cards: list[tuple[str, int, str]] | dict[str, int]) -> Counter[str]:
    """cards: iterable of (name, qty, board) or mainboard name→qty map."""
    c: Counter[str] = Counter()
    if isinstance(cards, dict):
        c.update(cards)
        return c
    for name, qty, board in cards:
        if board == "main":
            c[name] += qty
    return c


def _rally_axis(counts: Counter[str]) -> int:
    return counts.get("Rally at the Hornburg", 0) + counts.get("Burning-Tree Emissary", 0)


def _axe_axis(counts: Counter[str]) -> int:
    return counts.get("Inventor's Axe", 0) + counts.get("Gingerbrute", 0)


def _resolve_mono_red_aggro(counts: Counter[str], best_name: str) -> str:
    """Rally preferred; Axe only when Axe-axis is clear and Rally-axis absent."""
    if best_name not in ("Mono Red Rally", "Mono Red Axe"):
        return best_name
    rally = _rally_axis(counts)
    axe = _axe_axis(counts)
    if rally > 0:
        # Rally present, or mixed Rally+Axe → Mono Red Rally
        return "Mono Red Rally"
    if axe >= 2:
        # Axe/Gingerbrute clearly present, no Rally-axis
        return "Mono Red Axe"
    # Goblin/synth mush or weak Axe signal → default Rally
    return "Mono Red Rally"


def _is_hawk_core(counts: Counter[str]) -> bool:
    """True Glint Hawk bounce package (not white-weenie Kor Skyfisher lists)."""
    return counts.get("Glint Hawk", 0) >= 2


def _hawk_variant_name(counts: Counter[str]) -> str:
    """White Hawk bounce; split by splash.

    - no B/U/G → Boros Hawk (WR base assumed when red package present or default)
    - black without red signals → Orzhov Hawk (WB)
    - black with red signals → Mardu Hawk (WRB)
    - blue → Jeskai Hawk; black+blue → 4c; green → Naya/5c

    Sneaky Snacker / Vandalblast alone do not add a color for naming.
    Makeshift Munitions is not a black splash and does not count as Hawk red naming.
    """
    has_b = _has_splash(counts, _HAWK_BLACK_SPLASH)
    has_u = _has_splash(counts, _HAWK_BLUE_SPLASH)
    has_g = _has_splash(counts, _HAWK_GREEN_SPLASH)
    has_r = _has_splash(counts, _HAWK_RED_SPLASH)
    if has_b and has_u and has_g:
        return "5c Hawk"
    if has_b and has_u:
        return "4c Hawk"
    if has_b and has_g:
        return "4c Hawk"
    if has_u and has_g:
        return "4c Hawk"
    if has_g:
        return "Naya Hawk"
    if has_b:
        return "Mardu Hawk" if has_r else "Orzhov Hawk"
    if has_u:
        return "Jeskai Hawk"
    return "Boros Hawk"


def _resolve_hawk_family(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Prefer Hawk over Affinity/etc. when Glint Hawk core is present; apply color name."""
    if _is_hawk_core(counts):
        return _hawk_variant_name(counts)
    # Signature may still fire weakly without enough Hawks — do not keep as Hawk.
    if best_name in _HAWK_FAMILY or best_name == "Boros Hawk":
        # Fall through to next-best non-Hawk score if any.
        for name, score in scores:
            if name not in _HAWK_FAMILY and name != "Boros Hawk" and score >= 8:
                return name
        return "Unknown"
    return best_name


# Green land-aura ramp (mana, not Abundant Growth color-fixing).
_TWIDDLE_RAMP = frozenset(
    {
        "Utopia Sprawl",
        "Wild Growth",
        "Fertile Ground",
        "Overgrowth",
        "Dawn's Reflection",
        "New Horizons",
        "Trace of Abundance",
        "Market Festival",
    }
)
# Cycling (or Twitch) that untaps lands. Snap is an untapper but not a cycler.
_TWIDDLE_UNTAP_CYCLERS = frozenset(
    {
        "Twitch",
        "View of Tumbling Sands",
        "Vizier of Tumbling Sands",
        "Esper Sojourners",
    }
)


def _twiddle_ramp_count(counts: Counter[str]) -> int:
    return sum(counts.get(name, 0) for name in _TWIDDLE_RAMP)


def _twiddle_untap_count(counts: Counter[str]) -> int:
    return sum(counts.get(name, 0) for name in _TWIDDLE_UNTAP_CYCLERS)


def _is_twiddle_storm_core(counts: Counter[str]) -> bool:
    """UG Twiddle Storm: green land-aura ramp plus land-untap cyclers.

    Typical Challenge shell is Utopia Sprawl + Wild Growth + Fertile Ground
    with Vizier of Tumbling Sands / Esper Sojourners (Twitch optional).
    Requires both packages so Gruul Ramp / Elves (ramp only) and generic
    Control (cantrips only) stay out.
    """
    return _twiddle_ramp_count(counts) >= 6 and _twiddle_untap_count(counts) >= 4


def _is_ruby_storm_core(counts: Counter[str]) -> bool:
    """Anarchomancer + Thornscape Familiar package with Needle/Woodlot storage lands."""
    gob = counts.get("Goblin Anarchomancer", 0)
    thorn = counts.get("Thornscape Familiar", 0)
    lands = counts.get("Sandstone Needle", 0) + counts.get("Hickory Woodlot", 0)
    return gob >= 2 and thorn >= 2 and (gob + thorn) >= 6 and lands >= 4


def _resolve_twiddle_storm(
    counts: Counter[str], best_name: str, scores: list[tuple[str, int]]
) -> str:
    """Prefer Twiddle Storm when the UG ramp + land-untap cycler core is present.

    Does **not** steal Turbo Fog / Cycle Storm / Tron when those cores (or a
    higher Tron score) already won. Dimir Control / Gruul Ramp mislabels of
    this shell are retargeted.
    """
    if _is_twiddle_storm_core(counts):
        if best_name in ("Turbo Fog", "Cycle Storm", "Tron"):
            return best_name
        if _is_turbo_fog_core(counts) or _is_cycle_storm_core(counts):
            return best_name
        return "Twiddle Storm"
    if best_name == "Twiddle Storm":
        for name, score in scores:
            if name != "Twiddle Storm" and score >= 8:
                return name
        return "Unknown"
    return best_name


def _resolve_ruby_storm(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Prefer Ruby Storm when dual-creature + storage-land core is present; else demote."""
    if _is_ruby_storm_core(counts):
        return "Ruby Storm"
    if best_name == "Ruby Storm":
        for name, score in scores:
            if name != "Ruby Storm" and score >= 8:
                return name
        return "Unknown"
    return best_name


def _is_cycle_storm_core(counts: Counter[str]) -> bool:
    """Lotus Petal + ritual/Songs package with cycling creatures / Reaping payoff.

    Excludes fog shells (Weather the Storm alone) and Lotus Petal storage-land
    lists without the black cycling engine.
    """
    petal = counts.get("Lotus Petal", 0)
    ritual = counts.get("Dark Ritual", 0) + counts.get("Cabal Ritual", 0)
    songs = counts.get("Songs of the Damned", 0)
    cyclers = (
        counts.get("Drannith Stinger", 0)
        + counts.get("Drannith Healer", 0)
        + counts.get("Street Wraith", 0)
        + counts.get("Imposing Vantasaur", 0)
        + counts.get("Monstrous Carabid", 0)
        + counts.get("Horror of the Broken Lands", 0)
    )
    reaping = counts.get("Reaping the Graves", 0)
    if petal < 3:
        return False
    if songs >= 3 and ritual >= 3 and (cyclers >= 4 or reaping >= 3):
        return True
    if songs >= 3 and cyclers >= 6 and reaping >= 3:
        return True
    return False


def _resolve_cycle_storm(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Keep Cycle Storm only for the cycling-storm combo core; else demote."""
    if _is_cycle_storm_core(counts):
        return "Cycle Storm"
    if best_name == "Cycle Storm":
        for name, score in scores:
            if name != "Cycle Storm" and score >= 8:
                return name
        return "Unknown"
    return best_name


def _fog_effect_count(counts: Counter[str]) -> int:
    return (
        counts.get("Moment's Peace", 0)
        + counts.get("Weather the Storm", 0)
        + counts.get("Tangle", 0)
        + counts.get("Fog", 0)
        + counts.get("Respite", 0)
    )


def _is_turbo_fog_core(counts: Counter[str]) -> bool:
    """UG fog mill package: Moment's Peace plus fog density / Stream of Thought.

    Requires Moment's Peace so Poison/proliferate lists that only splash
    Weather the Storm are not labeled Turbo Fog.
    """
    mop = counts.get("Moment's Peace", 0)
    if mop < 3:
        return False
    fogs = _fog_effect_count(counts)
    stream = counts.get("Stream of Thought", 0)
    # Typical Challenge shell: 4 MoP + 4 WtS + 3–4 Tangle (+ optional Fog/Respite).
    if fogs >= 8:
        return True
    if mop >= 3 and counts.get("Weather the Storm", 0) >= 3 and (stream >= 1 or fogs >= 9):
        return True
    return False


def _resolve_turbo_fog(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Keep Turbo Fog when the fog-mill core won the score race.

    Also retarget Cycle Storm → Turbo Fog when the fog core is present (legacy
    Weather-the-Storm false positives). Does **not** steal Tron / other higher
    scores that merely splash fog effects alongside a different engine.
    """
    if _is_turbo_fog_core(counts) and best_name in ("Turbo Fog", "Cycle Storm"):
        return "Turbo Fog"
    if best_name == "Turbo Fog":
        for name, score in scores:
            if name != "Turbo Fog" and score >= 8:
                return name
        return "Unknown"
    return best_name


def _is_faeries_core(counts: Counter[str]) -> bool:
    """Spellstutter Sprite package with ninja / seer support."""
    if counts.get("Spellstutter Sprite", 0) < 2:
        return False
    return (
        counts.get("Ninja of the Deep Hours", 0) >= 1
        or counts.get("Faerie Seer", 0) >= 2
        or counts.get("Moon-Circuit Hacker", 0) >= 1
    )


def _faeries_variant_name(counts: Counter[str]) -> str:
    """Split Faeries by black/red identity cards (not by shared Sprite/Ninja core).

    - black only → Dimir Faeries
    - red only → Izzet Faeries
    - both → Grixis Faeries
    - neither → Mono-Blue Faeries
    """
    has_b = _has_splash(counts, _FAERIES_BLACK_SPLASH)
    has_r = _has_splash(counts, _FAERIES_RED_SPLASH)
    if has_b and has_r:
        return "Grixis Faeries"
    if has_b:
        return "Dimir Faeries"
    if has_r:
        return "Izzet Faeries"
    return "Mono-Blue Faeries"


def _resolve_faeries_family(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Apply color-split Faeries names when Sprite core is present."""
    if _is_faeries_core(counts):
        return _faeries_variant_name(counts)
    if best_name in _FAERIES_FAMILY:
        for name, score in scores:
            if name not in _FAERIES_FAMILY and score >= 8:
                return name
        return "Unknown"
    return best_name


def _affinity_land_count(counts: Counter[str]) -> int:
    return sum(counts.get(n, 0) for n in _AFFINITY_ARTIFACT_LANDS)


def _is_affinity_core(counts: Counter[str]) -> bool:
    """Artifact-land Affinity package (classic Thoughtcast/Enforcer or sac Familiar)."""
    lands = _affinity_land_count(counts)
    thoughtcast = counts.get("Thoughtcast", 0)
    enforcers = counts.get("Myr Enforcer", 0) + counts.get("Sojourner's Companion", 0)
    familiar = counts.get("Refurbished Familiar", 0)
    if lands >= 4 and (thoughtcast >= 2 or enforcers >= 2):
        return True
    # Sac Affinity (often Grixis/Jund): Familiar + KCS/Munitions + bridges
    if lands >= 3 and familiar >= 3 and (
        counts.get("Krark-Clan Shaman", 0) >= 1
        or counts.get("Makeshift Munitions", 0) >= 1
        or (
            counts.get("Ichor Wellspring", 0) >= 2
            and counts.get("Reckoner's Bargain", 0) + counts.get("Deadly Dispute", 0) >= 2
        )
    ):
        return True
    # Jund Wildfire / post-Dispute sac Affinity sometimes cuts Familiar or
    # Wellspring. Bridges plus Chrysalis or Wildfire, with a Familiar or sac
    # outlet, is still Affinity — not Gruul Ramp and not banned Broodscale.
    wildfire_payoff = (
        counts.get("Writhing Chrysalis", 0) >= 3
        or counts.get("Cleansing Wildfire", 0) >= 3
    )
    sac_outlet = (
        familiar >= 3
        or counts.get("Ichor Wellspring", 0) >= 2
        or counts.get("Fanatical Offering", 0) >= 3
        or (
            counts.get("Krark-Clan Shaman", 0) >= 1
            and counts.get("Makeshift Munitions", 0) >= 1
        )
    )
    if (
        lands >= 4
        and counts.get("Glint Hawk", 0) < 2
        and sum(counts.get(name, 0) for name in _CAW_GATE_LANDS) < 3
        and wildfire_payoff
        and sac_outlet
    ):
        return True
    return False


def _affinity_variant_name(counts: Counter[str]) -> str:
    """Split Affinity by splash identity cards (not by shared Enforcer/Familiar core).

    Sneaky Snacker / Vandalblast alone do not add a color (same as Hawk / Faeries).
    Writhing Chrysalis counts as green even when MTGO omits card colors.
    """
    has_w = _has_splash(counts, _AFFINITY_WHITE_SPLASH)
    has_u = _has_splash(counts, _AFFINITY_BLUE_SPLASH)
    has_b = _has_splash(counts, _AFFINITY_BLACK_SPLASH)
    has_r = _has_splash(counts, _AFFINITY_RED_SPLASH)
    has_g = _has_splash(counts, _AFFINITY_GREEN_SPLASH)
    key = "".join(
        letter
        for letter, present in (
            ("W", has_w),
            ("U", has_u),
            ("B", has_b),
            ("R", has_r),
            ("G", has_g),
        )
        if present
    )
    if not key:
        return "Mono-Blue Affinity" if counts.get("Thoughtcast", 0) >= 2 else "Grixis Affinity"
    return _AFFINITY_COLOR_NAMES.get(key, f"{key} Affinity")


def _resolve_affinity_family(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Color-split Affinity when the signature already won (do not steal Broodscale etc.)."""
    if _is_affinity_core(counts) and best_name in (
        "Gruul Ramp",
        "Broodscale Combo",
        "Unknown",
        "BG Gardens",
    ):
        # Wildfire / Chrysalis artifact shells that lost the signature race.
        if not _is_gardens_core(counts):
            return _affinity_variant_name(counts)
    if not _is_affinity_name(best_name):
        return best_name
    if _is_affinity_core(counts):
        return _affinity_variant_name(counts)
    # Weak Bargain/Familiar hits without artifact-land core → demote
    for name, score in scores:
        if not _is_affinity_name(name) and score >= 8:
            return name
    return "Unknown"


def _inside_out_count(counts: Counter[str]) -> int:
    """Inside Out / Turn Inside Out (裏返し) combo pieces."""
    return counts.get("Inside Out", 0) + counts.get("Turn Inside Out", 0)


def _is_boros_tribe_core(counts: Counter[str]) -> bool:
    """Tireless Tribe + Inside Out combo — not a Gates deck, not generic Madness loot."""
    return counts.get("Tireless Tribe", 0) >= 3 and _inside_out_count(counts) >= 3


def _is_caw_gates_core(counts: Counter[str]) -> bool:
    """Actual Gate-land package (Basilisk/Citadel/Heap/…). Hawk alone is insufficient."""
    return sum(counts.get(name, 0) for name in _CAW_GATE_LANDS) >= 3


def _is_madness_core(counts: Counter[str]) -> bool:
    """Loot package with Madness payoffs (Temper / Imp / Kiss / Tribe / Epicure)."""
    # Tribe + Inside Out is Boros Tribe, not Madness (handled upstream).
    if _is_boros_tribe_core(counts):
        return False
    loot = (
        counts.get("Grab the Prize", 0)
        + counts.get("Highway Robbery", 0)
        + counts.get("Faithless Looting", 0)
    )
    temper = counts.get("Fiery Temper", 0)
    rakdos = (
        counts.get("Kitchen Imp", 0)
        + counts.get("Vampire's Kiss", 0)
        + counts.get("Alms of the Vein", 0)
    )
    tribe = counts.get("Tireless Tribe", 0)
    discovery = counts.get("Thrilling Discovery", 0) + counts.get("Pursue the Past", 0)
    epicure_snacker = counts.get("Voldaren Epicure", 0) + counts.get("Sneaky Snacker", 0)
    # White Tribe loot without Inside Out still counts as Madness (→ Boros Madness).
    if tribe >= 2 and (discovery + counts.get("Faithless Looting", 0)) >= 4:
        return True
    if loot >= 3 and (temper + rakdos + epicure_snacker + tribe) >= 4:
        return True
    if loot >= 4 and (temper + rakdos + epicure_snacker) >= 2:
        return True
    return False


def _madness_variant_name(counts: Counter[str]) -> str:
    """Split Madness by splash identity cards (not by shared loot/Temper core).

    Sneaky Snacker / Vandalblast alone do not add a color. Twinned Vision /
    Inside Out do not add blue (loot filters used in Mono-Red and Boros shells).
    Tireless Tribe + Inside Out is Boros Tribe (not Boros Madness).
    """
    if _is_boros_tribe_core(counts):
        return "Boros Tribe"
    has_b = _has_splash(counts, _MADNESS_BLACK_SPLASH)
    has_w = _has_splash(counts, _MADNESS_WHITE_SPLASH)
    has_g = _has_splash(counts, _MADNESS_GREEN_SPLASH)
    # Red is assumed from Madness core / signature.
    key = "".join(
        letter
        for letter, present in (
            ("W", has_w),
            ("B", has_b),
            ("R", True),
            ("G", has_g),
        )
        if present
    )
    return _MADNESS_COLOR_NAMES.get(key, f"{key} Madness")


def _resolve_madness_family(counts: Counter[str], best_name: str, scores: list[tuple[str, int]]) -> str:
    """Color-split Madness when the signature already won (do not steal Burn etc.)."""
    if _is_boros_tribe_core(counts) and (
        _is_madness_name(best_name) or best_name in ("Boros Tribe", "Caw-Gates", "Burn")
    ):
        return "Boros Tribe"
    if not _is_madness_name(best_name):
        return best_name
    if _is_madness_core(counts):
        return _madness_variant_name(counts)
    for name, score in scores:
        if not _is_madness_name(name) and score >= 8:
            return name
    return "Unknown"


def _resolve_boros_tribe(
    counts: Counter[str], best_name: str, scores: list[tuple[str, int]]
) -> str:
    """Promote Tireless Tribe + Inside Out over Caw-Gates / Madness mislabels."""
    if _is_boros_tribe_core(counts):
        return "Boros Tribe"
    if best_name == "Boros Tribe":
        for name, score in scores:
            if name != "Boros Tribe" and score >= 8:
                return name
        return "Unknown"
    return best_name


def _resolve_caw_gates(
    counts: Counter[str], best_name: str, scores: list[tuple[str, int]]
) -> str:
    """Keep Caw-Gates only with Gate lands; otherwise fall through."""
    if best_name != "Caw-Gates":
        return best_name
    if _is_caw_gates_core(counts):
        return "Caw-Gates"
    for name, score in scores:
        if name != "Caw-Gates" and score >= 8:
            return name
    return "Unknown"


def _terror_variant_name(counts: Counter[str]) -> str:
    """U Terror vs UB Terror by Gurmag / black removal (Snacker alone stays U)."""
    if _has_splash(counts, _TERROR_BLACK_SPLASH):
        return "UB Terror"
    return "U Terror"


def _resolve_terror_family(
    counts: Counter[str], best_name: str, scores: list[tuple[str, int]]
) -> str:
    """Color-split Terror when the signature (or Terror family) already won."""
    if best_name not in _TERROR_FAMILY:
        return best_name
    return _terror_variant_name(counts)


def _is_ephemerate_core(counts: Counter[str]) -> bool:
    """Ephemerate bounce package: Ephemerate + Mulldrifter + Archaeomancer."""
    return (
        counts.get("Ephemerate", 0) >= 1
        and counts.get("Mulldrifter", 0) >= 1
        and counts.get("Archaeomancer", 0) >= 1
    )


def _ephemerate_variant_name(counts: Counter[str]) -> str:
    """Split Ephemerate by black splash: black → Esper; else Jeskai.

    Sneaky Snacker / Vandalblast alone do not add a color (global exclusions).
    """
    if _has_splash(counts, _EPHEMERATE_BLACK_SPLASH):
        return "Esper Ephemerate"
    return "Jeskai Ephemerate"


def _resolve_ephemerate_family(
    counts: Counter[str], best_name: str, scores: list[tuple[str, int]]
) -> str:
    """Color-split Ephemerate when the package (or signature) already won.

    Does not steal Familiars: only runs when best_name is already in the
    Ephemerate family (including Dimir Control → Jeskai promotion upstream).
    """
    if best_name not in _EPHEMERATE_FAMILY:
        return best_name
    if _is_ephemerate_core(counts):
        return _ephemerate_variant_name(counts)
    # Signature hit without the bounce package (e.g. Ephemerate-only Orzhov):
    # keep the Jeskai label; do not invent Esper from black alone.
    return "Jeskai Ephemerate"


def _control_variant_name(counts: Counter[str]) -> str:
    """Split Control by black/red identity cards (not by shared counter/Mystic core).

    - black only → Dimir Control
    - red only → Izzet Control
    - both → Grixis Control
    - neither → Dimir Control (default; avoids renaming High Tide false positives)
    """
    has_b = _has_splash(counts, _CONTROL_BLACK_SPLASH)
    has_r = _has_splash(counts, _CONTROL_RED_SPLASH)
    if has_b and has_r:
        return "Grixis Control"
    if has_b:
        return "Dimir Control"
    if has_r:
        return "Izzet Control"
    return "Dimir Control"


def _resolve_control_family(
    counts: Counter[str], best_name: str, scores: list[tuple[str, int]]
) -> str:
    """Apply color-split Control names when the Control signature already won."""
    if best_name not in _CONTROL_FAMILY:
        return best_name
    return _control_variant_name(counts)


def _is_gardens_core(counts: Counter[str]) -> bool:
    """BG Gardens sac shell: Khalni Garden plus Wellspring/Offering and black removal.

    The old Gardens signature only scored Cuombajj / Crypt Rats / Shinobi, so
    current Garden lists with Cast Down and Troll fell through to Broodscale
    Combo or Unknown. Do not steal Spy, Turbo Fog, Terror, Faeries, or a real
    Affinity artifact-land core.
    """
    if counts.get("Khalni Garden", 0) < 3:
        return False
    if counts.get("Balustrade Spy", 0) > 0 or counts.get("Dread Return", 0) > 0:
        return False
    if counts.get("Moment's Peace", 0) >= 3:
        return False
    if counts.get("Spellstutter Sprite", 0) >= 2 or counts.get("Tolarian Terror", 0) >= 2:
        return False
    if _is_affinity_core(counts):
        return False
    sac = counts.get("Ichor Wellspring", 0) >= 3 or counts.get("Fanatical Offering", 0) >= 3
    removal = (
        counts.get("Cast Down", 0)
        + counts.get("Defile", 0)
        + counts.get("Chainer's Edict", 0)
        + counts.get("Doom Blade", 0)
    ) >= 2
    # BG Gardens is a black-green name. A red splash is a different deck.
    red_splash = any(
        counts.get(card, 0) > 0
        for card in (
            "Writhing Chrysalis",
            "Cleansing Wildfire",
            "Galvanic Blast",
            "Lightning Bolt",
            "Krark-Clan Shaman",
            "Makeshift Munitions",
            "Cast into the Fire",
            "Breath Weapon",
            "Skred",
            "Pyroblast",
        )
    )
    return sac and removal and not red_splash


def _resolve_gardens(counts: Counter[str], best_name: str) -> str:
    """Keep clear Khalni Garden sac shells on the existing BG Gardens label."""
    if not _is_gardens_core(counts):
        return best_name
    if best_name in (
        "Spy Combo",
        "Turbo Fog",
        "Cycle Storm",
        "Tron",
        "Elves",
        "Walls Combo",
    ):
        return best_name
    if best_name in _TERROR_FAMILY or best_name in _FAERIES_FAMILY:
        return best_name
    if _is_affinity_name(best_name) and _is_affinity_core(counts):
        return best_name
    return "BG Gardens"


def classify_deck(
    main: Counter[str] | dict[str, int],
    *,
    event_date: date | datetime | str | None = None,
) -> Classification:
    counts = Counter(main)
    day = parse_event_date(event_date)
    scores: list[tuple[str, int]] = []
    for name, sigs in SIGNATURES:
        # Banned defining cards cannot win on or after the ban date, and a
        # stored list that still contains the banned card is not published
        # as that archetype.
        if archetype_banned_on(name, day) or list_contains_banned_defining_card(
            name, counts, day
        ):
            continue
        if name == "Broodscale Combo" and counts.get("Basking Broodscale", 0) < 1:
            continue
        # Hawk signature only counts when Glint Hawk is present (avoids WW false positives).
        if name == "Boros Hawk" and counts.get("Glint Hawk", 0) < 2:
            continue
        # Twiddle Storm only scores with green land-aura ramp + land-untap cyclers.
        if name == "Twiddle Storm" and not _is_twiddle_storm_core(counts):
            continue
        # Ruby Storm only scores with the dual-creature + storage-land core.
        if name == "Ruby Storm" and not _is_ruby_storm_core(counts):
            continue
        # Cycle Storm only scores with the Lotus Petal + Songs cycling combo core.
        if name == "Cycle Storm" and not _is_cycle_storm_core(counts):
            continue
        # Turbo Fog only scores with Moment's Peace + fog density (not WtS-only).
        if name == "Turbo Fog" and not _is_turbo_fog_core(counts):
            continue
        # Caw-Gates only with Gate lands (Hawk / Tribe shells must not win on Hawk alone).
        if name == "Caw-Gates" and not _is_caw_gates_core(counts):
            continue
        # Boros Tribe only with Tireless Tribe + Inside Out combo.
        if name == "Boros Tribe" and not _is_boros_tribe_core(counts):
            continue
        score = 0
        for card, weight in sigs:
            if card_banned_on(card, day):
                continue
            qty = counts.get(card, 0)
            if qty > 0:
                score += weight * min(qty, 4)
        if score > 0:
            scores.append((name, score))
    scores.sort(key=lambda x: (-x[1], x[0]))
    if not scores or scores[0][1] < 8:
        # Still promote clear Hawk cores that lost the threshold race only on paper.
        if _is_hawk_core(counts):
            name = _hawk_variant_name(counts)
            hawk_score = next((s for n, s in scores if n == "Boros Hawk"), 0)
            return Classification(archetype=name, score=max(hawk_score, 8), runners_up=scores[:3])
        if _is_twiddle_storm_core(counts) and not (
            _is_turbo_fog_core(counts) or _is_cycle_storm_core(counts)
        ):
            twiddle_score = next((s for n, s in scores if n == "Twiddle Storm"), 0)
            return Classification(
                archetype="Twiddle Storm",
                score=max(twiddle_score, 8),
                runners_up=scores[:3],
            )
        if _is_ruby_storm_core(counts):
            ruby_score = next((s for n, s in scores if n == "Ruby Storm"), 0)
            return Classification(
                archetype="Ruby Storm", score=max(ruby_score, 8), runners_up=scores[:3]
            )
        if _is_turbo_fog_core(counts):
            fog_score = next((s for n, s in scores if n == "Turbo Fog"), 0)
            return Classification(
                archetype="Turbo Fog", score=max(fog_score, 8), runners_up=scores[:3]
            )
        if _is_cycle_storm_core(counts):
            cycle_score = next((s for n, s in scores if n == "Cycle Storm"), 0)
            return Classification(
                archetype="Cycle Storm", score=max(cycle_score, 8), runners_up=scores[:3]
            )
        if _is_boros_tribe_core(counts):
            tribe_score = next((s for n, s in scores if n == "Boros Tribe"), 0)
            return Classification(
                archetype="Boros Tribe", score=max(tribe_score, 8), runners_up=scores[:3]
            )
        if _is_faeries_core(counts):
            name = _faeries_variant_name(counts)
            fairy_score = max(
                (s for n, s in scores if n in _FAERIES_FAMILY),
                default=0,
            )
            return Classification(archetype=name, score=max(fairy_score, 8), runners_up=scores[:3])
        if _is_affinity_core(counts):
            name = _affinity_variant_name(counts)
            aff_score = next((s for n, s in scores if _is_affinity_name(n)), 0)
            return Classification(archetype=name, score=max(aff_score, 8), runners_up=scores[:3])
        if _is_madness_core(counts):
            name = _madness_variant_name(counts)
            mad_score = next((s for n, s in scores if _is_madness_name(n)), 0)
            return Classification(archetype=name, score=max(mad_score, 8), runners_up=scores[:3])
        if _is_gardens_core(counts):
            return Classification(archetype="BG Gardens", score=8, runners_up=scores[:3])
        return Classification(archetype="Unknown", score=scores[0][1] if scores else 0, runners_up=scores[:3])
    best_name, best_score = scores[0]
    # Promote Sprite packages that scored as Control/Terror into Faeries family
    # (final Dimir/Izzet/Mono-Blue/Grixis name comes from _resolve_faeries_family).
    if best_name in _CONTROL_FAMILY | {"U Terror", "UB Terror"} and counts.get(
        "Spellstutter Sprite", 0
    ) >= 2:
        best_name = "Dimir Faeries"
    # BUW Ephemerate bounce that scored as Dimir Control (e.g. Brvnx 2026-09-21).
    if best_name in _CONTROL_FAMILY and _is_ephemerate_core(counts):
        best_name = "Jeskai Ephemerate"
    if best_name == "Burn" and counts.get("Grab the Prize", 0) + counts.get("Sneaky Snacker", 0) >= 3:
        best_name = "Mono-Red Madness"
    best_name = _resolve_mono_red_aggro(counts, best_name)
    best_name = _resolve_hawk_family(counts, best_name, scores)
    best_name = _resolve_ruby_storm(counts, best_name, scores)
    # Fog mill before Cycle Storm so MoP shells never stay as cycling combo.
    best_name = _resolve_turbo_fog(counts, best_name, scores)
    best_name = _resolve_cycle_storm(counts, best_name, scores)
    # After Fog/Cycle so a true MoP mill or Petal combo is not renamed Twiddle.
    best_name = _resolve_twiddle_storm(counts, best_name, scores)
    best_name = _resolve_faeries_family(counts, best_name, scores)
    # After Faeries demotion may land on Affinity signature — apply color name / core gate.
    best_name = _resolve_affinity_family(counts, best_name, scores)
    # Tribe before Madness/Caw so Inside Out Boros packages do not stay mislabeled.
    best_name = _resolve_boros_tribe(counts, best_name, scores)
    best_name = _resolve_caw_gates(counts, best_name, scores)
    best_name = _resolve_madness_family(counts, best_name, scores)
    # Madness demotion can land on a weak Affinity signature; re-check the core.
    best_name = _resolve_affinity_family(counts, best_name, scores)
    best_name = _resolve_ephemerate_family(counts, best_name, scores)
    best_name = _resolve_terror_family(counts, best_name, scores)
    # Control last among color-split families so Ephemerate/Faeries steals win first.
    best_name = _resolve_control_family(counts, best_name, scores)
    best_name = _resolve_gardens(counts, best_name)
    # Final ban gate: never publish a banned-card archetype after its ban date.
    if archetype_banned_on(best_name, day) or list_contains_banned_defining_card(
        best_name, counts, day
    ):
        for name, score in scores:
            if name != best_name and score >= 8 and not archetype_banned_on(name, day):
                best_name = name
                break
        else:
            best_name = "Unknown"
    return Classification(archetype=best_name, score=best_score, runners_up=scores[1:4])


def classify_from_card_rows(
    card_rows: list[dict],
    *,
    event_date: date | datetime | str | None = None,
) -> str:
    main: Counter[str] = Counter()
    for row in card_rows:
        if row.get("board") == "main":
            main[row["name"]] += int(row.get("qty") or 0)
    return classify_deck(main, event_date=event_date).archetype
