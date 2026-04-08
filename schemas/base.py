from dataclasses import dataclass
from appls import SCRIPT_PATH, ICONS_PATH
from enums.general import *

@dataclass
class UserData:
    localization:str
    version:str
    id:str | None = None
    email:str | None = None
    name:str | None = None
    display_name:str | None = None

@dataclass
class CommandData:
    cmd_id:str
    cmd_name:str
    cmd_desc:str
    promoted:str
    icon_folder:str
    pallete_id:str
    pallete_name:str
    pallete_file:str

    @property
    def icon_path(self) -> str:
        return str(ICONS_PATH / self.icon_folder)
        
@dataclass
class UiData:
    tab_id:str
    tab_name:str
    panel_id:str
    panel_name:str
    
@dataclass
class ComponentData:
    id:str
    name:str
    type:ComponentTypeEnum = ComponentTypeEnum.component
    is_sheet:bool = False
    has_pattern:bool = False
    has_drawings:bool = False

@dataclass
class ComponentTree:
    component:str
    parent:str | None = None
    childs:list[str] | None = None
    
@dataclass
class ComponentItem:
    cid:str
    data:ComponentData
    tree:ComponentTree | None = None

@dataclass
class ItemData:
    id:str    
    name:str
    path:str | None = None
    has_childs:bool = False

@dataclass
class GetItemRequest:
    type:ComponentTypeEnum | FusionFileTypeEnum
    id:str
    name:str
    

@dataclass
class ResponseItems:
    data: dict[str, ComponentItem | ItemData]

@dataclass
class HtmlResponseDTO:
    response_type:ResponseEnum
    msg:str
    status:str
    data:ResponseItems | None = None
    localization:str | None = None    


@dataclass
class HtmlRequestDTO:
    msg:str
    data:GetItemRequest | None = None

    def __post_init__(self):
        if isinstance(self.data, dict):
            self.data = GetItemRequest(**self.data)
    
