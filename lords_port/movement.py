"""
Movement mini-games.

The original game has 5 types of movement sequences that the player
must navigate between planets:
  1. Meteorites  - avoid incoming meteorites with left/right arrows
  2. Galaxy curves - drive between beacons + match engine power 1-4
  3. Maze of time - turn left/right based on horn sound direction
  4. Light jump   - black holes: select power 1-3, hit enter
  5. Pulsars      - turn shield left/right/front based on pulsar sound

Each mini-game is audio-based. In this port, we provide both audio
feedback (using the original WAV sounds) and visual feedback (for
accessibility and debugging).
"""

import random
import time
from dataclasses import dataclass
from typing import Optional, Callable

import config as cfg


@dataclass
class MoveResult:
    """Result of a movement mini-game."""
    success: bool
    score: int = 0        # coins collected during movement
    message: str = ""


class MovementMiniGame:
    """Base class for movement mini-games."""

    def __init__(self, audio_manager=None, difficulty=1):
        self.audio = audio_manager
        self.difficulty = difficulty
        self.help_enabled = False

    def play(self, on_key_callback: Optional[Callable] = None) -> MoveResult:
        """Run the mini-game. Override in subclasses."""
        raise NotImplementedError

    def toggle_help(self):
        """Toggle special help mode (can't be turned off until landing)."""
        self.help_enabled = True


