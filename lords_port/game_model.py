"""
Core game model: players, planets, and economic state.

This module implements the game board (65 planets in a circle),
player state (cash, bank, loan, ship resources, owned planets),
and the economic rules (buying/selling planets, resources, rent,
circle completion, banking, loans).
"""

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import config as cfg
from config import (PlanetType, Resource, Difficulty, GameState,
                    ALL_RESOURCES, PLANET_COUNTS, PLANET_RESOURCES)


@dataclass
class Planet:
    """A planet on the game board."""
    position: int                          # 0..64
    planet_type: str                       # PlanetType enum
    owner: Optional[str] = None            # player name or None (free)
    resources: Dict[str, int] = field(default_factory=dict)  # resource -> amount
    purchase_price: int = 0

    def __post_init__(self):
        if not self.resources:
            self.resources = {r: 0 for r in self.get_needed_resources()}

    def get_needed_resources(self):
        """Return the list of resources this planet type needs."""
        return PLANET_RESOURCES.get(self.planet_type, [])

    @property
    def is_base(self):
        return self.planet_type == PlanetType.BASE

    @property
    def is_free(self):
        return self.owner is None and not self.is_base

    @property
    def is_teleport(self):
        return self.planet_type == PlanetType.TELEPORT

    @property
    def is_truck(self):
        return self.planet_type == PlanetType.TRUCK

    @property
    def is_market(self):
        return self.planet_type == PlanetType.MARKET

    @property
    def is_home(self):
        return self.planet_type not in (PlanetType.BASE, PlanetType.TELEPORT,
                                        PlanetType.TRUCK, PlanetType.MARKET)


@dataclass
class Player:
    """A player in the game (human or AI)."""
    name: str
    is_human: bool = False
    cash: int = cfg.STARTING_CASH
    bank: int = 0
    loan: int = 0
    position: int = cfg.BASE_POSITION
    ship_resources: Dict[str, int] = field(default_factory=dict)
    owned_planets: List[int] = field(default_factory=list)  # positions
    circles_completed: int = 0
    is_alive: bool = True
    # AI state
    ai_difficulty: int = Difficulty.NORMAL

    def __post_init__(self):
        if not self.ship_resources:
            self.ship_resources = {r: 50 for r in ALL_RESOURCES}

    @property
    def net_worth(self):
        """Total money = cash + bank - loan."""
        return self.cash + self.bank - self.loan

    @property
    def can_move(self):
        """Check if ship has all resources to move."""
        return all(v > 0 for v in self.ship_resources.values())

    def consume_resources_for_move(self):
        """Consume some resources when moving to next planet."""
        for r in ALL_RESOURCES:
            self.ship_resources[r] = max(0, self.ship_resources[r] - random.randint(3, 8))

    def pay(self, amount):
        """Pay from cash. Returns True if successful."""
        if self.cash >= amount:
            self.cash -= amount
            return True
        return False

    def receive(self, amount):
        """Receive cash."""
        self.cash += amount

    def take_damage(self, amount):
        """Lose cash from enemy attack (half of cash)."""
        loss = self.cash // 2
        self.cash -= loss
        return loss


