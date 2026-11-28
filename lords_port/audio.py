"""
Audio manager for the Lords of the Galaxy port.

Plays decoded WAV files (originally .vgz format, decoded by subtracting
0x7d from each byte). Uses prismatoid (Prism) for text-to-speech fallback
when audio files are missing.

Prism is a platform-agnostic TTS library that automatically picks the best
backend (screen reader if running, otherwise a speech engine).
"""

import os
import threading
import wave
import config as cfg


class AudioManager:
    """Manages all audio playback for the game."""

    def __init__(self, audio_dir=None, volume=0.7, tts_fallback=True):
        self.audio_dir = audio_dir or cfg.AUDIO_DIR
        self.volume = volume
        self.tts_fallback = tts_fallback
        self._cache = {}       # name -> pygame.Sound
        self._prism_context = None
        self._prism_backend = None
        self._prism_lock = threading.Lock()
        self._initialized = False
        self._init_pygame_mixer()
        if self.tts_fallback:
            self._init_prism()

    def _init_pygame_mixer(self):
        """Initialize pygame mixer for audio playback."""
        try:
            import pygame
            pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            pygame.mixer.music.set_volume(self.volume)
            self._initialized = True
        except Exception as e:
            print(f"[Audio] pygame.mixer init failed: {e}")
            self._initialized = False

    def _init_prism(self):
        """Initialize Prism TTS backend."""
        try:
            import prism
            self._prism_context = prism.Context()
            self._prism_backend = self._prism_context.create_best()
            if self._prism_backend:
                print(f"[Audio] Prism TTS backend: {self._prism_backend.name}")
            else:
                print("[Audio] No Prism TTS backend available")
        except Exception as e:
            print(f"[Audio] Prism init failed: {e}")
            self._prism_backend = None

    def _get_sound(self, relative_path):
        """Load and cache a sound from the audio directory."""
        if relative_path in self._cache:
            return self._cache[relative_path]

        # Build full path (convert backslash paths from original game)
        clean_path = relative_path.replace("\\", "/").replace(".vgz", ".wav")
        # Handle case sensitivity - the original game uses mixed case
        full_path = os.path.join(self.audio_dir, clean_path)
        if not os.path.exists(full_path):
            # Try lowercase
            full_path = os.path.join(self.audio_dir, clean_path.lower())
        if not os.path.exists(full_path):
            # Try with original case from directory listing
            parts = clean_path.split("/")
            cur = self.audio_dir
            for part in parts:
                found = None
                if os.path.isdir(cur):
                    for f in os.listdir(cur):
                        if f.lower() == part.lower():
                            found = os.path.join(cur, f)
                            break
                if found:
                    cur = found
                else:
                    cur = os.path.join(cur, part)
            full_path = cur

        if os.path.exists(full_path):
            try:
                import pygame
                snd = pygame.mixer.Sound(full_path)
                snd.set_volume(self.volume)
                self._cache[relative_path] = snd
                return snd
            except Exception as e:
                print(f"[Audio] Failed to load {full_path}: {e}")

        return None

    def play(self, relative_path, block=False):
        """Play a sound file. Returns the channel or None."""
        snd = self._get_sound(relative_path)
        if snd:
            ch = snd.play()
            if block and ch:
                import pygame
                while ch.get_busy():
                    pygame.time.delay(50)
            return ch
        # If sound not found and TTS enabled, speak the filename
        if self.tts_fallback:
            name = os.path.splitext(os.path.basename(relative_path))[0]
            self.speak(name.replace("_", " "))
        return None

    def play_sequence(self, paths):
        """Play multiple sounds in sequence (blocking)."""
        for p in paths:
            self.play(p, block=True)

    def speak(self, text):
        """Speak text using Prism TTS."""
        if not self.tts_fallback:
            return
        if not self._prism_backend:
            return
        try:
            with self._prism_lock:
                # interrupt=True to stop previous speech
                self._prism_backend.speak(text, interrupt=True)
        except Exception as e:
            print(f"[Audio] Prism speak failed: {e}")

    def set_volume(self, vol):
        """Set master volume (0.0 to 1.0)."""
        self.volume = max(0.0, min(1.0, vol))
        if self._initialized:
            import pygame
            pygame.mixer.music.set_volume(self.volume)
        for snd in self._cache.values():
            snd.set_volume(self.volume)

    def stop_all(self):
        """Stop all currently playing sounds."""
        if self._initialized:
            import pygame
            pygame.mixer.stop()

    # ── Convenience methods for common sounds ──────────────────────────
    def play_menu_sound(self, name):
        """Play a menu sound (e.g., 'game', 'quit', 'learn')."""
        return self.play(f"menu/{name}.wav")

    def play_score_sound(self, digit):
        """Play a score digit sound."""
        return self.play(f"score/{digit}.wav")

    def play_enemy_sound(self, enemy_type, name):
        """Play an enemy sound. enemy_type: 1=monster, 2=monster2, 3=pirate."""
        return self.play(f"enemy/{enemy_type}/{name}.wav")

    def play_move_sound(self, move_type, name):
        """Play a movement sound."""
        return self.play(f"move/{move_type}/{name}.wav")

    def play_game_sound(self, name):
        """Play a game sound."""
        return self.play(f"game/{name}.wav")

    def play_help_sound(self, category, name=None):
        """Play a help sound."""
        if name is not None:
            return self.play(f"help/{category}/{name}.wav")
        return self.play(f"help/{category}.wav")

    def play_learn_sound(self, name):
        """Play a learn sound."""
        return self.play(f"Learn/{name}.wav")

    def play_training_sound(self, name):
        """Play a training sound."""
        return self.play(f"training/{name}.wav")

    def play_score_announcement(self, score):
        """Announce a score by playing digit sounds + 'points'."""
        # Play each digit
        for digit in str(score):
            self.play_score_sound(digit)
        self.play("score/say_points.wav", block=True)
