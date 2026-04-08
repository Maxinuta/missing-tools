import adsk.core as ac, adsk.fusion as af, traceback
from appls import COMMANDS_IDS, SETUP_PATH, WORKSPACE_ID
from schemas.base import *

from komms.autils import AddinUtils
from komms.uis.ui_setup import SetupUI


class ApplRepository:
    def __init__(
        self,
        _app: ac.Application,
        _ui: ac.UserInterface,
        _handlers: list,
    ):
        self.ui = _ui
        self.app = _app
        self.json_path = str(SETUP_PATH / "configs.json")
        self.appl_config_json = AddinUtils.load_json(self.json_path)
        self._handlers = _handlers
        self.setup: SetupUI = SetupUI(_app, _ui, self.appl_config_json, _handlers)

    def start(self):
        try:
            self.setup.start()
        except:
            self.ui.messageBox(
                "start() failed:\n{}".format(traceback.format_exc())
            )

    def stop(self):
        try:
            self.setup.stop()
        except:
            self.ui.messageBox(
                "stop() failed:\n{}".format(traceback.format_exc())
            )