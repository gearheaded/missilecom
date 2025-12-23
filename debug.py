# debug.py
# -*- coding: utf-8 -*-
"""
=====================================================================
 IN-GAME DEVELOPER CONSOLE (BOTTOM TERMINAL)
 Activation key: tilde/backtick `

-------------------------
 AVAILABLE COMMANDS
-------------------------

 General:
    help                - show available commands
    clear               - clear console output
    history             - print recent commands

 Cheats:
    god on/off          - toggle god mode (base takes no damage)
    money <amount>      - set meta bank to <amount>
    give money <amount> - add to meta bank
    hp <value>          - set base HP (clamped to [0, max])

 Difficulty:
    diff +<n> / diff -<n>  - adjust persistent difficulty
    difficulty <n>         - set difficulty directly

 Spawning missiles:
    spawn <type>
        basic, fast, heavy, zigzag, sidewinder,
        splitter, cluster, stealth, homing,
        upgrade_easy, upgrade_hard

 Meta upgrades:
    set meta <key> <value>
    add meta <key> <amount>

 Run upgrades:
    spread <value>
    reload <value>
    bullet_speed <value>

 Waves:
    wave <n>              - jump to wave n
    nextwave              - force next wave start

 Misc:
    killall               - destroy all missiles
    print meta            - show current meta state
    print game            - show wave, hp, difficulty, etc.

=====================================================================
"""

import pygame
from config import WIDTH, HEIGHT

from missiles import (
    Missile, FastMissile, HeavyMissile, ZigZagMissile,
    SidewinderMissile, SplitterMissile, ClusterMissile,
    StealthMissile, HomingMissile,
    UpgradeMissileEasy, UpgradeMissileHard,
)