class GameBoard:
    """The 65-planet game board arranged in a circle."""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.planets: List[Planet] = []
        self._generate_board()

    def _generate_board(self):
        """Generate the 65-planet board with types assigned to positions."""
        # Build the list of planet types
        types = []
        for ptype, count in PLANET_COUNTS.items():
            types.extend([ptype] * count)
        assert len(types) == cfg.BOARD_SIZE, f"Expected {cfg.BOARD_SIZE} planets, got {len(types)}"

        # Position 0 is always the base
        self.rng.shuffle(types)
        # Remove base from shuffled list and place at position 0
        types.remove(PlanetType.BASE)

        self.planets = []
        self.planets.append(Planet(position=0, planet_type=PlanetType.BASE))
        for i in range(1, cfg.BOARD_SIZE):
            ptype = types[i - 1]
            price = self.rng.randint(cfg.PLANET_PRICE_MIN, cfg.PLANET_PRICE_MAX)
            self.planets.append(Planet(position=i, planet_type=ptype, purchase_price=price))

    def get_planet(self, position):
        """Get planet at position (wraps around the circle)."""
        pos = position % cfg.BOARD_SIZE
        return self.planets[pos]

    def next_position(self, position, steps):
        """Move forward N steps on the circular board."""
        return (position + steps) % cfg.BOARD_SIZE

    def get_planets_owned_by(self, player_name):
        """Get all planets owned by a player."""
        return [p for p in self.planets if p.owner == player_name]

    def get_free_planets(self):
        """Get all free planets (not base, not owned)."""
        return [p for p in self.planets if p.is_free]

    def count_planet_type_owned(self, player_name, planet_type):
        """Count how many of a planet type a player owns."""
        return sum(1 for p in self.planets if p.owner == player_name and p.planet_type == planet_type)


