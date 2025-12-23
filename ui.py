# ui.py
"""
UIManager centralizes all drawing related to:
- HUD
- Death screen
- Meta upgrade menu
- Wave intro splash
- Text utilities
"""

import pygame
from config import WIDTH, HEIGHT, MAX_LEVEL, SPREAD_MAX_LEVEL, MAX_TURRETS


# ---------------------------------------------------------
# UI Manager
# ---------------------------------------------------------

class UIManager:
    def __init__(self, font_main, font_big, font_small):
        self.font_main = font_main
        self.font_big = font_big
        self.font_small = font_small

    # ---------------------------
    # Basic utilities
    # ---------------------------

    def draw_text(self, surface, text, x, y, color=(255, 255, 255), center=False):
        surf = self.font_main.render(text, True, color)
        rect = surf.get_rect()
        if center:
            rect.center = (x, y)
        else:
            rect.topleft = (x, y)
        surface.blit(surf, rect)

    def draw_centered_big(self, surface, text, x, y, color=(255, 255, 255)):
        surf = self.font_big.render(text, True, color)
        rect = surf.get_rect(center=(x, y))
        surface.blit(surf, rect)

    def draw_centered_small(self, surface, text, x, y, color=(255, 255, 255)):
        surf = self.font_small.render(text, True, color)
        rect = surf.get_rect(center=(x, y))
        surface.blit(surf, rect)

    # ---------------------------
    # HUD
    # ---------------------------

    def draw_hud(self, surface, game):
        """
        Displays score, wave, HP bar, run-only upgrades,
        and the temporary upgrade pickup notification.
        """

        # Score, wave, HP
        self.draw_text(surface, f"Score: {game.score}", 10, 10)
        self.draw_text(surface, f"Wave: {game.wave}", 10, 35)
        self.draw_text(surface, f"Base HP: {game.base_hp}/{game.max_hp}", 10, 60)

        # HP bar
        bar_x, bar_y = 10, 80
        bar_w, bar_h = 200, 14
        ratio = max(0, game.base_hp) / max(1, game.max_hp)

        pygame.draw.rect(surface, (80, 80, 80), (bar_x, bar_y, bar_w, bar_h), 1)
        if ratio > 0:
            inner = int((bar_w - 2) * ratio)
            if ratio > 0.5:
                col = (80, 220, 80)
            elif ratio > 0.2:
                col = (220, 180, 40)
            else:
                col = (220, 60, 60)
            pygame.draw.rect(surface, col, (bar_x + 1, bar_y + 1, inner, bar_h - 2))

        # Run points
        self.draw_text(surface, f"Run pts: {game.run_points}", 10, 105)
        self.draw_text(surface, f"Bank: {game.meta['meta_points']}", 10, 130, color=(230, 230, 60))

        # Status effects
        sy = 155
        if game.shield_hits > 0:
            self.draw_text(surface, f"Shield: {game.shield_hits}", 10, sy, color=(120, 200, 255))
            sy += 25
        if game.slow_time_timer > 0:
            self.draw_text(surface, "Slow time", 10, sy, color=(180, 160, 255))
            sy += 25
        if game.score_multiplier > 1.0:
            self.draw_text(surface, f"Score x{game.score_multiplier:.1f}", 10, sy, color=(255, 230, 150))
            sy += 25
        if game.machinegun_timer > 0:
            self.draw_text(surface, "Machine Gun!", 10, sy, color=(255, 150, 150))
            sy += 25

        # Right-side panel: run upgrades
        panel_x = WIDTH - 230
        panel_y = 10
        panel_w = 220
        panel_h = 110

        panel_rect = pygame.Rect(panel_x - 10, panel_y - 5, panel_w, panel_h)
        panel_surf = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
        panel_surf.fill((0, 0, 0, 140))
        surface.blit(panel_surf, panel_rect.topleft)
        pygame.draw.rect(surface, (80, 80, 80), panel_rect, 1)

        self.draw_text(surface, "Run Upgrades", panel_x, panel_y, color=(230, 230, 60))
        self.draw_text(surface, f"Reload:      +{game.run_reload_level}",      panel_x, panel_y + 25)
        self.draw_text(surface, f"Bullet speed:+{game.run_bullet_speed_level}", panel_x, panel_y + 50)
        self.draw_text(surface, f"Spread:      +{game.run_spread_level}",       panel_x, panel_y + 75)

        # Temporary pickup notification
        if game.upgrade_message_timer > 0 and game.upgrade_message:
            self.draw_centered_small(surface, game.upgrade_message, WIDTH // 2, 25, color=(230, 230, 60))

    # ---------------------------
    # Death screen
    # ---------------------------

    def draw_death_screen(self, surface, game):
        """Shown when game is over but upgrade panel not yet open."""
        self.draw_centered_big(surface, "You died!", WIDTH // 2, HEIGHT // 2 - 70, color=(200, 60, 60))
        self.draw_centered_small(surface, f"Score: {game.score}", WIDTH // 2, HEIGHT // 2 - 40)
        self.draw_centered_small(surface, f"Run gave: {game.run_points} points", WIDTH // 2, HEIGHT // 2 - 10)

    # ---------------------------
    # Meta upgrade menu
    # ---------------------------

    def _level_label(self, current, cap):
        return "MAX" if current >= cap else str(current)

    def draw_meta_menu(self, surface, game):
        lv = game.meta

        y0 = HEIGHT // 2 + 10
        self.draw_centered_small(surface, f"Bank: {lv['meta_points']} points",
                                 WIDTH // 2, y0, color=(230, 230, 60))
        self.draw_centered_small(surface, f"Difficulty: {lv['difficulty_level']}",
                                 WIDTH // 2, y0 + 25, color=(180, 180, 180))

        rows = [
            (1, f"Move speed (lvl {self._level_label(lv['move_speed_level'], MAX_LEVEL)})",       "[10 pts]"),
            (2, f"Early warning (lvl {self._level_label(lv['early_warning_level'], MAX_LEVEL)})", "[10 pts]"),
            (3, f"Reload speed (lvl {self._level_label(lv['reload_level'], MAX_LEVEL)})",         "[20 pts]"),
            (4, f"Jammer (lvl {self._level_label(lv['jammer_level'], MAX_LEVEL)})",               "[20 pts]"),
            (5, f"Bullet speed (lvl {self._level_label(lv['bullet_speed_level'], MAX_LEVEL)})",   "[25 pts]"),
            (6, f"Spread (lvl {self._level_label(lv['spread_level'], SPREAD_MAX_LEVEL)})",        "[50 pts]"),
            (7, f"Reinforce base (lvl {self._level_label(lv['reinforce_level'], MAX_LEVEL)})",    "[150 pts]"),
            (8, f"Turrets (lvl {self._level_label(lv['turret_level'], MAX_TURRETS)})",            "[100 pts]"),
            # NOTE: turret split unlock appears only when turret_level == MAX_TURRETS
        ]

        # If turret split is unlocked
        if lv["turret_level"] >= MAX_TURRETS:
            rows.append(
                (9, f"Turret Spead (lvl {self._level_label(lv.get('turret_split_level', 0), 3)})",
                 "[200 pts]")
            )

        y_start = y0 + 55
        lh = 24

        col_num_x = WIDTH // 2 - 260
        col_desc_x = WIDTH // 2 - 220
        col_cost_x = WIDTH // 2 + 190

        for i, (num, desc, cost) in enumerate(rows):
            y = y_start + i * lh
            self.draw_text(surface, f"{num})", col_num_x, y)
            self.draw_text(surface, desc,  col_desc_x, y)
            self.draw_text(surface, cost,  col_cost_x, y)

        self.draw_centered_small(
            surface,
            "Press 1–9 to buy, R to start a new run, N to wipe ALL progress",
            WIDTH // 2,
            y_start + len(rows) * lh + 20,
            color=(255, 255, 255),
        )

    # ---------------------------
    # Wave intro splash
    # ---------------------------

    def draw_wave_intro(self, surface, game):
        if game.wave % 5 == 0:
            self.draw_centered_big(surface, f"BOSS WAVE {game.wave}",
                                   WIDTH // 2, HEIGHT // 2 - 10,
                                   color=(255, 100, 100))
        else:
            self.draw_centered_big(surface, f"Wave {game.wave}",
                                   WIDTH // 2, HEIGHT // 2 - 10,
                                   color=(230, 230, 60))

        self.draw_centered_small(surface, "Get ready!",
                                 WIDTH // 2, HEIGHT // 2 + 25)
