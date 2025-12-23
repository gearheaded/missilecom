# effects.py
"""
Visual/gameplay effects helpers for Missile Roguelite.

Contains:
- ScreenShake: camera shake when big missiles hit
- FlashOverlay: red flash on base damage, blue flash on shield hits
- draw_smoke_trails: helper to render missile smoke puffs

Explosion is still defined in missiles.py and used from there.
"""

import math
import pygame
from config import WIDTH, HEIGHT


# ---------------------------------------------------------
# Screen shake controller
# ---------------------------------------------------------

class ScreenShake:
    """
    Simple additive screen shake.

    Typical use in Game:
        self.shake = ScreenShake()

        # when a missile hits the ground:
        self.shake.add_shake(intensity)

        # each frame in update():
        self.shake.update(dt)

        # in draw():
        ox, oy = self.shake.get_offset()
        self.screen.blit(self.bg_surface, (ox, oy))
        ...draw everything offset by (ox, oy)...
    """

    def __init__(self):
        self.shake_timer = 0
        self.shake_intensity = 0.0

    def add_shake(self, amount, duration_ms=200):
        """Start or refresh a shake with given strength and duration."""
        # If a big hit comes in, override weak shake with stronger one
        self.shake_timer = max(self.shake_timer, duration_ms)
        self.shake_intensity = max(self.shake_intensity, float(amount))

    def update(self, dt):
        if self.shake_timer > 0:
            self.shake_timer -= dt
            if self.shake_timer < 0:
                self.shake_timer = 0

    def get_offset(self):
        """Return (dx, dy) to add to all drawing calls."""
        if self.shake_timer <= 0 or self.shake_intensity <= 0:
            return 0, 0

        t = pygame.time.get_ticks()
        # Simple sinusoidal shake
        dx = int(math.sin(t * 0.07) * self.shake_intensity)
        dy = int(math.cos(t * 0.09) * self.shake_intensity * 0.7)
        return dx, dy


# ---------------------------------------------------------
# Flash overlays (red for base hit, blue for shield)
# ---------------------------------------------------------

class FlashOverlay:
    """
    Manages:
      - Red flash on base damage
      - Blue flash on shield hit

    Typical use in Game:
        self.flash = FlashOverlay()

        # when base takes damage:
        self.flash.hit_red(power)

        # when shield absorbs a hit:
        self.flash.shield_flash()

        # each frame:
        self.flash.update(dt)
        self.flash.draw(self.screen)
    """

    def __init__(self):
        self.red_timer = 0
        self.red_alpha = 0

        self.shield_timer = 0
        self.shield_alpha = 0

    def hit_red(self, power=1.0):
        """Trigger a red flash. power scales brightness a bit."""
        self.red_timer = 200
        base_alpha = 120
        self.red_alpha = min(255, int(base_alpha * max(0.2, power)))

    def shield_flash(self):
        """Trigger a short blue flash when shield takes a hit."""
        self.shield_timer = 200
        self.shield_alpha = 160

    def update(self, dt):
        # Red flash fade
        if self.red_timer > 0:
            self.red_timer -= dt
            if self.red_timer < 0:
                self.red_timer = 0
            # exponential-ish fade
            self.red_alpha = int(self.red_alpha * 0.85)
            if self.red_alpha < 0:
                self.red_alpha = 0

        # Shield flash fade
        if self.shield_timer > 0:
            self.shield_timer -= dt
            if self.shield_timer < 0:
                self.shield_timer = 0
            self.shield_alpha = int(self.shield_alpha * 0.85)
            if self.shield_alpha < 0:
                self.shield_alpha = 0

    def draw(self, surface):
        # Red overlay
        if self.red_alpha > 0:
            red = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            red.fill((255, 40, 40, self.red_alpha))
            surface.blit(red, (0, 0))

        # Blue overlay (shield)
        if self.shield_alpha > 0:
            blue = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            blue.fill((120, 170, 255, self.shield_alpha))
            surface.blit(blue, (0, 0))


# ---------------------------------------------------------
# Smoke trail rendering helper
# ---------------------------------------------------------

def draw_smoke_trails(surface, trails):
    """
    Draws smoke puffs stored as dicts:

        {
            "x": float,
            "y": float,
            "life": int (ms remaining),
            "color": (r, g, b),
            "radius": int
        }

    Game should update and cull the list in its update() method.
    """

    for t in trails:
        life_ratio = max(0.0, min(1.0, t["life"] / 400.0))
        alpha = int(170 * life_ratio)
        r = t.get("radius", 3)
        color = t.get("color", (180, 180, 180))

        # Core puff
        core = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(core, (color[0], color[1], color[2], alpha), (r, r), r)
        surface.blit(core, (t["x"] - r, t["y"] - r))

        # Soft outer glow
        if r > 2:
            glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
            pygame.draw.circle(glow,
                               (color[0], color[1], color[2], int(alpha * 0.4)),
                               (2 * r, 2 * r),
                               2 * r)
            surface.blit(glow, (t["x"] - 2 * r, t["y"] - 2 * r))
