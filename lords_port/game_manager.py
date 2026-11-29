"""
Game Manager - main game loop and state machine.

Coordinates all game systems: board, players, menus, movement,
combat, and audio. This is the central controller.
"""

import random
import time
from typing import Optional

import config as cfg
from config import GameState, Difficulty, MenuType, MovementType
from game_model import GameModel
from audio import AudioManager
from menus import Menu, MenuBuilder, MenuItem
from movement import create_movement_game
from enemies import create_combat, random_enemy_type


class GameManager:
    """Main game controller."""

    def __init__(self, audio_manager=None, difficulty=Difficulty.NORMAL,
                 player_name="Player", num_ai=5):
        self.audio = audio_manager or AudioManager()
        self.difficulty = difficulty
        self.model = GameModel(player_name=player_name,
                               difficulty=difficulty,
                               num_ai_players=num_ai)
        self.current_menu: Optional[Menu] = None
        self.menu_stack = []
        self.running = False
        self.move_info = None
        self.pending_action = None
        self.pending_resource = None
        self._ai_timer = 0

    # ── State Transitions ──────────────────────────────────────────────
    def start_game(self):
        """Start a new game - transition to gameplay mode."""
        self.model = GameModel(
            player_name=self.model.human_name,
            difficulty=self.difficulty,
            num_ai_players=5
        )
        self.model.state = GameState.GAMEPLAY
        self.current_menu = None
        self.menu_stack.clear()
        if self.audio:
            self.audio.play("game/made_it.vgz")

    def show_main_menu(self):
        """Show the main menu (return to menu state)."""
        self.model.state = GameState.MENU
        self.current_menu = MenuBuilder.build_main_menu()
        self.menu_stack.clear()
        if self.audio:
            self.audio.speak("Main menu")
            self.audio.play("menu/game.wav")

    def pause_game(self):
        """Pause the game."""
        self.model.state = GameState.PAUSE
        self.current_menu = MenuBuilder.build_pause_menu()
        if self.audio:
            self.audio.speak("Pause menu")

    def resume_game(self):
        """Resume from pause."""
        self.model.state = GameState.GAMEPLAY
        self.current_menu = None
        if self.audio:
            self.audio.speak("Game resumed")

    def game_over(self):
        """End the game."""
        self.model.state = GameState.GAME_OVER
        self.model.check_game_over()
        self.current_menu = MenuBuilder.build_game_over_menu()
        if self.audio:
            self.audio.speak("Game over")
            self.audio.play("game/game_over.wav")

    # ── Menu Navigation ────────────────────────────────────────────────
    def open_menu(self, menu_type: str):
        """Open a specific menu."""
        if self.current_menu is not None:
            return  # Can't open another menu until current is closed

        player = self.model.players[self.model.human_name]
        planet = self.model.board.get_planet(player.position)

        if menu_type == "main":
            self.current_menu = MenuBuilder.build_main_menu()
            menu_name = "Main menu"
        elif menu_type == "planet":
            self.current_menu = MenuBuilder.build_planet_menu(planet, player)
            menu_name = f"Planet menu. {planet.planet_type} {planet.position}"
        elif menu_type == "ship":
            self.current_menu = MenuBuilder.build_ship_menu(planet, player)
            menu_name = "Ship menu"
        elif menu_type == "money":
            self.current_menu = MenuBuilder.build_money_menu(planet, player)
            menu_name = "Money menu"
        elif menu_type == "pause":
            self.current_menu = MenuBuilder.build_pause_menu()
            menu_name = "Pause menu"
        else:
            menu_name = ""

        if self.current_menu and self.audio:
            # Speak the menu name first for accessibility
            if menu_name:
                self.audio.speak(menu_name)
            # Then play the first item's sound or speak its label
            item = self.current_menu.current_item()
            if item:
                if item.sound:
                    self.audio.play(item.sound)
                else:
                    self.audio.speak(item.label)

    def close_menu(self):
        """Close the current menu."""
        if self.menu_stack:
            self.current_menu = self.menu_stack.pop()
            if self.audio:
                item = self.current_menu.current_item()
                if item:
                    self.audio.speak(item.label)
        else:
            self.current_menu = None
            if self.audio:
                self.audio.speak("Menu closed")

    def menu_up(self):
        """Navigate menu up."""
        if self.current_menu:
            self.current_menu.move_up()
            item = self.current_menu.current_item()
            if item and self.audio:
                if item.sound:
                    self.audio.play(item.sound)
                else:
                    self.audio.speak(item.label)
            elif self.audio:
                self.audio.speak(item.label if item else "")

    def menu_down(self):
        """Navigate menu down."""
        if self.current_menu:
            self.current_menu.move_down()
            item = self.current_menu.current_item()
            if item and self.audio:
                if item.sound:
                    self.audio.play(item.sound)
                else:
                    self.audio.speak(item.label)

    def menu_select(self):
        """Select the current menu item."""
        if not self.current_menu:
            return None
        item = self.current_menu.select()
        if item:
            return self._handle_menu_action(item)
        return None

    def _handle_menu_action(self, item: MenuItem):
        """Handle a menu action. Returns a result message."""
        action = item.action
        player_name = self.model.human_name
        player = self.model.players[player_name]
        planet = self.model.board.get_planet(player.position)

        # ── Main Menu Actions ──
        if action == "start_game":
            self.start_game()
            return "Game started!"
        elif action == "quit":
            self.running = False
            return "Quitting..."
        elif action == "game_manager":
            return "Game manager not available in port mode."
        elif action == "learn_sounds":
            self._learn_sounds()
            return "Learning sounds..."
        elif action == "training":
            self._start_training()
            return "Starting training..."
        elif action == "send_score":
            return self._send_score()

        elif action == "test_speakers":
            self._test_speakers()
            return "Testing speakers..."
        elif action == "get_id":
            return f"Your ID: {player_name}"

        # ── Planet Menu Actions ──
        elif action == "buy_planet":
            ok, msg = self.model.buy_planet(player_name, player.position)
            if ok:
                self.close_menu()
            return msg
        elif action == "return_planet":
            ok, msg = self.model.return_planet(player_name, player.position)
            if ok:
                self.close_menu()
            return msg
        elif action.startswith("buy_planet_resource:"):
            resource = action.split(":")[1]
            self.pending_action = f"buy_planet_resource"
            self.pending_resource = resource
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_quantity_submenu(resource)
            return f"Select quantity for {resource}"
        elif action == "planet_status":
            status = ", ".join(f"{r}: {v}" for r, v in planet.resources.items())
            return f"Planet resources: {status}"
        elif action == "sell_products":
            earnings = 0
            for r in planet.get_needed_resources():
                if planet.resources[r] > 0:
                    earnings += planet.resources[r] * 2
                    planet.resources[r] = 0
            player.bank += earnings
            return f"Sold products for {earnings} coins to bank."

        # ── Ship Menu Actions ──
        elif action == "move_next":
            self.close_menu()
            move_info, msg = self.model.move_to_next_planet(player_name)
            if move_info:
                self.move_info = move_info
                self._start_movement()
                return msg
            return msg
        elif action.startswith("buy_ship_resource:"):
            resource = action.split(":")[1]
            self.pending_action = "buy_ship_resource"
            self.pending_resource = resource
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_quantity_submenu(resource)
            return f"Select quantity for {resource}"
        elif action == "ship_status":
            status = ", ".join(f"{r}: {v}" for r, v in player.ship_resources.items())
            return f"Ship resources: {status}"
        elif action == "sos":
            msg = self.model.use_sos(player_name)
            self.close_menu()
            return msg
        elif action == "teleport":
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_teleport_submenu()
            return "Select teleport destination"
        elif action == "order_truck":
            return "Truck ordering: use F2 map to select destination."

        # ── Money Menu Actions ──
        elif action == "check_cash":
            return f"Cash: {player.cash} coins"
        elif action == "check_bank":
            return f"Bank: {player.bank} coins"
        elif action == "check_loan":
            return f"Loan: {player.loan} coins"
        elif action == "send_to_bank":
            self.pending_action = "send_to_bank"
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_amount_submenu("send_to_bank")
            return "Select amount to send to bank"
        elif action == "get_from_bank":
            self.pending_action = "get_from_bank"
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_amount_submenu("get_from_bank")
            return "Select amount to get from bank"
        elif action == "get_loan":
            self.pending_action = "get_loan"
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_amount_submenu("get_loan")
            return "Select loan amount"
        elif action == "repay_loan":
            self.pending_action = "repay_loan"
            self.menu_stack.append(self.current_menu)
            self.current_menu = MenuBuilder.build_amount_submenu("repay_loan")
            return "Select amount to repay"
        elif action == "exchange":
            ok, msg = self.model.exchange_money(player_name)
            return msg

        # ── Submenu Actions ──
        elif action.startswith("send_to_bank:"):
            amount = int(action.split(":")[1])
            ok, msg = self.model.send_to_bank(player_name, amount)
            self.close_menu()
            return msg
        elif action.startswith("get_from_bank:"):
            amount = int(action.split(":")[1])
            ok, msg = self.model.get_from_bank(player_name, amount)
            self.close_menu()
            return msg
        elif action.startswith("get_loan:"):
            amount = int(action.split(":")[1])
            ok, msg = self.model.get_loan(player_name, amount)
            self.close_menu()
            return msg
        elif action.startswith("repay_loan:"):
            amount = int(action.split(":")[1])
            ok, msg = self.model.repay_loan(player_name, amount)
            self.close_menu()
            return msg
        elif action.startswith("quantity:"):
            quantity = int(action.split(":")[1])
            if self.pending_action == "buy_planet_resource":
                ok, msg = self.model.buy_planet_resource(
                    player_name, player.position, self.pending_resource, quantity)
            elif self.pending_action == "buy_ship_resource":
                ok, msg = self.model.buy_ship_resource(
                    player_name, player.position, self.pending_resource, quantity)
            else:
                ok, msg = False, "Unknown action"
            self.pending_action = None
            self.pending_resource = None
            self.close_menu()
            return msg
        elif action.startswith("teleport_to:"):
            dest = action.split(":")[1]
            ok, msg = self.model.teleport(player_name, dest)
            self.close_menu()
            if ok:
                self.close_menu()
            return msg
        elif action == "close_menu":
            self.close_menu()
            return ""
        elif action == "cancel":
            self.close_menu()
            return "Cancelled"
        elif action == "resume":
            self.resume_game()
            return ""
        elif action == "return_to_menu":
            self.model.state = GameState.MENU
            self.show_main_menu()
            return ""
        elif action == "play_again":
            self.start_game()
            return "New game started!"

        return f"Unknown action: {action}"

    # ── Movement ───────────────────────────────────────────────────────
    def _start_movement(self):
        """Start a movement mini-game."""
        if not self.move_info:
            return

        move_type = self.move_info['movement_type']
        game = create_movement_game(move_type, self.audio, self.difficulty)
        result = game.play()

        # Complete the move
        player_name = self.model.human_name
        msg = self.model.complete_move(player_name, self.move_info, result.success)
        player = self.model.players[player_name]
        player.cash += result.score

        self.move_info = None

        # Check for enemy attack on the new planet
        if player.position != cfg.BASE_POSITION:
            if random.random() < 0.35:  # 35% chance of enemy attack
                self._start_combat()

        # Check win condition
        self.model.check_game_over()

    def _start_combat(self):
        """Start an enemy combat encounter."""
        enemy_type = random_enemy_type()
        combat = create_combat(enemy_type, self.audio, self.difficulty)
        result = combat.play()

        player_name = self.model.human_name
        self.model.enemy_attack(player_name, enemy_type, result.won)

        if not result.won:
            if self.audio:
                self.audio.play("game/game_over.vgz")

    # ── Training / Learn ───────────────────────────────────────────────
    def _learn_sounds(self):
        """Play learning sounds."""
        sounds = [
            ("move/1/meteor1.wav", "Meteorite sound"),
            ("move/2/beacon1.wav", "Beacon sound"),
            ("move/3/sh1.wav", "Maze horn sound"),
            ("Learn/bhole1.wav", "Black hole sound"),
            ("move/5/puls1.wav", "Pulsar sound"),
            ("enemy/1/galaxy_monster.wav", "Galaxy monster"),
            ("enemy/3/galaxy_pir.wav", "Galaxy pirate"),
            ("move/1/coins.wav", "Coins sound"),
            ("Learn/coin.wav", "Single coin"),
        ]
        for path, desc in sounds:
            if self.audio:
                self.audio.speak(desc)
                self.audio.play(path, block=True)

    def _start_training(self):
        """Start a training session (single movement practice)."""
        move_type = random.randint(1, 5)
        game = create_movement_game(move_type, self.audio, self.difficulty)
        result = game.play()
        if self.audio:
            self.audio.speak(result.message)

    def _test_speakers(self):
        """Test speaker setup."""
        if self.audio:
            self.audio.play("testspk/f_left.wav", block=True)
            self.audio.play("testspk/f_right.wav", block=True)

    # ── Game Info ──────────────────────────────────────────────────────
    def get_current_planet_info(self):
        """Get info about the current planet."""
        player = self.model.players[self.model.human_name]
        planet = self.model.board.get_planet(player.position)
        owner = planet.owner if planet.owner else "free"
        return f"Position {planet.position}, {planet.planet_type}, owner: {owner}"

    def get_player_status(self):
        """Get the player's current status."""
        player = self.model.players[self.model.human_name]
        return (f"Cash: {player.cash}, Bank: {player.bank}, "
                f"Loan: {player.loan}, Position: {player.position}, "
                f"Circles: {player.circles_completed}")

    def get_galaxy_map_info(self, position):
        """Get info about a position on the galaxy map."""
        planet = self.model.board.get_planet(position)
        owner = planet.owner if planet.owner else "free"
        return f"Position {planet.position}: {planet.planet_type}, owner: {owner}"

    # ── Score Submission ────────────────────────────────────────────────
    def _send_score(self):
        """Send the player's score to the connected server (legacy or websocket)."""
        player = self.model.players.get(self.model.human_name)
        if not player:
            return "No player found."
        # Calculate score
        from save_load import ScoreSystem
        ss = ScoreSystem()
        score = ss.calculate_score(player)
        # Save locally
        ss.add_score(player.name, score, self.difficulty)
        # Send to server if connected
        if hasattr(self, 'network') and self.network and self.network.connected:
            self.network.send_score(score, self.difficulty)
            return f"Score {score} submitted to server!"
        else:
            return f"Score {score} saved locally. Connect to a server to submit online."
