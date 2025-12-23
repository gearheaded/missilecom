# powerups.py
"""
Central powerup logic for Missile Roguelite.

Pickup kinds and effects:

Persistent-ish run upgrades:
    reload       - small run-only reload buff
    bullet_speed - small run-only bullet speed buff
    spread       - small run-only spread buff

Temporary buffs:
    shield       - adds 1 shield hit
    slow         - slows all missiles for a few seconds
    score        - temporarily doubles score gain
    machinegun   - very fast fire rate for a few seconds

New flashy powerups:
    burst        - short burst spread buff (extra spread levels temporarily)
    shockwave    - instant large shockwave that damages all missiles on-screen
    homing       - short duration where bullets home slightly toward nearest missile
    laser        - short duration where shots become high-damage beams

Game integration:
- Game must define attributes:
    shield_hits, shield_flash_timer
    slow_time_timer, slow_factor
    score_multiplier, score_mult_timer
    machinegun_timer
    homing_timer
    burst_timer
    laser_timer

- Game should handle timers in update() and adjust bullet behavior accordingly.
"""

import random


POWERUP_KINDS = [
    "reload",
    "bullet_speed",
    "spread",
    "shield",
    "slow",
    "score",
    "machinegun",
    "burst",
    "shockwave",
    "homing",
    "laser",
]


def choose_powerup_kind():
    """
    Randomly choose a pickup kind. Weights can be tuned here.
    More common: core combat boosts.
    Rarer: big flashy effects.
    """
    kinds = [
        "reload", "bullet_speed", "spread",
        "shield", "slow", "score",
        "machinegun", "burst", "shockwave", "homing", "laser",
    ]
    weights = [
        4, 4, 4,   # reload/bullet_speed/spread
        2, 2, 2,   # shield/slow/score
        2,         # machinegun
        1, 1, 1, 1 # burst/shockwave/homing/laser (rarer)
    ]
    return random.choices(kinds, weights=weights, k=1)[0]


def apply_powerup(game, kind):
    """
    Apply a powerup to the game instance.
    Returns a string to show as a 'Powerup: X' message,
    or None if the game code already sets the message.
    """
    # Run-only weapon upgrades
    if kind in ("reload", "bullet_speed", "spread"):
        game.grant_run_upgrade(kind, tier=1)
        return None

    if kind == "shield":
        game.shield_hits += 1
        return "Shield +1"

    if kind == "slow":
        game.slow_time_timer += 4000
        return "Slow time"

    if kind == "score":
        game.score_multiplier = 2.0
        game.score_mult_timer = 6000
        return "Score x2"

    if kind == "machinegun":
        game.machinegun_timer += 4000
        return "Machine Gun"

    if kind == "burst":
        game.burst_timer = getattr(game, "burst_timer", 0) + 4000
        return "Burst Shot"

    if kind == "shockwave":
        destroyed = 0
        for m in list(game.missiles):
            if hasattr(m, "hp"):
                m.hp -= 5
                if m.hp <= 0:
                    game.kill_missile_with_player_hit(m)
                    destroyed += 1
            else:
                m.kill()
                destroyed += 1
        return "Shockwave" if destroyed == 0 else "Shockwave (%d hit)" % destroyed

    if kind == "homing":
        game.homing_timer = getattr(game, "homing_timer", 0) + 4000
        return "Homing Shots"

    if kind == "laser":
        current = getattr(game, "laser_timer", 0)
        game.laser_timer = current + 4000  # add 4 seconds each pickup
        # Track the longest burst window for overheat visuals
        if not hasattr(game, "laser_timer_max"):
            game.laser_timer_max = game.laser_timer
        else:
            game.laser_timer_max = max(game.laser_timer_max, game.laser_timer)
        return "Laser Beam"

    return kind
