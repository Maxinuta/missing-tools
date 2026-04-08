from enum import StrEnum

class CmdNamesEnum(StrEnum):
    flat_pattern = "pllt_ft"
    project_backup = "pllt_pb"

class ActionsEnum(StrEnum):
    init = "init"
    refresh = "refresh"
    select = "select"
    execute = "execute"
    #close = "close"

class ResponseEnum(StrEnum):
    delta = "delta"
    refresh = "refresh"
    confirm = "confirm"
    error = "error"

class ResponseStatusEnum(StrEnum):
    OK = "200 OK"
    NOT_FOUND = "404 NOT FOUND"
    INTERNAL_ERROR = "500 INTERNAL ERROR"

class ComponentTypeEnum(StrEnum):
    component = "component"
    assembly = "assembly"
    sheet = "sheet"
    unknown = "unknown"

class FusionFileTypeEnum(StrEnum):
    project = "project"
    folder = "folder"
    design = "design"
    drawing = "drawing"
