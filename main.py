import pygame
import random
import sys
import math

from config import (
    WIDTH, HEIGHT, FPS,
    BASE_HP, REINFORCE_HP_BONUS,
    BULLET_BASE_SPEED, MISSILE_START_SPEED, MISSILE_SPEED_INCREASE_PER_WAVE,
    BASE_MISSILES_PER_WAVE, MISSILES_PER_WAVE_GROWTH,
    MAX_LEVEL, SPREAD_MAX_LEVEL, MAX_TURRETS, TURRET_SPLIT_MAX,
    UPGRADE_COSTS,
)

from missiles import (
    WHITE, BLACK, GREEN, YELLOW, GRAY,
    ORANGE, CYAN, PURPLE, STEEL,
    Player, StaticTurret, Bullet, TurretBullet,
    Missile, FastMissile, HeavyMissile, ZigZagMissile,
    UpgradeMissileEasy, UpgradeMissileHard,
    SidewinderMissile, SplitterMissile, FragmentMissile,
    ClusterMissile, StealthMissile, HomingMissile,
    Explosion, Pickup,
)

from powerups import apply_powerup, choose_powerup_kind
from waves import pick_missile_class
from effects import ScreenShake, FlashOverlay
from debug import DebugConsole

PLAYER_SPEED = 6  # local base speed


# ---------- META ----------

def default_meta():
    return {
        "meta_points": 0,
        "reload_level": 0,
        "bullet_speed_level": 0,
        "spread_level": 0,
        "move_speed_level": 0,
        "jammer_level": 0,
        "early_warning_level": 0,
        "reinforce_level": 0,
        "difficulty_level": 0,    # persistent within a session
        "turret_level": 0,        # extra fixed turrets
        "turret_split_level": 0,  # turret-splitting meta
        "turret_auto_level": 0,   # turret auto-fire on/off
    }


def load_meta():
    # Start fresh every program launch (no disk persistence)
    return default_meta()


def save_meta(meta):
    # No-op for now (session-only progression)
    return


# ---------- GAME ----------

