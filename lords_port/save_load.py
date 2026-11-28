"""
Game save/load system.

Implements the game.dat format for offline game persistence.
Compatible with the original game's save format conceptually.
"""

import os
import json
import time
from typing import Optional
import config as cfg


class GameSave:
    """Handles saving and loading offline games."""

    def __init__(self, save_dir=None):
        self.save_dir = save_dir or os.path.join(cfg.BASE_DIR, 'saves')
        os.makedirs(self.save_dir, exist_ok=True)

    def save_game(self, model, filename='game.dat') -> bool:
        """Save the current game state to a file."""
        try:
            path = os.path.join(self.save_dir, filename)
            data = {
                'version': 1,
                'timestamp': time.time(),
                'difficulty': model.difficulty,
                'state': model.state,
                'current_player': model.current_player,
                'human_name': model.human_name,
                'players': {},
                'planets': [],
                'message_log': model.message_log[-50:],  # last 50 messages
            }

            # Save players
            for name, p in model.players.items():
                data['players'][name] = {
                    'name': p.name,
                    'is_human': p.is_human,
                    'cash': p.cash,
                    'bank': p.bank,
                    'loan': p.loan,
                    'position': p.position,
                    'ship_resources': dict(p.ship_resources),
                    'owned_planets': list(p.owned_planets),
                    'circles_completed': p.circles_completed,
                    'is_alive': p.is_alive,
                }

            # Save planets
            for planet in model.board.planets:
                data['planets'].append({
                    'position': planet.position,
                    'type': planet.planet_type,
                    'owner': planet.owner,
                    'resources': dict(planet.resources),
                    'purchase_price': planet.purchase_price,
                })

            with open(path, 'w') as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            print(f"[Save] Error: {e}")
            return False

    def load_game(self, filename='game.dat') -> Optional[dict]:
        """Load a game state from a file. Returns the data dict or None."""
        try:
            path = os.path.join(self.save_dir, filename)
            if not os.path.exists(path):
                return None
            with open(path, 'r') as f:
                data = json.load(f)
            return data
        except Exception as e:
            print(f"[Load] Error: {e}")
            return None

    def list_saves(self):
        """List all saved games."""
        saves = []
        for f in os.listdir(self.save_dir):
            if f.endswith('.dat'):
                path = os.path.join(self.save_dir, f)
                stat = os.stat(path)
                saves.append({
                    'filename': f,
                    'size': stat.st_size,
                    'modified': stat.st_mtime,
                })
        return sorted(saves, key=lambda s: s['modified'], reverse=True)

    def delete_save(self, filename) -> bool:
        """Delete a save file."""
        try:
            path = os.path.join(self.save_dir, filename)
            if os.path.exists(path):
                os.remove(path)
                return True
            return False
        except Exception:
            return False


class ScoreSystem:
    """Local score tracking (replaces vipgameszone.com top1.php)."""

    def __init__(self, scores_file=None):
        self.scores_file = scores_file or os.path.join(cfg.BASE_DIR, 'scores.json')
        self.scores = []
        self._load()

    def _load(self):
        """Load scores from file."""
        try:
            if os.path.exists(self.scores_file):
                with open(self.scores_file, 'r') as f:
                    self.scores = json.load(f)
        except Exception:
            self.scores = []

    def _save(self):
        """Save scores to file."""
        try:
            with open(self.scores_file, 'w') as f:
                json.dump(self.scores, f, indent=2)
        except Exception:
            pass

    def add_score(self, player_name, score, difficulty=1):
        """Add a new score entry."""
        entry = {
            'name': player_name,
            'score': score,
            'difficulty': difficulty,
            'date': time.strftime('%Y-%m-%d %H:%M:%S'),
            'timestamp': time.time(),
        }
        self.scores.append(entry)
        self.scores.sort(key=lambda s: s['score'], reverse=True)
        self.scores = self.scores[:100]  # keep top 100
        self._save()
        return entry

    def get_top_scores(self, count=10):
        """Get the top N scores."""
        return self.scores[:count]

    def get_player_best(self, player_name):
        """Get a player's best score."""
        player_scores = [s for s in self.scores if s['name'] == player_name]
        if player_scores:
            return max(player_scores, key=lambda s: s['score'])
        return None

    def calculate_score(self, player):
        """Calculate a player's score (net worth + bonuses)."""
        base = player.net_worth
        circle_bonus = player.circles_completed * 500
        planet_bonus = len(player.owned_planets) * 100
        return base + circle_bonus + planet_bonus


class ConfigCompat:
    """Compatibility with original config.dat format.

    The original lordsCfg.exe writes config.dat as 4 lines:
      <first_name>
      <last_name>
      <email>
      <login>  (max 6 chars, alphanumeric)
    """

    @staticmethod
    def read_config_dat(path='config.dat'):
        """Read the original config.dat format."""
        try:
            with open(path, 'r') as f:
                lines = f.read().strip().split('\n')
            if len(lines) >= 4:
                return {
                    'first_name': lines[0].strip(),
                    'last_name': lines[1].strip(),
                    'email': lines[2].strip(),
                    'login': lines[3].strip(),
                }
        except Exception:
            pass
        return None

    @staticmethod
    def write_config_dat(data, path='config.dat'):
        """Write config in the original config.dat format."""
        try:
            with open(path, 'w') as f:
                f.write(f"{data.get('first_name', '')}\n")
                f.write(f"{data.get('last_name', '')}\n")
                f.write(f"{data.get('email', '')}\n")
                f.write(f"{data.get('login', '')[:6]}\n")
            return True
        except Exception:
            return False

    @staticmethod
    def validate_login(login):
        """Validate login (alphanumeric, max 6 chars)."""
        if not login or len(login) > 6:
            return False
        return login.isalnum()