class GameModel:
    """Main game state manager."""

    def __init__(self, player_name="Player", difficulty=Difficulty.NORMAL,
                 num_ai_players=5, seed=None):
        self.difficulty = difficulty
        self.board = GameBoard(seed=seed)
        self.players: Dict[str, Player] = {}
        self.human_name = player_name
        self.state = GameState.MENU
        self.current_player = player_name
        self.turn_order: List[str] = []
        self.message_log: List[str] = []
        self.winner: Optional[str] = None
        self._init_players(player_name, num_ai_players)

    def _init_players(self, human_name, num_ai):
        """Initialize players: 1 human + N AI."""
        self.players[human_name] = Player(name=human_name, is_human=True)
        self.turn_order.append(human_name)
        ai_names = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
        for i in range(min(num_ai, 5)):
            name = ai_names[i]
            self.players[name] = Player(name=name, is_human=False,
                                        ai_difficulty=self.difficulty)
            self.turn_order.append(name)

    # ── Planet Operations ──────────────────────────────────────────────
    def buy_planet(self, player_name, position):
        """Player buys a free planet. Returns (success, message)."""
        player = self.players[player_name]
        planet = self.board.get_planet(position)

        if planet.is_base:
            return False, "The base cannot be bought."
        if not planet.is_free:
            return False, f"This planet is owned by {planet.owner}."
        if player.cash < planet.purchase_price:
            return False, "Not enough cash to buy this planet."

        player.cash -= planet.purchase_price
        planet.owner = player_name
        player.owned_planets.append(position)
        return True, f"Planet {planet.planet_type} {position} purchased for {planet.purchase_price} coins."

    def return_planet(self, player_name, position):
        """Return a planet to the bank for half price."""
        player = self.players[player_name]
        planet = self.board.get_planet(position)

        if planet.owner != player_name:
            return False, "You don't own this planet."

        refund = planet.purchase_price // 2
        player.cash += refund
        planet.owner = None
        planet.resources = {r: 0 for r in planet.get_needed_resources()}
        player.owned_planets.remove(position)
        return True, f"Planet returned to bank. Received {refund} coins."

    def buy_planet_resource(self, player_name, position, resource_type, amount):
        """Buy resources for a planet (1 coin per point)."""
        player = self.players[player_name]
        planet = self.board.get_planet(position)

        if planet.owner != player_name:
            return False, "You don't own this planet."
        if resource_type not in planet.get_needed_resources():
            return False, f"This planet doesn't need {resource_type}."
        if planet.resources[resource_type] + amount > cfg.MAX_RESOURCE:
            return False, f"Maximum resource is {cfg.MAX_RESOURCE}."
        cost = amount * cfg.RESOURCE_COST
        if player.cash < cost:
            return False, "Not enough cash."

        player.cash -= cost
        planet.resources[resource_type] += amount
        return True, f"Bought {amount} {resource_type} for {cost} coins."

    def buy_ship_resource(self, player_name, position, resource_type, amount):
        """Buy resources for the ship. Price depends on planet type."""
        player = self.players[player_name]
        planet = self.board.get_planet(position)

        # Determine cost per point
        if planet.is_base or planet.owner == player_name:
            cost_per = cfg.SHIP_RESOURCE_COST_BASE
        elif planet.is_market:
            cost_per = cfg.SHIP_RESOURCE_COST_MARKET
        else:
            cost_per = cfg.SHIP_RESOURCE_COST_OTHER
            # On non-base/market planets, can only buy 2 kinds
            if resource_type not in planet.get_needed_resources()[:2]:
                return False, f"Cannot buy {resource_type} on this planet."

        cost = amount * cost_per
        if player.cash < cost:
            return False, "Not enough cash."

        player.cash -= cost
        player.ship_resources[resource_type] += amount
        return True, f"Bought {amount} {resource_type} for ship at {cost_per} coins each ({cost} total)."

    # ── Movement ───────────────────────────────────────────────────────
    def move_to_next_planet(self, player_name):
        """Start a movement: determine target and distance."""
        player = self.players[player_name]
        if not player.can_move:
            return None, "Your ship doesn't have enough resources to move!"

        # Random task: move 2-12 positions
        steps = random.randint(2, 12)
        target_pos = self.board.next_position(player.position, steps)
        target_planet = self.board.get_planet(target_pos)

        # Choose a random movement type (1-5)
        move_type = random.randint(1, 5)

        return {
            'steps': steps,
            'target_position': target_pos,
            'target_planet': target_planet,
            'movement_type': move_type,
            'start_position': player.position,
        }, f"Move to {target_planet.planet_type} {target_pos}, {steps} positions ahead."

    def complete_move(self, player_name, move_info, success):
        """Complete a movement after the mini-game."""
        player = self.players[player_name]
        player.consume_resources_for_move()

        if success:
            old_pos = player.position
            new_pos = move_info['target_position']
            player.position = new_pos

            # Check if we crossed the base (completed a circle)
            if new_pos <= old_pos or (old_pos + move_info['steps']) >= cfg.BOARD_SIZE:
                self._complete_circle(player_name)

            # Pay rent if landing on owned planet
            planet = self.board.get_planet(new_pos)
            if planet.owner and planet.owner != player_name:
                rent = cfg.RENT_TELEPORT_TRUCK if (planet.is_teleport or planet.is_truck) else cfg.RENT_PER_PLANET
                player.cash -= rent
                self.players[planet.owner].bank += rent
                return f"Landed on {planet.planet_type} {new_pos} owned by {planet.owner}. Paid {rent} coins rent."
            return f"Landed on {planet.planet_type} {new_pos}."
        else:
            # Failed the mini-game: land on a random nearby planet
            offset = random.choice([-1, 1])
            new_pos = (move_info['target_position'] + offset) % cfg.BOARD_SIZE
            player.position = new_pos
            planet = self.board.get_planet(new_pos)
            return f"Failed to reach target. Landed on {planet.planet_type} {new_pos} instead."

    def _complete_circle(self, player_name):
        """Handle circle completion: earnings + bonus."""
        player = self.players[player_name]
        player.circles_completed += 1

        # Get earnings from owned planets
        total_earnings = 0
        for pos in player.owned_planets:
            planet = self.board.get_planet(pos)
            for r in planet.get_needed_resources():
                if planet.resources[r] >= cfg.RESOURCE_CONSUMPTION_PER_CIRCLE:
                    planet.resources[r] -= cfg.RESOURCE_CONSUMPTION_PER_CIRCLE
                    total_earnings += cfg.RESOURCE_CONSUMPTION_PER_CIRCLE * cfg.RESOURCE_EARN_RATE

        player.bank += total_earnings
        player.cash += cfg.CIRCLE_COMPLETION_BONUS

        self.message_log.append(
            f"{player_name} completed a circle! Earnings: {total_earnings}, Bonus: {cfg.CIRCLE_COMPLETION_BONUS}"
        )

    def use_sos(self, player_name):
        """Use S.O.S to return to base (costs 100 coins)."""
        player = self.players[player_name]
        if player.cash >= cfg.SOS_COST:
            player.cash -= cfg.SOS_COST
        else:
            player.loan += cfg.SOS_COST  # add to loan if can't pay
        player.position = cfg.BASE_POSITION
        return f"S.O.S used. Returned to base. Cost: {cfg.SOS_COST} coins."

    def teleport(self, player_name, destination_type):
        """Teleport from a teleport station."""
        player = self.players[player_name]
        planet = self.board.get_planet(player.position)

        if not planet.is_teleport:
            return False, "You must be on a teleport station to teleport."

        # Find destination
        dest_pos = None
        if destination_type == "base":
            dest_pos = cfg.BASE_POSITION
        elif destination_type == "market":
            markets = [p for p in self.board.planets if p.is_market]
            if markets:
                dest_pos = self.rng.choice(markets).position
        elif destination_type == "truck":
            trucks = [p for p in self.board.planets if p.is_truck]
            if trucks:
                dest_pos = self.rng.choice(trucks).position

        if dest_pos is None:
            return False, "No destination found."

        # Cost
        if planet.owner != player_name:
            if player.cash < cfg.TELEPORT_COST:
                return False, "Not enough cash to teleport."
            player.cash -= cfg.TELEPORT_COST

        player.position = dest_pos
        return True, f"Teleported to position {dest_pos}."

    def order_truck(self, player_name, destination_pos):
        """Order a space truck from a truck station."""
        player = self.players[player_name]
        planet = self.board.get_planet(player.position)

        if not planet.is_truck:
            return False, "You must be on a truck station to order a truck."

        # Can't order to another truck station
        dest_planet = self.board.get_planet(destination_pos)
        if dest_planet.is_truck:
            return False, "Cannot order truck to another truck station."

        # Cost
        if planet.owner != player_name:
            if player.cash < cfg.TRUCK_COST:
                return False, "Not enough cash to order truck."
            player.cash -= cfg.TRUCK_COST

        player.position = destination_pos
        return True, f"Truck delivered you to position {destination_pos}."

    # ── Banking ────────────────────────────────────────────────────────
    def send_to_bank(self, player_name, amount):
        """Transfer cash to bank account."""
        player = self.players[player_name]
        if amount < cfg.BANK_TRANSFER_MIN or amount > cfg.BANK_TRANSFER_MAX:
            return False, f"Amount must be {cfg.BANK_TRANSFER_MIN}-{cfg.BANK_TRANSFER_MAX}."
        if player.cash < amount:
            return False, "Not enough cash."
        player.cash -= amount
        player.bank += amount
        return True, f"Sent {amount} coins to bank."

    def get_from_bank(self, player_name, amount):
        """Withdraw from bank account."""
        player = self.players[player_name]
        if amount < cfg.BANK_TRANSFER_MIN or amount > cfg.BANK_TRANSFER_MAX:
            return False, f"Amount must be {cfg.BANK_TRANSFER_MIN}-{cfg.BANK_TRANSFER_MAX}."
        if player.bank < amount:
            return False, "Not enough in bank."
        player.bank -= amount
        player.cash += amount
        return True, f"Withdrew {amount} coins from bank."

    def get_loan(self, player_name, amount):
        """Take a loan from the bank."""
        player = self.players[player_name]
        if player.cash > cfg.LOAN_CASH_LIMIT:
            return False, f"Cannot get loan if cash > {cfg.LOAN_CASH_LIMIT}."
        if player.loan + amount > cfg.MAX_LOAN:
            return False, f"Maximum loan is {cfg.MAX_LOAN}."
        player.loan += amount
        player.cash += amount
        return True, f"Got a loan of {amount} coins."

    def repay_loan(self, player_name, amount):
        """Repay part of the loan."""
        player = self.players[player_name]
        if player.loan < amount:
            amount = player.loan
        if player.cash < amount:
            return False, "Not enough cash."
        player.cash -= amount
        player.loan -= amount
        return True, f"Repaid {amount} coins of loan."

    def exchange_money(self, player_name):
        """Exchange money on a non-base planet (random gain/loss)."""
        player = self.players[player_name]
        # Random: 50% chance gain, 50% chance lose
        factor = random.choice([0.5, 0.7, 1.3, 1.7])
        new_cash = int(player.cash * factor)
        diff = new_cash - player.cash
        player.cash = new_cash
        if diff > 0:
            return True, f"Exchange successful! Gained {diff} coins."
        else:
            return True, f"Exchange lost {-diff} coins."

    # ── Combat ─────────────────────────────────────────────────────────
    def enemy_attack(self, player_name, enemy_type, player_won):
        """Handle an enemy attack result."""
        player = self.players[player_name]
        if player_won:
            # Reward: coins per enemy killed
            reward = {1: 50, 2: 70, 3: 100}.get(enemy_type, 50)
            player.cash += reward
            return True, f"You defeated the enemy! Earned {reward} coins."
        else:
            loss = player.take_damage(0)  # loses half cash
            return False, f"Enemy defeated you! Lost {loss} coins (half your cash)."

    # ── Win Condition ──────────────────────────────────────────────────
    def check_game_over(self):
        """Check if all planets are sold and determine winner."""
        free = self.board.get_free_planets()
        if not free:
            # Game over: player with most net worth wins
            winner = max(self.players.values(), key=lambda p: p.net_worth)
            self.winner = winner.name
            self.state = GameState.GAME_OVER
            return True
        return False

    # ── AI Turn ────────────────────────────────────────────────────────
    def ai_turn(self, ai_name):
        """Simple AI logic for a computer-controlled player."""
        player = self.players[ai_name]
        if not player.is_alive:
            return

        # AI buys resources if low
        for r in ALL_RESOURCES:
            if player.ship_resources[r] < 20:
                # Try to buy at current position
                planet = self.board.get_planet(player.position)
                if planet.is_base or planet.owner == ai_name or planet.is_market:
                    self.buy_ship_resource(ai_name, player.position, r, 30)

        # AI buys free planets if has cash
        if player.cash > 400:
            free_planets = self.board.get_free_planets()
            # Find a planet near current position
            for p in free_planets:
                if abs(p.position - player.position) <= 5 and p.purchase_price <= player.cash:
                    self.buy_planet(ai_name, p.position)
                    break

        # AI moves
        if player.can_move:
            move_info, msg = self.move_to_next_planet(ai_name)
            if move_info:
                # AI has 60-80% chance of success based on difficulty
                success_rate = 0.5 + 0.1 * player.ai_difficulty
                success = random.random() < success_rate
                self.complete_move(ai_name, move_info, success)

                # Random enemy attack (not on base)
                if player.position != cfg.BASE_POSITION and random.random() < 0.3:
                    enemy_type = random.randint(1, 3)
                    won = random.random() < 0.5
                    self.enemy_attack(ai_name, enemy_type, won)

    def get_state_snapshot(self):
        """Return a serializable snapshot of the game state (for networking)."""
        return {
            'players': {
                name: {
                    'name': p.name,
                    'cash': p.cash,
                    'bank': p.bank,
                    'loan': p.loan,
                    'position': p.position,
                    'ship_resources': p.ship_resources,
                    'owned_planets': p.owned_planets,
                    'circles_completed': p.circles_completed,
                    'is_alive': p.is_alive,
                }
                for name, p in self.players.items()
            },
            'planets': [
                {
                    'position': p.position,
                    'type': p.planet_type,
                    'owner': p.owner,
                    'resources': p.resources,
                    'price': p.purchase_price,
                }
                for p in self.board.planets
            ],
            'state': self.state,
            'current_player': self.current_player,
            'winner': self.winner,
            'difficulty': self.difficulty,
        }
