# defaults.py  ← new file in the add-in root
import json
import os
from pathlib import Path


USER_SETTINGS_DEFAULTS = {
    "localization": "CZE",
    "version":      "0.0.0",
    "id":           None,
    "email":        None,
    "name":         None,
    "display_name": None,
}

CONFIGS_DEFAULTS = {
    "setup": {
        "tab_id":     "msp_tab",
        "tab_name":   "MSP",
        "panel_id":   "msp_panel",
        "panel_name": "Tools"
    },
    "cmd_ft": {
        "cmd_id":       "cmd_ft",
        "cmd_name":     "Flat-pattern Batch Export",
        "cmd_desc":     "Export flat-patterns",
        "promoted":     "true",
        "icon_folder":  "icons_ft",
        "pallete_id":   "pllt_ft",
        "pallete_name": "Flat-pattern batch export",
        "pallete_file": "ft.html"
    },
    "cmd_pb": {
        "cmd_id":       "cmd_pb",
        "cmd_name":     "Project Batch Export",
        "cmd_desc":     "Batch export your fusion project",
        "promoted":     "true",
        "icon_folder":  "icons_pb",
        "pallete_id":   "pllt_pb",
        "pallete_name": "Project BackUp",
        "pallete_file": "pb.html"
    }
}


class DefaultsFactory:
    FILES: dict[str, dict] = {
        "user_settings.json": USER_SETTINGS_DEFAULTS,
        "configs.json":       CONFIGS_DEFAULTS,
    }

    @classmethod
    def ensure_all(cls, setup_path: Path) -> None:
        """Iterates all files and creates any that are missing."""
        for filename, defaults in cls.FILES.items():
            cls._ensure_file(setup_path / filename, defaults)

    @classmethod
    def _ensure_file(cls, path: Path, defaults: dict) -> None:
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(defaults, f, indent=4, ensure_ascii=False)