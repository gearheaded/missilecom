# config.py
"""
Central config & balance values for the Missile Roguelite.

Change window size, HP, missile damage, upgrade costs/caps, debug defaults here.
"""

# ---------- Window & timing ----------
WIDTH  = 1280  # bump this up from 1024 if you want a bigger window
HEIGHT = 800   # bump this up from 720
FPS    = 60

# ---------- Base HP & reinforce ----------
BASE_HP            = 100   # starting HP
REINFORCE_HP_BONUS = 50    # extra HP per reinforce level

# ---------- Missile damage (non-boss) ----------
# These are the "normal" values; bosses scale them.
MISSILE_DAMAGE = {
    "basic":      50,   # Missile
    "fast":       30,   # FastMissile
    "heavy":      80,   # HeavyMissile
    "zigzag":     60,   # ZigZagMissile
    "sidewinder": 40,   # SidewinderMissile
    "splitter":   50,   # SplitterMissile
    "fragment":   20,   # FragmentMissile
    "cluster":    0,    # main orb does no direct damage
    "stealth":    40,   # StealthMissile
    "homing":     50,   # HomingMissile
    "upgrade_easy":  0, # upgrade missiles never hurt the base
    "upgrade_hard":  0,
}

# ---------- Base missile count & speed ----------
BULLET_BASE_SPEED                = 11.0
MISSILE_START_SPEED              = 1.0
MISSILE_SPEED_INCREASE_PER_WAVE  = 0.2

BASE_MISSILES_PER_WAVE           = 6
MISSILES_PER_WAVE_GROWTH         = 2

# ---------- Meta / progression ----------
META_FILE = "meta_progress.json"

MAX_LEVEL         = 10  # most meta-upgrades cap here
SPREAD_MAX_LEVEL  = 3   # useful cap for spread
MAX_TURRETS       = 5
TURRET_SPLIT_MAX  = 3   # same idea as spread: 0–3
TURRET_AUTO_MAX   = 1   # on/off

# ---------- Meta upgrade costs ----------
# You asked: move=10, early=10, reload=20, jammer=20,
# bullet=25, spread=50, turret=100, reinforce=150, turret split=200 turret auto=300.
UPGRADE_COSTS = {
    "move_speed":    10,
    "early_warning": 10,
    "reload":        20,
    "jammer":        20,
    "bullet_speed":  25,
    "spread":        50,
    "turret":        100,
    "reinforce":     150,
    "turret_split":  200,
    "turret_auto":   1000,
}

# ---------- Debug / cheats ----------
# These aren't wired into keys, but can be enabled used the debug menu.
DEBUG_GOD_MODE          = False   # If True, base takes no damage
DEBUG_INFINITE_MONEY    = False   # If True, you can override meta_points logic
DEBUG_DIFFICULTY_STEP   = 5       # How much to change difficulty when using debug keys
