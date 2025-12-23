# missiles.py
import pygame
import random
import math

from config import WIDTH, HEIGHT, MISSILE_DAMAGE

# Logical screen size used for clamping – must match main.py
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 800

# Colors (exported for main to reuse)
WHITE  = (255, 255, 255)
BLACK  = (0,   0,   0)
RED    = (200, 60,  60)
GREEN  = (60,  200, 60)
YELLOW = (230, 230, 60)
GRAY   = (80,  80,  80)
ORANGE = (255, 165, 0)
CYAN   = (80,  200, 255)
PURPLE = (180, 80,  200)
GOLD   = (255, 215, 0)
STEEL  = (150, 150, 170)


class Player(pygame.sprite.Sprite):
    def __init__(self, x, y, base_speed, speed_bonus):
        super().__init__()
        self.width = 52
        self.height = 26
        self.image = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

        # Base with rounded corners
        base_rect = pygame.Rect(2, self.height - 12, self.width - 4, 12)
        pygame.draw.rect(self.image, (35, 110, 35), base_rect, border_radius=6)
        pygame.draw.rect(self.image, (20, 60, 20), base_rect, width=2, border_radius=6)

        # Turret body
        turret_rect = pygame.Rect(self.width // 2 - 11, self.height - 24, 22, 13)
        pygame.draw.rect(self.image, (70, 200, 70), turret_rect, border_radius=4)

        # Highlight strip
        highlight_rect = pygame.Rect(
            turret_rect.x + 3, turret_rect.y + 3,
            turret_rect.width - 6, 4
        )
        pygame.draw.rect(self.image, (150, 255, 150), highlight_rect, border_radius=2)

        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.bottom = y

        self.base_speed = base_speed
        self.speed_bonus = speed_bonus

    @property
    def speed(self):
        return self.base_speed + self.speed_bonus

    def update(self, *args):
        # args[0] is keys if provided
        keys = args[0] if args else pygame.key.get_pressed()

        # Hold Shift for precise slow movement
        if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]:
            speed = 3  # slow speed
        else:
            speed = self.speed

        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.rect.x -= speed
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.rect.x += speed

        # Keep inside screen
        if self.rect.left < 0:
            self.rect.left = 0
        if self.rect.right > WIDTH:
            self.rect.right = WIDTH

    def shoot(self, bullet_group, all_sprites, target_pos, bullet_speed, spread_level):
        # Clamp target so it's always above the turret a bit
        tx, ty = target_pos
        turret_y = self.rect.top
        ty = min(ty, turret_y - 10)  # never aim below your own turret

        # Spread – cap effective spread and keep cone fairly tight
        effective = max(0, min(spread_level, 3))  # still max 3, but tighter angle
        if effective <= 0:
            offsets = [0]
        else:
            # Smaller step = narrower cone
            step = 10
            offsets = [i * step for i in range(-effective, effective + 1)]

        for off in offsets:
            target_x = tx + off
            bullet = Bullet(self.rect.centerx, turret_y, (target_x, ty), bullet_speed)
            bullet_group.add(bullet)
            all_sprites.add(bullet)


