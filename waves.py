# waves.py
"""
Wave composition + missile selection logic for Missile Roguelite.
Handles themed waves, difficulty scaling, and boss/mega-boss special cases.

Relies on:
 - config.py for difficulty, upgrade caps, etc.
 - missiles.py for missile classes.
"""

import random
from config import MAX_LEVEL
from missiles import (
    Missile, FastMissile, HeavyMissile, ZigZagMissile,
    SidewinderMissile, SplitterMissile, FragmentMissile,
    ClusterMissile, StealthMissile, HomingMissile,
    UpgradeMissileEasy, UpgradeMissileHard
)

# ---------------------------------------------------------
# Weighted choice helper
# ---------------------------------------------------------

def weighted_choice(weight_map):
    """Given a dict {class: weight}, return chosen class."""
    total = sum(weight_map.values())
    r = random.uniform(0, total)
    upto = 0
    for cls, w in weight_map.items():
        if upto + w >= r:
            return cls
        upto += w
    # fallback
    return random.choice(list(weight_map.keys()))


# ---------------------------------------------------------
# Main missile selection function
# ---------------------------------------------------------

def pick_missile_class(wave, difficulty, theme):
    """
    Returns a missile class based on wave number, difficulty, and theme.

    `main.py` handles:
        - Speed scaling
        - HP scaling
        - Boss giant-scaling for mega-boss waves
        - Selection of x-position based on theme lanes
    """

    # ---------------------------------------------------------
    # 1. Mega-boss waves are handled entirely in main.py
    #    We just return HeavyMissile here so main.py can up-scale it.
    # ---------------------------------------------------------
    if wave % 10 == 0:
        return HeavyMissile   # main.py will scale to a huge monster

    # ---------------------------------------------------------
    # 2. Base weights for normal waves
    # ---------------------------------------------------------
    weights = {
        Missile:          40,
        FastMissile:      24,
        HeavyMissile:     18,
        ZigZagMissile:    22,
        SidewinderMissile:18,
        SplitterMissile:  14,
        ClusterMissile:   8,
        StealthMissile:   12,
        HomingMissile:    10,
    }

    # ---------------------------------------------------------
    # 3. Increase difficulty scaling
    # ---------------------------------------------------------
    if difficulty > 0:
        # General difficulty multiplier
        mult = 1.0 + difficulty * 0.05

        for k in weights:
            weights[k] *= mult

        # Heavier missiles become more common at higher difficulty
        weights[HeavyMissile]   *= (1.0 + difficulty * 0.08)
        weights[SplitterMissile] *= (1.0 + difficulty * 0.10)
        weights[ClusterMissile] *= (1.0 + difficulty * 0.12)
        weights[HomingMissile]  *= (1.0 + difficulty * 0.12)

    # ---------------------------------------------------------
    # 4. Add wave-based difficulty (progression)
    # ---------------------------------------------------------
    if wave >= 5:
        weights[HeavyMissile]      *= 1.25
        weights[SplitterMissile]   *= 1.2
        weights[SidewinderMissile] *= 1.1

    if wave >= 10:
        weights[ClusterMissile]    *= 1.7
        weights[HomingMissile]     *= 1.4
        weights[StealthMissile]    *= 1.3

    if wave >= 20:
        weights[SplitterMissile]   *= 1.4
        weights[ClusterMissile]    *= 1.5
        weights[HeavyMissile]      *= 1.4

    if wave >= 35:
        weights[HomingMissile]     *= 1.5
        weights[StealthMissile]    *= 1.4

    # ---------------------------------------------------------
    # 5. Themed waves override probabilities
    # ---------------------------------------------------------

    if theme == "left":
        # Slight bias toward zigzag & sidewinders
        weights[ZigZagMissile]     *= 1.6
        weights[SidewinderMissile] *= 1.6

    elif theme == "right":
        # Similar bias, but not identical
        weights[ZigZagMissile]     *= 1.4
        weights[FastMissile]       *= 1.7

    elif theme == "cluster":
        # Cluster-themed wave
        weights[ClusterMissile]  *= 3.0
        weights[FragmentMissile] = 0  # fragments only appear on breakup

    elif theme == "boss":
        # These waves are still regular missiles, but main.py buffs them.
        weights[HeavyMissile]      *= 2.0
        weights[ClusterMissile]    *= 1.8
        weights[SplitterMissile]   *= 1.8
        weights[HomingMissile]     *= 1.6

    # mixed theme → no special bias

    # ---------------------------------------------------------
    # 6. Low-wave softening (tutorial)
    # ---------------------------------------------------------
    if wave <= 2:
        weights = {
            Missile:       80,
            FastMissile:   20,
        }

    elif wave <= 4:
        weights[SplitterMissile] *= 0.5
        weights[SidewinderMissile] *= 0.5
        weights[ClusterMissile] *= 0.3

    # ---------------------------------------------------------
    # 7. Tiny chance of upgrade missiles
    # ---------------------------------------------------------
    upgrade_chance = 0.04  # ~4% chance per spawn
    if random.random() < upgrade_chance:
        # Hard upgrade slightly rarer
        if random.random() < 0.33:
            return UpgradeMissileHard
        return UpgradeMissileEasy

    # ---------------------------------------------------------
    # 8. Choose final missile class
    # ---------------------------------------------------------
    return weighted_choice(weights)
