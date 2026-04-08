import os
import adsk.core as ac, adsk.fusion as af, traceback
from dataclasses import dataclass
from enums.general import *
from schemas.base import *


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize_filename(name: str) -> str:
    """Remove characters that are invalid in file/folder names on Win & Mac."""
    invalid = r'\/:*?"<>|'
    result = "".join("_" if c in invalid else c for c in name).strip()
    return result or "_unnamed"


# ---------------------------------------------------------------------------
# FlatPatternSrvc
# ---------------------------------------------------------------------------

class FlatPatternSrvc:
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface):
        self.app = _app
        self.ui = _ui
        self.design = af.Design.cast(self.app.activeProduct)
        self.root = self.design.rootComponent

    def _format_Component_to_data(self, c: af.Component, isRoot: bool) -> ComponentData:
        return ComponentData(
            id="root" if isRoot else c.id,
            name=c.name,
            type=ComponentTypeEnum.assembly if c.occurrences.count > 0 else ComponentTypeEnum.component,
            is_sheet=True if c.activeSheetMetalRule else False,
            has_pattern=True if c.flatPattern else False
        )

    def _format_Component_to_tree(self, c: af.Component, parent_id: str) -> ComponentTree:
        return ComponentTree(
            component=c.id,
            parent=parent_id,
            childs=self._unique_child_ids(c.occurrences) if c.occurrences.count > 0 else None
        )

    def _find_component(self, cid: str) -> af.Component | None:
        for occ in self.root.allOccurrences:
            if occ.component.id == cid:
                return occ.component
        return None

    @staticmethod
    def _unique_child_ids(occurrences) -> list[str]:
        """Return deduplicated list of child component IDs.
        Patterns (rectangular, circular, …) create multiple occurrences that
        reference the same component – we only want it listed once.
        dict.fromkeys preserves insertion order while eliminating duplicates.
        """
        return list(dict.fromkeys(occ.component.id for occ in occurrences))

    def _get_init_data(self) -> HtmlResponseDTO:
        items: dict[str, ComponentItem] = {
            "root": ComponentItem(
                cid="root",
                data=self._format_Component_to_data(self.root, isRoot=True),
                tree=ComponentTree(
                    component="root",
                    parent=None,
                    childs=self._unique_child_ids(self.root.occurrences)
                )
            )
        }
        for occ in self.root.occurrences:
            c = occ.component
            items[c.id] = ComponentItem(
                cid=c.id,
                data=self._format_Component_to_data(c, isRoot=False),
                tree=self._format_Component_to_tree(c, "root")
            )
        return HtmlResponseDTO(
            response_type=ResponseEnum.delta,
            msg="init",
            status=ResponseStatusEnum.OK,
            data=ResponseItems(data=items)
        )

    def _get_refresh_data(self, req: HtmlRequestDTO) -> HtmlResponseDTO:
        parent_id = req.data.id
        parent = self._find_component(parent_id)
        if not parent:
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg=f"Component {parent_id} not found",
                status=ResponseStatusEnum.NOT_FOUND
            )
        items: dict[str, ComponentItem] = {}
        for occ in parent.occurrences:
            c = occ.component
            items[c.id] = ComponentItem(
                cid=c.id,
                data=self._format_Component_to_data(c, isRoot=False),
                tree=self._format_Component_to_tree(c, parent_id)
            )
        return HtmlResponseDTO(
            response_type=ResponseEnum.delta,
            msg="refresh",
            status=ResponseStatusEnum.OK,
            data=ResponseItems(data=items)
        )

    # ------------------------------------------------------------------
    # EXECUTE  –  export flat patterns as DXF
    # ------------------------------------------------------------------
    def _execute(self, data: dict) -> HtmlResponseDTO:
        selected: list[str] = data.get("selected", [])
        if not selected:
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg="No items selected",
                status=ResponseStatusEnum.NOT_FOUND
            )

        # 1. Ask user for output folder
        folder_dlg = self.ui.createFolderDialog()
        folder_dlg.title = "Select output folder for flat pattern export (DXF)"
        if folder_dlg.showDialog() != ac.DialogResults.DialogOK:
            return HtmlResponseDTO(
                response_type=ResponseEnum.confirm,
                msg="Export cancelled by user",
                status=ResponseStatusEnum.OK
            )
        output_folder: str = folder_dlg.folder

        exported: list[str] = []
        errors:   list[str] = []
        doc = self.app.activeDocument

        for cid in selected:
            comp = self._find_component(cid)
            if not comp:
                errors.append(f"[ID:{cid}] — component not found")
                continue

            comp_name = comp.name

            # 2a. Verify the component is a sheet-metal part.
            #     activeSheetMetalRule is the canonical check – no FlatPatternProduct needed.
            if not comp.activeSheetMetalRule:
                errors.append(f"{comp_name} — not a sheet metal part (Sheet Metal Rule missing)")
                continue

            # 2b. Get existing flat pattern, or create one
            flat: af.FlatPattern = comp.flatPattern
            if not flat:
                try:
                    sheet_bodies = [b for b in comp.bRepBodies if b.isSheetMetal]
                    if not sheet_bodies:
                        errors.append(f"{comp_name} — no sheet metal body (bRepBody.isSheetMetal)")
                        continue

                    # Use the largest planar face as the stationary face for unfolding
                    flat_faces = [
                        f for b in sheet_bodies
                        for f in b.faces
                        if f.geometry.objectType == ac.Plane.classType()
                    ]
                    if not flat_faces:
                        errors.append(f"{comp_name} — no planar face found for flat pattern")
                        continue

                    target_face = max(flat_faces, key=lambda f: f.area)
                    flat = comp.createFlatPattern(target_face)
                    if not flat:
                        errors.append(f"{comp_name} — createFlatPattern() returned None")
                        continue
                except Exception as e:
                    errors.append(f"{comp_name} — error creating flat pattern: {e}")
                    continue

            # 2c. Export DXF.
            #     FlatPatternProduct is fetched HERE – after flat pattern exists in the doc –
            #     so itemByProductType() is guaranteed to succeed.
            try:
                flat_prod: af.FlatPatternProduct = doc.products.itemByProductType(
                    "FlatPatternProductType"
                )
                if not flat_prod:
                    errors.append(f"{comp_name} — FlatPatternProduct still unavailable")
                    continue

                safe_name = _sanitize_filename(comp_name)
                dxf_path = os.path.join(output_folder, f"{safe_name}.dxf")

                export_opts = flat_prod.exportManager.createDXFFlatPatternExportOptions(dxf_path, flat)
                if flat_prod.exportManager.execute(export_opts):
                    exported.append(comp_name)
                else:
                    errors.append(f"{comp_name} — exportManager.execute() returned False")
            except Exception as e:
                errors.append(f"{comp_name} — error exporting DXF: {e}")

        # 4. Summary dialog
        lines: list[str] = []
        if exported:
            lines.append(f"Successfully exported ({len(exported)}) → {output_folder}:")
            lines.extend(f"  ✓ {n}" for n in exported)
        if errors:
            if lines:
                lines.append("")
            lines.append(f"Errors ({len(errors)}):")
            lines.extend(f"  ✗ {e}" for e in errors)

        if lines:
            self.ui.messageBox("\n".join(lines), "Flat Pattern Export (DXF)")

        if exported:
            return HtmlResponseDTO(
                response_type=ResponseEnum.confirm,
                msg=f"Export complete: {len(exported)} files exported, {len(errors)} errors",
                status=ResponseStatusEnum.OK
            )
        return HtmlResponseDTO(
            response_type=ResponseEnum.error,
            msg=f"Export failed: {len(errors)} errors",
            status=ResponseStatusEnum.INTERNAL_ERROR
        )

    def handler(self, action_str, data: dict) -> HtmlResponseDTO:
        try:
            match action_str:
                case ActionsEnum.init:
                    return self._get_init_data()
                case ActionsEnum.refresh:
                    req = HtmlRequestDTO(**data)
                    return self._get_refresh_data(req)
                case ActionsEnum.select:
                    return HtmlResponseDTO(
                        response_type=ResponseEnum.confirm,
                        msg="select acknowledged",
                        status=ResponseStatusEnum.OK
                    )
                case ActionsEnum.execute:
                    return self._execute(data)
                case _:
                    return HtmlResponseDTO(
                        response_type=ResponseEnum.error,
                        msg="ERROR unknown action",
                        status=ResponseStatusEnum.INTERNAL_ERROR
                    )
        except Exception as e:
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg=str(e),
                status=ResponseStatusEnum.INTERNAL_ERROR
            )


