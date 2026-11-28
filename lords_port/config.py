"""
Game configuration and constants.

All values are derived from the original game documentation (help.txt)
and reverse engineering of lords.exe with rea + Ghidra.
"""

import os
import json

# ── Paths ──────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(BASE_DIR, "audio")
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

# ── Game Board ─────────────────────────────────────────────────────────
BOARD_SIZE = 65                # positions 0..64 (0 = base, arranged in a circle)
BASE_POSITION = 0
STARTING_CASH = 3000           # each player starts with 3000 coins
MAX_PLAYERS = 6
MIN_ONLINE_PARTNERS = 1
MAX_ONLINE_PARTNERS = 5

# ── Circle Completion Bonus ────────────────────────────────────────────
CIRCLE_COMPLETION_BONUS = 250  # coins added to cash when completing a circle
RESOURCE_CONSUMPTION_PER_CIRCLE = 25  # each planet loses 25 of each resource
RESOURCE_EARN_RATE = 2         # 2 coins per resource point consumed

# ── Planet Economy ─────────────────────────────────────────────────────
PLANET_PRICE_MIN = 150
PLANET_PRICE_MAX = 300
PLANET_RETURN_RATE = 0.5       # bank pays half purchase price when returning
RENT_PER_PLANET = 20           # rent paid when landing on owned planet
RENT_TELEPORT_TRUCK = 40       # fixed rent for teleport/truck stations
MAX_RESOURCE = 100             # max resource points per planet
RESOURCE_COST = 1              # 1 coin per resource point

# ── Ship Resource Costs (per point) ────────────────────────────────────
SHIP_RESOURCE_COST_BASE = 1     # on base or own planets
SHIP_RESOURCE_COST_MARKET = 2   # on market
SHIP_RESOURCE_COST_OTHER = 3    # on other planets

# ── S.O.S. ─────────────────────────────────────────────────────────────
SOS_COST = 100                 # cost to use S.O.S to return to base

# ── Teleport / Truck ───────────────────────────────────────────────────
TELEPORT_COST = 30             # cost to teleport (if not owner)
TRUCK_COST = 50                # cost to order space truck (if not owner)

# ── Bank / Loan ────────────────────────────────────────────────────────
MAX_LOAN = 3000
LOAN_CASH_LIMIT = 500          # can't get loan if cash > 500
BANK_TRANSFER_MIN = 100
BANK_TRANSFER_MAX = 1000

# ── Combat ─────────────────────────────────────────────────────────────
ENEMY_CASH_LOSS_RATE = 0.5     # lose half cash if enemy beats you

# ── Planet Types (15 kinds) ────────────────────────────────────────────
class PlanetType:
    BASE = "base"
    OXYGEN = "oxygen"
    WOOD = "wood"
    OCEAN = "ocean"
    RAIN = "rain"
    RESTAURANT = "restaurant"
    SPORT = "sport"
    MARKET = "market"
    AGRICULTURE = "agriculture"
    FACTORY = "factory"
    MINE = "mine"
    SAVANNAH = "savannah"
    SYNTHESIS = "synthesis"
    TELEPORT = "teleport"
    TRUCK = "truck"

# Count of each planet type on the board
PLANET_COUNTS = {
    PlanetType.BASE: 1,
    PlanetType.TELEPORT: 10,
    PlanetType.TRUCK: 6,
    # 11 home planet types, 4 each = 44; plus 4 markets = 48 non-special
    # Total: 1 + 10 + 6 + 44 + 4 = 65
    PlanetType.MARKET: 4,
    PlanetType.OXYGEN: 4,
    PlanetType.WOOD: 4,
    PlanetType.OCEAN: 4,
    PlanetType.RAIN: 4,
    PlanetType.RESTAURANT: 4,
    PlanetType.SPORT: 4,
    PlanetType.AGRICULTURE: 4,
    PlanetType.FACTORY: 4,
    PlanetType.MINE: 4,
    PlanetType.SAVANNAH: 4,
    PlanetType.SYNTHESIS: 4,
}

# Resources each home planet type produces (2 kinds each)
# 6 resources: fuel, machines, oxygen, water, food, weapons
class Resource:
    FUEL = "fuel"
    MACHINES = "machines"
    OXYGEN = "oxygen"
    WATER = "water"
    FOOD = "food"
    WEAPONS = "weapons"

