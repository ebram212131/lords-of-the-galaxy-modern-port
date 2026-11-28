"""
Menu system for the Lords of the Galaxy port.

Menus:
  - Main menu: Game, Game Manager, Learn Sounds, Training, Send Score,
               Test Speakers, Get ID, Quit
  - Planet menu: Buy planet, Return planet, Buy fuel/machines/oxygen/
                 water/food/weapons, Get status, Close
  - Ship menu: Move to next planet, Buy resources, Get status,
               S.O.S, Teleport (on teleport), Order truck (on truck), Close
  - Money menu: Check cash, Check bank, Check loan, Send/Get money,
                Get/Repay loan (base only), Exchange (non-base), Close
"""

from dataclasses import dataclass, field
from typing import List, Optional, Callable
import config as cfg


@dataclass
class MenuItem:
    """A single menu item."""
    label: str
    action: str            # action identifier
    submenu: Optional[str] = None  # submenu type if applicable
    enabled: bool = True
    sound: Optional[str] = None    # audio file to play on focus


@dataclass
class Menu:
    """A menu with navigable items."""
    title: str
    items: List[MenuItem] = field(default_factory=list)
    selected_index: int = 0
    parent: Optional[str] = None

    def current_item(self) -> Optional[MenuItem]:
        if 0 <= self.selected_index < len(self.items):
            return self.items[self.selected_index]
        return None

    def move_up(self):
        """Move selection up (wrap around)."""
        self.selected_index = (self.selected_index - 1) % len(self.items)

    def move_down(self):
        """Move selection down (wrap around)."""
        self.selected_index = (self.selected_index + 1) % len(self.items)

    def select(self) -> Optional[MenuItem]:
        """Return the currently selected item."""
        return self.current_item()