class DebugConsole:
    def __init__(self, font):
        self.font = font
        self.active = False
        self.buffer = ""
        self.history = []
        self.output_lines = []
        self.max_history = 32
        self.max_output = 12

    # -----------------------------
    # State control
    # -----------------------------
    def toggle(self):
        self.active = not self.active
        if self.active:
            self.print_line("Console opened. Type 'help' for commands.")

    # -----------------------------
    # Output helpers
    # -----------------------------
    def print_line(self, text):
        self.output_lines.append(text)
        if len(self.output_lines) > self.max_output:
            self.output_lines.pop(0)

    # -----------------------------
    # Event handling
    # -----------------------------
    def handle_key(self, event, game):
        if event.key == pygame.K_ESCAPE:
            self.active = False
            return

        if event.key == pygame.K_BACKSPACE:
            self.buffer = self.buffer[:-1]
            return

        if event.key == pygame.K_RETURN:
            cmd = self.buffer.strip()
            if cmd:
                self.history.append(cmd)
                if len(self.history) > self.max_history:
                    self.history.pop(0)
                self.print_line("> " + cmd)
                self.execute_command(cmd, game)
            self.buffer = ""
            return

        ch = event.unicode
        if ch and ch.isprintable():
            self.buffer += ch

    # -----------------------------
    # Command execution
    # -----------------------------
    def execute_command(self, cmd, game):
        parts = cmd.split()
        if not parts:
            return

        op = parts[0].lower()

        # ---- General ----
        if op == "help":
            self.print_line("Commands: help, clear, history, god, money, give, hp, diff, difficulty,")
            self.print_line("spawn, set, add, spread, reload, bullet_speed, wave, nextwave,")
            self.print_line("killall, print meta, print game")
            return

        if op == "clear":
            self.output_lines = []
            return

        if op == "history":
            for h in self.history[-10:]:
                self.print_line(h)
            return

        # ---- God mode ----
        if op == "god":
            if len(parts) == 1:
                game.debug_god_mode = not getattr(game, "debug_god_mode", False)
            else:
                arg = parts[1].lower()
                if arg in ("on", "true", "1"):
                    game.debug_god_mode = True
                elif arg in ("off", "false", "0"):
                    game.debug_god_mode = False
            self.print_line("God mode: " + ("ON" if game.debug_god_mode else "OFF"))
            return

        # ---- Money / meta points ----
        if op in ("money", "give"):
            if len(parts) < 2:
                self.print_line("Usage: money <amount> or give <amount>")
                return
            try:
                val = int(parts[1])
            except ValueError:
                self.print_line("Amount must be an integer.")
                return

            if op == "money":
                game.meta["meta_points"] = max(0, val)
                self.print_line("Meta points set to %d" % game.meta["meta_points"])
            else:
                game.meta["meta_points"] = max(0, game.meta["meta_points"] + val)
                self.print_line("Meta points += %d -> %d" % (val, game.meta["meta_points"]))
            return

        # ---- Base HP ----
        if op == "hp":
            if len(parts) < 2:
                self.print_line("Usage: hp <value>")
                return
            try:
                val = int(parts[1])
            except ValueError:
                self.print_line("hp value must be integer")
                return
            val = max(0, min(val, game.max_hp))
            game.base_hp = val
            self.print_line("Base HP set to %d/%d" % (val, game.max_hp))
            return

        # ---- Difficulty ----
        if op in ("diff", "difficulty"):
            if len(parts) < 2:
                self.print_line("Usage: diff <+n|-n|n>")
                return
            arg = parts[1]
            cur = game.meta.get("difficulty_level", 0)
            try:
                if arg.startswith("+") or arg.startswith("-"):
                    delta = int(arg)
                    game.meta["difficulty_level"] = max(0, cur + delta)
                else:
                    val = int(arg)
                    game.meta["difficulty_level"] = max(0, val)
                self.print_line("Difficulty now %d" % game.meta["difficulty_level"])
                game.apply_meta_to_stats()
            except ValueError:
                self.print_line("diff argument must be integer (+n, -n, or n)")
            return

        # ---- Spawn missiles ----
        if op == "spawn":
            if len(parts) < 2:
                self.print_line("Usage: spawn <type>")
                return
            mtype = parts[1].lower()
            mapping = {
                "basic":        Missile,
                "fast":         FastMissile,
                "heavy":        HeavyMissile,
                "zigzag":       ZigZagMissile,
                "sidewinder":   SidewinderMissile,
                "splitter":     SplitterMissile,
                "cluster":      ClusterMissile,
                "stealth":      StealthMissile,
                "homing":       HomingMissile,
                "upgrade_easy": UpgradeMissileEasy,
                "upgrade_hard": UpgradeMissileHard,
            }
            cls = mapping.get(mtype)
            if not cls:
                self.print_line("Unknown missile type.")
                return
            import random
            x = random.randint(20, WIDTH - 20)
            m = cls(x, game.missile_speed)
            game.missiles.add(m)
            game.all_sprites.add(m)
            self.print_line("Spawned missile: %s" % mtype)
            return

        # ---- Meta upgrades direct set/add ----
        if op in ("set", "add") and len(parts) >= 4 and parts[1].lower() == "meta":
            key = parts[2]
            if key not in game.meta:
                self.print_line("Unknown meta key: %s" % key)
                return
            try:
                val = int(parts[3])
            except ValueError:
                self.print_line("Meta value must be integer")
                return

            if op == "set":
                game.meta[key] = val
                self.print_line("meta[%s] set to %d" % (key, val))
            else:
                game.meta[key] += val
                self.print_line("meta[%s] += %d -> %d" % (key, val, game.meta[key]))
            game.apply_meta_to_stats()
            return

        # ---- Run upgrades direct set ----
        if op in ("spread", "reload", "bullet_speed"):
            if len(parts) < 2:
                self.print_line("Usage: %s <value>" % op)
                return
            try:
                val = int(parts[1])
            except ValueError:
                self.print_line("Value must be integer")
                return
            if op == "spread":
                game.run_spread_level = max(0, val)
            elif op == "reload":
                game.run_reload_level = max(0, val)
            elif op == "bullet_speed":
                game.run_bullet_speed_level = max(0, val)
            self.print_line("%s run-level set to %d" % (op, val))
            return

        # ---- Waves ----
        if op == "wave":
            if len(parts) < 2:
                self.print_line("Usage: wave <n>")
                return
            try:
                target = int(parts[1])
            except ValueError:
                self.print_line("wave n: n must be integer")
                return
            if target < 1:
                target = 1
            game.wave = target - 1
            for m in list(game.missiles):
                m.kill()
            for b in list(game.bullets):
                b.kill()
            game.next_wave()
            self.print_line("Jumped to wave %d" % game.wave)
            return

        if op == "nextwave":
            for m in list(game.missiles):
                m.kill()
            for b in list(game.bullets):
                b.kill()
            game.next_wave()
            self.print_line("Forced wave %d" % game.wave)
            return

        # ---- Misc ----
        if op == "killall":
            n = len(game.missiles)
            for m in list(game.missiles):
                m.kill()
            self.print_line("Killed %d missiles." % n)
            return

        if op == "print":
            if len(parts) >= 2 and parts[1].lower() == "meta":
                self.print_line(str(game.meta))
                return
            if len(parts) >= 2 and parts[1].lower() == "game":
                self.print_line(
                    "wave=%d, hp=%d/%d, diff=%d, score=%d"
                    % (
                        game.wave,
                        game.base_hp,
                        game.max_hp,
                        game.meta.get("difficulty_level", 0),
                        game.score,
                    )
                )
                return

        self.print_line("Unknown command: " + cmd)

    # -----------------------------
    # Drawing
    # -----------------------------
    def draw(self, surface):
        if not self.active:
            return

        bar_h = 140
        y = HEIGHT - bar_h

        # Background bar
        bg = pygame.Surface((WIDTH, bar_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 210))
        surface.blit(bg, (0, y))

        # Output lines
        line_y = y + 8
        for line in self.output_lines:
            text_surf = self.font.render(line, True, (230, 230, 230))
            surface.blit(text_surf, (8, line_y))
            line_y += 18

        # Clear prompt area explicitly
        prompt_rect = pygame.Rect(0, y + bar_h - 28, WIDTH, 24)
        pygame.draw.rect(surface, (0, 0, 0), prompt_rect)

        # Prompt
        prompt = "> " + self.buffer
        text_surf = self.font.render(prompt, True, (255, 255, 255))
        surface.blit(text_surf, (8, y + bar_h - 24))
