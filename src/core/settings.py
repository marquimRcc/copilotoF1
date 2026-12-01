"""Gerenciador de configurações persistentes da aplicação fora do repositório Git."""

import json
import os
import sys
from dataclasses import asdict, dataclass
from typing import Any


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LEGACY_CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "settings.json")
EXAMPLE_CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "settings.example.json")


def get_default_settings_path() -> str:
    """Retorna o caminho de preferências do usuário (%APPDATA% no Windows ou ~/.config)."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "CopilotoF1", "settings.json")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "CopilotoF1", "settings.json")


DEFAULT_CONFIG_PATH = get_default_settings_path()


@dataclass
class AppSettings:
    window_x: int = 40
    window_y: int = 40
    active_theme: str = "padrao"
    active_layout: int = 1
    selected_track_id: int = -1  # -1 = Automático
    locked_click_through: bool = False
    audio_cue: bool = False


class SettingsManager:
    """Carrega e persiste as preferências do usuário em disco."""

    def __init__(self, config_path: str | None = None):
        self.config_path = config_path if config_path is not None else get_default_settings_path()
        self.settings = AppSettings()
        self.load()

    def load(self) -> AppSettings:
        """Lê o arquivo de configurações se existir (com migração/fallback do template)."""
        target = self.config_path
        if not os.path.exists(target) and target == get_default_settings_path():
            for fallback in (LEGACY_CONFIG_PATH, EXAMPLE_CONFIG_PATH):
                if os.path.exists(fallback):
                    target = fallback
                    break
        if os.path.exists(target):
            try:
                with open(target, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.settings = AppSettings(
                        window_x=int(data.get("window_x", 40)),
                        window_y=int(data.get("window_y", 40)),
                        active_theme=str(data.get("active_theme", "padrao")),
                        active_layout=int(data.get("active_layout", 1)),
                        selected_track_id=int(data.get("selected_track_id", -1)),
                        locked_click_through=bool(data.get("locked_click_through", False)),
                        audio_cue=bool(data.get("audio_cue", False)),
                    )
            except Exception:
                pass
        return self.settings

    def save(self) -> bool:
        """Salva as configurações atuais no arquivo JSON."""
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.config_path)), exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(asdict(self.settings), f, indent=2)
            return True
        except Exception:
            return False

    def update(self, **kwargs: Any) -> bool:
        """Atualiza campos específicos e grava em disco."""
        changed = False
        for k, v in kwargs.items():
            if hasattr(self.settings, k):
                setattr(self.settings, k, v)
                changed = True
        if changed:
            return self.save()
        return False