class MeteoritesGame(MovementMiniGame):
    """
    Meteorites zone: avoid incoming meteorites.
    - Hear meteorite sounds from left/right/center
    - Use left/right arrows to dodge
    - Hear "right direction" when on course
    - Hit space for special help (continuous beeping when meteorite ahead)
    """

    def play(self, on_key_callback=None) -> MoveResult:
        import pygame

        # Number of meteorites to dodge based on difficulty
        num_meteorites = 5 + self.difficulty * 3
        dodged = 0
        crashed = 0
        coins_collected = 0

        if self.audio:
            self.audio.play("move/1/meteor1.wav")

        clock = pygame.time.Clock()
        start_time = time.time()
        max_duration = 30.0  # 30 seconds max

        # Current direction: -1=left, 0=center, 1=right
        direction = 0
        meteorite_direction = 0  # where the next meteorite is coming from

        for i in range(num_meteorites):
            # Random meteorite direction
            meteorite_direction = random.choice([-1, 0, 1])

            # Play meteorite sound
            if self.audio:
                idx = (i % 6) + 1
                self.audio.play(f"move/1/meteor{idx}.wav")

            # Wait for player input (with timeout)
            timeout = 3.0
            responded = False
            t0 = time.time()

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_LEFT:
                            direction = -1
                            responded = True
                        elif event.key == pygame.K_RIGHT:
                            direction = 1
                            responded = True
                        elif event.key == pygame.K_SPACE:
                            self.toggle_help()
                        elif event.key == pygame.K_LCTRL or event.key == pygame.K_RCTRL:
                            # Collect coins
                            coins_collected += 10
                            if self.audio:
                                self.audio.play("move/1/coins.wav")

                if responded:
                    break
                clock.tick(30)

            # Check if dodged correctly
            if direction == -meteorite_direction or (meteorite_direction == 0 and direction != 0):
                dodged += 1
            else:
                crashed += 1
                if self.audio:
                    self.audio.play("move/1/meteor1.wav")

            if time.time() - start_time > max_duration:
                break

        success = crashed <= (num_meteorites // 3)
        return MoveResult(
            success=success,
            score=coins_collected,
            message=f"Meteorites: dodged {dodged}, crashed {crashed}"
        )


class GalaxyCurvesGame(MovementMiniGame):
    """
    Galaxy curves: drive between beacons + match engine power.
    - Hear left/right beacon sounds
    - Use left/right to steer between beacons
    - Hear "power N" command, press 1-4 to match
    """

    def play(self, on_key_callback=None) -> MoveResult:
        import pygame

        num_segments = 4 + self.difficulty * 2
        correct = 0
        coins_collected = 0

        if self.audio:
            self.audio.play("move/2/beacon1.wav")

        clock = pygame.time.Clock()

        for i in range(num_segments):
            # Play beacon sounds
            if self.audio:
                beacon = (i % 2) + 1
                self.audio.play(f"move/2/beacon{beacon}.wav")

            # Random power command 1-4
            target_power = random.randint(1, 4)

            # Wait for steering + power input
            steered = False
            power_matched = False
            t0 = time.time()
            timeout = 5.0

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                            steered = True
                        elif event.unicode in '1234':
                            power_matched = (int(event.unicode) == target_power)
                        elif event.key == pygame.K_SPACE:
                            self.toggle_help()
                        elif event.key == pygame.K_LCTRL or event.key == pygame.K_RCTRL:
                            coins_collected += 10

                if steered and power_matched:
                    break
                clock.tick(30)

            if steered and power_matched:
                correct += 1

        success = correct >= (num_segments // 2)
        return MoveResult(
            success=success,
            score=coins_collected,
            message=f"Galaxy curves: {correct}/{num_segments} segments correct"
        )


class MazeOfTimeGame(MovementMiniGame):
    """
    Maze of time: turn based on horn sound direction.
    - Hear horn sound from left/right/center
    - Press left/right arrow to turn in that direction
    - If center, don't turn (go straight)
    """

    def play(self, on_key_callback=None) -> MoveResult:
        import pygame

        num_turns = 6 + self.difficulty * 2
        correct = 0
        coins_collected = 0

        clock = pygame.time.Clock()

        for i in range(num_turns):
            # Random horn direction: -1=left, 0=center, 1=right
            horn_dir = random.choice([-1, 0, 1])

            # Play horn sound (use sh1/sh2/sh3 from move/3)
            if self.audio:
                idx = (i % 3) + 1
                self.audio.play(f"move/3/sh{idx}.wav")

            # Wait for input
            t0 = time.time()
            timeout = 4.0
            responded = False

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_LEFT and horn_dir == -1:
                            correct += 1
                            responded = True
                        elif event.key == pygame.K_RIGHT and horn_dir == 1:
                            correct += 1
                            responded = True
                        elif event.key == pygame.K_UP and horn_dir == 0:
                            correct += 1
                            responded = True
                        elif event.key == pygame.K_SPACE:
                            self.toggle_help()
                        elif event.key == pygame.K_LCTRL or event.key == pygame.K_RCTRL:
                            coins_collected += 10

                if responded:
                    break
                clock.tick(30)

        success = correct >= (num_turns // 2)
        return MoveResult(
            success=success,
            score=coins_collected,
            message=f"Maze of time: {correct}/{num_turns} turns correct"
        )


class LightJumpGame(MovementMiniGame):
    """
    Light jump: avoid black holes by jumping.
    - Hear black hole sound
    - Select power 1-3 based on hole type
    - Press Enter to jump
    """

    def play(self, on_key_callback=None) -> MoveResult:
        import pygame

        num_jumps = 4 + self.difficulty * 2
        correct = 0
        coins_collected = 0

        clock = pygame.time.Clock()

        for i in range(num_jumps):
            # Random black hole type 1-3
            hole_type = random.randint(1, 3)

            # Play black hole sound (use Learn/bhole sounds)
            if self.audio:
                idx = ((hole_type - 1) % 3) + 1
                self.audio.play(f"Learn/bhole{idx}.wav")

            # Wait for power selection + enter
            selected_power = 0
            t0 = time.time()
            timeout = 5.0

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.unicode in '123':
                            selected_power = int(event.unicode)
                        elif event.key == pygame.K_RETURN and selected_power > 0:
                            if selected_power == hole_type:
                                correct += 1
                            break
                        elif event.key == pygame.K_SPACE:
                            self.toggle_help()
                        elif event.key == pygame.K_LCTRL or event.key == pygame.K_RCTRL:
                            coins_collected += 10

                if selected_power == hole_type:
                    break
                clock.tick(30)

        success = correct >= (num_jumps // 2)
        return MoveResult(
            success=success,
            score=coins_collected,
            message=f"Light jump: {correct}/{num_jumps} jumps correct"
        )


class PulsarsGame(MovementMiniGame):
    """
    Pulsars: turn shield to match pulsar direction.
    - Hear pulsar sound from left/right/front
    - Left arrow = shield left, Right arrow = shield right, Up = shield front
    """

    def play(self, on_key_callback=None) -> MoveResult:
        import pygame

        num_pulsars = 5 + self.difficulty * 2
        correct = 0
        coins_collected = 0

        clock = pygame.time.Clock()

        for i in range(num_pulsars):
            # Random pulsar direction: -1=left, 0=front, 1=right
            pulsar_dir = random.choice([-1, 0, 1])

            # Play pulsar sound
            if self.audio:
                idx = (i % 3) + 1
                self.audio.play(f"move/5/puls{idx}.wav")

            # Wait for shield input
            t0 = time.time()
            timeout = 4.0
            responded = False

            while time.time() - t0 < timeout:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_LEFT and pulsar_dir == -1:
                            correct += 1
                            responded = True
                        elif event.key == pygame.K_RIGHT and pulsar_dir == 1:
                            correct += 1
                            responded = True
                        elif event.key == pygame.K_UP and pulsar_dir == 0:
                            correct += 1
                            responded = True
                        elif event.key == pygame.K_SPACE:
                            self.toggle_help()
                        elif event.key == pygame.K_LCTRL or event.key == pygame.K_RCTRL:
                            coins_collected += 10

                if responded:
                    break
                clock.tick(30)

        success = correct >= (num_pulsars // 2)
        return MoveResult(
            success=success,
            score=coins_collected,
            message=f"Pulsars: {correct}/{num_pulsars} shields correct"
        )


# ── Factory ────────────────────────────────────────────────────────────
MOVEMENT_GAMES = {
    cfg.MovementType.METEORITES: MeteoritesGame,
    cfg.MovementType.GALAXY_CURVES: GalaxyCurvesGame,
    cfg.MovementType.MAZE_OF_TIME: MazeOfTimeGame,
    cfg.MovementType.LIGHT_JUMP: LightJumpGame,
    cfg.MovementType.PULSARS: PulsarsGame,
}


def create_movement_game(move_type, audio_manager=None, difficulty=1):
    """Create a movement mini-game of the specified type."""
    cls = MOVEMENT_GAMES.get(move_type, MeteoritesGame)
    return cls(audio_manager=audio_manager, difficulty=difficulty)
