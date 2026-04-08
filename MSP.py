# Assuming you have not changed the general structure of the template no modification is needed in this file.
#from . import commands

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from .lib import fusionAddInUtils as futil
import adsk.core as ac, adsk.fusion as af, traceback
from komms.appl_process import ApplRepository
from manage import User
from defaults import DefaultsFactory
from appls import SETUP_PATH

_app = ac.Application.get()
_ui = _app.userInterface
handlers = []
repo = ApplRepository(_app, _ui, handlers)
user = User(_app, _ui)

def run(context):
    try:
        try:
            DefaultsFactory.ensure_all(SETUP_PATH)
            changelog = user.check_and_update()
            if changelog is not None:
                _ui.messageBox(
                    f"✅ Add-in has been updated!\n\n{changelog}\n\n"
                    "Please restart Fusion 360 to complete the update.",
                    "Update complete"
                )
        except Exception:
            pass 
        user.start()
        repo.start()
    except:
        futil.handle_error('run')


def stop(context):
    try:
        repo.stop()
        user.stop()
        handlers.clear()
    except:
        futil.handle_error('stop')