class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Missile Roguelite")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.paused = False
        # Fonts
        self.font = pygame.font.SysFont("consolas", 20)

        # Effects & debug console
        self.shake = ScreenShake()
        self.flash = FlashOverlay()
        self.debug_console = DebugConsole(self.font)

        self.meta = load_meta()
        self.debug_show = False      # F1 toggles debug HUD
        self.debug_god_mode = False  # used by debug console "god"
        self.paused = False          # P toggles pause

        self.running = True
        self.reset_game()

    # ----- Auto firing for turrets -----

    def auto_fire_turrets(self):
        if not self.missiles:
            return

        # pick missile closest to the ground
        target = max(self.missiles, key=lambda m: m.rect.centery)
        from config import FPS

        # approximate lead: assume its vx and downward speed persisting
        vx = getattr(target, "vx", 0.0)
        vy = getattr(target, "speedy", self.missile_speed) * getattr(target, "speed_factor", 1.0)

        lead_time = 0.4  # seconds
        lead_px_x = vx * FPS * lead_time
        lead_px_y = vy * FPS * lead_time

        tx = target.rect.centerx + lead_px_x
        ty = target.rect.centery + lead_px_y

        # Clamp target to screen
        tx = max(0, min(tx, WIDTH))
        ty = max(0, min(ty, HEIGHT - 50))

        target_pos = (tx, ty)

        for t in getattr(self, "extra_turrets", []):
            t.shoot(
                self.bullets,
                self.all_sprites,
                target_pos,
                self.bullet_speed,
                getattr(self, "turret_spread_level", 0)
            )

    # ----- Homing bullets _gently_ steer toward the closest missile -----

    def update_homing_bullets(self, dt):
        """Gently steer bullets toward nearest missile while homing_timer > 0."""
        if self.homing_timer <= 0 or not self.missiles:
            return

        factor = (dt / 16.0)
        homing_strength = 0.08 * factor  # small adjustment per frame

        missiles_list = list(self.missiles)
        if not missiles_list:
            return

        for b in list(self.bullets):
            if not hasattr(b, "vx") or not hasattr(b, "vy"):
                continue

            bx, by = b.rect.center
            # find nearest missile
            nearest = None
            best_dist2 = None
            for m in missiles_list:
                mx, my = m.rect.center
                dx = mx - bx
                dy = my - by
                d2 = dx*dx + dy*dy
                if best_dist2 is None or d2 < best_dist2:
                    best_dist2 = d2
                    nearest = m

            if nearest is None:
                continue

            mx, my = nearest.rect.center
            dx = mx - bx
            dy = my - by
            dist = math.hypot(dx, dy)
            if dist == 0:
                continue

            # keep speed roughly the same, just nudge direction
            speed = math.hypot(b.vx, b.vy) or 1.0
            tx = (dx / dist) * speed
            ty = (dy / dist) * speed

            b.vx = b.vx + (tx - b.vx) * homing_strength
            b.vy = b.vy + (ty - b.vy) * homing_strength

    # ----- Background (starfield + gradient + skyline) -----

    def create_bg_gradient(self):
        self.bg_surface = pygame.Surface((WIDTH, HEIGHT))
        top_color = (5, 5, 25)
        bottom_color = (5, 5, 5)
        for y in range(HEIGHT):
            t = y / HEIGHT
            r = int(top_color[0] + (bottom_color[0] - top_color[0]) * t)
            g = int(top_color[1] + (bottom_color[1] - top_color[1]) * t)
            b = int(top_color[2] + (bottom_color[2] - top_color[2]) * t)
            pygame.draw.line(self.bg_surface, (r, g, b), (0, y), (WIDTH, y))

        # Moon-ish blob
        moon_x, moon_y = WIDTH - 140, 110
        moon_r = 30
        pygame.draw.circle(self.bg_surface, (235, 235, 245), (moon_x, moon_y), moon_r)
        pygame.draw.circle(self.bg_surface, (210, 210, 225),
                           (moon_x - 6, moon_y - 4), moon_r - 4)

        # Soft clouds
        cloud = pygame.Surface((WIDTH, 120), pygame.SRCALPHA)
        pygame.draw.ellipse(cloud, (40, 40, 60, 90), (-80, 10, WIDTH // 2, 80))
        pygame.draw.ellipse(cloud, (40, 40, 60, 70), (WIDTH // 3, 0, WIDTH // 2, 90))
        self.bg_surface.blit(cloud, (0, 60))

    def create_stars(self):
        self.stars = []
        for _ in range(90):
            x = random.randint(0, WIDTH)
            y = random.randint(0, HEIGHT)
            radius = random.randint(1, 3)
            speed = random.uniform(0.15, 0.6)
            self.stars.append([x, y, radius, speed])

    def update_stars(self, dt):
        factor = dt / 16.0
        for s in self.stars:
            s[1] += s[3] * factor
            if s[1] > HEIGHT:
                s[0] = random.randint(0, WIDTH)
                s[1] = random.randint(-50, -10)
                s[2] = random.randint(1, 3)
                s[3] = random.uniform(0.15, 0.6)

    def draw_stars(self):
        for x, y, radius, speed in self.stars:
            pygame.draw.circle(self.screen, (160, 160, 160), (int(x), int(y)), radius)

    def create_skyline(self):
        self.skyline = []
        self.window_lights = []
        x = 0
        horizon_y = HEIGHT - 5
        while x < WIDTH:
            w = random.randint(25, 70)
            h = random.randint(30, 110)
            rect = pygame.Rect(x, horizon_y - h, w, h)
            self.skyline.append(rect)
            x += w + random.randint(5, 20)

            # Window lights
            for wx in range(rect.x + 4, rect.right - 4, 10):
                for wy in range(rect.y + 6, rect.bottom - 6, 12):
                    if random.random() < 0.35:
                        color = random.choice([
                            (255, 230, 160),
                            (230, 210, 140),
                            (190, 190, 200),
                        ])
                        self.window_lights.append((wx, wy, 4, 6, color))

    # ----- Apply meta to stats -----

    def apply_meta_to_stats(self):
        diff = self.meta.get("difficulty_level", 0)

        # Reload (ms)
        rl = self.meta["reload_level"]
        self.shot_delay = max(80, 260 - rl * 18)

        # Bullet base speed
        bl = self.meta["bullet_speed_level"]
        self.bullet_speed = BULLET_BASE_SPEED + bl * 1.0

        # Spread – meta spread capped at SPREAD_MAX_LEVEL
        self.spread_level = min(self.meta["spread_level"], SPREAD_MAX_LEVEL)

        # Turret spread level (0–TURRET_SPLIT_MAX)
        self.turret_spread_level = min(
            self.meta.get("turret_split_level", 0),
            TURRET_SPLIT_MAX
        )

        # Turret auto-fire
        self.turret_auto = self.meta.get("turret_auto_level", 0) > 0

        # Move speed bonus
        ml = self.meta["move_speed_level"]
        self.move_speed_bonus = 0.5 * ml

        # Missile speed (jammer + difficulty)
        jl = self.meta["jammer_level"]
        base_speed = MISSILE_START_SPEED * (0.94 ** jl)
        difficulty_speed_mult = 1.0 + diff * 0.04
        self.missile_speed = max(0.4, base_speed * difficulty_speed_mult)

        # Missiles per wave (early warning + difficulty)
        el = self.meta["early_warning_level"]
        base_count = BASE_MISSILES_PER_WAVE - (el // 2)
        base_count = max(2, base_count)
        difficulty_wave_mult = 1.0 + diff * 0.03
        self.missiles_per_wave_base = max(2, int(base_count * difficulty_wave_mult))

        # HP (reinforce)
        rlvl = self.meta["reinforce_level"]
        self.max_hp = BASE_HP + rlvl * REINFORCE_HP_BONUS

        # Early warning distance
        self.warning_distance = 220 + el * 35

    def build_extra_turrets(self):
        self.extra_turrets = []
        n = min(MAX_TURRETS, self.meta.get("turret_level", 0))
        if n <= 0:
            return
        y = HEIGHT - 10
        for i in range(n):
            x = int((i + 1) * WIDTH / (n + 1))
            turret = StaticTurret(x, y, PLAYER_SPEED, 0)
            self.extra_turrets.append(turret)
            self.all_sprites.add(turret)

    def reset_game(self):
        self.apply_meta_to_stats()

        self.all_sprites = pygame.sprite.Group()
        self.missiles = pygame.sprite.Group()
        self.bullets = pygame.sprite.Group()
        self.pickups = pygame.sprite.Group()

        self.player = Player(WIDTH // 2, HEIGHT - 10, PLAYER_SPEED, self.move_speed_bonus)
        self.all_sprites.add(self.player)

        self.wave = 1
        self.score = 0
        self.base_hp = self.max_hp

        self.missiles_spawned_this_wave = 0
        self.missiles_destroyed_this_wave = 0
        self.missiles_per_wave = self.missiles_per_wave_base

        self.spawn_timer = 0
        self.spawn_delay = 800  # ms

        self.game_over = False
        self.showing_wave_intro = True
        self.wave_intro_timer = 0

        self.run_points = 0
        self.meta_menu_open = False
        self.meta_awarded_for_this_run = False

        self.turret_auto_timer = 0

        self.last_shot_time = 0

        # Run-only bullet upgrades
        self.run_reload_level = 0
        self.run_bullet_speed_level = 0
        self.run_spread_level = 0

        self.upgrade_message = ""
        self.upgrade_message_timer = 0

        # Hit flash & shield
        self.base_hit_flash_timer = 0
        self.shield_flash_timer = 0
        self.shield_hits = 0

        # Slow time, machine gun, score multiplier
        self.slow_time_timer = 0
        self.slow_factor = 1.0

        self.machinegun_timer = 0   # temporary rapid-fire buff
        self.score_multiplier = 1.0
        self.score_mult_timer = 0

        # Laser / burst / homing powerups
        self.laser_timer = 0
        self.laser_timer_max = 0
        self.burst_timer = 0
        self.homing_timer = 0

        # Smoke trails
        self.smoke_trails = []

        # Early-warning scheduled missiles
        self.incoming_warnings = []

        # Background assets
        self.create_bg_gradient()
        self.create_stars()
        self.create_skyline()

        # Craters and fires for low HP effects
        self.craters = []
        for _ in range(8):
            cx = random.randint(30, WIDTH - 30)
            cy = HEIGHT - 8
            r = random.randint(6, 11)
            self.craters.append((cx, cy, r))

        self.fire_spots = []
        if self.skyline:
            chosen = random.sample(self.skyline, min(10, len(self.skyline)))
            for b in chosen:
                self.fire_spots.append((b.centerx, b.top))

        # Extra turrets from meta
        self.build_extra_turrets()

    # ----- Shot delay with machine gun powerup -----

    def get_shot_delay(self):
        """Current fire delay, including machine gun powerup."""
        base = self.shot_delay
        if self.machinegun_timer > 0:
            return max(30, int(base * 0.25))
        return base

    # ----- Effective spread helper ----

    def get_effective_spread(self):
        """
        Base spread (meta + run upgrades) plus temporary burst bonus.
        Burst powerup adds +2 spread levels while active.
        """
        base = self.spread_level
        if self.burst_timer > 0:
            base += 2
        return min(base, 8)  # safety clamp it so it doesn't get ridiculous

    # ----- Wave theming -----

    def get_wave_theme(self):
        if self.wave % 10 == 0:
            return "mega_boss"
        elif self.wave % 5 == 0:
            return "boss"
        elif self.wave % 4 == 0:
            return "right"
        elif self.wave % 4 == 2:
            return "left"
        elif self.wave % 3 == 0:
            return "cluster"
        else:
            return "mixed"

    # ----- Special spawns for new missiles -----

    def spawn_split_fragments(self, missile):
        cx, cy = missile.rect.center
        for angle in (-0.8, 0, 0.8):
            vx = angle * 4.0
            vy = self.missile_speed * 2.0
            frag = FragmentMissile(cx, cy, vx, vy)
            self.missiles.add(frag)
            self.all_sprites.add(frag)

    def spawn_cluster_shower(self, missile):
        cx, cy = missile.rect.center
        count = 5
        for _ in range(count):
            offset_x = random.randint(-25, 25)
            vx = random.uniform(-0.5, 0.5)
            vy = self.missile_speed * 2.2
            frag = FragmentMissile(cx + offset_x, cy, vx, vy)
            self.missiles.add(frag)
            self.all_sprites.add(frag)

    # ----- Early warning helpers -----

    def get_early_warning_lead(self):
        """
        How many seconds before spawn to show top-lane warning icons.
        Level 5 -> 1.0s, then +0.4s/level up to level 10 (max 3.0s).
        """
        lvl = self.meta.get("early_warning_level", 0)
        if lvl < 5:
            return 0.0
        lead = 1.0 + 0.4 * (lvl - 5)
        return min(3.0, lead)

    def classify_missile_kind(self, missile_or_cls):
        """
        Return a logical kind string for coloring warning icons.
        Accepts either a missile instance or a missile class.
        """
        cls = missile_or_cls
        if not isinstance(missile_or_cls, type):
            cls = missile_or_cls.__class__
        name = cls.__name__
        mapping = {
            "Missile": "basic",
            "FastMissile": "fast",
            "HeavyMissile": "heavy",
            "ZigZagMissile": "zigzag",
            "SidewinderMissile": "sidewinder",
            "SplitterMissile": "splitter",
            "FragmentMissile": "fragment",
            "ClusterMissile": "cluster",
            "StealthMissile": "stealth",
            "HomingMissile": "homing",
            "UpgradeMissileEasy": "upgrade",
            "UpgradeMissileHard": "upgrade",
        }
        return mapping.get(name, "basic")

    def create_missile_instance(self, missile_cls, x, theme):
        """Create and fully configure a missile (including boss/mega boss scaling)."""
        missile = missile_cls(x, self.missile_speed)

        # Boss wave buffs
        if theme == "boss":
            missile.hp = int(missile.hp * 3)
            missile.damage = int(missile.damage * 1.5)
            missile.score_value *= 3
        elif theme == "mega_boss":
            old_center = missile.rect.center
            missile.hp *= 10
            missile.damage *= 3
            missile.score_value *= 10
            if hasattr(missile, "speedy"):
                missile.speedy *= 0.5
            w, h = missile.image.get_size()
            scale = 2.5
            big_image = pygame.transform.scale(
                missile.image, (int(w * scale), int(h * scale))
            )
            missile.image = big_image
            missile.rect = missile.image.get_rect(center=old_center)

        return missile

    # ----- Missile spawning -----

    def spawn_missile(self):
        if self.missiles_spawned_this_wave >= self.missiles_per_wave:
            return

        theme = self.get_wave_theme()

        if theme == "left":
            x = random.randint(20, WIDTH // 2)
        elif theme == "right":
            x = random.randint(WIDTH // 2, WIDTH - 20)
        else:
            x = random.randint(20, WIDTH - 20)

        diff = self.meta.get("difficulty_level", 0)

        if theme == "mega_boss":
            missile_cls = HeavyMissile
        else:
            missile_cls = pick_missile_class(self.wave, diff, theme)

        lead = self.get_early_warning_lead()
        if lead <= 0.0:
            # Spawn immediately (no early warning)
            missile = self.create_missile_instance(missile_cls, x, theme)
            self.missiles.add(missile)
            self.all_sprites.add(missile)
        else:
            # Schedule spawn and show preview at the top of the screen
            kind = self.classify_missile_kind(missile_cls)
            now = pygame.time.get_ticks()
            self.incoming_warnings.append({
                "time": now + int(lead * 1000),
                "x": x,
                "missile_cls": missile_cls,
                "kind": kind,
                "theme": theme,
            })

        self.missiles_spawned_this_wave += 1

    def next_wave(self):
        self.wave += 1
        self.missiles_spawned_this_wave = 0
        self.missiles_destroyed_this_wave = 0

        self.missile_speed += MISSILE_SPEED_INCREASE_PER_WAVE
        self.missiles_per_wave = self.missiles_per_wave_base + (self.wave - 1) * MISSILES_PER_WAVE_GROWTH

        # Make early waves a bit gentler
        if self.wave <= 3:
            self.missiles_per_wave = max(3, int(self.missiles_per_wave * 0.7))
            # Slightly slower spawn for early waves
            self.spawn_delay = 900
        else:
            self.spawn_delay = 800

        if self.wave % 10 == 0:
            self.missiles_per_wave = 3

        for m in list(self.missiles):
            m.kill()

        self.showing_wave_intro = True
        self.wave_intro_timer = 0
        self.score += 5 * self.wave

    # ----- Run-only bullet upgrades -----

    def grant_run_upgrade(self, kind, tier):
        name_map = {
            "reload": "Reload",
            "bullet_speed": "Bullet speed",
            "spread": "Spread",
        }
        name = name_map.get(kind, "Unknown")

        if kind == "reload":
            if tier == 1:
                self.run_reload_level += 1
                self.shot_delay = max(60, self.shot_delay - 30)
            else:
                self.run_reload_level += 2
                self.shot_delay = max(40, self.shot_delay - 60)

        elif kind == "bullet_speed":
            if tier == 1:
                self.run_bullet_speed_level += 1
                self.bullet_speed = min(24.0, self.bullet_speed + 1.5)
            else:
                self.run_bullet_speed_level += 2
                self.bullet_speed = min(28.0, self.bullet_speed + 3.0)

        elif kind == "spread":
            if tier == 1:
                self.run_spread_level += 1
                self.spread_level = min(5, self.spread_level + 1)
            else:
                self.run_spread_level += 2
                self.spread_level = min(6, self.spread_level + 2)

        plus = "++" if tier == 2 else "+"
        self.upgrade_message = f"Run upgrade: {name} {plus}"
        self.upgrade_message_timer = 2000

    # ----- Meta handling -----

    def reset_meta_progress(self):
        self.meta = default_meta()
        save_meta(self.meta)
        self.apply_meta_to_stats()
        self.upgrade_message = "Progress wiped!"
        self.upgrade_message_timer = 2000

    def award_run_meta_points(self):
        if self.meta_awarded_for_this_run:
            return
        self.meta["meta_points"] += self.run_points
        self.meta_awarded_for_this_run = True
        save_meta(self.meta)

    def open_meta_menu(self):
        self.meta_menu_open = True
        self.award_run_meta_points()

    def attempt_meta_purchase(self, cost_key, effect_fn):
        cost = UPGRADE_COSTS[cost_key]
        if self.meta["meta_points"] >= cost:
            self.meta["meta_points"] -= cost
            effect_fn()
            save_meta(self.meta)
            self.apply_meta_to_stats()
        else:
            self.upgrade_message = "Not enough points!"
            self.upgrade_message_timer = 1500

    def increase_difficulty(self):
        self.meta["difficulty_level"] += 1
        save_meta(self.meta)

    def kill_missile_with_player_hit(self, missile):
        """
        Handle everything that should happen when the player destroys a missile:
        score, run points, split/cluster behavior, powerup drops, and explosion.
        """
        if not missile.alive():
            return

        center = missile.rect.center
        base_value = getattr(missile, "score_value", 10)
        self.score += int(base_value * self.score_multiplier)
        self.run_points += 1

        # Special behaviors
        if isinstance(missile, SplitterMissile):
            self.spawn_split_fragments(missile)
        if isinstance(missile, ClusterMissile) and not getattr(missile, "exploded", False):
            missile.exploded = True
            self.spawn_cluster_shower(missile)

        # Upgrade missiles give run upgrades instead of ground drops
        if isinstance(missile, (UpgradeMissileEasy, UpgradeMissileHard)):
            kind = getattr(missile, "upgrade_kind", None)
            tier = getattr(missile, "upgrade_tier", 1)
            if kind in ("reload", "bullet_speed", "spread"):
                self.grant_run_upgrade(kind, tier=tier)
        else:
            # Chance to drop a ground pickup
            if random.random() < 0.16:
                pickup_kind = choose_powerup_kind()
                pickup = Pickup(center[0], HEIGHT - 8, pickup_kind)
                self.pickups.add(pickup)
                self.all_sprites.add(pickup)

        missile.kill()
        self.missiles_destroyed_this_wave += 1

        # Explosion
        _, expl_color = self.get_missile_fx_colors(missile)
        power = getattr(missile, "damage", 50)
        if power <= 0:
            power = 50
        explosion = Explosion(
            center,
            size_scale=1.0 + power / 100.0,
            base_color=expl_color,
        )
        self.all_sprites.add(explosion)

    # ----- Laser beam helpers -----

    def apply_laser_damage(self):
        """Continuous beam damage along the aim direction while laser_timer > 0."""
        if self.laser_timer <= 0:
            return

        keys = pygame.key.get_pressed()
        mouse_buttons = pygame.mouse.get_pressed()
        firing = keys[pygame.K_SPACE] or mouse_buttons[0]
        if not firing:
            return

        base_x = self.player.rect.centerx
        base_y = self.player.rect.top
        mx, my = pygame.mouse.get_pos()
        my = min(my, base_y - 10)

        dx = mx - base_x
        dy = my - base_y
        dist = math.hypot(dx, dy)
        if dist == 0:
            return

        ux = dx / dist
        uy = dy / dist
        max_dist = HEIGHT
        laser_radius = 12

        to_kill = []
        for m in list(self.missiles):
            cx, cy = m.rect.center
            t = ((cx - base_x) * ux + (cy - base_y) * uy)
            if t < 0 or t > max_dist:
                continue
            px = base_x + ux * t
            py = base_y + uy * t
            d = math.hypot(cx - px, cy - py)
            if d <= laser_radius:
                m.hp -= 5
                if m.hp <= 0:
                    to_kill.append(m)

        for m in to_kill:
            self.kill_missile_with_player_hit(m)

    def draw_laser_beam(self):
        """Draw the laser beam if active, with overheating effect."""
        if self.laser_timer <= 0:
            return
        beam = self.get_laser_beam()
        if not beam:
            return

        x1, y1, x2, y2 = beam

        # Overheat fraction: last 20% of the timer
        if self.laser_timer_max > 0:
            frac = float(self.laser_timer) / float(self.laser_timer_max)
        else:
            frac = 1.0

        overheating = frac < 0.2

        # Flicker when overheating: skip some frames
        if overheating:
            ticks = pygame.time.get_ticks()
            # On/off every 80 ms
            if (ticks // 80) % 2 == 0:
                return

        if overheating:
            # Hot orange/red beam
            outer_color = (255, 160, 80)
            inner_color = (255, 240, 220)
        else:
            # Normal cool blue beam
            outer_color = (80, 180, 255)
            inner_color = (200, 240, 255)

        # Outer glow
        pygame.draw.line(self.screen, outer_color, (x1, y1), (x2, y2), 8)
        # Core beam
        pygame.draw.line(self.screen, inner_color, (x1, y1), (x2, y2), 4)

    # ----- Main loop -----

    def run(self):
        while self.running:
            dt = self.clock.tick(FPS)
            self.handle_events()
            self.update(dt)
            self.draw()

        pygame.quit()
        sys.exit()

    # ----- Event handling -----

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            if event.type == pygame.KEYDOWN:
                # Backtick/tilde: toggle debug console
                if event.key == pygame.K_BACKQUOTE:
                    self.debug_console.toggle()
                    continue

                # While console is active, all keys go there
                if self.debug_console.active:
                    self.debug_console.handle_key(event, self)
                    continue

                # F1: toggle debug HUD
                if event.key == pygame.K_F1:
                    self.debug_show = not self.debug_show
                    continue

                # Normal game input
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                    continue

                # P: pause/unpause
                if event.key == pygame.K_p:
                    self.paused = not self.paused
                    continue

                if self.game_over:
                    if not self.meta_menu_open:
                        self.open_meta_menu()

                    if self.meta_menu_open:
                        # 1: Move speed
                        if event.key in (pygame.K_1, pygame.K_KP1):
                            if self.meta["move_speed_level"] < MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "move_speed",
                                    lambda: self.meta.__setitem__(
                                        "move_speed_level",
                                        self.meta["move_speed_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Move speed already max level"
                                self.upgrade_message_timer = 1500

                        # 2: Early warning
                        elif event.key in (pygame.K_2, pygame.K_KP2):
                            if self.meta["early_warning_level"] < MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "early_warning",
                                    lambda: self.meta.__setitem__(
                                        "early_warning_level",
                                        self.meta["early_warning_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Early warning already max level"
                                self.upgrade_message_timer = 1500

                        # 3: Reload speed
                        elif event.key in (pygame.K_3, pygame.K_KP3):
                            if self.meta["reload_level"] < MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "reload",
                                    lambda: self.meta.__setitem__(
                                        "reload_level",
                                        self.meta["reload_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Reload already max level"
                                self.upgrade_message_timer = 1500

                        # 4: Jammer
                        elif event.key in (pygame.K_4, pygame.K_KP4):
                            if self.meta["jammer_level"] < MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "jammer",
                                    lambda: self.meta.__setitem__(
                                        "jammer_level",
                                        self.meta["jammer_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Jammer already max level"
                                self.upgrade_message_timer = 1500

                        # 5: Bullet speed
                        elif event.key in (pygame.K_5, pygame.K_KP5):
                            if self.meta["bullet_speed_level"] < MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "bullet_speed",
                                    lambda: self.meta.__setitem__(
                                        "bullet_speed_level",
                                        self.meta["bullet_speed_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Bullet speed already max level"
                                self.upgrade_message_timer = 1500

                        # 6: Spread (capped at SPREAD_MAX_LEVEL)
                        elif event.key in (pygame.K_6, pygame.K_KP6):
                            if self.meta["spread_level"] < SPREAD_MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "spread",
                                    lambda: self.meta.__setitem__(
                                        "spread_level",
                                        self.meta["spread_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Spread already at useful cap"
                                self.upgrade_message_timer = 1500

                        # 7: Reinforce base
                        elif event.key in (pygame.K_7, pygame.K_KP7):
                            if self.meta["reinforce_level"] < MAX_LEVEL:
                                self.attempt_meta_purchase(
                                    "reinforce",
                                    lambda: self.meta.__setitem__(
                                        "reinforce_level",
                                        self.meta["reinforce_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Reinforce already max level"
                                self.upgrade_message_timer = 1500

                        # 8: Turrets
                        elif event.key in (pygame.K_8, pygame.K_KP8):
                            if self.meta["turret_level"] < MAX_TURRETS:
                                self.attempt_meta_purchase(
                                    "turret",
                                    lambda: self.meta.__setitem__(
                                        "turret_level",
                                        self.meta["turret_level"] + 1
                                    )
                                )
                            else:
                                self.upgrade_message = "Turrets already maxed"
                                self.upgrade_message_timer = 1500

                        # 9: Turret spread (unlocked at max turrets)
                        elif event.key in (pygame.K_9, pygame.K_KP9):
                            if self.meta["turret_level"] >= MAX_TURRETS:
                                if self.meta["turret_split_level"] < TURRET_SPLIT_MAX:
                                    self.attempt_meta_purchase(
                                        "turret_split",
                                        lambda: self.meta.__setitem__(
                                            "turret_split_level",
                                            self.meta["turret_split_level"] + 1
                                        )
                                    )
                                else:
                                    self.upgrade_message = "Turret spread already max level"
                                    self.upgrade_message_timer = 1500
                            else:
                                self.upgrade_message = "Need max turrets first for spread"
                                self.upgrade_message_timer = 1500

                        # 0: Turret auto-fire (only after some turret spread)
                        elif event.key in (pygame.K_0, pygame.K_KP0):
                            if self.meta["turret_level"] >= MAX_TURRETS and self.meta.get("turret_split_level", 0) > 0:
                                if self.meta.get("turret_auto_level", 0) == 0:
                                    self.attempt_meta_purchase(
                                        "turret_auto",
                                        lambda: self.meta.__setitem__(
                                            "turret_auto_level",
                                            1
                                        )
                                    )
                                else:
                                    self.upgrade_message = "Turret auto already unlocked"
                                    self.upgrade_message_timer = 1500
                            else:
                                self.upgrade_message = "Unlock turret spread first"
                                self.upgrade_message_timer = 1500

                        elif event.key == pygame.K_n:
                            self.reset_meta_progress()
                        elif event.key == pygame.K_r:
                            self.meta_menu_open = False
                            self.reset_game()
                    continue  # don't fall through when game_over

                # Alive: shooting with space
                if event.key == pygame.K_SPACE and not self.showing_wave_intro:
                    now = pygame.time.get_ticks()
                    if now - self.last_shot_time >= self.get_shot_delay():
                        target = pygame.mouse.get_pos()
                        self.player.shoot(
                            self.bullets, self.all_sprites,
                            target, self.bullet_speed, self.get_effective_spread()
                        )
                        for t in getattr(self, "extra_turrets", []):
                            t.shoot(
                                self.bullets, self.all_sprites,
                                target, self.bullet_speed,
                                getattr(self, "turret_spread_level", 0)
                            )
                        self.last_shot_time = now

            # Mouse shooting
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.debug_console.active:
                    continue  # ignore mouse while typing
                if self.game_over or self.showing_wave_intro:
                    continue
                now = pygame.time.get_ticks()
                if now - self.last_shot_time >= self.get_shot_delay():
                    target = event.pos
                    self.player.shoot(
                        self.bullets, self.all_sprites,
                        target, self.bullet_speed, self.get_effective_spread()
                    )
                    for t in getattr(self, "extra_turrets", []):
                        t.shoot(
                            self.bullets, self.all_sprites,
                            target, self.bullet_speed,
                            getattr(self, "turret_spread_level", 0)
                        )
                    self.last_shot_time = now

    # ----- Update -----

    def update(self, dt):
        # Effects
        self.shake.update(dt)
        self.flash.update(dt)

        self.update_stars(dt)

        # Timers
        if self.upgrade_message_timer > 0:
            self.upgrade_message_timer -= dt
            if self.upgrade_message_timer < 0:
                self.upgrade_message_timer = 0

        if self.base_hit_flash_timer > 0:
            self.base_hit_flash_timer -= dt
            if self.base_hit_flash_timer < 0:
                self.base_hit_flash_timer = 0

        if self.shield_flash_timer > 0:
            self.shield_flash_timer -= dt
            if self.shield_flash_timer < 0:
                self.shield_flash_timer = 0

        if self.slow_time_timer > 0:
            self.slow_time_timer -= dt
            if self.slow_time_timer <= 0:
                self.slow_time_timer = 0
                self.slow_factor = 1.0
            else:
                self.slow_factor = 0.4
        else:
            self.slow_factor = 1.0

        if self.score_mult_timer > 0:
            self.score_mult_timer -= dt
            if self.score_mult_timer <= 0:
                self.score_mult_timer = 0
                self.score_multiplier = 1.0

        if self.machinegun_timer > 0:
            self.machinegun_timer -= dt
            if self.machinegun_timer <= 0:
                self.machinegun_timer = 0

        if self.laser_timer > 0:
            self.laser_timer -= dt
            if self.laser_timer <= 0:
                self.laser_timer = 0

        if self.burst_timer > 0:
            self.burst_timer -= dt
            if self.burst_timer <= 0:
                self.burst_timer = 0

        if self.homing_timer > 0:
            self.homing_timer -= dt
            if self.homing_timer <= 0:
                self.homing_timer = 0

        # Pause handling
        if self.paused and not self.game_over:
            return

        # Update smoke trails lifetimes
        new_trails = []
        for t in self.smoke_trails:
            t["life"] -= dt
            if t["life"] > 0:
                new_trails.append(t)
        self.smoke_trails = new_trails

        if self.game_over:
            return

        keys = pygame.key.get_pressed()

        if self.showing_wave_intro:
            self.wave_intro_timer += dt
            if self.wave_intro_timer > 1500:
                self.showing_wave_intro = False

        # Apply slow-factor to missiles
        for m in self.missiles:
            m.speed_factor = self.slow_factor

        # Early-warning scheduled spawns
        if self.incoming_warnings:
            now = pygame.time.get_ticks()
            ready = [w for w in self.incoming_warnings if now >= w["time"]]
            self.incoming_warnings = [w for w in self.incoming_warnings if now < w["time"]]
            for w in ready:
                missile = self.create_missile_instance(w["missile_cls"], w["x"], w["theme"])
                self.missiles.add(missile)
                self.all_sprites.add(missile)

        # Update sprites
        self.all_sprites.update(keys, self.player.rect.centerx)

        # Homing bullets (if powerup active)
        self.update_homing_bullets(dt)

        # Automated turret firing
        if self.turret_auto and getattr(self, "extra_turrets", None) and self.missiles:
            self.turret_auto_timer += dt
            fire_delay = 80  # ms between bursts for auto-turrets
            while self.turret_auto_timer >= fire_delay:
                self.turret_auto_timer -= fire_delay
                self.auto_fire_turrets()

        # Spawn smoke trails behind damage-dealing missiles
        for m in self.missiles:
            if getattr(m, "damage", 0) <= 0 and not isinstance(m, ClusterMissile):
                continue
            if random.random() < 0.4:
                trail_color, _ = self.get_missile_fx_colors(m)
                radius = 3 + min(3, getattr(m, "damage", 5) // 30)
                self.smoke_trails.append({
                    "x": m.rect.centerx,
                    "y": m.rect.top + 4,
                    "life": 400,
                    "color": trail_color,
                    "radius": radius,
                })

        # Player pickups
        hits_pickups = pygame.sprite.spritecollide(self.player, self.pickups, dokill=True)
        for p in hits_pickups:
            msg = apply_powerup(self, p.kind)
            if msg:
                self.upgrade_message = f"Powerup: {msg}"
                self.upgrade_message_timer = 2000

        # Spawn missiles
        if not self.showing_wave_intro:
            self.spawn_timer += dt
            if (self.spawn_timer > self.spawn_delay and
                    self.missiles_spawned_this_wave < self.missiles_per_wave):
                self.spawn_missile()
                self.spawn_timer = 0

        # Cluster mid-air burst
        for missile in list(self.missiles):
            if isinstance(missile, ClusterMissile) and not missile.exploded:
                if missile.rect.top > HEIGHT // 3:
                    missile.exploded = True
                    self.spawn_cluster_shower(missile)
                    missile.kill()

        # Bullet vs missiles
        hits = pygame.sprite.groupcollide(self.missiles, self.bullets, False, True)
        for missile, bullets in hits.items():
            total_damage = sum(getattr(b, "damage", 1) for b in bullets)
            if hasattr(missile, "hp"):
                missile.hp -= total_damage
            if getattr(missile, "hp", 0) <= 0:
                self.kill_missile_with_player_hit(missile)

        # Laser beam damage
        self.apply_laser_damage(dt)

        # Missiles hitting ground
        for missile in list(self.missiles):
            if missile.rect.top > HEIGHT:
                # Offscreen sideways -> no impact
                if missile.rect.right < 0 or missile.rect.left > WIDTH:
                    missile.kill()
                    continue

                missile.kill()
                dmg = getattr(missile, "damage", 50)
                power = max(10, dmg)

                # Screen shake & flash even in god mode
                impact_strength = max(0.5, min(4.0, power / 50.0))
                self.shake.add_shake(impact_strength * 3.0, duration_ms=200 + int(power * 1.2))

                if dmg > 0 and not self.debug_god_mode:
                    if self.shield_hits > 0:
                        self.shield_hits -= 1
                        self.shield_flash_timer = 200
                        self.flash.shield_flash()
                    else:
                        self.base_hp -= dmg
                        self.base_hit_flash_timer = 200
                        self.flash.hit_red(power=power / 50.0)

                explosion_center = (missile.rect.centerx, HEIGHT - 5)
                _, expl_color = self.get_missile_fx_colors(missile)
                explosion = Explosion(
                    explosion_center,
                    size_scale=1.2 + power / 80.0,
                    base_color=expl_color,
                )
                self.all_sprites.add(explosion)

                if self.base_hp <= 0 and not self.game_over:
                    self.game_over = True
                    self.increase_difficulty()
                    self.open_meta_menu()

        # Wave complete
        if (self.missiles_spawned_this_wave >= self.missiles_per_wave and
                len(self.missiles) == 0 and not self.incoming_warnings):
            self.next_wave()

    # ----- Drawing helpers -----

    def draw_text(self, text, x, y, color=WHITE, center=False):
        surf = self.font.render(text, True, color)
        rect = surf.get_rect()
        if center:
            rect.center = (x, y)
        else:
            rect.topleft = (x, y)
        self.screen.blit(surf, rect)

    def get_missile_fx_colors(self, missile):
        trail = (200, 200, 200)
        expl = (255, 230, 150)

        if isinstance(missile, FastMissile):
            trail = (180, 220, 255)
            expl = (180, 220, 255)
        elif isinstance(missile, HeavyMissile):
            trail = (255, 180, 120)
            expl = (255, 140, 70)
        elif isinstance(missile, ZigZagMissile):
            trail = (220, 170, 255)
            expl = (210, 130, 255)
        elif isinstance(missile, SidewinderMissile):
            trail = (255, 210, 140)
            expl = (255, 190, 120)
        elif isinstance(missile, SplitterMissile):
            trail = (255, 160, 160)
            expl = (255, 120, 120)
        elif isinstance(missile, FragmentMissile):
            trail = (255, 200, 150)
            expl = (255, 160, 90)
        elif isinstance(missile, ClusterMissile):
            trail = (200, 160, 255)
            expl = (190, 130, 255)
        elif isinstance(missile, StealthMissile):
            trail = (180, 220, 255)
            expl = (190, 230, 255)
        elif isinstance(missile, HomingMissile):
            trail = (190, 200, 220)
            expl = (210, 220, 240)
        elif isinstance(missile, (UpgradeMissileEasy, UpgradeMissileHard)):
            trail = (255, 235, 170)
            expl = (255, 235, 190)

        return trail, expl

    def draw_hud(self):
        self.draw_text(f"Score: {self.score}", 10, 10)
        self.draw_text(f"Wave: {self.wave}", 10, 35)
        self.draw_text(f"Base HP: {self.base_hp}/{self.max_hp}", 10, 60)

        # HP bar
        bar_x = 10
        bar_y = 80
        bar_w = 200
        bar_h = 14
        ratio = max(0, self.base_hp) / self.max_hp if self.max_hp > 0 else 0
        pygame.draw.rect(self.screen, GRAY, (bar_x, bar_y, bar_w, bar_h), 1)
        inner_w = int((bar_w - 2) * ratio)
        if inner_w > 0:
            if ratio > 0.5:
                inner_color = (80, 220, 80)
            elif ratio > 0.2:
                inner_color = (220, 180, 40)
            else:
                inner_color = (220, 60, 60)
            pygame.draw.rect(self.screen, inner_color, (bar_x + 1, bar_y + 1, inner_w, bar_h - 2))

        self.draw_text(f"Run pts: {self.run_points}", 10, 105)
        self.draw_text(f"Bank: {self.meta['meta_points']}", 10, 130, color=YELLOW)

        # Status buffs
        status_y = 155
        if self.shield_hits > 0:
            self.draw_text(f"Shield: {self.shield_hits}", 10, status_y, color=(120, 200, 255))
            status_y += 25
        if self.slow_time_timer > 0:
            self.draw_text("Slow time", 10, status_y, color=(180, 160, 255))
            status_y += 25
        if self.score_multiplier > 1.0:
            self.draw_text(f"Score x{self.score_multiplier:.1f}", 10, status_y, color=(255, 230, 150))
            status_y += 25
        if self.machinegun_timer > 0:
            self.draw_text("Machine Gun!", 10, status_y, color=(255, 150, 150))
            status_y += 25
        if self.laser_timer > 0:
            self.draw_text("Laser", 10, status_y, color=(200, 240, 255))
            status_y += 25
        if self.burst_timer > 0:
            self.draw_text("Burst", 10, status_y, color=(255, 210, 150))
            status_y += 25
        if self.homing_timer > 0:
            self.draw_text("Homing", 10, status_y, color=(200, 255, 200))
            status_y += 25

        # Right-side run upgrade panel
        panel_x = WIDTH - 230
        panel_y = 10
        panel_w = 220
        panel_h = 110

        panel_rect = pygame.Rect(panel_x - 10, panel_y - 5, panel_w, panel_h)
        panel_surface = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
        panel_surface.fill((0, 0, 0, 140))
        self.screen.blit(panel_surface, panel_rect.topleft)
        pygame.draw.rect(self.screen, GRAY, panel_rect, 1)

        self.draw_text("Run Upgrades", panel_x, panel_y, color=YELLOW)
        self.draw_text(f"Reload:      +{self.run_reload_level}", panel_x, panel_y + 25)
        self.draw_text(f"Bullet speed:+{self.run_bullet_speed_level}", panel_x, panel_y + 50)
        self.draw_text(f"Spread:      +{self.run_spread_level}", panel_x, panel_y + 75)

        if self.upgrade_message_timer > 0 and self.upgrade_message:
            self.draw_text(self.upgrade_message, WIDTH // 2, 25, color=YELLOW, center=True)

        if self.paused and not self.game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 120))
            self.screen.blit(overlay, (0, 0))
            self.draw_text("PAUSED", WIDTH // 2, HEIGHT // 2, color=WHITE, center=True)

    def draw_death_info(self):
        self.draw_text("You died!", WIDTH // 2, HEIGHT // 2 - 70, (200, 60, 60), center=True)
        self.draw_text(f"Score: {self.score}", WIDTH // 2, HEIGHT // 2 - 40, color=WHITE, center=True)
        self.draw_text(f"Run gave: {self.run_points} points", WIDTH // 2, HEIGHT // 2 - 10, color=WHITE, center=True)

    def _level_label(self, current, cap):
        return "MAX" if current >= cap else str(current)

    def draw_meta_menu(self):
        lv = self.meta
        y0 = HEIGHT // 2 + 10

        self.draw_text(f"Bank: {lv['meta_points']} points", WIDTH // 2, y0, color=YELLOW, center=True)
        self.draw_text(f"Difficulty: {lv['difficulty_level']}", WIDTH // 2, y0 + 25, color=GRAY, center=True)

        y_start = y0 + 55
        line_height = 24

        rows = [
            (1, f"Move speed (lvl {self._level_label(lv['move_speed_level'], MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['move_speed']} pts]"),
            (2, f"Early warning (lvl {self._level_label(lv['early_warning_level'], MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['early_warning']} pts]"),
            (3, f"Reload speed (lvl {self._level_label(lv['reload_level'], MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['reload']} pts]"),
            (4, f"Jammer (lvl {self._level_label(lv['jammer_level'], MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['jammer']} pts]"),
            (5, f"Bullet speed (lvl {self._level_label(lv['bullet_speed_level'], MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['bullet_speed']} pts]"),
            (6, f"Spread (lvl {self._level_label(lv['spread_level'], SPREAD_MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['spread']} pts]"),
            (7, f"Reinforce base (lvl {self._level_label(lv['reinforce_level'], MAX_LEVEL)})",
             f"[{UPGRADE_COSTS['reinforce']} pts]"),
            (8, f"Turrets (lvl {self._level_label(lv['turret_level'], MAX_TURRETS)})",
             f"[{UPGRADE_COSTS['turret']} pts]"),
        ]

        if lv["turret_level"] >= MAX_TURRETS:
            rows.append(
                (9, f"Turret spread (lvl {self._level_label(lv.get('turret_split_level', 0), TURRET_SPLIT_MAX)})",
                 f"[{UPGRADE_COSTS['turret_split']} pts]")
            )

            # NEW: turret auto-fire row appears once spread is unlocked
            if lv.get("turret_split_level", 0) > 0:
                auto_label = "ON" if lv.get("turret_auto_level", 0) > 0 else "OFF"
                rows.append(
                    (0, f"Turret auto-fire ({auto_label})",
                     f"[{UPGRADE_COSTS['turret_auto']} pts]")
                )

        col_num_x = WIDTH // 2 - 260
        col_desc_x = WIDTH // 2 - 220
        col_cost_x = WIDTH // 2 + 190

        for idx, (num, desc, cost) in enumerate(rows):
            y = y_start + idx * line_height
            self.draw_text(f"{num})", col_num_x, y, color=WHITE)
            self.draw_text(desc,      col_desc_x, y, color=WHITE)
            self.draw_text(cost,      col_cost_x, y, color=WHITE)

        self.draw_text(
            "Press 0–9 to buy, R to start a new run, N to wipe ALL progress",
            WIDTH // 2,
            y_start + len(rows) * line_height + 20,
            color=WHITE,
            center=True,
        )

    def draw_debug(self):
        x = 10
        y = 260
        line = 18

        diff = self.meta.get("difficulty_level", 0)

        self.draw_text("[DEBUG]", x, y, color=YELLOW); y += line
        self.draw_text(f"Difficulty level: {diff}", x, y, color=GRAY); y += line
        self.draw_text(f"Missile speed: {self.missile_speed:.2f}", x, y, color=GRAY); y += line
        self.draw_text(f"Base missiles/wave: {self.missiles_per_wave_base}", x, y, color=GRAY); y += line
        self.draw_text(f"Current wave missiles: {self.missiles_per_wave}", x, y, color=GRAY); y += line
        self.draw_text(f"Spawned this wave: {self.missiles_spawned_this_wave}", x, y, color=GRAY); y += line
        self.draw_text(f"Alive missiles: {len(self.missiles)}", x, y, color=GRAY); y += line
        self.draw_text(f"Shield hits: {self.shield_hits}", x, y, color=GRAY); y += line
        self.draw_text(f"Slow factor: {self.slow_factor:.2f}", x, y, color=GRAY); y += line
        self.draw_text(f"Score mult: x{self.score_multiplier:.1f}", x, y, color=GRAY); y += line
        self.draw_text(f"Extra turrets: {len(getattr(self, 'extra_turrets', []))}", x, y, color=GRAY); y += line
        self.draw_text(f"God mode: {'ON' if self.debug_god_mode else 'OFF'}", x, y, color=GRAY); y += line

    def get_laser_beam(self):
        """
        Return (x1, y1, x2, y2) for the laser beam segment, clipped to the screen.
        Returns None if laser is not active or direction is degenerate.
        """
        if self.laser_timer <= 0:
            return None

        base_x = self.player.rect.centerx
        base_y = self.player.rect.top

        mx, my = pygame.mouse.get_pos()
        # Do not aim below the turret
        if my > base_y - 10:
            my = base_y - 10

        dx = mx - base_x
        dy = my - base_y
        dist = math.hypot(dx, dy)
        if dist == 0:
            return None

        ux = dx / dist
        uy = dy / dist

        # Find intersection with screen bounds in the forward direction
        t_candidates = []

        if ux != 0:
            t_left = (0 - base_x) / ux
            t_right = (WIDTH - base_x) / ux
            if t_left > 0:
                t_candidates.append(t_left)
            if t_right > 0:
                t_candidates.append(t_right)

        if uy != 0:
            t_top = (0 - base_y) / uy
            t_bottom = (HEIGHT - base_y) / uy
            if t_top > 0:
                t_candidates.append(t_top)
            if t_bottom > 0:
                t_candidates.append(t_bottom)

        if not t_candidates:
            length = max(WIDTH, HEIGHT) * 1.5
        else:
            length = min(t_candidates)

        end_x = base_x + ux * length
        end_y = base_y + uy * length

        return (base_x, base_y, end_x, end_y)

    def apply_laser_damage(self, dt):
        """
        Continuously damage missiles intersecting the laser beam.
        dt is in milliseconds.
        """
        if self.laser_timer <= 0 or not self.missiles:
            return

        beam = self.get_laser_beam()
        if not beam:
            return

        x1, y1, x2, y2 = beam
        vx = x2 - x1
        vy = y2 - y1
        seg_len2 = vx * vx + vy * vy
        if seg_len2 <= 0:
            return

        # Beam thickness and damage per second
        radius = 12
        laser_dps = 250.0
        damage = laser_dps * (dt / 1000.0)

        for m in list(self.missiles):
            cx, cy = m.rect.center

            # Project missile center onto beam segment
            t = ((cx - x1) * vx + (cy - y1) * vy) / seg_len2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0

            closest_x = x1 + t * vx
            closest_y = y1 + t * vy

            dx = cx - closest_x
            dy = cy - closest_y
            if dx * dx + dy * dy <= radius * radius:
                if hasattr(m, "hp"):
                    m.hp -= damage
                if getattr(m, "hp", 0) <= 0:
                    self.kill_missile_with_player_hit(m)

    def draw_turret_barrel(self):
        base_x = self.player.rect.centerx
        base_y = self.player.rect.top

        mx, my = pygame.mouse.get_pos()
        my = min(my, base_y - 10)

        dx = mx - base_x
        dy = my - base_y
        dist = math.hypot(dx, dy)
        if dist == 0:
            return
        length = 35
        ux = dx / dist
        uy = dy / dist
        end_x = base_x + ux * length
        end_y = base_y + uy * length

        pygame.draw.line(self.screen, GREEN, (base_x, base_y), (end_x, end_y), 4)

    def draw_warning_lines(self):
        """
        Draw early-warning impact lines near the ground, color-coded by danger.
        """
        for m in self.missiles:
            dmg = getattr(m, "damage", 0)
            if dmg <= 0:
                continue

            if m.rect.bottom >= HEIGHT - self.warning_distance:
                x = m.rect.centerx
                distance_to_ground = HEIGHT - m.rect.bottom
                if self.warning_distance <= 0:
                    ratio = 0
                else:
                    ratio = max(0.0, min(1.0, distance_to_ground / self.warning_distance))

                if ratio > 0.66:
                    color = (255, 255, 120)
                elif ratio > 0.33:
                    color = (255, 180, 80)
                else:
                    color = (255, 80, 80)

                pygame.draw.line(
                    self.screen,
                    color,
                    (x, HEIGHT - 5),
                    (x, HEIGHT - 25),
                    1
                )

    def draw_early_warning_icons(self):
        """
        Type-based icons:
          - Level >= 3: small markers above missiles
          - Level >= 5: glowing arrows at top of screen for scheduled missiles
        """
        el = self.meta.get("early_warning_level", 0)
        if el <= 0:
            return

        color_map = {
            "basic":     (255, 255, 160),
            "fast":      (180, 220, 255),
            "heavy":     (255, 180, 120),
            "zigzag":    (220, 170, 255),
            "sidewinder": (255, 210, 140),
            "splitter":  (255, 160, 160),
            "fragment":  (255, 200, 150),
            "cluster":   (200, 160, 255),
            "stealth":   (190, 230, 255),
            "homing":    (210, 220, 240),
            "upgrade":   (255, 235, 180),
        }

        # Icons above active missiles (level >= 3)
        if el >= 3:
            for m in self.missiles:
                dmg = getattr(m, "damage", 0)
                if dmg <= 0:
                    continue
                kind = self.classify_missile_kind(m)
                col = color_map.get(kind, (230, 230, 230))
                x = m.rect.centerx
                y = m.rect.top - 8
                if y < 5:
                    continue
                pygame.draw.line(self.screen, col, (x, y), (x, y + 6), 2)
                pygame.draw.circle(self.screen, col, (x, y), 3)

        # Top-of-screen lane markers for scheduled missiles (level >= 5)
        if el >= 5 and self.incoming_warnings:
            for w in self.incoming_warnings:
                x = w["x"]
                kind = w["kind"]
                col = color_map.get(kind, (230, 230, 230))

                # soft glow
                surf = pygame.Surface((28, 24), pygame.SRCALPHA)
                pygame.draw.ellipse(surf, (*col, 60), (2, 0, 24, 18))
                self.screen.blit(surf, (x - 14, 4))

                # vertical marker + arrow tip
                pygame.draw.line(self.screen, col, (x, 8), (x, 20), 2)
                pygame.draw.polygon(
                    self.screen,
                    col,
                    [(x, 22), (x - 5, 18), (x + 5, 18)],
                    0
                )

    def draw_smoke_trails(self):
        for t in self.smoke_trails:
            life_ratio = max(0.0, min(1.0, t["life"] / 400.0))
            alpha = int(170 * life_ratio)
            r = t.get("radius", 3)
            color = t.get("color", (180, 180, 180))

            surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*color, alpha), (r, r), r)
            self.screen.blit(surf, (t["x"] - r, t["y"] - r))

            if r > 2:
                glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
                pygame.draw.circle(glow, (*color, int(alpha * 0.4)), (2 * r, 2 * r), 2 * r)
                self.screen.blit(glow, (t["x"] - 2 * r, t["y"] - 2 * r))

    def draw_ground_and_skyline(self):
        hp_ratio = max(0.0, min(1.0, self.base_hp / self.max_hp)) if self.max_hp > 0 else 1.0

        if self.base_hit_flash_timer > 0:
            ground_color = (120, 40, 40)
        elif self.shield_flash_timer > 0 or self.shield_hits > 0:
            ground_color = (20, 60, 110)
        else:
            base_col = (28, 28, 34)
            damage_tint = int((1.0 - hp_ratio) * 80)
            ground_color = (
                min(255, base_col[0] + damage_tint),
                max(0,  base_col[1] - damage_tint // 3),
                max(0,  base_col[2] - damage_tint // 3),
            )

        pygame.draw.rect(self.screen, ground_color, (0, HEIGHT - 18, WIDTH, 18))

        for b in self.skyline:
            pygame.draw.rect(self.screen, (15, 15, 25), b)

        for wx, wy, ww, wh, color in getattr(self, "window_lights", []):
            pygame.draw.rect(self.screen, color, (wx, wy, ww, wh))

        if hp_ratio < 0.7:
            for x, y in self.fire_spots:
                base_h = 8 + int((1.0 - hp_ratio) * 12)
                jitter = random.randint(-2, 2)
                top_y = y - base_h + jitter

                base_rect = pygame.Rect(x - 3, y - 4, 6, 6)
                pygame.draw.rect(self.screen, (200, 100, 40), base_rect, border_radius=3)

                mid_radius = 4
                pygame.draw.circle(self.screen, (255, 150, 60),
                                   (x, y - 6), mid_radius)

                top_radius = 3
                pygame.draw.circle(self.screen, (255, 220, 120),
                                   (x, top_y), top_radius)

        if hp_ratio < 0.4:
            for cx, cy, r in self.craters:
                glow_r = r + 4
                surf = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
                pygame.draw.circle(surf, (255, 120, 60, 120), (glow_r, glow_r), glow_r)
                pygame.draw.circle(surf, (220, 80, 40, 220), (glow_r, glow_r), r)
                self.screen.blit(surf, (cx - glow_r, cy - glow_r // 2))

        pygame.draw.line(self.screen, GRAY, (0, HEIGHT - 5), (WIDTH, HEIGHT - 5), 2)

    def draw(self):
        # Base background
        self.screen.blit(self.bg_surface, (0, 0))
        self.draw_stars()
        self.draw_ground_and_skyline()
        self.draw_smoke_trails()

        # Boss tint
        if not self.game_over and self.wave % 5 == 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            hp_ratio = max(0.0, min(1.0, self.base_hp / self.max_hp)) if self.max_hp > 0 else 1.0
            base_alpha = 60
            extra = int((1.0 - hp_ratio) * 80)
            alpha = min(200, base_alpha + extra)
            overlay.fill((100, 0, 100, alpha))
            self.screen.blit(overlay, (0, 0))

        self.all_sprites.draw(self.screen)
        self.draw_warning_lines()
        self.draw_early_warning_icons()
        self.draw_turret_barrel()
        self.draw_laser_beam()
        self.draw_hud()

        if self.game_over:
            if self.meta_menu_open:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 180))
                self.screen.blit(overlay, (0, 0))

            self.draw_death_info()
            if self.meta_menu_open:
                self.draw_meta_menu()
        elif self.showing_wave_intro:
            if self.wave % 5 == 0:
                self.draw_text(f"BOSS WAVE {self.wave}", WIDTH // 2, HEIGHT // 2 - 10,
                               (255, 100, 100), center=True)
            else:
                self.draw_text(f"Wave {self.wave}", WIDTH // 2, HEIGHT // 2 - 10,
                               YELLOW, center=True)
            self.draw_text("Get ready!", WIDTH // 2, HEIGHT // 2 + 20, WHITE, center=True)

        if self.debug_show:
            self.draw_debug()

        # Debug console bar
        self.debug_console.draw(self.screen)

        # Full-screen flash overlays
        self.flash.draw(self.screen)

        # Screen shake: re-blit the whole frame with an offset
        ox, oy = self.shake.get_offset()
        if ox != 0 or oy != 0:
            temp = self.screen.copy()
            self.screen.fill((0, 0, 0))
            self.screen.blit(temp, (ox, oy))

        pygame.display.flip()


if __name__ == "__main__":
    game = Game()
    game.run()