class StaticTurret(Player):
    """Extra fixed turrets that don't move or read input."""
    def __init__(self, x, y, base_speed, speed_bonus):
        super().__init__(x, y, base_speed, speed_bonus)
        # Re-draw as a steel turret to distinguish from player
        self.image = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

        base_rect = pygame.Rect(2, self.height - 12, self.width - 4, 12)
        pygame.draw.rect(self.image, (50, 50, 70), base_rect, border_radius=6)
        pygame.draw.rect(self.image, (20, 20, 30), base_rect, width=2, border_radius=6)

        turret_rect = pygame.Rect(self.width // 2 - 11, self.height - 24, 22, 13)
        pygame.draw.rect(self.image, (150, 180, 220), turret_rect, border_radius=4)
        highlight_rect = pygame.Rect(
            turret_rect.x + 3, turret_rect.y + 3,
            turret_rect.width - 6, 4
        )
        pygame.draw.rect(self.image, (210, 230, 255), highlight_rect, border_radius=2)

        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.bottom = y

    def update(self, *args):
        # No movement – just sits and shoots when the Game tells it to
        pass

    def shoot(self, bullet_group, all_sprites, target_pos, bullet_speed, spread_level=0):
        tx, ty = target_pos
        turret_y = self.rect.top
        ty = min(ty, turret_y - 10)

        # Turret spread similar to player spread
        effective = max(0, min(spread_level, 3))
        if effective <= 0:
            offsets = [0]
        else:
            step = 10  # same step as player
            offsets = [i * step for i in range(-effective, effective + 1)]

        for off in offsets:
            target_x = tx + off
            bullet = TurretBullet(self.rect.centerx, turret_y, (target_x, ty), bullet_speed)
            bullet_group.add(bullet)
            all_sprites.add(bullet)

class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y, target_pos, speed):
        super().__init__()
        self.image = pygame.Surface((4, 12))
        self.image.fill(WHITE)
        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.centery = y

        tx, ty = target_pos
        dx = tx - x
        dy = ty - y
        dist = math.hypot(dx, dy)
        if dist == 0:
            dist = 1
        self.vx = (dx / dist) * speed
        self.vy = (dy / dist) * speed

        self.damage = 1  # base bullet damage

        # Track lifetime so bullets do not live forever (especially homing ones)
        self.spawn_time = pygame.time.get_ticks()
        self.max_lifetime_ms = 2500

    def update(self, *args):
        self.rect.x += self.vx
        self.rect.y += self.vy

        # Kill if off-screen
        if (self.rect.bottom < 0 or self.rect.top > HEIGHT or
                self.rect.right < 0 or self.rect.left > WIDTH):
            self.kill()
            return

        # Kill if too old (handles homing bullets that stall)
        now = pygame.time.get_ticks()
        if now - self.spawn_time > self.max_lifetime_ms:
            self.kill()


class TurretBullet(Bullet):
    """Heavier bullet used by extra turrets."""
    def __init__(self, x, y, target_pos, speed):
        super().__init__(x, y, target_pos, speed)
        # Bigger, punchier turret bullet
        self.image = pygame.Surface((10, 24))  # was smaller
        self.image.fill((200, 230, 255))
        self.rect = self.image.get_rect(center=(x, y))
        self.damage = 4  # was 2 – turrets feel impactful now


class Missile(pygame.sprite.Sprite):
    """Base missile type – red, 1 HP, 5 dmg."""
    def __init__(self, x, speed):
        super().__init__()
        self.image = pygame.Surface((10, 25))
        self.image.fill(RED)
        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.top = 0
        self.speedy = speed
        self.hp = 1
        self.score_value = 10
        self.damage = MISSILE_DAMAGE["basic"]
        self.upgrade_tier = 0   # 0 = normal
        self.upgrade_kind = None

    def update(self, *args):
        factor = getattr(self, "speed_factor", 1.0)
        self.rect.y += self.speedy * factor


class FastMissile(Missile):
    """Small, faster, 3 dmg."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.25)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((6, 18))
        self.image.fill(CYAN)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top
        self.hp = 1
        self.score_value = 15
        self.damage = MISSILE_DAMAGE["fast"]


class HeavyMissile(Missile):
    """Big, slow, tanky (3 HP), 8 dmg."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 0.7)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((18, 30))
        self.image.fill(ORANGE)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top
        self.hp = 3
        self.score_value = 25
        self.damage = MISSILE_DAMAGE["heavy"]