ALL_RESOURCES = [Resource.FUEL, Resource.MACHINES, Resource.OXYGEN,
                 Resource.WATER, Resource.FOOD, Resource.WEAPONS]

# Which 2 resources each home planet type needs
PLANET_RESOURCES = {
    PlanetType.OXYGEN:      [Resource.OXYGEN, Resource.WATER],
    PlanetType.WOOD:        [Resource.FUEL, Resource.FOOD],
    PlanetType.OCEAN:       [Resource.WATER, Resource.FOOD],
    PlanetType.RAIN:        [Resource.WATER, Resource.MACHINES],
    PlanetType.RESTAURANT:  [Resource.FOOD, Resource.FUEL],
    PlanetType.SPORT:       [Resource.MACHINES, Resource.WEAPONS],
    PlanetType.AGRICULTURE: [Resource.FOOD, Resource.WATER],
    PlanetType.FACTORY:     [Resource.MACHINES, Resource.FUEL],
    PlanetType.MINE:        [Resource.MACHINES, Resource.FUEL],
    PlanetType.SAVANNAH:    [Resource.FOOD, Resource.WATER],
    PlanetType.SYNTHESIS:   [Resource.MACHINES, Resource.OXYGEN],
    PlanetType.TELEPORT:    [Resource.FUEL, Resource.MACHINES],
    PlanetType.TRUCK:       [Resource.FUEL, Resource.MACHINES],
    PlanetType.MARKET:      ALL_RESOURCES,  # market needs all 6
}

# ── Movement Types (5 kinds) ───────────────────────────────────────────
class MovementType:
    METEORITES = 1    # avoid meteorites with left/right arrows
    GALAXY_CURVES = 2 # drive between beacons, match engine power 1-4
    MAZE_OF_TIME = 3  # turn left/right based on horn direction
    LIGHT_JUMP = 4    # black holes: select power 1-3, hit enter
    PULSARS = 5       # turn shield left/right/front based on pulsar sound

# ── Enemy Types (3 kinds) ──────────────────────────────────────────────
class EnemyType:
    GALAXY_MONSTER = 1  # target with arrows, shoot with enter
    GALAXY_PIRATE = 2   # target + select laser power 1-3, shoot
    ENEMY_ROBOT = 3     # wait until close, press enter N times

# ── Game States ────────────────────────────────────────────────────────
class GameState:
    MENU = "menu"
    CLIP = "clip"
    GAMEPLAY = "gameplay"
    PAUSE = "pause"
    GAME_OVER = "game_over"

# ── Difficulty ─────────────────────────────────────────────────────────
class Difficulty:
    EASY = 1
    NORMAL = 2
    HARD = 3

# ── Menu Types ─────────────────────────────────────────────────────────
class MenuType:
    MAIN = "main"
    PLANET = "planet"
    SHIP = "ship"
    MONEY = "money"

# ── Network / Server ───────────────────────────────────────────────────
DEFAULT_SERVER_HOST = "127.0.0.1"
DEFAULT_SERVER_PORT = 5555
DEFAULT_SERVER_ADDR = f"{DEFAULT_SERVER_HOST}:{DEFAULT_SERVER_PORT}"

# ── Display ────────────────────────────────────────────────────────────
WINDOW_WIDTH = 1024
WINDOW_HEIGHT = 768
FPS = 60

# Colors (for visual representation; the original game is audio-only
# but we add visual feedback for accessibility)
COLOR_BG = (10, 10, 30)
COLOR_TEXT = (220, 220, 240)
COLOR_HIGHLIGHT = (100, 200, 255)
COLOR_GREEN = (100, 255, 100)
COLOR_RED = (255, 100, 100)
COLOR_YELLOW = (255, 255, 100)
COLOR_PANEL = (30, 30, 60)


def load_config():
    """Load user configuration from config.json."""
    defaults = {
        "server_address": DEFAULT_SERVER_ADDR,
        "player_name": "Player",
        "volume": 0.7,
        "difficulty": Difficulty.NORMAL,
        "tts_fallback": True,
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                defaults.update(json.load(f))
        except Exception:
            pass
    return defaults


def save_config(cfg):
    """Save user configuration to config.json."""
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f, indent=2)
        return True
    except Exception:
        return False
