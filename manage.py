import adsk.core as ac, adsk.fusion as af, traceback
# updater.py  (přidáš do složky add-inu)
import urllib.request
import urllib.error
import json
import zipfile
import os
import shutil
SERVER_URL   = "https://anvil.sparteq.cz/anvil"
#testtest
from appls import SETUP_PATH
from schemas.base import *
from komms.autils import AddinUtils

class User:
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface):
        self.ui = _ui
        self.app = _app
        self.json_path = str(SETUP_PATH / "user_settings.json")
        self.data: UserData = UserData(**AddinUtils.load_json(self.json_path))

    @property
    def email(self) -> str:
        if not (att := self.data.email):
            att = self.app.currentUser.email
            self.data.email = att
        return att

    @property
    def name(self) -> str:
        if not (att := self.data.name):
            att = self.app.currentUser.name
            self.data.name = att
        return att

    @property
    def display_name(self) -> str:
        if not (att := self.data.display_name):
            att = self.app.currentUser.displayName
            self.data.display_name = att
        return att

    @property
    def adsk_user(self) -> ac.User:
        return self.app.currentUser
    
    def set_new_version(self, version:str):
        self.data.version = version
        self.save_local_config()

    def refresh(self):
        self.data.email = self.app.currentUser.email
        self.data.name = self.app.currentUser.userName
        self.data.display_name = self.app.currentUser.displayName

    def save_local_config(self):
        AddinUtils.save_json(self.json_path, self.data.__dict__)

    @property
    def get_local_version(self) -> str:
        return self.data.version or "0.0.0"

    def start(self):
        self.refresh()

    def stop(self):
        self.save_local_config()

    def check_and_update(self) -> str | None:
    
        with urllib.request.urlopen(f"{SERVER_URL}/addin/version", timeout=5) as r:
            info = json.loads(r.read())

        remote_version = info["version"]
        local_version  = self.get_local_version

        if not self._is_newer(remote_version, local_version):
            return None  

        tmp_zip = os.path.join(os.path.dirname(__file__), "_update.zip")
        urllib.request.urlretrieve(info["download_url"], tmp_zip)

        addin_dir = os.path.dirname(__file__)
        with zipfile.ZipFile(tmp_zip, "r") as z:
            z.extractall(addin_dir)
        os.remove(tmp_zip)        
        self.set_new_version(remote_version)

        return info.get("changelog", "")

    def _is_newer(self, remote: str, local: str) -> bool:
        def parse(v): return tuple(int(x) for x in v.split("."))
        return parse(remote) > parse(local)
