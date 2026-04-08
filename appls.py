import os
from pathlib import Path

DEBUG = True

# Gets the name of the add-in from the name of the folder the py file is in.
# This is used when defining unique internal names for various UI elements 
# that need a unique name. It's also recommended to use a company name as 
# part of the ID to better ensure the ID is unique.
ADDIN_NAME = os.path.basename(os.path.dirname(__file__))
COMPANY_NAME = 'ACME'
SCRIPT_PATH = (Path(__file__).parent)
ICONS_PATH = SCRIPT_PATH / "public"
SETUP_PATH = SCRIPT_PATH / "setup"
COMMANDS_IDS = ["cmd_ft", "cmd_pb"]
WORKSPACE_ID = "FusionSolidEnvironment"

# Palettes
sample_palette_id = f'{COMPANY_NAME}_{ADDIN_NAME}_palette_id'