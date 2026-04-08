import adsk.core as ac, adsk.fusion as af, traceback
from appls import COMMANDS_IDS, SETUP_PATH, WORKSPACE_ID
from komms.srvc import ProcessHandler
import dataclasses
from schemas.base import *
import json

class PaletteHTMLEventHandler(ac.HTMLEventHandler):
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface, config: CommandData):
        self.app = _app
        self.ui = _ui
        self.cmd = config
        self.ops = ProcessHandler(_app, _ui)
        super().__init__()

    def notify(self, args):
        try:
            html_args = ac.HTMLEventArgs.cast(args)
            action = html_args.action
            data = json.loads(html_args.data) if html_args.data else {}
            if action == "close":
                palette = self.ui.palettes.itemById(self.cmd.pallete_id)
                if palette:
                    palette.deleteMe()
            elif action in ActionsEnum._value2member_map_:
                response = self.ops.handle_call(self.cmd.pallete_id, action, data)
                palette = self.ui.palettes.itemById(self.cmd.pallete_id)
                if palette:
                    palette.sendInfoToHTML(response.response_type.value, json.dumps(dataclasses.asdict(response)))               
            else:
                print(f"Unknown action: {action}")
        except:
            self.ui.messageBox(
                "PaletteHTMLEventHandler failed:\n{}".format(traceback.format_exc())
            )

class PaletteCloseEventHandler(ac.UserInterfaceGeneralEventHandler):
    """Called when the user clicks the X button on the palette."""

    def __init__(self, _ui: ac.UserInterface):
        self.ui = _ui
        super().__init__()

    def notify(self, args):
        try:
            # Palette closed — save state, log, etc. here if needed
            pass
        except:
            self.ui.messageBox(
                "PaletteCloseEventHandler failed:\n{}".format(traceback.format_exc())
            )

class OperationCreateHandler(ac.CommandCreatedEventHandler):
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface, handlers: list, config:dict[str, CommandData]):
        self._handlers = handlers
        self.ui = _ui
        self.app = _app
        self.config = config
        super().__init__()

    def notify(self, args):
        try:
            cmd = ac.CommandCreatedEventArgs.cast(args).command

            onExecute = OperationExecuteHandler(self.app, self.ui, self._handlers, self.config)
            cmd.execute.add(onExecute)
            self._handlers.append(onExecute)
        except:
            self.ui.messageBox(
                "commandCreated failed:\n{}".format(traceback.format_exc())
            )

class OperationExecuteHandler(ac.CommandEventHandler):
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface, handlers: list, config:dict[str, CommandData]):
        self.ui = _ui
        self.app = _app
        self._handlers = handlers
        self.config = config
        super().__init__()

    def notify(self, args):
        try:
            # Try to find an existing palette
            cmd = ac.CommandEventArgs.cast(args).command
            if not (cmd_config := self.config.get(cmd.parentCommandDefinition.id)):
                raise Exception(f"CMD config ID:{cmd.parentCommandDefinition.id} not found")
            path = str(SETUP_PATH / "htmls" / cmd_config.pallete_file).replace("\\", "/")
            palette = self.ui.palettes.itemById(self.config.get(cmd.parentCommandDefinition.id).pallete_id)
            if not palette:
                palette = self.ui.palettes.add(
                    cmd_config.pallete_id,          # id
                    cmd_config.pallete_name,         # title displayed in the palette header
                    path,                # path to the HTML file
                    True,                # isVisible
                    False,                # showCloseButton
                    True,                # isResizable
                    400,                 # width
                    500,                 # height
                    True,                # useNewBrowser (Qt) — recommended!
                )

                onHTML = PaletteHTMLEventHandler(self.app, self.ui, cmd_config)
                palette.incomingFromHTML.add(onHTML)
                self._handlers.append(onHTML)
                onClose = PaletteCloseEventHandler(self.ui)
                palette.closed.add(onClose)
                self._handlers.append(onClose)
                palette.dockingState = ac.PaletteDockingStates.PaletteDockStateRight
            else:
                # Palette already exists — just make it visible
                palette.isVisible = True

        except:
            self.ui.messageBox(
                "execute failed:\n{}".format(traceback.format_exc())
            )

class OperationMediator:
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface, ):
        self.app = _app
        self.ui = _ui