# ---------------------------------------------------------------------------
# ProjectBackupSrvc
# ---------------------------------------------------------------------------

class ProjectBackupSrvc:
    def __init__(self, _app: ac.Application, _ui: ac.UserInterface):
        self.app = _app
        self.ui = _ui

    def handler(self, action_str, data: dict) -> HtmlResponseDTO:
        try:
            match action_str:
                case ActionsEnum.init:
                    return self._init()
                case ActionsEnum.refresh:
                    return self._refresh(data)
                case ActionsEnum.select:
                    return HtmlResponseDTO(
                        response_type=ResponseEnum.confirm,
                        msg="select acknowledged",
                        status=ResponseStatusEnum.OK
                    )
                case ActionsEnum.execute:
                    return self._execute(data)
                case _:
                    return HtmlResponseDTO(
                        response_type=ResponseEnum.error,
                        msg="ERROR unknown action",
                        status=ResponseStatusEnum.INTERNAL_ERROR
                    )
        except Exception as e:
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg=str(e),
                status=ResponseStatusEnum.INTERNAL_ERROR
            )

    # ------------------------------------------------------------------
    # INIT / REFRESH  (unchanged logic, kept intact)
    # ------------------------------------------------------------------
    def _init(self) -> HtmlResponseDTO:
        items: dict[str, ItemData] = {}

        for project in self.app.data.dataProjects:
            items[project.id] = ItemData(
                id=project.id,
                name=project.name,
                has_childs=True
            )
            root = project.rootFolder
            for folder in root.dataFolders:
                items[folder.id] = ItemData(
                    id=folder.id,
                    name=folder.name,
                    path=project.id,
                    has_childs=True
                )
            for file in root.dataFiles:
                items[file.id] = ItemData(
                    id=file.id,
                    name=file.name,
                    path=project.id
                )

        return HtmlResponseDTO(
            response_type=ResponseEnum.delta,
            msg="init",
            status=ResponseStatusEnum.OK,
            data=ResponseItems(data=items)
        )

    def _refresh(self, data: dict) -> HtmlResponseDTO:
        item_id: str = data["id"]
        item_type = FusionFileTypeEnum(data["type"])
        items: dict[str, ItemData] = {}

        if item_type == FusionFileTypeEnum.project:
            target_folder = next(
                (p.rootFolder for p in self.app.data.dataProjects if p.id == item_id),
                None
            )
        else:
            target_folder = self._find_folder(item_id)

        if target_folder is None:
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg=f"Item {item_id} not found",
                status=ResponseStatusEnum.NOT_FOUND
            )

        for folder in target_folder.dataFolders:
            items[folder.id] = ItemData(
                id=folder.id,
                name=folder.name,
                path=item_id,
                has_childs=True
            )
        for file in target_folder.dataFiles:
            items[file.id] = ItemData(
                id=file.id,
                name=file.name,
                path=item_id
            )

        return HtmlResponseDTO(
            response_type=ResponseEnum.delta,
            msg="refresh",
            status=ResponseStatusEnum.OK,
            data=ResponseItems(data=items)
        )

    # ------------------------------------------------------------------
    # EXECUTE  –  backup selected items to local folder as F3D
    # ------------------------------------------------------------------
    def _execute(self, data: dict) -> HtmlResponseDTO:
        # selected = [{ id, name, path, type }, ...]  — received from HTML
        selected: list[dict] = data.get("selected", [])
        if not selected:
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg="No items selected",
                status=ResponseStatusEnum.NOT_FOUND
            )

        # 1. Ask user for output folder
        folder_dlg = self.ui.createFolderDialog()
        folder_dlg.title = "Select output folder for project backup"
        if folder_dlg.showDialog() != ac.DialogResults.DialogOK:
            return HtmlResponseDTO(
                response_type=ResponseEnum.confirm,
                msg="Backup cancelled by user",
                status=ResponseStatusEnum.OK
            )
        output_root: str = folder_dlg.folder

        # 2. Collect all (DataFile, relative_path) pairs to export
        #    relative_path uses "/" separators and already includes ".f3d"
        to_export: list[tuple[ac.DataFile, str]] = []
        coll_errors: list[str] = []

        for item in selected:
            item_id   = item.get("id", "")
            item_type = item.get("type", FusionFileTypeEnum.design)
            item_name = item.get("name", item_id)

            try:
                if item_type == FusionFileTypeEnum.project:
                    project = next(
                        (p for p in self.app.data.dataProjects if p.id == item_id), None
                    )
                    if not project:
                        coll_errors.append(f"Project '{item_name}' not found")
                        continue
                    self._collect_folder_files(
                        project.rootFolder,
                        _sanitize_filename(project.name),
                        to_export
                    )

                elif item_type == FusionFileTypeEnum.folder:
                    folder = self._find_folder(item_id)
                    if not folder:
                        coll_errors.append(f"Folder '{item_name}' not found")
                        continue
                    proj_name = self._find_project_name_for_folder(item_id)
                    base = (
                        f"{_sanitize_filename(proj_name)}/{_sanitize_filename(folder.name)}"
                        if proj_name
                        else _sanitize_filename(folder.name)
                    )
                    self._collect_folder_files(folder, base, to_export)

                else:  # design / drawing / file
                    result = self._find_data_file_with_path(item_id)
                    if not result:
                        coll_errors.append(f"File '{item_name}' not found in data panel")
                        continue
                    data_file, rel_path = result
                    to_export.append((data_file, rel_path))

            except Exception as e:
                coll_errors.append(f"'{item_name}': {e}")

        if not to_export:
            msg = "No files to export."
            if coll_errors:
                msg += "\n" + "\n".join(coll_errors)
            return HtmlResponseDTO(
                response_type=ResponseEnum.error,
                msg=msg,
                status=ResponseStatusEnum.NOT_FOUND
            )

        # 3. Export each file
        #    Strategy: open document silently → export as F3D → close without saving.
        exported: list[str] = []
        errors:   list[str] = list(coll_errors)

        for data_file, rel_path in to_export:
            local_path = os.path.join(output_root, rel_path.replace("/", os.sep))
            try:
                os.makedirs(os.path.dirname(local_path), exist_ok=True)

                # Open document invisibly (showDocument=False)
                doc: ac.Document = self.app.documents.open(data_file, False)
                if not doc:
                    errors.append(f"{rel_path} — unable to open document")
                    continue

                try:
                    design: af.Design = af.Design.cast(
                        doc.products.itemByProductType("DesignProductType")
                    )
                    if not design:
                        errors.append(f"{rel_path} — document does not contain a Design (drawing?)")
                        continue

                    export_opts = design.exportManager.createFusionArchiveExportOptions(local_path)
                    if design.exportManager.execute(export_opts):
                        exported.append(rel_path)
                    else:
                        errors.append(f"{rel_path} — exportManager.execute() returned False")
                finally:
                    doc.close(False)  # close without saving

            except Exception as e:
                errors.append(f"{rel_path}: {e}")

        # 4. Summary dialog
        lines: list[str] = []
        if exported:
            lines.append(f"Backed up ({len(exported)}) → {output_root}:")
            lines.extend(f"  ✓ {p}" for p in exported)
        if errors:
            if lines:
                lines.append("")
            lines.append(f"Errors ({len(errors)}):")
            lines.extend(f"  ✗ {e}" for e in errors)

        if lines:
            self.ui.messageBox("\n".join(lines), "Project Backup")

        if exported:
            return HtmlResponseDTO(
                response_type=ResponseEnum.confirm,
                msg=f"Backup complete: {len(exported)} files, {len(errors)} errors",
                status=ResponseStatusEnum.OK
            )
        return HtmlResponseDTO(
            response_type=ResponseEnum.error,
            msg=f"Backup failed: {len(errors)} errors",
            status=ResponseStatusEnum.INTERNAL_ERROR
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _collect_folder_files(
        self,
        folder: ac.DataFolder,
        base_path: str,
        result: list
    ) -> None:
        """Recursively collect (DataFile, relative_path) pairs."""
        for subfolder in folder.dataFolders:
            self._collect_folder_files(
                subfolder,
                f"{base_path}/{_sanitize_filename(subfolder.name)}",
                result
            )
        for data_file in folder.dataFiles:
            result.append(
                (data_file, f"{base_path}/{_sanitize_filename(data_file.name)}.f3d")
            )

    def _find_data_file_with_path(
        self, file_id: str
    ) -> tuple[ac.DataFile, str] | None:
        """Find a DataFile by ID and return it together with its full relative path."""
        for project in self.app.data.dataProjects:
            result = self._search_file_in_folder(
                project.rootFolder,
                file_id,
                _sanitize_filename(project.name)
            )
            if result:
                return result
        return None

    def _search_file_in_folder(
        self,
        folder: ac.DataFolder,
        file_id: str,
        current_path: str
    ) -> tuple[ac.DataFile, str] | None:
        for data_file in folder.dataFiles:
            if data_file.id == file_id:
                return (data_file, f"{current_path}/{_sanitize_filename(data_file.name)}.f3d")
        for subfolder in folder.dataFolders:
            result = self._search_file_in_folder(
                subfolder,
                file_id,
                f"{current_path}/{_sanitize_filename(subfolder.name)}"
            )
            if result:
                return result
        return None

    def _find_folder(self, folder_id: str) -> ac.DataFolder | None:
        for project in self.app.data.dataProjects:
            result = self._search_folder(project.rootFolder, folder_id)
            if result:
                return result
        return None

    def _search_folder(
        self, folder: ac.DataFolder, target_id: str
    ) -> ac.DataFolder | None:
        if folder.id == target_id:
            return folder
        for sub in folder.dataFolders:
            result = self._search_folder(sub, target_id)
            if result:
                return result
        return None

    def _find_project_name_for_folder(self, folder_id: str) -> str | None:
        """Return the name of the project that contains this folder, or None."""
        for project in self.app.data.dataProjects:
            if self._folder_in_subtree(project.rootFolder, folder_id):
                return project.name
        return None

    def _folder_in_subtree(self, folder: ac.DataFolder, target_id: str) -> bool:
        if folder.id == target_id:
            return True
        for sub in folder.dataFolders:
            if self._folder_in_subtree(sub, target_id):
                return True
        return False


# ---------------------------------------------------------------------------
# ProcessHandler
# ---------------------------------------------------------------------------

class ProcessHandler:
    _registry: dict[CmdNamesEnum, type] = {
        CmdNamesEnum.flat_pattern: FlatPatternSrvc,
        CmdNamesEnum.project_backup: ProjectBackupSrvc,
    }

    def __init__(self, _app: ac.Application, _ui: ac.UserInterface):
        self.app = _app
        self.ui = _ui
        self._instances: dict[CmdNamesEnum, object] = {}

    def get_service(self, cmd: CmdNamesEnum):
        if cmd not in self._instances:
            cls = self._registry.get(cmd)
            if cls is None:
                raise ValueError(f"No service registered for {cmd}")
            self._instances[cmd] = cls(self.app, self.ui)
        return self._instances[cmd]

    def handle_call(self, cmd: CmdNamesEnum, action_str, data: dict) -> HtmlResponseDTO:
        srvc = self.get_service(cmd)
        return srvc.handler(action_str, data)