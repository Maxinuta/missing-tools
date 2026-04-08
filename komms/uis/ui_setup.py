import adsk.core as ac, adsk.fusion as af, traceback
from appls import COMMANDS_IDS, SETUP_PATH, WORKSPACE_ID
from schemas.base import *

from komms.autils import AddinUtils
from komms.uis.ui_cmds import OperationCreateHandler

class SetupUI:
    def __init__(
        self,
        _app: ac.Application,
        _ui: ac.UserInterface,
        config: dict,
        handlers: list,
    ):
        self.ui = _ui
        self.app = _app
        self.ui_config: UiData = UiData(**config.get("setup"))
        self.cmd_configs: dict[str, CommandData] = {
            p: CommandData(**config.get(p)) for p in COMMANDS_IDS
        }
        self._handlers = handlers
        self.designWS = self.ui.workspaces.itemById(WORKSPACE_ID)

    def _clear_ui(self):
        for _, cmd in self.cmd_configs.items():
            if existing := self.ui.commandDefinitions.itemById(cmd.cmd_id):
                existing.deleteMe()            
            if palette := self.ui.palettes.itemById(cmd.pallete_id):
                palette.deleteMe()
        if tab := self.designWS.toolbarTabs.itemById(self.ui_config.tab_id):
            if panel := self.designWS.toolbarPanels.itemById(self.ui_config.panel_id):
                panel.deleteMe()
            tab.deleteMe()

    @property
    def addin_panel(self) -> ac.ToolbarPanel | None:
        return self.designWS.toolbarPanels.itemById(self.ui_config.panel_id)

    @property
    def addin_tab(self) -> ac.ToolbarTab | None:
        return self.designWS.toolbarTabs.itemById(self.ui_config.tab_id)

    def set_up_ui(self):
        tab = self.addin_tab or self.designWS.toolbarTabs.add(
            self.ui_config.tab_id, self.ui_config.tab_name
        )
        if not self.addin_panel:
            tab.toolbarPanels.add(self.ui_config.panel_id, self.ui_config.panel_name)

    def set_up_command(self, data: CommandData):
        if att := self.ui.commandDefinitions.itemById(data.cmd_id):
            att.deleteMe()
        btn_def = self.ui.commandDefinitions.addButtonDefinition(
            data.cmd_id,
            data.cmd_name,
            data.cmd_desc,
            str(data.icon_path),
        )
        create_hndr = OperationCreateHandler(self.app, self.ui, self._handlers, self.cmd_configs)
        btn_def.commandCreated.add(create_hndr)
        self._handlers.append(create_hndr)
        print(f"Handlers in list: {len(self._handlers)}")
        ctrl = self.addin_panel.controls.addCommand(btn_def)
        ctrl.isPromoted = True

    def start(self):
        self.set_up_ui()
        for _, c in self.cmd_configs.items():
            self.set_up_command(c)

    def stop(self):
        self._clear_ui()
