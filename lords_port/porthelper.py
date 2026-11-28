"""
PortHelper - wxPython configuration tool for Lords of the Galaxy.

This tool allows users to:
  - Set the multiplayer server address
  - Set the player name
  - Adjust volume
  - Select difficulty
  - Choose audio directory
  - Enable/disable TTS fallback
  - Test connection to server
  - Launch the game client
  - Launch the server

The configuration is saved to config.json and used by both the
game client and the server.
"""

import os
import sys
import json
import socket
import threading

# Add parent directory for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg
from config import Difficulty

try:
    import wx
    HAS_WX = True
except ImportError:
    HAS_WX = False
    print("wxPython is not installed. Install with: pip install wxPython")
    sys.exit(1)


class PortHelperFrame(wx.Frame):
    """Main configuration window."""

    def __init__(self):
        super().__init__(None, title="Lords of the Galaxy - Port Helper",
                         size=(600, 580))
        self.config = cfg.load_config()
        self._init_ui()
        self._load_config_to_ui()
        self.Centre()

    def _init_ui(self):
        """Initialize the UI."""
        panel = wx.Panel(self)
        vbox = wx.BoxSizer(wx.VERTICAL)

        # Title
        title = wx.StaticText(panel, label="Lords of the Galaxy - Port Configuration")
        title_font = wx.Font(14, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL,
                             wx.FONTWEIGHT_BOLD)
        title.SetFont(title_font)
        vbox.Add(title, 0, wx.ALL | wx.CENTER, 10)

        # Server settings group
        server_box = wx.StaticBox(panel, label="Server Settings")
        server_sizer = wx.StaticBoxSizer(server_box, wx.VERTICAL)

        # Server address
        addr_row = wx.BoxSizer(wx.HORIZONTAL)
        addr_row.Add(wx.StaticText(panel, label="Server Address:"), 0,
                     wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.server_addr = wx.TextCtrl(panel, value=cfg.DEFAULT_SERVER_ADDR,
                                        size=(250, -1))
        addr_row.Add(self.server_addr, 1, wx.ALL | wx.EXPAND, 5)
        self.test_btn = wx.Button(panel, label="Test Connection")
        self.test_btn.Bind(wx.EVT_BUTTON, self.on_test_connection)
        addr_row.Add(self.test_btn, 0, wx.ALL, 5)
        server_sizer.Add(addr_row, 0, wx.EXPAND)

        self.conn_status = wx.StaticText(panel, label="Not tested")
        server_sizer.Add(self.conn_status, 0, wx.ALL, 5)

        vbox.Add(server_sizer, 0, wx.ALL | wx.EXPAND, 10)

        # Player settings group
        player_box = wx.StaticBox(panel, label="Player Settings")
        player_sizer = wx.StaticBoxSizer(player_box, wx.VERTICAL)

        # Player name
        name_row = wx.BoxSizer(wx.HORIZONTAL)
        name_row.Add(wx.StaticText(panel, label="Player Name:"), 0,
                     wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.player_name = wx.TextCtrl(panel, value="Player", size=(200, -1))
        name_row.Add(self.player_name, 1, wx.ALL | wx.EXPAND, 5)
        player_sizer.Add(name_row, 0, wx.EXPAND)

        # Difficulty
        diff_row = wx.BoxSizer(wx.HORIZONTAL)
        diff_row.Add(wx.StaticText(panel, label="Difficulty:"), 0,
                     wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.difficulty = wx.Choice(panel, choices=["Easy", "Normal", "Hard"])
        self.difficulty.SetSelection(1)
        diff_row.Add(self.difficulty, 1, wx.ALL | wx.EXPAND, 5)
        player_sizer.Add(diff_row, 0, wx.EXPAND)

        vbox.Add(player_sizer, 0, wx.ALL | wx.EXPAND, 10)

        # Audio settings group
        audio_box = wx.StaticBox(panel, label="Audio Settings")
        audio_sizer = wx.StaticBoxSizer(audio_box, wx.VERTICAL)

        # Volume
        vol_row = wx.BoxSizer(wx.HORIZONTAL)
        vol_row.Add(wx.StaticText(panel, label="Volume:"), 0,
                    wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.volume = wx.Slider(panel, value=70, minValue=0, maxValue=100,
                                style=wx.HORIZONTAL)
        vol_row.Add(self.volume, 1, wx.ALL | wx.EXPAND, 5)
        self.vol_label = wx.StaticText(panel, label="70%")
        vol_row.Add(self.vol_label, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.volume.Bind(wx.EVT_SLIDER, self.on_volume_change)
        audio_sizer.Add(vol_row, 0, wx.EXPAND)

        # Audio directory
        dir_row = wx.BoxSizer(wx.HORIZONTAL)
        dir_row.Add(wx.StaticText(panel, label="Audio Directory:"), 0,
                    wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        self.audio_dir = wx.TextCtrl(panel, value="", size=(300, -1))
        dir_row.Add(self.audio_dir, 1, wx.ALL | wx.EXPAND, 5)
        self.browse_btn = wx.Button(panel, label="Browse...")
        self.browse_btn.Bind(wx.EVT_BUTTON, self.on_browse_audio)
        dir_row.Add(self.browse_btn, 0, wx.ALL, 5)
        audio_sizer.Add(dir_row, 0, wx.EXPAND)

        # TTS fallback
        self.tts_cb = wx.CheckBox(panel, label="Enable TTS fallback for missing audio")
        self.tts_cb.SetValue(True)
        audio_sizer.Add(self.tts_cb, 0, wx.ALL, 5)

        vbox.Add(audio_sizer, 0, wx.ALL | wx.EXPAND, 10)

        # Buttons
        btn_row = wx.BoxSizer(wx.HORIZONTAL)

        self.save_btn = wx.Button(panel, label="Save Config")
        self.save_btn.Bind(wx.EVT_BUTTON, self.on_save)
        btn_row.Add(self.save_btn, 0, wx.ALL, 5)

        self.launch_game_btn = wx.Button(panel, label="Launch Game")
        self.launch_game_btn.Bind(wx.EVT_BUTTON, self.on_launch_game)
        btn_row.Add(self.launch_game_btn, 0, wx.ALL, 5)

        self.launch_server_btn = wx.Button(panel, label="Launch Server")
        self.launch_server_btn.Bind(wx.EVT_BUTTON, self.on_launch_server)
        btn_row.Add(self.launch_server_btn, 0, wx.ALL, 5)

        self.close_btn = wx.Button(panel, label="Close")
        self.close_btn.Bind(wx.EVT_BUTTON, self.on_close)
        btn_row.Add(self.close_btn, 0, wx.ALL, 5)

        vbox.Add(btn_row, 0, wx.ALL | wx.CENTER, 10)

        panel.SetSizer(vbox)

    def _load_config_to_ui(self):
        """Load config values into UI controls."""
        self.server_addr.SetValue(self.config.get('server_address', cfg.DEFAULT_SERVER_ADDR))
        self.player_name.SetValue(self.config.get('player_name', 'Player'))
        vol = int(self.config.get('volume', 0.7) * 100)
        self.volume.SetValue(vol)
        self.vol_label.SetLabel(f"{vol}%")
        self.audio_dir.SetValue(self.config.get('audio_dir', cfg.AUDIO_DIR))
        self.tts_cb.SetValue(self.config.get('tts_fallback', True))
        diff = self.config.get('difficulty', Difficulty.NORMAL)
        self.difficulty.SetSelection(diff - 1)

    def on_volume_change(self, event):
        """Update volume label when slider changes."""
        self.vol_label.SetLabel(f"{self.volume.GetValue()}%")

    def on_browse_audio(self, event):
        """Browse for audio directory."""
        dlg = wx.DirDialog(self, "Select Audio Directory",
                           defaultPath=self.audio_dir.GetValue())
        if dlg.ShowModal() == wx.ID_OK:
            self.audio_dir.SetValue(dlg.GetPath())
        dlg.Destroy()

    def on_test_connection(self, event):
        """Test connection to the server."""
        addr = self.server_addr.GetValue()
        self.conn_status.SetLabel("Testing...")
        self.test_btn.Enable(False)

        # Run test in background
        def test():
            try:
                host, port = addr.rsplit(':', 1)
                port = int(port)
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5)
                result = sock.connect_ex((host, port))
                sock.close()
                wx.CallAfter(self._connection_result, result == 0)
            except Exception as e:
                wx.CallAfter(self._connection_result, False, str(e))

        threading.Thread(target=test, daemon=True).start()

    def _connection_result(self, success, error=None):
        """Handle connection test result."""
        if success:
            self.conn_status.SetLabel("Connected successfully!")
            self.conn_status.SetForegroundColour(wx.GREEN)
        else:
            self.conn_status.SetLabel(f"Connection failed: {error or 'refused'}")
            self.conn_status.SetForegroundColour(wx.RED)
        self.test_btn.Enable(True)

    def on_save(self, event):
        """Save configuration."""
        self.config['server_address'] = self.server_addr.GetValue()
        self.config['player_name'] = self.player_name.GetValue()
        self.config['volume'] = self.volume.GetValue() / 100.0
        self.config['audio_dir'] = self.audio_dir.GetValue()
        self.config['tts_fallback'] = self.tts_cb.GetValue()
        self.config['difficulty'] = self.difficulty.GetSelection() + 1

        if cfg.save_config(self.config):
            wx.MessageBox("Configuration saved successfully!",
                         "Saved", wx.OK | wx.ICON_INFORMATION)
        else:
            wx.MessageBox("Failed to save configuration.",
                         "Error", wx.OK | wx.ICON_ERROR)

    def on_launch_game(self, event):
        """Launch the game client."""
        self.on_save(None)  # Save first
        import subprocess
        client_path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                   'lords_port', 'client.py')
        subprocess.Popen([sys.executable, client_path])

    def on_launch_server(self, event):
        """Launch the server."""
        import subprocess
        server_path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                   'server', 'server.py')
        addr = self.server_addr.GetValue()
        host, port = addr.rsplit(':', 1) if ':' in addr else ('0.0.0.0', addr)
        subprocess.Popen([sys.executable, server_path, '--host', '0.0.0.0', '--port', port])
        wx.MessageBox(f"Server started on port {port}", "Server",
                     wx.OK | wx.ICON_INFORMATION)

    def on_close(self, event):
        """Close the window."""
        self.Close()


def main():
    """Entry point for PortHelper."""
    app = wx.App(False)
    frame = PortHelperFrame()
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