class MenuBuilder:
    """Builds menus based on current game state."""

    @staticmethod
    def build_main_menu() -> Menu:
        """Build the main menu."""
        items = [
            MenuItem("Game", "start_game", sound="menu/game.wav"),
            MenuItem("Game Manager", "game_manager", sound="menu/g_m.wav"),
            MenuItem("Learn Game Sounds", "learn_sounds", sound="menu/learn.wav"),
            MenuItem("Training", "training", sound="menu/train.wav"),
            MenuItem("Send Score", "send_score", sound="menu/send_score.wav"),
            MenuItem("Test Speakers", "test_speakers", sound="menu/test_speakers.wav"),
            MenuItem("Get ID", "get_id", sound="menu/get_id.wav"),
            MenuItem("Quit Game", "quit", sound="menu/QUIT.wav"),
        ]
        return Menu(title="Main Menu", items=items)

    @staticmethod
    def build_planet_menu(planet, player) -> Menu:
        """Build the planet menu based on planet type and ownership."""
        items = []

        if not planet.is_base:
            # Buy planet (if free)
            if planet.is_free:
                items.append(MenuItem("Buy Planet", "buy_planet", sound="menu/Bgrn.wav"))

            # Return planet (if owned)
            if planet.owner == player.name:
                items.append(MenuItem("Return Planet to Bank", "return_planet"))

            # Buy resources for planet (if owned)
            if planet.owner == player.name and planet.is_home:
                for r in planet.get_needed_resources():
                    items.append(MenuItem(f"Buy {r}", f"buy_planet_resource:{r}"))

            # Get status (if owned)
            if planet.owner == player.name:
                items.append(MenuItem("Get Status", "planet_status"))

            # Sell products (if owned home planet)
            if planet.owner == player.name and planet.is_home:
                items.append(MenuItem("Sell Products", "sell_products"))

        items.append(MenuItem("Close Menu", "close_menu"))
        return Menu(title=f"Planet Menu - {planet.planet_type} {planet.position}", items=items)

    @staticmethod
    def build_ship_menu(planet, player) -> Menu:
        """Build the ship menu based on planet type."""
        items = []

        # Move to next planet
        items.append(MenuItem("Move to Next Planet", "move_next"))

        # Buy resources for ship
        if planet.is_base or planet.is_market:
            # All resources available
            for r in cfg.ALL_RESOURCES:
                items.append(MenuItem(f"Buy {r}", f"buy_ship_resource:{r}"))
        elif planet.is_home or planet.is_teleport or planet.is_truck:
            # Only 2 resources available
            for r in planet.get_needed_resources()[:2]:
                items.append(MenuItem(f"Buy {r}", f"buy_ship_resource:{r}"))

        # Get status
        items.append(MenuItem("Get Status", "ship_status"))

        # S.O.S (available on all planets except base)
        if not planet.is_base:
            items.append(MenuItem("S.O.S", "sos"))

        # Teleport (only on teleport stations)
        if planet.is_teleport:
            items.append(MenuItem("Teleport", "teleport", submenu="teleport_dest"))

        # Order space truck (only on truck stations)
        if planet.is_truck:
            items.append(MenuItem("Order Space Truck", "order_truck", submenu="truck_dest"))

        items.append(MenuItem("Close Menu", "close_menu"))
        return Menu(title=f"Ship Menu - {planet.planet_type} {planet.position}", items=items)

    @staticmethod
    def build_money_menu(planet, player) -> Menu:
        """Build the money menu."""
        items = []

        # Available on all planets
        items.append(MenuItem("Check Cash", "check_cash"))
        items.append(MenuItem("Check Bank Account", "check_bank"))
        items.append(MenuItem("Check Loan", "check_loan"))

        if planet.is_base:
            # Base-only items
            items.append(MenuItem("Send Money to Bank", "send_to_bank", submenu="amount"))
            items.append(MenuItem("Get Money from Bank", "get_from_bank", submenu="amount"))
            items.append(MenuItem("Get Loan", "get_loan", submenu="amount"))
            items.append(MenuItem("Repay Loan", "repay_loan", submenu="amount"))
        else:
            # Non-base: exchange
            items.append(MenuItem("Exchange", "exchange"))

        items.append(MenuItem("Close Menu", "close_menu"))
        return Menu(title="Money Menu", items=items)

    @staticmethod
    def build_amount_submenu(action) -> Menu:
        """Build a submenu for selecting an amount (100-1000)."""
        amounts = [100, 200, 300, 500, 1000]
        items = [MenuItem(f"{a} coins", f"{action}:{a}") for a in amounts]
        items.append(MenuItem("Cancel", "cancel"))
        return Menu(title="Select Amount", items=items)

    @staticmethod
    def build_teleport_submenu() -> Menu:
        """Build teleport destination submenu."""
        items = [
            MenuItem("Base", "teleport_to:base"),
            MenuItem("Market", "teleport_to:market"),
            MenuItem("Truck Station", "teleport_to:truck"),
            MenuItem("Cancel", "cancel"),
        ]
        return Menu(title="Teleport Destination", items=items)

    @staticmethod
    def build_difficulty_menu() -> Menu:
        """Build difficulty selection menu."""
        items = [
            MenuItem("Easy", "difficulty:1"),
            MenuItem("Normal", "difficulty:2"),
            MenuItem("Hard", "difficulty:3"),
            MenuItem("Cancel", "cancel"),
        ]
        return Menu(title="Select Difficulty", items=items)

    @staticmethod
    def build_quantity_submenu(resource_name) -> Menu:
        """Build a submenu for selecting resource quantity."""
        quantities = [10, 25, 50, 100]
        items = [MenuItem(f"{q} units", f"quantity:{q}") for q in quantities]
        items.append(MenuItem("Cancel", "cancel"))
        return Menu(title=f"Buy {resource_name} - Quantity", items=items)

    @staticmethod
    def build_pause_menu() -> Menu:
        """Build the pause menu."""
        items = [
            MenuItem("Resume Game", "resume"),
            MenuItem("Return to Main Menu", "return_to_menu"),
            MenuItem("Quit Game", "quit"),
        ]
        return Menu(title="Pause Menu", items=items)

    @staticmethod
    def build_game_over_menu() -> Menu:
        """Build the game over menu."""
        items = [
            MenuItem("Play Again", "play_again"),
            MenuItem("Return to Main Menu", "return_to_menu"),
            MenuItem("Quit Game", "quit"),
        ]
        return Menu(title="Game Over", items=items)
