"""
Enemy combat system.

Three enemy types attack the player on planets (not on the base):
  1. Galaxy monsters - target with arrows, shoot with Enter
  2. Galaxy pirates  - target + select laser power 1-3, shoot
  3. Enemy robots    - wait until close, press Enter N times

If the player wins, they get coins. If they lose, they lose half their cash.
"""

import random
import time
from dataclasses import dataclass
from typing import Optional

import config as cfg


@dataclass
class CombatResult:
    """Result of an enemy encounter."""
    won: bool
    reward: int = 0
    damage: int = 0
    message: str = ""


class EnemyCombat:
    """Base class for enemy combat encounters."""

    def __init__(self, audio_manager=None, difficulty=1):
        self.audio = audio_manager
        self.difficulty = difficulty
        self.enemy_type = 0

    def announce(self):
        """Play the enemy announcement sound."""
        if self.audio:
            self.audio.play_enemy_sound(self.enemy_type, "signal.wav")

    def play(self) -> CombatResult:
        """Run the combat encounter. Override in subclasses."""
        raise NotImplementedError


class GalaxyMonsterCombat(EnemyCombat):
    """
    Galaxy monsters combat.
    - Hear monster sounds from left/right/center
    - Use left/right arrows to target
    - When target sound is continuous, press Enter to shoot
    """

    def __init__(self, audio_manager=None, difficulty=1):
        super().__init__(audio_manager, difficulty)
        self.enemy_type = cfg.EnemyType.GALAXY_MONSTER

    def play(self) -> CombatResult:
        import pygame

        self.announce()
        if self.audio:
            self.audio.play_enemy_sound(1, "galaxy_monster.wav")

        num_monsters = 3 + self.difficulty
        killed = 0
        clock = pygame.time.Clock()

        for i in range(num_monsters):
            # Random monster position: -1=left, 0=center, 1=right
            monster_pos = random.choice([-1, 0, 1])

            # Play monster approach sound
            if self.audio:
                idx = (i % 3) + 1
                self.audio.play_enemy_sound(1, f"monster{idx}.wav")

            # Wait for targeting + shooting
            direction = 0
            t0 = time.time()
            timeout = 6.0

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_LEFT:
                            direction = -1
                        elif event.key == pygame.K_RIGHT:
                            direction = 1
                        elif event.key == pygame.K_RETURN:
                            if direction == monster_pos:
                                killed += 1
                                if self.audio:
                                    self.audio.play_enemy_sound(1, "success.wav")
                            else:
                                if self.audio:
                                    self.audio.play_enemy_sound(1, "death.wav")
                            break
                clock.tick(30)

        won = killed >= (num_monsters // 2)
        reward = killed * 50 if won else 0
        return CombatResult(
            won=won,
            reward=reward,
            message=f"Galaxy monsters: killed {killed}/{num_monsters}"
        )


class GalaxyPirateCombat(EnemyCombat):
    """
    Galaxy pirates combat.
    - Hear pirate ship sounds from left/right/center
    - Target with arrows until target sound is continuous
    - Select laser power 1-3 matching the ship type
    - Press Enter to shoot
    """

    def __init__(self, audio_manager=None, difficulty=1):
        super().__init__(audio_manager, difficulty)
        self.enemy_type = cfg.EnemyType.GALAXY_PIRATE

    def play(self) -> CombatResult:
        import pygame

        self.announce()
        if self.audio:
            self.audio.play_enemy_sound(3, "galaxy_pir.wav")

        num_pirates = 2 + self.difficulty
        killed = 0
        clock = pygame.time.Clock()

        for i in range(num_pirates):
            # Random pirate ship type 1-3
            ship_type = random.randint(1, 3)

            # Play ship sound
            if self.audio:
                self.audio.play_enemy_sound(3, f"ship{ship_type}.wav")

            # Wait for targeting + power selection + shoot
            direction = 0
            selected_power = 0
            t0 = time.time()
            timeout = 8.0

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_LEFT:
                            direction = -1
                        elif event.key == pygame.K_RIGHT:
                            direction = 1
                        elif event.unicode in '123':
                            selected_power = int(event.unicode)
                        elif event.key == pygame.K_RETURN:
                            if selected_power == ship_type:
                                killed += 1
                                if self.audio:
                                    self.audio.play_enemy_sound(3, "success.wav")
                            break
                clock.tick(30)

        won = killed >= (num_pirates // 2)
        reward = killed * 70 if won else 0
        return CombatResult(
            won=won,
            reward=reward,
            message=f"Galaxy pirates: destroyed {killed}/{num_pirates}"
        )


class EnemyRobotCombat(EnemyCombat):
    """
    Enemy robots combat.
    - Hear robot sound approaching from left or right
    - Wait until robot is close (targeting sound)
    - Press Enter N times (N = robot number 1-3)
    """

    def __init__(self, audio_manager=None, difficulty=1):
        super().__init__(audio_manager, difficulty)
        self.enemy_type = cfg.EnemyType.ENEMY_ROBOT

    def play(self) -> CombatResult:
        import pygame

        self.announce()
        if self.audio:
            self.audio.play_enemy_sound(2, "galaxy_monster.wav")

        num_robots = 3 + self.difficulty
        killed = 0
        clock = pygame.time.Clock()

        for i in range(num_robots):
            # Random robot number 1-3
            robot_num = random.randint(1, 3)

            # Play robot approach sound
            if self.audio:
                self.audio.play_enemy_sound(2, f"monster{robot_num}.wav")

            # Wait for Enter presses
            enter_count = 0
            t0 = time.time()
            timeout = 6.0

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_RETURN:
                            enter_count += 1
                            if enter_count >= robot_num:
                                killed += 1
                                if self.audio:
                                    self.audio.play_enemy_sound(2, "success.wav")
                                break
                clock.tick(30)

        won = killed >= (num_robots // 2)
        reward = killed * 100 if won else 0
        return CombatResult(
            won=won,
            reward=reward,
            message=f"Enemy robots: destroyed {killed}/{num_robots}"
        )


# ── Factory ────────────────────────────────────────────────────────────
COMBAT_CLASSES = {
    cfg.EnemyType.GALAXY_MONSTER: GalaxyMonsterCombat,
    cfg.EnemyType.GALAXY_PIRATE: GalaxyPirateCombat,
    cfg.EnemyType.ENEMY_ROBOT: EnemyRobotCombat,
}


def create_combat(enemy_type, audio_manager=None, difficulty=1):
    """Create a combat encounter of the specified enemy type."""
    cls = COMBAT_CLASSES.get(enemy_type, GalaxyMonsterCombat)
    return cls(audio_manager=audio_manager, difficulty=difficulty)


def random_enemy_type():
    """Return a random enemy type."""
    return random.randint(1, 3)
