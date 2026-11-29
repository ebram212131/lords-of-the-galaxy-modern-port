"""
Pygame client - main entry point for the game.

This is the main game client that:
  - Initializes pygame and audio
  - Runs the main game loop
  - Handles keyboard input (menus, movement, combat)
  - Renders visual feedback (for accessibility and debugging)
  - Supports both offline (single-player with AI) and online (multiplayer) modes

The server address is configurable via the PortHelper tool (wxPython)
and stored in config.json. When online mode is selected, the client
connects to the configured server.
"""

import sys
import os
import pygame

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as cfg
from config import GameState, Difficulty
from audio import AudioManager
from game_manager import GameManager
from network import NetworkClient


class LordsClient:
    """Main pygame game client."""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(
            (cfg.WINDOW_WIDTH, cfg.WINDOW_HEIGHT),
            pygame.RESIZABLE
        )
        pygame.display.set_caption("Lords of the Galaxy - Python Port")
        self.clock = pygame.time.Clock()

        # Load config
        self.config = cfg.load_config()

        # Audio
        self.audio = AudioManager(
            volume=self.config.get('volume', 0.7),
            tts_fallback=self.config.get('tts_fallback', True)
        )

        # Game manager (offline mode)
        self.game = GameManager(
            audio_manager=self.audio,
            difficulty=self.config.get('difficulty', Difficulty.NORMAL),
            player_name=self.config.get('player_name', 'Player')
        )

        # Network client (online mode)
        self.network = None
        self.online_mode = False

        # Fonts
        self.font_large = pygame.font.Font(None, 36)
        self.font_medium = pygame.font.Font(None, 24)
        self.font_small = pygame.font.Font(None, 18)

        # Display state
        self.message = ""
        self.message_timer = 0
        self.show_help = False

    def run(self):
        """Main game loop."""
        self.game.running = True
        self.game.show_main_menu()

        while self.game.running:
            self._handle_events()
            self._update()
            self._render()
            self.clock.tick(cfg.FPS)

        pygame.quit()

    def _handle_events(self):
        """Handle pygame events."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.game.running = False
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key, event.unicode)

    def _handle_key(self, key, unicode):
        """Handle a key press."""
        state = self.game.model.state

        # Global keys (work in all states)
        if key == pygame.K_F1:
            self.show_help = not self.show_help
            return
        if key == pygame.K_F2:
            self._show_galaxy_map()
            return
        if key == pygame.K_F3:
            self._show_owned_planets()
            return
        if key == pygame.K_F4:
            self._show_free_planets()
            return

        # If a menu is open, handle menu navigation (works in ALL states)
        if self.game.current_menu:
            if key in (pygame.K_UP, pygame.K_w):
                self.game.menu_up()
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.game.menu_down()
            elif key == pygame.K_RETURN:
                msg = self.game.menu_select()
                if msg:
                    self.message = msg
                    self.message_timer = 180
                    if self.audio:
                        self.audio.speak(msg)
            elif key == pygame.K_SPACE:
                # In main menu, space also selects; in gameplay menus, space = planet price check
                if state == GameState.MENU:
                    msg = self.game.menu_select()
                    if msg:
                        self.message = msg
                        self.message_timer = 180
                        if self.audio:
                            self.audio.speak(msg)
                else:
                    # In gameplay, space = check planet price
                    player = self.game.model.players.get(self.game.model.human_name)
                    if player:
                        planet = self.game.model.board.get_planet(player.position)
                        msg = f"Planet {planet.planet_type} {planet.position}, price: {planet.purchase_price}"
                        self.message = msg
                        self.message_timer = 180
                        if self.audio:
                            self.audio.speak(msg)
            elif key == pygame.K_ESCAPE:
                self.game.close_menu()
            return

        # No menu open - handle state-specific keys
        if state == GameState.GAMEPLAY:
            if key == pygame.K_p:
                self.game.open_menu("planet")
            elif key == pygame.K_s:
                self.game.open_menu("ship")
            elif key == pygame.K_m:
                self.game.open_menu("money")
            elif key == pygame.K_ESCAPE:
                self.game.pause_game()
            elif key == pygame.K_BACKSPACE:
                self.game.show_main_menu()
            elif key == pygame.K_TAB:
                self.message = self.game.get_current_planet_info()
                self.message_timer = 180
                if self.audio:
                    self.audio.speak(self.message)
            elif key == pygame.K_LSHIFT or key == pygame.K_RSHIFT:
                player = self.game.model.players[self.game.model.human_name]
                self.message = f"Your position: {player.position}"
                self.message_timer = 180
                if self.audio:
                    self.audio.speak(self.message)
            elif key == pygame.K_LCTRL or key == pygame.K_RCTRL:
                self.message = self.game.get_current_planet_info()
                self.message_timer = 180
                if self.audio:
                    self.audio.speak(self.message)

        elif state == GameState.GAME_OVER:
            if key == pygame.K_RETURN:
                self.game.menu_select()

        elif state == GameState.MENU:
            if key == pygame.K_UP:
                self.game.menu_up()
            elif key == pygame.K_DOWN:
                self.game.menu_down()
            elif key == pygame.K_ESCAPE:
                self.game.running = False

    def _update(self):
        """Update game state."""
        if self.message_timer > 0:
            self.message_timer -= 1

    def _render(self):
        """Render the game."""
        self.screen.fill(cfg.COLOR_BG)

        # Title
        title = self.font_large.render("Lords of the Galaxy", True, cfg.COLOR_HIGHLIGHT)
        self.screen.blit(title, (20, 10))

        # Player status
        if self.game.model.state in (GameState.GAMEPLAY, GameState.PAUSE):
            self._render_player_status()
            self._render_planet_info()

        # Menu
        if self.game.current_menu:
            self._render_menu()

        # Message
        if self.message and self.message_timer > 0:
            self._render_message()

        # Help overlay
        if self.show_help:
            self._render_help()

        pygame.display.flip()

    def _render_player_status(self):
        """Render player status panel."""
        player = self.game.model.players.get(self.game.model.human_name)
        if not player:
            return

        y = 50
        lines = [
            f"Player: {player.name}",
            f"Cash: {player.cash}  Bank: {player.bank}  Loan: {player.loan}",
            f"Position: {player.position}  Circles: {player.circles_completed}",
            f"Net Worth: {player.net_worth}",
        ]
        for line in lines:
            text = self.font_medium.render(line, True, cfg.COLOR_TEXT)
            self.screen.blit(text, (20, y))
            y += 28

        # Ship resources
        y += 10
        text = self.font_medium.render("Ship Resources:", True, cfg.COLOR_YELLOW)
        self.screen.blit(text, (20, y))
        y += 28
        for r, v in player.ship_resources.items():
            text = self.font_small.render(f"  {r}: {v}", True, cfg.COLOR_TEXT)
            self.screen.blit(text, (20, y))
            y += 22

    def _render_planet_info(self):
        """Render current planet info."""
        player = self.game.model.players.get(self.game.model.human_name)
        if not player:
            return
        planet = self.game.model.board.get_planet(player.position)

        x = 500
        y = 50
        lines = [
            f"Current Planet:",
            f"  Type: {planet.planet_type}",
            f"  Position: {planet.position}",
            f"  Owner: {planet.owner or 'free'}",
            f"  Price: {planet.purchase_price}",
        ]
        for line in lines:
            text = self.font_medium.render(line, True, cfg.COLOR_TEXT)
            self.screen.blit(text, (x, y))
            y += 28

        if planet.owner == player.name:
            y += 10
            text = self.font_medium.render("Planet Resources:", True, cfg.COLOR_YELLOW)
            self.screen.blit(text, (x, y))
            y += 28
            for r, v in planet.resources.items():
                text = self.font_small.render(f"  {r}: {v}", True, cfg.COLOR_TEXT)
                self.screen.blit(text, (x, y))
                y += 22

    def _render_menu(self):
        """Render the current menu."""
        menu = self.game.current_menu
        if not menu:
            return

        # Menu panel
        panel_x = 300
        panel_y = 200
        panel_w = 400
        panel_h = len(menu.items) * 30 + 80

        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((*cfg.COLOR_PANEL, 230))
        pygame.draw.rect(panel, cfg.COLOR_HIGHLIGHT, panel.get_rect(), 2)
        self.screen.blit(panel, (panel_x, panel_y))

        # Title
        title = self.font_large.render(menu.title, True, cfg.COLOR_HIGHLIGHT)
        self.screen.blit(title, (panel_x + 20, panel_y + 15))

        # Items
        for i, item in enumerate(menu.items):
            y = panel_y + 55 + i * 30
            color = cfg.COLOR_HIGHLIGHT if i == menu.selected_index else cfg.COLOR_TEXT
            text = self.font_medium.render(item.label, True, color)
            self.screen.blit(text, (panel_x + 30, y))

            # Selection indicator
            if i == menu.selected_index:
                arrow = self.font_medium.render(">", True, cfg.COLOR_HIGHLIGHT)
                self.screen.blit(arrow, (panel_x + 15, y))

    def _render_message(self):
        """Render the current message."""
        if not self.message:
            return

        alpha = min(255, self.message_timer * 2)
        text = self.font_medium.render(self.message, True, cfg.COLOR_YELLOW)

        # Background
        bg = pygame.Surface((text.get_width() + 20, text.get_height() + 10), pygame.SRCALPHA)
        bg.fill((0, 0, 0, alpha // 2))
        x = (cfg.WINDOW_WIDTH - text.get_width()) // 2
        y = cfg.WINDOW_HEIGHT - 60
        self.screen.blit(bg, (x - 10, y - 5))
        self.screen.blit(text, (x, y))

    def _render_help(self):
        """Render help overlay."""
        help_lines = [
            "Lords of the Galaxy - Help",
            "",
            "Menu Navigation: Up/Down arrows, Enter to select, Escape to close",
            "Planet Menu: P key    Ship Menu: S key    Money Menu: M key",
            "Pause: Escape    Back to Main Menu: Backspace",
            "",
            "Movement Mini-Games:",
            "  Meteorites: Left/Right arrows to dodge",
            "  Galaxy Curves: Left/Right + 1-4 for engine power",
            "  Maze of Time: Left/Right/Up based on horn direction",
            "  Light Jump: 1-3 for power, Enter to jump",
            "  Pulsars: Left/Right/Up for shield direction",
            "",
            "Combat:",
            "  Monsters: Arrows to target, Enter to shoot",
            "  Pirates: Arrows + 1-3 for laser power, Enter to shoot",
            "  Robots: Enter N times (N = robot number)",
            "",
            "Info Keys: Tab=planet, Shift=position, Ctrl=status",
            "Maps: F2=galaxy, F3=owned planets, F4=free planets",
            "  F1=Help (this screen)",
            "",
            "Collect coins with Ctrl during movement (when you hear coin sound)",
            "Space = special help in mini-games",
        ]
        panel = pygame.Surface((500, len(help_lines) * 22 + 20), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 220))
        pygame.draw.rect(panel, cfg.COLOR_HIGHLIGHT, panel.get_rect(), 2)
        self.screen.blit(panel, (260, 50))
        for i, line in enumerate(help_lines):
            text = self.font_small.render(line, True, cfg.COLOR_TEXT)
            self.screen.blit(text, (270, 60 + i * 22))

    def _show_galaxy_map(self):
        """Show the galaxy map."""
        player = self.game.model.players[self.game.model.human_name]
        info = self.game.get_galaxy_map_info(player.position)
        self.message = f"Your position: {info}"
        self.message_timer = 300
        self.audio.speak(info)

    def _show_owned_planets(self):
        """Show owned planets list."""
        player = self.game.model.players[self.game.model.human_name]
        if player.owned_planets:
            planets = [f"{p}" for p in player.owned_planets]
            self.message = f"Owned planets: {', '.join(planets)}"
        else:
            self.message = "You don't own any planets."
        self.message_timer = 300
        self.audio.speak(self.message)

    def _show_free_planets(self):
        """Show free planets list."""
        free = self.game.model.board.get_free_planets()
        if free:
            positions = [str(p.position) for p in free[:10]]
            self.message = f"Free planets (first 10): {', '.join(positions)}"
        else:
            self.message = "No free planets available."
        self.message_timer = 300
        self.audio.speak(self.message)

    def connect_online(self, server_address=None):
        """Connect to a multiplayer server."""
        addr = server_address or self.config.get('server_address', cfg.DEFAULT_SERVER_ADDR)
        self.network = NetworkClient(addr)

        # Register handlers
        self.network.register_handler('login_ok', self._on_login_ok)
        self.network.register_handler('game_state', self._on_game_state)
        self.network.register_handler('chat', self._on_chat)
        self.network.register_handler('error', self._on_error)
        self.network.register_handler('score_submitted', self._on_score_submitted)
        self.network.register_handler('score_list', self._on_score_list)

        player_name = self.config.get('player_name', 'Player')
        if self.network.connect(player_name):
            self.online_mode = True
            # IMPORTANT: pass network to game_manager so send_score works
            self.game.network = self.network
            self.message = f"Connected to server at {addr}"
            self.message_timer = 180
            if self.audio:
                self.audio.speak(f"Connected to server at {addr}")
        else:
            self.message = f"Failed to connect to {addr}"
            self.message_timer = 180
            if self.audio:
                self.audio.speak(f"Failed to connect to {addr}")

    def _on_score_submitted(self, msg):
        rank = msg.get('rank', 0)
        total = msg.get('total_scores', 0)
        score = msg.get('score', 0)
        self.message = f"Score {score} submitted! Rank: {rank} of {total}"
        self.message_timer = 300
        if self.audio:
            self.audio.speak(f"Score {score} submitted. Your rank is {rank} out of {total}")

    def _on_score_list(self, msg):
        scores = msg.get('scores', [])
        if scores:
            lines = ["Top scores:"]
            for i, s in enumerate(scores[:10]):
                lines.append(f"{i+1}. {s['name']}: {s['score']}")
            self.message = "  ".join(lines[:3])
        else:
            self.message = "No scores yet"
        self.message_timer = 300
        if self.audio:
            self.audio.speak(self.message)

    def _on_login_ok(self, msg):
        self.message = "Login successful!"
        self.message_timer = 180

    def _on_game_state(self, msg):
        """Update game state from server."""
        state = msg.get('state', {})
        # Update local model from server state
        # (This would update planets, players, etc.)
        pass

    def _on_chat(self, msg):
        sender = msg.get('sender', 'Unknown')
        text = msg.get('text', '')
        self.message = f"{sender}: {text}"
        self.message_timer = 300
        self.audio.speak(self.message)

    def _on_error(self, msg):
        self.message = f"Error: {msg.get('text', 'Unknown')}"
        self.message_timer = 180


def main():
    """Main entry point."""
    client = LordsClient()
    client.run()


if __name__ == "__main__":
    main()