class ZigZagMissile(Missile):
    """Purple missile that weaves left/right, 6 dmg."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.05)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((12, 24))
        self.image.fill(PURPLE)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top
        self.hp = 1
        self.vx = random.choice([-2, 2])
        self.score_value = 20
        self.damage = MISSILE_DAMAGE["zigzag"]

    def update(self, *args):
        super().update(*args)
        factor = getattr(self, "speed_factor", 1.0)
        self.rect.x += self.vx * factor
        if self.rect.left <= 0 or self.rect.right >= SCREEN_WIDTH:
            self.vx *= -1


class UpgradeMissileEasy(Missile):
    """Gold missile: easy tier upgrade, no damage if it hits base."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.05)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((10, 22))
        self.image.fill(GOLD)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.hp = 2
        self.score_value = 5
        self.damage = MISSILE_DAMAGE["upgrade_easy"]
        self.upgrade_tier = 1

        self.upgrade_kind = random.choice(["reload", "bullet_speed", "spread"])
        self._draw_icon()

    def _draw_icon(self):
        label_map = {
            "reload": "R",
            "bullet_speed": "V",  # Velocity
            "spread": "S",
        }
        label = label_map.get(self.upgrade_kind, "?")
        font = pygame.font.SysFont("consolas", 14)
        text_surf = font.render(label, True, BLACK)
        text_rect = text_surf.get_rect(center=(self.image.get_width() // 2,
                                               self.image.get_height() // 2))
        self.image.blit(text_surf, text_rect)


class UpgradeMissileHard(Missile):
    """Smaller, faster upgrade missile: harder tier, better bonus."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.4)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((7, 18))
        self.image.fill(GOLD)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.hp = 3
        self.score_value = 8
        self.damage = MISSILE_DAMAGE["upgrade_hard"]
        self.upgrade_tier = 2
        self.vx = random.choice([-2, 2])

        self.upgrade_kind = random.choice(["reload", "bullet_speed", "spread"])
        self._draw_icon()

    def _draw_icon(self):
        label_map = {
            "reload": "R",
            "bullet_speed": "V",
            "spread": "S",
        }
        label = label_map.get(self.upgrade_kind, "?")
        font = pygame.font.SysFont("consolas", 12)
        text_surf = font.render(label, True, BLACK)
        text_rect = text_surf.get_rect(center=(self.image.get_width() // 2,
                                               self.image.get_height() // 2))
        self.image.blit(text_surf, text_rect)

    def update(self, *args):
        super().update(*args)
        factor = getattr(self, "speed_factor", 1.0)
        self.rect.x += self.vx * factor
        if self.rect.left <= 0 or self.rect.right >= SCREEN_WIDTH:
            self.vx *= -1


class SidewinderMissile(Missile):
    """Falls diagonally left/right, moderate damage."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.1)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((10, 22))
        self.image.fill((255, 200, 120))
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.vx = random.choice([-1.5, 1.5])
        self.hp = 1
        self.damage = MISSILE_DAMAGE["sidewinder"]
        self.score_value = 18

    def update(self, *args):
        super().update(*args)
        factor = getattr(self, "speed_factor", 1.0)
        self.rect.x += self.vx * factor
        if self.rect.left <= 0 or self.rect.right >= SCREEN_WIDTH:
            self.vx *= -1


class SplitterMissile(Missile):
    """Splits into fragments on death."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.0)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((12, 24))
        self.image.fill((255, 120, 120))
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.hp = 1
        self.damage = MISSILE_DAMAGE["splitter"]
        self.score_value = 24


class FragmentMissile(pygame.sprite.Sprite):
    """Fast little shard from Splitter or Cluster."""
    def __init__(self, x, y, vx, vy):
        super().__init__()
        self.image = pygame.Surface((5, 10))
        self.image.fill(ORANGE)
        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.centery = y
        self.vx = vx
        self.vy = vy
        self.hp = 1
        self.damage = MISSILE_DAMAGE["fragment"]
        self.score_value = 0
        self.upgrade_tier = 0
        self.upgrade_kind = None

    def update(self, *args):
        factor = getattr(self, "speed_factor", 1.0)
        self.rect.x += self.vx * factor
        self.rect.y += self.vy * factor
        # Let main handle bottom impact.
        # Only self-kill if we go off the top or far off sides.
        if (self.rect.bottom < 0 or
                self.rect.right < -40 or self.rect.left > SCREEN_WIDTH + 40):
            self.kill()


class ClusterMissile(Missile):
    """Slow orb that bursts into vertical shards mid-air."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 0.7)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top
        self.image = pygame.Surface((14, 14))
        self.image.fill(PURPLE)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.hp = 2
        self.damage = MISSILE_DAMAGE["cluster"]  # main orb does no direct damage
        self.score_value = 30
        self.exploded = False


class StealthMissile(Missile):
    """Semi-transparent missile, harder to see, moderate dmg."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 1.05)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top

        self.image = pygame.Surface((10, 22), pygame.SRCALPHA)
        self.image.fill((255, 255, 255, 70))  # faint
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.hp = 1
        self.damage = MISSILE_DAMAGE["stealth"]
        self.score_value = 18


class HomingMissile(Missile):
    """Slowly steers towards the player's X position, solid dmg."""
    def __init__(self, x, speed):
        super().__init__(x, speed * 0.95)
        prev_centerx = self.rect.centerx
        prev_top = self.rect.top

        self.image = pygame.Surface((10, 22))
        self.image.fill(STEEL)
        self.rect = self.image.get_rect()
        self.rect.centerx = prev_centerx
        self.rect.top = prev_top

        self.hp = 1
        self.damage = MISSILE_DAMAGE["homing"]
        self.score_value = 24
        self.turn_speed = 0.7

    def update(self, *args):
        # args[1] is player_x if passed
        player_x = None
        if len(args) >= 2:
            player_x = args[1]

        super().update(*args)  # move downward
        factor = getattr(self, "speed_factor", 1.0)

        if player_x is not None:
            if self.rect.centerx < player_x - 2:
                self.rect.x += self.turn_speed * factor
            elif self.rect.centerx > player_x + 2:
                self.rect.x -= self.turn_speed * factor


class Explosion(pygame.sprite.Sprite):
    def __init__(self, center, size_scale=1.0, base_color=YELLOW):
        super().__init__()
        self.base_color = base_color
        self.max_radius = int(22 * size_scale)
        self.radius = 4
        self.growth = 1.6 * size_scale
        size = self.max_radius * 2
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        self.rect = self.image.get_rect()
        self.rect.center = center

    def update(self, *args):
        self.radius += self.growth
        self.image.fill((0, 0, 0, 0))

        center = (self.max_radius, self.max_radius)
        r = int(self.radius)
        cr, cg, cb = self.base_color

        # Three concentric circles for a nice glow
        rings = [
            (r,     170),
            (r - 3, 110),
            (r - 6, 50),
        ]
        for rr, alpha in rings:
            if rr <= 0:
                continue
            color = (cr, cg, cb, alpha)
            pygame.draw.circle(self.image, color, center, rr)

        if self.radius >= self.max_radius:
            self.kill()


class Pickup(pygame.sprite.Sprite):
    """Ground pickup that grants a run-only bullet/utility upgrade when touched."""
    def __init__(self, x, y, kind):
        super().__init__()
        self.kind = kind  # 'reload', 'bullet_speed', 'spread', 'shield', 'slow', 'score', 'machinegun', etc.

        # Base image with glow
        size = 18
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)

        color_map = {
            "reload":       (120, 255, 120),
            "bullet_speed": (120, 200, 255),
            "spread":       (255, 220, 120),
            "shield":       (100, 200, 255),
            "slow":         (180, 160, 255),
            "score":        (255, 230, 150),
            "machinegun":   (255, 150, 150),
            "burst":        (255, 200, 180),
            "shockwave":    (255, 180, 180),
            "homing":       (180, 255, 180),
            "laser":        (200, 200, 255),
        }
        base_color = color_map.get(kind, (200, 200, 200))

        # Soft outer glow
        glow = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*base_color, 80), (2, 2, size - 4, size - 4))
        self.image.blit(glow, (0, 0))

        # Inner pill
        inner_rect = pygame.Rect(3, 3, size - 6, size - 6)
        pygame.draw.rect(self.image, base_color, inner_rect, border_radius=6)
        pygame.draw.rect(self.image, (255, 255, 255), inner_rect, width=1, border_radius=6)

        label_map = {
            "reload":       "R",
            "bullet_speed": "V",
            "spread":       "S",
            "shield":       "SH",
            "slow":         "SL",
            "score":        "2X",
            "machinegun":   "MG",
            "burst":        "B",
            "shockwave":    "SW",
            "homing":       "H",
            "laser":        "L",
        }
        label = label_map.get(kind, "?")
        font = pygame.font.SysFont("consolas", 11)
        text_surf = font.render(label, True, BLACK)
        text_rect = text_surf.get_rect(center=(size // 2, size // 2))
        self.image.blit(text_surf, text_rect)

        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.bottom = y  # main sets y e.g. HEIGHT - 8

    def update(self, *args):
        # Static pickup on the ground
        pass
