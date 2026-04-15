# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, see <http://www.gnu.org/licenses/>.

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import uuid
import zipfile
from dataclasses import dataclass

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from bpy.types import AddonPreferences, Operator, Panel
from bpy_extras.io_utils import ImportHelper


bl_info = {
    "name": "Krita KRA Importer",
    "author": "OpenAI",
    "description": "Import Krita .kra files as image planes",
    "blender": (4, 2, 0),
    "version": (0, 2, 0),
    "location": "File > Import > Krita (.kra)",
    "warning": "",
    "category": "Import-Export",
}


TRANSLATIONS_ZH = {
    ("*", "Import Krita"): "导入 Krita",
    ("*", "Import"): "导入方式",
    ("*", "Use Visible Merge"): "使用可见合并",
    ("*", "Import the visible merged result as a single plane"): "将当前可见合并结果导入为单个平面",
    ("*", "Animation Sequence"): "动画序列",
    ("*", "Render the whole Krita animation as an image sequence on one plane"): "将整张 Krita 动画渲染为单个平面的图像序列",
    ("*", "Per Layer"): "分层导入",
    ("*", "Export layers through Krita and import them as separate planes"): "通过 Krita 导出图层并分别导入为平面",
    ("*", "Merge Layer Groups"): "合并图层组",
    ("*", "Export group projections from Krita instead of always recursing into child layers"): "优先导出 Krita 中的图层组投影，而不是总是递归到子图层",
    ("*", "Import Hidden Layers"): "导入隐藏图层",
    ("*", "Include layers hidden in Krita during per-layer export"): "在分层导入时包含 Krita 中隐藏的图层",
    ("*", "Use Emission"): "启用自发光",
    ("*", "Drive the material emission with the imported image color"): "使用导入图像的颜色驱动材质自发光",
    ("*", "Emission Strength"): "自发光强度",
    ("*", "Strength used when emission is enabled"): "启用自发光时使用的强度",
    ("*", "Cast Shadows"): "投射阴影",
    ("*", "Allow imported planes to cast shadows"): "允许导入的平面投射阴影",
    ("*", "Use Krita Frame Range"): "使用 Krita 帧范围",
    ("*", "Use the animation frame range stored in the Krita document"): "使用 Krita 文档中保存的动画帧范围",
    ("*", "Start Frame"): "起始帧",
    ("*", "First Krita frame to render when not using the document frame range"): "未使用文档帧范围时渲染的第一帧 Krita 帧",
    ("*", "End Frame"): "结束帧",
    ("*", "Last Krita frame to render when not using the document frame range"): "未使用文档帧范围时渲染的最后一帧 Krita 帧",
    ("*", "Frame Hold"): "帧保持",
    ("*", "How many Blender frames each rendered Krita frame should occupy"): "每张导出的 Krita 帧在 Blender 中保持多少帧",
    ("*", "Sequence Start"): "起始播放帧",
    ("*", "Timeline frame where the imported image sequence begins"): "导入图像序列在时间线中的起始帧",
    ("*", "Loop"): "循环播放",
    ("*", "Loop the image sequence during playback"): "播放时循环图像序列",
    ("*", "Pack Images"): "打包图像",
    ("*", "Pack exported images into the current .blend after import"): "导入后将导出的图像打包进当前 .blend",
    ("*", "Pixels Per Unit"): "每单位像素",
    ("*", "How many source pixels equal one Blender unit"): "多少源像素等于一个 Blender 单位",
    ("*", "Layer Spacing"): "图层间距",
    ("*", "Z offset between imported layers to prevent z-fighting"): "导入图层之间的 Z 轴偏移，用于避免闪烁重叠",
    ("*", "Krita Executable"): "Krita 可执行文件",
    ("*", "Path to krita.exe or kritarunner.exe used for per-layer export"): "用于分层导出的 krita.exe 或 kritarunner.exe 路径",
    ("*", "Per Layer import requires a working Krita installation."): "分层导入需要本机已正确安装 Krita。",
    ("*", "Set Krita Executable in addon preferences before importing from Krita."): "在从 Krita 导入之前，请先在插件偏好设置中配置 Krita 可执行文件。",
    ("*", "Reload KRA"): "KRA 重载",
    ("*", "Re-export the selected Krita import and update its planes"): "重新导出当前选中的 Krita 导入，并更新对应平面",
    ("*", "KRA Import"): "KRA 导入",
    ("*", "Select a KRA-imported object."): "请选择一个由 KRA 导入生成的对象。",
    ("*", "Krita (.kra)"): "Krita（.kra）",
    ("*", "Collection"): "集合",
    ("*", "Source"): "源文件",
    ("*", "Mode"): "模式",
    ("*", "Emission"): "自发光",
    ("*", "Shadows"): "阴影",
    ("*", "On"): "开",
    ("*", "Off"): "关",
    ("*", "Imported 1 plane"): "已导入 1 个平面",
    ("*", "Imported {:d} plane(s)"): "已导入 {:d} 个平面",
    ("*", "Imported animation sequence ({:d} playback frame(s), source {:d}-{:d})"): "已导入动画序列（{:d} 个播放帧，源帧范围 {:d}-{:d}）",
    ("*", "Select an object that belongs to a KRA import first"): "请先选中一个属于 KRA 导入结果的对象",
    ("*", "Reloaded {:d} plane(s) from Krita"): "已从 Krita 重新载入 {:d} 个平面",
}

TRANSLATIONS = {
    "zh_CN": TRANSLATIONS_ZH,
    "zh_HANS": TRANSLATIONS_ZH,
}


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
WEBP_SIGNATURE = b"RIFF"
CONFIG_FILE_NAME = "krita_layer_export_config.json"
MANIFEST_FILE_NAME = "krita_layer_export_manifest.json"
ERROR_FILE_NAME = "krita_layer_export_error.txt"
ANIMATION_CONFIG_FILE_NAME = "krita_animation_export_config.json"
ANIMATION_MANIFEST_FILE_NAME = "krita_animation_export_manifest.json"
ANIMATION_ERROR_FILE_NAME = "krita_animation_export_error.txt"
KRA_IMPORT_ID_PROP = "kra_import_id"
KRA_LAYER_KEY_PROP = "kra_layer_key"
KRA_SOURCE_PATH_PROP = "kra_source_path"
KRA_COLLECTION_PROP = "kra_import_collection"
KRA_IMPORT_MODE_PROP = "kra_import_mode"
KRA_MERGE_GROUPS_PROP = "kra_merge_groups"
KRA_IMPORT_HIDDEN_PROP = "kra_import_hidden"
KRA_USE_EMISSION_PROP = "kra_use_emission"
KRA_EMISSION_STRENGTH_PROP = "kra_emission_strength"
KRA_CAST_SHADOWS_PROP = "kra_cast_shadows"
KRA_PACK_IMAGES_PROP = "kra_pack_images"
KRA_PIXELS_PER_UNIT_PROP = "kra_pixels_per_unit"
KRA_LAYER_SPACING_PROP = "kra_layer_spacing"
KRA_USE_KRITA_FRAME_RANGE_PROP = "kra_use_krita_frame_range"
KRA_ANIMATION_START_FRAME_PROP = "kra_animation_start_frame"
KRA_ANIMATION_END_FRAME_PROP = "kra_animation_end_frame"
KRA_FRAME_HOLD_PROP = "kra_frame_hold"
KRA_SEQUENCE_START_FRAME_PROP = "kra_sequence_start_frame"
KRA_LOOP_SEQUENCE_PROP = "kra_loop_sequence"


KRITA_EXPORT_SCRIPT = textwrap.dedent(
    """
    import json
    import os
    import sys
    import traceback

    from krita import InfoObject, Krita

    DEFAULT_ERROR_FILE_NAME = "krita_layer_export_error.txt"


    def _coerce_arg(args):
        if not args:
            raise RuntimeError("kritarunner did not pass any arguments to main()")

        candidate = args[0]
        if isinstance(candidate, (list, tuple)):
            if not candidate:
                raise RuntimeError("kritarunner passed an empty nested argument list to main()")
            candidate = candidate[0]

        if not isinstance(candidate, str):
            raise RuntimeError(f"kritarunner passed an unsupported argument type: {type(candidate)!r}")

        return candidate


    def _default_error_path(config_path):
        if not config_path:
            return DEFAULT_ERROR_FILE_NAME
        return os.path.join(os.path.dirname(config_path), DEFAULT_ERROR_FILE_NAME)


    def _write_error(error_path, message):
        try:
            with open(error_path, "w", encoding="utf-8") as handle:
                handle.write(message)
        except Exception:
            pass


    def _node_type(node):
        try:
            return str(node.type()).lower()
        except Exception:
            return ""


    def _document_export_subdir(document):
        document_name = document.fileName() if document.fileName() else "Untitled"
        file_name = os.path.splitext(os.path.basename(document_name))[0]
        return file_name


    def _export_root_dir(config, document):
        return os.path.join(config["export_dir"], _document_export_subdir(document))


    def _collect_manifest_entries(parent_node, parent_dir, config, manifest_layers, order_ref):
        for node in parent_node.childNodes():
            node_type = _node_type(node)
            node_name = node.name()

            if not config["import_hidden"] and not node.visible():
                continue
            if not config["export_filter_layers"] and "filter" in node_type:
                continue

            if node_type == "grouplayer" and not config["merge_groups"]:
                new_dir = os.path.join(parent_dir, node_name)
                _collect_manifest_entries(node, new_dir, config, manifest_layers, order_ref)
                continue

            bounds = node.bounds()
            if bounds.width() <= 0 or bounds.height() <= 0:
                continue

            export_path = os.path.join(parent_dir, f"{node_name}.png")
            manifest_layers.append(
                {
                    "name": node_name,
                    "file": export_path,
                    "layer_key": os.path.relpath(export_path, config["export_dir"]).replace(os.sep, "/"),
                    "left": int(bounds.x()),
                    "top": int(bounds.y()),
                    "width": int(bounds.width()),
                    "height": int(bounds.height()),
                    "opacity": float(node.opacity()) / 255.0,
                    "nodetype": node_type,
                    "order": order_ref[0],
                }
            )
            order_ref[0] += 1


    def _export_layers_with_official_plugin(document, config):
        try:
            from exportlayers.uiexportlayers import UIExportLayers
        except Exception as exc:
            raise RuntimeError("Export Layers plugin not available/enabled") from exc

        exporter = UIExportLayers()
        exporter.directoryTextField.setText(config["export_dir"])
        exporter.exportFilterLayersCheckBox.setChecked(config["export_filter_layers"])
        exporter.batchmodeCheckBox.setChecked(True)
        exporter.groupAsLayer.setChecked(config["merge_groups"])
        exporter.ignoreInvisibleLayersCheckBox.setChecked(not config["import_hidden"])
        exporter.cropToImageBounds.setChecked(True)
        exporter.formatsComboBox.clear()
        exporter.formatsComboBox.addItem("PNG")
        exporter.formatsComboBox.setCurrentIndex(0)
        exporter.rectWidthSpinBox.setValue(document.width())
        exporter.rectHeightSpinBox.setValue(document.height())
        exporter.resSpinBox.setValue(document.resolution())
        exporter.export(document)


    def main(*args):
        config_path = None
        error_path = None
        try:
            print(f"[krita-layer-export] raw args: {args!r}")
            config_path = _coerce_arg(args)
            error_path = _default_error_path(config_path)
            print(f"[krita-layer-export] config path: {config_path}")

            if not os.path.isfile(config_path):
                raise RuntimeError(f"Config file does not exist: {config_path}")

            with open(config_path, "r", encoding="utf-8") as handle:
                config = json.load(handle)

            error_path = config.get("error_path") or error_path
            print("[krita-layer-export] config loaded")

            app = Krita.instance()
            app.setBatchmode(True)
            print("[krita-layer-export] Krita.instance() ready")

            document = app.openDocument(config["kra_path"])
            if document is None:
                raise RuntimeError("Krita could not open the .kra document")
            print(f"[krita-layer-export] document opened: {config['kra_path']}")

            document.setBatchmode(True)
            document.waitForDone()
            print("[krita-layer-export] document is ready")

            _export_layers_with_official_plugin(document, config)
            print("[krita-layer-export] official Export Layers plugin completed")

            export_root = _export_root_dir(config, document)
            if not os.path.isdir(export_root):
                raise RuntimeError(f"Export Layers plugin produced no export directory: {export_root}")

            manifest_layers = []
            order_ref = [0]
            _collect_manifest_entries(document.rootNode(), export_root, config, manifest_layers, order_ref)
            print(f"[krita-layer-export] exported layers: {len(manifest_layers)}")

            missing_files = [item["file"] for item in manifest_layers if not os.path.isfile(item["file"])]
            if missing_files:
                print(f"[krita-layer-export] missing exported files: {missing_files!r}")
            manifest_layers = [item for item in manifest_layers if os.path.isfile(item["file"])]

            if not manifest_layers:
                raise RuntimeError(
                    "Export Layers plugin produced zero files that match the expected node mapping"
                )

            manifest = {
                "canvas_width": int(document.width()),
                "canvas_height": int(document.height()),
                "layers": manifest_layers,
            }

            with open(config["manifest_path"], "w", encoding="utf-8") as handle:
                json.dump(manifest, handle, ensure_ascii=False, indent=2)

            try:
                document.close()
            except Exception:
                pass
            print(f"[krita-layer-export] manifest written: {config['manifest_path']}")
            return 0
        except Exception:
            if error_path is None:
                error_path = _default_error_path(config_path)
            _write_error(error_path, traceback.format_exc())
            raise
    """
)


KRITA_ANIMATION_EXPORT_SCRIPT = textwrap.dedent(
    """
    import json
    import os
    import shutil
    import sys
    import traceback

    from krita import InfoObject, Krita

    DEFAULT_ERROR_FILE_NAME = "krita_animation_export_error.txt"


    def _coerce_arg(args):
        if not args:
            raise RuntimeError("kritarunner did not pass any arguments to main()")

        candidate = args[0]
        if isinstance(candidate, (list, tuple)):
            if not candidate:
                raise RuntimeError("kritarunner passed an empty nested argument list to main()")
            candidate = candidate[0]

        if not isinstance(candidate, str):
            raise RuntimeError(f"kritarunner passed an unsupported argument type: {type(candidate)!r}")

        return candidate


    def _default_error_path(config_path):
        if not config_path:
            return DEFAULT_ERROR_FILE_NAME
        return os.path.join(os.path.dirname(config_path), DEFAULT_ERROR_FILE_NAME)


    def _write_error(error_path, message):
        try:
            with open(error_path, "w", encoding="utf-8") as handle:
                handle.write(message)
        except Exception:
            pass


    def _save_projection_frame(document, frame_number, output_path):
        document.setCurrentTime(frame_number)
        document.refreshProjection()
        document.waitForDone()
        export_config = InfoObject()
        if not document.exportImage(output_path, export_config):
            raise RuntimeError(f"Failed to save frame {frame_number} to {output_path}")


    def main(*args):
        config_path = None
        error_path = None
        try:
            print(f"[krita-animation-export] raw args: {args!r}")
            config_path = _coerce_arg(args)
            error_path = _default_error_path(config_path)
            print(f"[krita-animation-export] config path: {config_path}")

            if not os.path.isfile(config_path):
                raise RuntimeError(f"Config file does not exist: {config_path}")

            with open(config_path, "r", encoding="utf-8") as handle:
                config = json.load(handle)

            error_path = config.get("error_path") or error_path
            print("[krita-animation-export] config loaded")

            app = Krita.instance()
            app.setBatchmode(True)
            print("[krita-animation-export] Krita.instance() ready")

            document = app.openDocument(config["kra_path"])
            if document is None:
                raise RuntimeError("Krita could not open the .kra document")

            document.setBatchmode(True)
            document.waitForDone()

            detected_start = int(document.fullClipRangeStartTime())
            detected_end = int(document.fullClipRangeEndTime())
            detected_fps = int(document.framesPerSecond())
            start_frame = detected_start if config["use_krita_frame_range"] else int(config["start_frame"])
            end_frame = detected_end if config["use_krita_frame_range"] else int(config["end_frame"])

            if end_frame < start_frame:
                raise RuntimeError("Animation end frame must be greater than or equal to start frame")

            export_dir = config["frames_dir"]
            if os.path.isdir(export_dir):
                shutil.rmtree(export_dir, ignore_errors=True)
            os.makedirs(export_dir, exist_ok=True)

            frames = []
            sequence_index = 1
            for frame_number in range(start_frame, end_frame + 1):
                output_path = os.path.join(export_dir, f"{sequence_index:04d}.png")
                _save_projection_frame(document, frame_number, output_path)
                frames.append(
                    {
                        "source_frame": frame_number,
                        "file": output_path,
                        "sequence_index": sequence_index,
                    }
                )
                sequence_index += 1

            manifest = {
                "canvas_width": int(document.width()),
                "canvas_height": int(document.height()),
                "fps": detected_fps,
                "detected_start_frame": detected_start,
                "detected_end_frame": detected_end,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "frames": frames,
            }

            with open(config["manifest_path"], "w", encoding="utf-8") as handle:
                json.dump(manifest, handle, ensure_ascii=False, indent=2)

            try:
                document.close()
            except Exception:
                pass
            return 0
        except Exception:
            if error_path is None:
                error_path = _default_error_path(config_path)
            _write_error(error_path, traceback.format_exc())
            raise
    """
)


def _sanitize_name(value: str) -> str:
    cleaned = bpy.path.clean_name(value) or "KritaImport"
    return cleaned[:63]


def _normalize_path(value: str) -> str:
    return str(Path(bpy.path.abspath(value)).expanduser().resolve())


def _validate_kra_source_path(source_path: str) -> None:
    if not source_path:
        raise RuntimeError("No .kra file was selected")

    suffix = Path(source_path).suffix.lower()
    if suffix not in {".kra", ".krz"}:
        raise RuntimeError(f"Expected a .kra or .krz file, got: {source_path}")


def _resolve_kra_source_path(raw_path: str) -> str:
    _validate_kra_source_path(raw_path)
    return _normalize_path(raw_path)


def _get_addon_preferences() -> "KRAIMPORTER_APT_preferences | None":
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def _detect_extension(blob: bytes, fallback_name: str = "") -> str | None:
    lower_name = fallback_name.lower()
    if lower_name.endswith(".png") or blob.startswith(PNG_SIGNATURE):
        return ".png"
    if lower_name.endswith((".jpg", ".jpeg")) or blob.startswith(JPEG_SIGNATURE):
        return ".jpg"
    if lower_name.endswith(".webp") or (blob.startswith(WEBP_SIGNATURE) and blob[8:12] == b"WEBP"):
        return ".webp"
    return None


@dataclass
class ImportedLayer:
    name: str
    file_path: str
    layer_key: str
    left: int
    top: int
    width: int
    height: int
    opacity: float
    nodetype: str
    order: int


@dataclass
class LayerManifest:
    canvas_width: int
    canvas_height: int
    layers: list[ImportedLayer]


@dataclass
class AnimationFrame:
    source_frame: int
    file_path: str
    sequence_index: int


@dataclass
class AnimationManifest:
    canvas_width: int
    canvas_height: int
    fps: int
    detected_start_frame: int
    detected_end_frame: int
    start_frame: int
    end_frame: int
    frames: list[AnimationFrame]


class KraArchive:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.archive = zipfile.ZipFile(filepath, "r")

    def close(self) -> None:
        self.archive.close()

    def extract_merged_image(self, target_dir: str, output_name: str) -> str:
        blob = self.archive.read("mergedimage.png")
        os.makedirs(target_dir, exist_ok=True)
        output_path = os.path.join(target_dir, output_name + ".png")
        with open(output_path, "wb") as handle:
            handle.write(blob)
        return output_path


class KRAIMPORTER_APT_preferences(AddonPreferences):
    bl_idname = __package__

    krita_executable_path: StringProperty(
        name="Krita Executable",
        subtype="FILE_PATH",
        description="Path to krita.exe or kritarunner.exe used for per-layer export",
        default="",
    )

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        layout.prop(self, "krita_executable_path")
        layout.label(text="Per Layer import requires a working Krita installation.")


def _resolve_krita_runner_path(krita_executable_path: str) -> str:
    if not krita_executable_path:
        raise RuntimeError("Krita executable path is not configured in the addon preferences")

    configured = Path(bpy.path.abspath(krita_executable_path)).expanduser()
    if not configured.exists():
        raise RuntimeError(f"Krita executable path does not exist: {configured}")

    if configured.name.lower().startswith("kritarunner"):
        return str(configured)

    runner_name = "kritarunner.exe" if configured.suffix.lower() == ".exe" else "kritarunner"
    runner_path = configured.with_name(runner_name)
    if not runner_path.exists():
        raise RuntimeError(
            f"Could not find kritarunner next to the configured Krita executable: {runner_path}"
        )
    return str(runner_path)


def _kritarunner_script_dir() -> str:
    appdata = os.getenv("APPDATA")
    if not appdata:
        raise RuntimeError("APPDATA is not available; cannot locate kritarunner's user script directory")

    script_dir = os.path.join(appdata, "kritarunner")
    os.makedirs(script_dir, exist_ok=True)
    return script_dir


def _write_krita_export_script(module_name: str, script_text: str = KRITA_EXPORT_SCRIPT) -> str:
    script_dir = _kritarunner_script_dir()
    script_path = os.path.join(script_dir, f"{module_name}.py")
    with open(script_path, "w", encoding="utf-8") as handle:
        handle.write(script_text)
    return script_path


def _read_optional_text(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read().strip()


def _is_retryable_kritarunner_failure(result: subprocess.CompletedProcess[str], error_path: str) -> bool:
    stderr_text = (result.stderr or "").strip()
    stdout_text = (result.stdout or "").strip()
    error_text = _read_optional_text(error_path)
    if error_text:
        return False
    if stdout_text:
        return False
    if not stderr_text:
        return False

    retry_markers = (
        "Could not find platform independent libraries <prefix>",
        "added to PYTHONPATH",
    )
    return any(marker in stderr_text for marker in retry_markers)


def _format_krita_subprocess_failure(
    *,
    headline: str,
    command: list[str],
    runner_path: str,
    manifest_path: str,
    error_path: str,
    result: subprocess.CompletedProcess[str],
) -> str:
    details_parts = []
    if result.stderr.strip():
        details_parts.append("stderr:\n" + result.stderr.strip())
    if result.stdout.strip():
        details_parts.append("stdout:\n" + result.stdout.strip())
    error_text = _read_optional_text(error_path)
    if error_text:
        details_parts.append("error file:\n" + error_text)
    details = "\n\n".join(details_parts).strip()
    return (
        f"{headline}\n"
        f"command: {' '.join(command)}\n"
        f"runner: {runner_path}\n"
        f"manifest: {manifest_path}\n"
        f"error file: {error_path}\n"
        f"{details}"
    ).strip()


def _run_kritarunner_command(
    *,
    command: list[str],
    cwd: str,
    runner_path: str,
    manifest_path: str,
    error_path: str,
    failure_headline: str,
) -> subprocess.CompletedProcess[str]:
    last_result: subprocess.CompletedProcess[str] | None = None
    for attempt in range(2):
        if os.path.exists(error_path):
            try:
                os.remove(error_path)
            except OSError:
                pass

        result = subprocess.run(
            command,
            cwd=cwd,
            env=os.environ.copy(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        last_result = result

        if result.returncode == 0:
            return result

        if attempt == 0 and _is_retryable_kritarunner_failure(result, error_path):
            continue

        raise RuntimeError(
            _format_krita_subprocess_failure(
                headline=failure_headline,
                command=command,
                runner_path=runner_path,
                manifest_path=manifest_path,
                error_path=error_path,
                result=result,
            )
        )

    assert last_result is not None
    return last_result


def _run_krita_layer_export(
    kra_path: str,
    export_dir: str,
    merge_groups: bool,
    import_hidden: bool,
    krita_executable_path: str,
) -> LayerManifest:
    runner_path = _resolve_krita_runner_path(krita_executable_path)
    script_module_name = f"krita_layer_export_runner_{uuid.uuid4().hex}"
    script_path = _write_krita_export_script(script_module_name)

    config_path = os.path.join(export_dir, CONFIG_FILE_NAME)
    manifest_path = os.path.join(export_dir, MANIFEST_FILE_NAME)
    error_path = os.path.join(export_dir, ERROR_FILE_NAME)

    config = {
        "kra_path": kra_path,
        "export_dir": export_dir,
        "merge_groups": merge_groups,
        "import_hidden": import_hidden,
        "export_filter_layers": False,
        "manifest_path": manifest_path,
        "error_path": error_path,
    }
    with open(config_path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)

    command = [runner_path, "-s", script_module_name, "-f", "main", config_path]
    try:
        result = _run_kritarunner_command(
            command=command,
            cwd=export_dir,
            runner_path=runner_path,
            manifest_path=manifest_path,
            error_path=error_path,
            failure_headline="Krita layer export failed.",
        )
    finally:
        try:
            os.remove(script_path)
        except OSError:
            pass

    if not os.path.exists(manifest_path):
        raise RuntimeError(
            _format_krita_subprocess_failure(
                headline="Krita layer export did not produce a manifest file.",
                command=command,
                runner_path=runner_path,
                manifest_path=manifest_path,
                error_path=error_path,
                result=result,
            )
        )

    with open(manifest_path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    layers = [
        ImportedLayer(
            name=item["name"],
            file_path=item["file"],
            layer_key=item.get("layer_key", item["name"]),
            left=int(item["left"]),
            top=int(item["top"]),
            width=int(item["width"]),
            height=int(item["height"]),
            opacity=float(item["opacity"]),
            nodetype=item["nodetype"],
            order=int(item["order"]),
        )
        for item in payload.get("layers", [])
    ]

    return LayerManifest(
        canvas_width=int(payload["canvas_width"]),
        canvas_height=int(payload["canvas_height"]),
        layers=layers,
    )


def _run_krita_animation_export(
    *,
    kra_path: str,
    export_dir: str,
    use_krita_frame_range: bool,
    start_frame: int,
    end_frame: int,
    krita_executable_path: str,
) -> AnimationManifest:
    runner_path = _resolve_krita_runner_path(krita_executable_path)
    script_module_name = f"krita_animation_export_runner_{uuid.uuid4().hex}"
    script_path = _write_krita_export_script(script_module_name, KRITA_ANIMATION_EXPORT_SCRIPT)

    frames_dir = os.path.join(export_dir, "frames_source")
    config_path = os.path.join(export_dir, ANIMATION_CONFIG_FILE_NAME)
    manifest_path = os.path.join(export_dir, ANIMATION_MANIFEST_FILE_NAME)
    error_path = os.path.join(export_dir, ANIMATION_ERROR_FILE_NAME)

    config = {
        "kra_path": kra_path,
        "frames_dir": frames_dir,
        "use_krita_frame_range": use_krita_frame_range,
        "start_frame": start_frame,
        "end_frame": end_frame,
        "manifest_path": manifest_path,
        "error_path": error_path,
    }
    with open(config_path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)

    command = [runner_path, "-s", script_module_name, "-f", "main", config_path]
    try:
        result = _run_kritarunner_command(
            command=command,
            cwd=export_dir,
            runner_path=runner_path,
            manifest_path=manifest_path,
            error_path=error_path,
            failure_headline="Krita animation export failed.",
        )
    finally:
        try:
            os.remove(script_path)
        except OSError:
            pass

    if not os.path.exists(manifest_path):
        raise RuntimeError(
            _format_krita_subprocess_failure(
                headline="Krita animation export did not produce a manifest file.",
                command=command,
                runner_path=runner_path,
                manifest_path=manifest_path,
                error_path=error_path,
                result=result,
            )
        )

    with open(manifest_path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    frames = [
        AnimationFrame(
            source_frame=int(item["source_frame"]),
            file_path=item["file"],
            sequence_index=int(item["sequence_index"]),
        )
        for item in payload.get("frames", [])
    ]

    return AnimationManifest(
        canvas_width=int(payload["canvas_width"]),
        canvas_height=int(payload["canvas_height"]),
        fps=int(payload["fps"]),
        detected_start_frame=int(payload["detected_start_frame"]),
        detected_end_frame=int(payload["detected_end_frame"]),
        start_frame=int(payload["start_frame"]),
        end_frame=int(payload["end_frame"]),
        frames=frames,
    )


def ensure_collection(context: bpy.types.Context, name: str) -> bpy.types.Collection:
    collection = bpy.data.collections.new(name)
    context.scene.collection.children.link(collection)
    return collection


def _find_collection_by_import_id(import_id: str) -> bpy.types.Collection | None:
    for collection in bpy.data.collections:
        if collection.get(KRA_IMPORT_ID_PROP) == import_id:
            return collection
    return None


def _find_import_objects(import_id: str) -> list[bpy.types.Object]:
    return [obj for obj in bpy.data.objects if obj.get(KRA_IMPORT_ID_PROP) == import_id]


def _store_collection_metadata(
    collection: bpy.types.Collection,
    import_id: str,
    source_path: str,
    import_settings: dict[str, object],
) -> None:
    collection[KRA_IMPORT_ID_PROP] = import_id
    collection[KRA_SOURCE_PATH_PROP] = source_path
    collection[KRA_IMPORT_MODE_PROP] = import_settings["import_mode"]
    collection[KRA_MERGE_GROUPS_PROP] = bool(import_settings["merge_groups"])
    collection[KRA_IMPORT_HIDDEN_PROP] = bool(import_settings["import_hidden"])
    collection[KRA_USE_EMISSION_PROP] = bool(import_settings["use_emission"])
    collection[KRA_EMISSION_STRENGTH_PROP] = float(import_settings["emission_strength"])
    collection[KRA_CAST_SHADOWS_PROP] = bool(import_settings["cast_shadows"])
    collection[KRA_PACK_IMAGES_PROP] = bool(import_settings["pack_images"])
    collection[KRA_PIXELS_PER_UNIT_PROP] = float(import_settings["pixels_per_unit"])
    collection[KRA_LAYER_SPACING_PROP] = float(import_settings["layer_spacing"])
    collection[KRA_USE_KRITA_FRAME_RANGE_PROP] = bool(import_settings["use_krita_frame_range"])
    collection[KRA_ANIMATION_START_FRAME_PROP] = int(import_settings["animation_start_frame"])
    collection[KRA_ANIMATION_END_FRAME_PROP] = int(import_settings["animation_end_frame"])
    collection[KRA_FRAME_HOLD_PROP] = int(import_settings["frame_hold"])
    collection[KRA_SEQUENCE_START_FRAME_PROP] = int(import_settings["sequence_start_frame"])
    collection[KRA_LOOP_SEQUENCE_PROP] = bool(import_settings["loop_sequence"])


def _read_collection_metadata(collection: bpy.types.Collection) -> dict[str, object]:
    source_path = collection.get(KRA_SOURCE_PATH_PROP)
    if not source_path:
        raise RuntimeError("Selected KRA import is missing its source file path metadata")

    return {
        "import_id": str(collection.get(KRA_IMPORT_ID_PROP, "")),
        "source_path": str(source_path),
        "import_mode": str(collection.get(KRA_IMPORT_MODE_PROP, "MERGED")),
        "merge_groups": bool(collection.get(KRA_MERGE_GROUPS_PROP, True)),
        "import_hidden": bool(collection.get(KRA_IMPORT_HIDDEN_PROP, False)),
        "use_emission": bool(collection.get(KRA_USE_EMISSION_PROP, False)),
        "emission_strength": float(collection.get(KRA_EMISSION_STRENGTH_PROP, 1.0)),
        "cast_shadows": bool(collection.get(KRA_CAST_SHADOWS_PROP, False)),
        "pack_images": bool(collection.get(KRA_PACK_IMAGES_PROP, True)),
        "pixels_per_unit": float(collection.get(KRA_PIXELS_PER_UNIT_PROP, 1000.0)),
        "layer_spacing": float(collection.get(KRA_LAYER_SPACING_PROP, 0.001)),
        "use_krita_frame_range": bool(collection.get(KRA_USE_KRITA_FRAME_RANGE_PROP, True)),
        "animation_start_frame": int(collection.get(KRA_ANIMATION_START_FRAME_PROP, 1)),
        "animation_end_frame": int(collection.get(KRA_ANIMATION_END_FRAME_PROP, 1)),
        "frame_hold": int(collection.get(KRA_FRAME_HOLD_PROP, 1)),
        "sequence_start_frame": int(collection.get(KRA_SEQUENCE_START_FRAME_PROP, 0)),
        "loop_sequence": bool(collection.get(KRA_LOOP_SEQUENCE_PROP, True)),
    }


def _tag_import_object(
    obj: bpy.types.Object,
    import_id: str,
    layer_key: str,
    source_path: str,
    collection_name: str,
) -> None:
    obj[KRA_IMPORT_ID_PROP] = import_id
    obj[KRA_LAYER_KEY_PROP] = layer_key
    obj[KRA_SOURCE_PATH_PROP] = source_path
    obj[KRA_COLLECTION_PROP] = collection_name


def _find_selected_import_context(
    context: bpy.types.Context,
) -> tuple[str | None, bpy.types.Collection | None]:
    candidates = []
    if context.active_object is not None:
        candidates.append(context.active_object)
    for obj in context.selected_objects:
        if obj not in candidates:
            candidates.append(obj)

    for obj in candidates:
        import_id = obj.get(KRA_IMPORT_ID_PROP)
        if not import_id:
            continue
        collection = _find_collection_by_import_id(str(import_id))
        if collection is not None:
            return str(import_id), collection

    return None, None


def _safe_remove_material(material: bpy.types.Material | None) -> None:
    if material is not None and material.users == 0:
        bpy.data.materials.remove(material)


def _safe_remove_image(image: bpy.types.Image | None) -> None:
    if image is not None and image.users == 0:
        bpy.data.images.remove(image)


def _replace_object_mesh(obj: bpy.types.Object, width: float, height: float) -> None:
    old_mesh = obj.data if isinstance(obj.data, bpy.types.Mesh) else None
    obj.data = create_plane_mesh(obj.name, width, height)
    if old_mesh is not None and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)


def _assign_object_material(
    obj: bpy.types.Object,
    image: bpy.types.Image,
    opacity: float,
    use_emission: bool,
    emission_strength: float,
    sequence_settings: dict[str, object] | None = None,
) -> None:
    old_material = obj.data.materials[0] if obj.data.materials else None
    old_image = None
    if old_material is not None and old_material.use_nodes:
        for node in old_material.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                old_image = node.image
                break

    obj.data.materials.clear()
    material = ensure_image_material(
        f"{_sanitize_name(obj.name)}_MAT",
        image,
        opacity,
        use_emission,
        emission_strength,
        sequence_settings=sequence_settings,
    )
    obj.data.materials.append(material)

    _safe_remove_material(old_material)
    _safe_remove_image(old_image)


def _set_object_shadow_state(obj: bpy.types.Object, cast_shadows: bool) -> None:
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = cast_shadows


def _asset_root_for_source(source_path: str, pack_images: bool) -> str:
    stem = _sanitize_name(Path(source_path).stem)
    if pack_images:
        return tempfile.mkdtemp(prefix=f"{stem}_", dir=tempfile.gettempdir())

    source_dir = Path(source_path).resolve().parent
    asset_dir = source_dir / f"{stem}_krita_export"
    asset_dir.mkdir(parents=True, exist_ok=True)
    return str(asset_dir)


def _display_import_mode(import_mode: str) -> str:
    return {
        "MERGED": "Use Visible Merge",
        "ANIMATION": "Animation Sequence",
        "LAYERS": "Per Layer",
    }.get(import_mode, import_mode)


def _build_animation_sequence(
    source_frames: list[AnimationFrame],
    export_dir: str,
    frame_hold: int,
) -> list[str]:
    if frame_hold <= 1:
        return [frame.file_path for frame in source_frames]

    remap_dir = os.path.join(export_dir, "frames_remapped")
    shutil.rmtree(remap_dir, ignore_errors=True)
    os.makedirs(remap_dir, exist_ok=True)

    remapped_paths: list[str] = []
    sequence_index = 1
    for frame in source_frames:
        suffix = Path(frame.file_path).suffix or ".png"
        for _ in range(frame_hold):
            output_path = os.path.join(remap_dir, f"{sequence_index:04d}{suffix}")
            shutil.copy2(frame.file_path, output_path)
            remapped_paths.append(output_path)
            sequence_index += 1
    return remapped_paths


def _configure_sequence_image_user(
    texture: bpy.types.ShaderNodeTexImage,
    image: bpy.types.Image,
    sequence_paths: list[str],
    sequence_start_frame: int,
    loop_sequence: bool,
) -> None:
    if not sequence_paths:
        raise RuntimeError("Animation sequence did not produce any frames")

    image.source = "SEQUENCE"
    image.filepath = sequence_paths[0]
    image.filepath_raw = sequence_paths[0]
    image.reload()
    texture.image_user.frame_start = sequence_start_frame
    texture.image_user.frame_offset = 0
    texture.image_user.frame_duration = len(sequence_paths)
    texture.image_user.use_cyclic = loop_sequence
    texture.image_user.use_auto_refresh = True


def _plane_location(
    *,
    left: int,
    top: int,
    width: int,
    height: int,
    canvas_width: int,
    canvas_height: int,
    total_layers: int,
    index: int,
    pixels_per_unit: float,
    layer_spacing: float,
    import_mode: str,
) -> tuple[float, float, float]:
    center_x = (left + (width / 2.0) - (canvas_width / 2.0)) / pixels_per_unit
    center_y = -((top + (height / 2.0) - (canvas_height / 2.0)) / pixels_per_unit)
    z = -((total_layers - index - 1) * layer_spacing) if import_mode == "LAYERS" else 0.0
    return (center_x, center_y, z)


def _upsert_import_object(
    *,
    collection: bpy.types.Collection,
    import_id: str,
    source_path: str,
    layer_key: str,
    layer_name: str,
    image: bpy.types.Image,
    width: float,
    height: float,
    location: tuple[float, float, float],
    opacity: float,
    use_emission: bool,
    emission_strength: float,
    cast_shadows: bool,
    sequence_settings: dict[str, object] | None,
    existing_objects: dict[str, bpy.types.Object],
) -> bpy.types.Object:
    object_name = _sanitize_name(layer_name)
    obj = existing_objects.pop(layer_key, None)
    if obj is None:
        mesh = create_plane_mesh(object_name, width, height)
        obj = bpy.data.objects.new(object_name, mesh)
        collection.objects.link(obj)
    else:
        if collection not in obj.users_collection:
            collection.objects.link(obj)
        obj.name = object_name
        _replace_object_mesh(obj, width, height)

    obj.location = location
    _assign_object_material(
        obj,
        image,
        opacity,
        use_emission,
        emission_strength,
        sequence_settings=sequence_settings,
    )
    _set_object_shadow_state(obj, cast_shadows)
    _tag_import_object(obj, import_id, layer_key, source_path, collection.name)
    return obj


def _delete_import_object(obj: bpy.types.Object) -> None:
    material = obj.data.materials[0] if isinstance(obj.data, bpy.types.Mesh) and obj.data.materials else None
    image = None
    if material is not None and material.use_nodes:
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                image = node.image
                break

    mesh = obj.data if isinstance(obj.data, bpy.types.Mesh) else None
    bpy.data.objects.remove(obj, do_unlink=True)

    if mesh is not None and mesh.users == 0:
        bpy.data.meshes.remove(mesh)
    _safe_remove_material(material)
    _safe_remove_image(image)


def _reload_import_collection(
    context: bpy.types.Context,
    collection: bpy.types.Collection,
) -> int:
    config = _read_collection_metadata(collection)
    source_path = _normalize_path(str(config["source_path"]))
    _validate_kra_source_path(source_path)
    import_id = str(config["import_id"])
    pack_images = bool(config["pack_images"])
    asset_root = _asset_root_for_source(source_path, pack_images)
    cleanup_root = pack_images
    archive: KraArchive | None = None

    try:
        existing_objects = {
            str(obj.get(KRA_LAYER_KEY_PROP)): obj
            for obj in _find_import_objects(import_id)
            if obj.get(KRA_LAYER_KEY_PROP)
        }

        if str(config["import_mode"]) == "MERGED":
            archive = KraArchive(source_path)
            image_path = archive.extract_merged_image(asset_root, "mergedimage")
            image = bpy.data.images.load(image_path, check_existing=False)
            if pack_images:
                image.pack()

            _upsert_import_object(
                collection=collection,
                import_id=import_id,
                source_path=source_path,
                layer_key="merged",
                layer_name=Path(source_path).stem,
                image=image,
                width=image.size[0] / float(config["pixels_per_unit"]),
                height=image.size[1] / float(config["pixels_per_unit"]),
                location=(0.0, 0.0, 0.0),
                opacity=1.0,
                use_emission=bool(config["use_emission"]),
                emission_strength=float(config["emission_strength"]),
                cast_shadows=bool(config["cast_shadows"]),
                sequence_settings=None,
                existing_objects=existing_objects,
            )
        elif str(config["import_mode"]) == "ANIMATION":
            if pack_images:
                raise RuntimeError("Animation sequence import currently requires Pack Images to be disabled")

            prefs = _get_addon_preferences()
            krita_path = prefs.krita_executable_path if prefs else ""
            manifest = _run_krita_animation_export(
                kra_path=source_path,
                export_dir=asset_root,
                use_krita_frame_range=bool(config["use_krita_frame_range"]),
                start_frame=int(config["animation_start_frame"]),
                end_frame=int(config["animation_end_frame"]),
                krita_executable_path=krita_path,
            )
            if not manifest.frames:
                raise RuntimeError("Krita exported zero animation frames from this document")

            sequence_paths = _build_animation_sequence(
                manifest.frames,
                asset_root,
                int(config["frame_hold"]),
            )
            image = bpy.data.images.load(sequence_paths[0], check_existing=False)
            _upsert_import_object(
                collection=collection,
                import_id=import_id,
                source_path=source_path,
                layer_key="animation_merged",
                layer_name=Path(source_path).stem,
                image=image,
                width=manifest.canvas_width / float(config["pixels_per_unit"]),
                height=manifest.canvas_height / float(config["pixels_per_unit"]),
                location=(0.0, 0.0, 0.0),
                opacity=1.0,
                use_emission=bool(config["use_emission"]),
                emission_strength=float(config["emission_strength"]),
                cast_shadows=bool(config["cast_shadows"]),
                sequence_settings={
                    "paths": sequence_paths,
                    "start_frame": int(config["sequence_start_frame"]),
                    "loop": bool(config["loop_sequence"]),
                },
                existing_objects=existing_objects,
            )
        else:
            prefs = _get_addon_preferences()
            krita_path = prefs.krita_executable_path if prefs else ""
            manifest = _run_krita_layer_export(
                kra_path=source_path,
                export_dir=asset_root,
                merge_groups=bool(config["merge_groups"]),
                import_hidden=bool(config["import_hidden"]),
                krita_executable_path=krita_path,
            )
            if not manifest.layers:
                raise RuntimeError("Krita exported zero layers from this document")

            for layer in manifest.layers:
                image = bpy.data.images.load(layer.file_path, check_existing=False)
                if pack_images:
                    image.pack()

                _upsert_import_object(
                    collection=collection,
                    import_id=import_id,
                    source_path=source_path,
                    layer_key=layer.layer_key,
                    layer_name=layer.name,
                    image=image,
                    width=layer.width / float(config["pixels_per_unit"]),
                    height=layer.height / float(config["pixels_per_unit"]),
                    location=_plane_location(
                        left=layer.left,
                        top=layer.top,
                        width=layer.width,
                        height=layer.height,
                        canvas_width=manifest.canvas_width,
                        canvas_height=manifest.canvas_height,
                        total_layers=len(manifest.layers),
                        index=layer.order,
                        pixels_per_unit=float(config["pixels_per_unit"]),
                        layer_spacing=float(config["layer_spacing"]),
                        import_mode="LAYERS",
                    ),
                    opacity=layer.opacity,
                    use_emission=bool(config["use_emission"]),
                    emission_strength=float(config["emission_strength"]),
                    cast_shadows=bool(config["cast_shadows"]),
                    sequence_settings=None,
                    existing_objects=existing_objects,
                )

        for stale in existing_objects.values():
            _delete_import_object(stale)

        context.view_layer.update()
        return len(_find_import_objects(import_id))
    finally:
        if archive is not None:
            archive.close()
        if cleanup_root and asset_root and os.path.isdir(asset_root):
            shutil.rmtree(asset_root, ignore_errors=True)


def ensure_image_material(
    name: str,
    image: bpy.types.Image,
    opacity: float,
    use_emission: bool,
    emission_strength: float,
    sequence_settings: dict[str, object] | None = None,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.surface_render_method = "DITHERED"
    material.use_backface_culling = False
    material.use_backface_culling_shadow = False
    material.use_transparent_shadow = False

    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    output.location = (300, 0)

    shader = nodes.new(type="ShaderNodeBsdfPrincipled")
    shader.location = (0, 0)
    shader.inputs["Roughness"].default_value = 1.0
    if "Specular IOR Level" in shader.inputs:
        shader.inputs["Specular IOR Level"].default_value = 0.0

    texture = nodes.new(type="ShaderNodeTexImage")
    texture.location = (-500, 0)
    texture.image = image
    if sequence_settings is not None:
        _configure_sequence_image_user(
            texture,
            image,
            list(sequence_settings["paths"]),
            int(sequence_settings["start_frame"]),
            bool(sequence_settings["loop"]),
        )

    opacity_value = nodes.new(type="ShaderNodeValue")
    opacity_value.location = (-500, -180)
    opacity_value.outputs[0].default_value = opacity

    alpha_math = nodes.new(type="ShaderNodeMath")
    alpha_math.operation = "MULTIPLY"
    alpha_math.location = (-200, -90)

    if use_emission:
        shader.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        if "Emission Color" in shader.inputs:
            links.new(texture.outputs["Color"], shader.inputs["Emission Color"])
        elif "Emission" in shader.inputs:
            links.new(texture.outputs["Color"], shader.inputs["Emission"])

        if "Emission Strength" in shader.inputs:
            shader.inputs["Emission Strength"].default_value = emission_strength
    else:
        links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    if "Alpha" in texture.outputs:
        links.new(texture.outputs["Alpha"], alpha_math.inputs[0])
    else:
        alpha_math.inputs[0].default_value = 1.0
    links.new(opacity_value.outputs[0], alpha_math.inputs[1])
    links.new(alpha_math.outputs[0], shader.inputs["Alpha"])
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    return material


def create_plane_mesh(name: str, width: float, height: float) -> bpy.types.Mesh:
    mesh = bpy.data.meshes.new(name)
    half_w = width / 2.0
    half_h = height / 2.0
    vertices = [
        (-half_w, -half_h, 0.0),
        (half_w, -half_h, 0.0),
        (half_w, half_h, 0.0),
        (-half_w, half_h, 0.0),
    ]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_data = uv_layer.data
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop_index, uv in enumerate(uvs):
        uv_data[loop_index].uv = uv

    return mesh


class IMPORT_SCENE_OT_kra(Operator, ImportHelper):
    bl_idname = "import_scene.kra"
    bl_label = "Import Krita"
    bl_options = {"PRESET", "UNDO"}

    filename_ext = ".kra"
    filter_glob: StringProperty(default="*.kra;*.krz", options={"HIDDEN"})

    def _on_import_mode_changed(self, context: bpy.types.Context) -> None:
        if self.import_mode == "ANIMATION":
            self.pack_images = False

    import_mode: EnumProperty(
        name="Import",
        items=[
            ("MERGED", "Use Visible Merge", "Import the visible merged result as a single plane"),
            ("ANIMATION", "Animation Sequence", "Render the whole Krita animation as an image sequence on one plane"),
            ("LAYERS", "Per Layer", "Export layers through Krita and import them as separate planes"),
        ],
        default="MERGED",
        update=_on_import_mode_changed,
    )
    merge_groups: BoolProperty(
        name="Merge Layer Groups",
        description="Export group projections from Krita instead of always recursing into child layers",
        default=True,
    )
    import_hidden: BoolProperty(
        name="Import Hidden Layers",
        description="Include layers hidden in Krita during per-layer export",
        default=False,
    )
    use_emission: BoolProperty(
        name="Use Emission",
        description="Drive the material emission with the imported image color",
        default=False,
    )
    emission_strength: FloatProperty(
        name="Emission Strength",
        description="Strength used when emission is enabled",
        default=1.0,
        min=0.0,
        soft_max=10.0,
    )
    cast_shadows: BoolProperty(
        name="Cast Shadows",
        description="Allow imported planes to cast shadows",
        default=False,
    )
    use_krita_frame_range: BoolProperty(
        name="Use Krita Frame Range",
        description="Use the animation frame range stored in the Krita document",
        default=True,
    )
    animation_start_frame: bpy.props.IntProperty(
        name="Start Frame",
        description="First Krita frame to render when not using the document frame range",
        default=1,
        min=0,
    )
    animation_end_frame: bpy.props.IntProperty(
        name="End Frame",
        description="Last Krita frame to render when not using the document frame range",
        default=24,
        min=0,
    )
    frame_hold: bpy.props.IntProperty(
        name="Frame Hold",
        description="How many Blender frames each rendered Krita frame should occupy",
        default=1,
        min=1,
        soft_max=12,
    )
    sequence_start_frame: bpy.props.IntProperty(
        name="Sequence Start",
        description="Timeline frame where the imported image sequence begins",
        default=0,
    )
    loop_sequence: BoolProperty(
        name="Loop",
        description="Loop the image sequence during playback",
        default=True,
    )
    pack_images: BoolProperty(
        name="Pack Images",
        description="Pack exported images into the current .blend after import",
        default=True,
    )
    pixels_per_unit: FloatProperty(
        name="Pixels Per Unit",
        description="How many source pixels equal one Blender unit",
        default=1000.0,
        min=1.0,
        soft_min=100.0,
    )
    layer_spacing: FloatProperty(
        name="Layer Spacing",
        description="Z offset between imported layers to prevent z-fighting",
        default=0.001,
        min=0.0,
        soft_max=0.1,
        precision=4,
    )

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        layout.prop(self, "import_mode")
        if self.import_mode in {"LAYERS", "ANIMATION"}:
            prefs = _get_addon_preferences()
            if prefs and not prefs.krita_executable_path:
                box = layout.box()
                box.label(text="Set Krita Executable in addon preferences before importing from Krita.")
        if self.import_mode == "LAYERS":
            layout.prop(self, "merge_groups")
            layout.prop(self, "import_hidden")
            layout.prop(self, "layer_spacing")
        elif self.import_mode == "ANIMATION":
            self.pack_images = False
            layout.prop(self, "use_krita_frame_range")
            if not self.use_krita_frame_range:
                layout.prop(self, "animation_start_frame")
                layout.prop(self, "animation_end_frame")
            layout.prop(self, "frame_hold")
            layout.prop(self, "sequence_start_frame")
            layout.prop(self, "loop_sequence")
        layout.prop(self, "use_emission")
        if self.use_emission:
            layout.prop(self, "emission_strength")
        layout.prop(self, "cast_shadows")
        layout.prop(self, "pixels_per_unit")
        if self.import_mode == "ANIMATION":
            row = layout.row()
            row.enabled = False
            row.prop(self, "pack_images")
        else:
            layout.prop(self, "pack_images")

    def execute(self, context: bpy.types.Context) -> set[str]:
        archive: KraArchive | None = None
        asset_root = ""
        cleanup_root = False

        try:
            source_path = _resolve_kra_source_path(self.filepath)
            import_id = uuid.uuid4().hex
            import_settings = {
                "import_mode": self.import_mode,
                "merge_groups": self.merge_groups,
                "import_hidden": self.import_hidden,
                "use_emission": self.use_emission,
                "emission_strength": self.emission_strength,
                "cast_shadows": self.cast_shadows,
                "pack_images": self.pack_images,
                "pixels_per_unit": self.pixels_per_unit,
                "layer_spacing": self.layer_spacing,
                "use_krita_frame_range": self.use_krita_frame_range,
                "animation_start_frame": self.animation_start_frame,
                "animation_end_frame": self.animation_end_frame,
                "frame_hold": self.frame_hold,
                "sequence_start_frame": self.sequence_start_frame,
                "loop_sequence": self.loop_sequence,
            }
            asset_root = self._asset_root()
            cleanup_root = self.pack_images

            collection = ensure_collection(context, _sanitize_name(Path(source_path).stem))
            _store_collection_metadata(collection, import_id, source_path, import_settings)

            if self.import_mode == "MERGED":
                archive = KraArchive(source_path)
                image_path = archive.extract_merged_image(asset_root, "mergedimage")
                image = bpy.data.images.load(image_path, check_existing=False)
                if self.pack_images:
                    image.pack()
                width = image.size[0] / self.pixels_per_unit
                height = image.size[1] / self.pixels_per_unit
                self._create_object(
                    collection,
                    import_id,
                    source_path,
                    "merged",
                    Path(source_path).stem,
                    image,
                    width,
                    height,
                    (0.0, 0.0, 0.0),
                    1.0,
                    sequence_settings=None,
                )
                self.report({"INFO"}, bpy.app.translations.pgettext_iface("Imported 1 plane"))
                return {"FINISHED"}

            if self.import_mode == "ANIMATION":
                prefs = _get_addon_preferences()
                krita_path = prefs.krita_executable_path if prefs else ""
                manifest = _run_krita_animation_export(
                    kra_path=source_path,
                    export_dir=asset_root,
                    use_krita_frame_range=self.use_krita_frame_range,
                    start_frame=self.animation_start_frame,
                    end_frame=self.animation_end_frame,
                    krita_executable_path=krita_path,
                )
                if not manifest.frames:
                    raise RuntimeError("Krita exported zero animation frames from this document")

                sequence_paths = _build_animation_sequence(
                    manifest.frames,
                    asset_root,
                    self.frame_hold,
                )
                image = bpy.data.images.load(sequence_paths[0], check_existing=False)
                width = manifest.canvas_width / self.pixels_per_unit
                height = manifest.canvas_height / self.pixels_per_unit
                self._create_object(
                    collection,
                    import_id,
                    source_path,
                    "animation_merged",
                    Path(source_path).stem,
                    image,
                    width,
                    height,
                    (0.0, 0.0, 0.0),
                    1.0,
                    sequence_settings={
                        "paths": sequence_paths,
                        "start_frame": self.sequence_start_frame,
                        "loop": self.loop_sequence,
                    },
                )
                self.report(
                    {"INFO"},
                    bpy.app.translations.pgettext_iface(
                        "Imported animation sequence ({:d} playback frame(s), source {:d}-{:d})"
                    ).format(len(sequence_paths), manifest.start_frame, manifest.end_frame),
                )
                return {"FINISHED"}

            prefs = _get_addon_preferences()
            krita_path = prefs.krita_executable_path if prefs else ""
            manifest = _run_krita_layer_export(
                kra_path=source_path,
                export_dir=asset_root,
                merge_groups=self.merge_groups,
                import_hidden=self.import_hidden,
                krita_executable_path=krita_path,
            )
            if not manifest.layers:
                raise RuntimeError("Krita exported zero layers from this document")

            for layer in manifest.layers:
                image = bpy.data.images.load(layer.file_path, check_existing=False)
                if self.pack_images:
                    image.pack()

                width = layer.width / self.pixels_per_unit
                height = layer.height / self.pixels_per_unit
                location = self._plane_location(
                    left=layer.left,
                    top=layer.top,
                    width=layer.width,
                    height=layer.height,
                    canvas_width=manifest.canvas_width,
                    canvas_height=manifest.canvas_height,
                    total_layers=len(manifest.layers),
                    index=layer.order,
                )
                self._create_object(
                    collection,
                    import_id,
                    source_path,
                    layer.layer_key,
                    layer.name,
                    image,
                    width,
                    height,
                    location,
                    layer.opacity,
                    sequence_settings=None,
                )

            self.report(
                {"INFO"},
                bpy.app.translations.pgettext_iface("Imported {:d} plane(s)").format(len(manifest.layers)),
            )
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        finally:
            if archive is not None:
                archive.close()
            if cleanup_root and asset_root and os.path.isdir(asset_root):
                shutil.rmtree(asset_root, ignore_errors=True)

    def _asset_root(self) -> str:
        stem = _sanitize_name(Path(self.filepath).stem)
        if self.pack_images:
            return tempfile.mkdtemp(prefix=f"{stem}_", dir=tempfile.gettempdir())

        source_dir = Path(self.filepath).resolve().parent
        asset_dir = source_dir / f"{stem}_krita_export"
        asset_dir.mkdir(parents=True, exist_ok=True)
        return str(asset_dir)

    def _plane_location(
        self,
        left: int,
        top: int,
        width: int,
        height: int,
        canvas_width: int,
        canvas_height: int,
        total_layers: int,
        index: int,
    ) -> tuple[float, float, float]:
        return _plane_location(
            left=left,
            top=top,
            width=width,
            height=height,
            canvas_width=canvas_width,
            canvas_height=canvas_height,
            total_layers=total_layers,
            index=index,
            pixels_per_unit=self.pixels_per_unit,
            layer_spacing=self.layer_spacing,
            import_mode=self.import_mode,
        )

    def _create_object(
        self,
        collection: bpy.types.Collection,
        import_id: str,
        source_path: str,
        layer_key: str,
        layer_name: str,
        image: bpy.types.Image,
        width: float,
        height: float,
        location: tuple[float, float, float],
        opacity: float,
        sequence_settings: dict[str, object] | None = None,
    ) -> None:
        object_name = _sanitize_name(layer_name)
        mesh = create_plane_mesh(object_name, width, height)
        obj = bpy.data.objects.new(object_name, mesh)
        obj.location = location

        material = ensure_image_material(
            f"{object_name}_MAT",
            image,
            opacity,
            self.use_emission,
            self.emission_strength,
            sequence_settings=sequence_settings,
        )
        mesh.materials.append(material)
        collection.objects.link(obj)
        _set_object_shadow_state(obj, self.cast_shadows)
        _tag_import_object(obj, import_id, layer_key, source_path, collection.name)


class KRAIMPORTER_OT_reload(Operator):
    bl_idname = "kra_importer.reload"
    bl_label = "Reload KRA"
    bl_description = "Re-export the selected Krita import and update its planes"
    bl_options = {"REGISTER", "UNDO"}

    use_emission: BoolProperty(
        name="Use Emission",
        description="Drive the material emission with the imported image color",
        default=False,
    )
    emission_strength: FloatProperty(
        name="Emission Strength",
        description="Strength used when emission is enabled",
        default=1.0,
        min=0.0,
        soft_max=10.0,
    )
    cast_shadows: BoolProperty(
        name="Cast Shadows",
        description="Allow imported planes to cast shadows",
        default=False,
    )
    use_krita_frame_range: BoolProperty(
        name="Use Krita Frame Range",
        description="Use the animation frame range stored in the Krita document",
        default=True,
    )
    animation_start_frame: bpy.props.IntProperty(
        name="Start Frame",
        description="First Krita frame to render when not using the document frame range",
        default=1,
        min=0,
    )
    animation_end_frame: bpy.props.IntProperty(
        name="End Frame",
        description="Last Krita frame to render when not using the document frame range",
        default=24,
        min=0,
    )
    frame_hold: bpy.props.IntProperty(
        name="Frame Hold",
        description="How many Blender frames each rendered Krita frame should occupy",
        default=1,
        min=1,
        soft_max=12,
    )
    sequence_start_frame: bpy.props.IntProperty(
        name="Sequence Start",
        description="Timeline frame where the imported image sequence begins",
        default=0,
    )
    loop_sequence: BoolProperty(
        name="Loop",
        description="Loop the image sequence during playback",
        default=True,
    )

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        import_id, collection = _find_selected_import_context(context)
        return bool(import_id and collection)

    def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> set[str]:
        import_id, collection = _find_selected_import_context(context)
        if not import_id or collection is None:
            self.report(
                {"ERROR"},
                bpy.app.translations.pgettext_iface("Select an object that belongs to a KRA import first"),
            )
            return {"CANCELLED"}

        config = _read_collection_metadata(collection)
        self.use_emission = bool(config["use_emission"])
        self.emission_strength = float(config["emission_strength"])
        self.cast_shadows = bool(config["cast_shadows"])
        self.use_krita_frame_range = bool(config["use_krita_frame_range"])
        self.animation_start_frame = int(config["animation_start_frame"])
        self.animation_end_frame = int(config["animation_end_frame"])
        self.frame_hold = int(config["frame_hold"])
        self.sequence_start_frame = int(config["sequence_start_frame"])
        self.loop_sequence = bool(config["loop_sequence"])
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        import_id, collection = _find_selected_import_context(context)
        config = _read_collection_metadata(collection) if import_id and collection else None
        layout.prop(self, "use_emission")
        if self.use_emission:
            layout.prop(self, "emission_strength")
        layout.prop(self, "cast_shadows")
        if config and str(config["import_mode"]) == "ANIMATION":
            layout.separator()
            layout.prop(self, "use_krita_frame_range")
            if not self.use_krita_frame_range:
                layout.prop(self, "animation_start_frame")
                layout.prop(self, "animation_end_frame")
            layout.prop(self, "frame_hold")
            layout.prop(self, "sequence_start_frame")
            layout.prop(self, "loop_sequence")

    def execute(self, context: bpy.types.Context) -> set[str]:
        import_id, collection = _find_selected_import_context(context)
        if not import_id or collection is None:
            self.report(
                {"ERROR"},
                bpy.app.translations.pgettext_iface("Select an object that belongs to a KRA import first"),
            )
            return {"CANCELLED"}

        try:
            collection[KRA_USE_EMISSION_PROP] = bool(self.use_emission)
            collection[KRA_EMISSION_STRENGTH_PROP] = float(self.emission_strength)
            collection[KRA_CAST_SHADOWS_PROP] = bool(self.cast_shadows)
            if str(collection.get(KRA_IMPORT_MODE_PROP, "MERGED")) == "ANIMATION":
                collection[KRA_PACK_IMAGES_PROP] = False
                collection[KRA_USE_KRITA_FRAME_RANGE_PROP] = bool(self.use_krita_frame_range)
                collection[KRA_ANIMATION_START_FRAME_PROP] = int(self.animation_start_frame)
                collection[KRA_ANIMATION_END_FRAME_PROP] = int(self.animation_end_frame)
                collection[KRA_FRAME_HOLD_PROP] = int(self.frame_hold)
                collection[KRA_SEQUENCE_START_FRAME_PROP] = int(self.sequence_start_frame)
                collection[KRA_LOOP_SEQUENCE_PROP] = bool(self.loop_sequence)
            plane_count = _reload_import_collection(context, collection)
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        self.report(
            {"INFO"},
            bpy.app.translations.pgettext_iface("Reloaded {:d} plane(s) from Krita").format(plane_count),
        )
        return {"FINISHED"}


class VIEW3D_PT_kra_import(Panel):
    bl_label = "KRA Import"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "KRA Import"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        import_id, collection = _find_selected_import_context(context)
        if not import_id or collection is None:
            layout.label(text="Select a KRA-imported object.")
            return

        config = _read_collection_metadata(collection)
        row = layout.row()
        row.label(text="Collection")
        row.label(text=collection.name)
        row = layout.row()
        row.label(text="Source")
        row.label(text=Path(str(config["source_path"])).name)
        row = layout.row()
        row.label(text="Mode")
        row.label(text=_display_import_mode(str(config["import_mode"])))
        row = layout.row()
        row.label(text="Emission")
        row.label(text="On" if config["use_emission"] else "Off")
        row = layout.row()
        row.label(text="Shadows")
        row.label(text="On" if config["cast_shadows"] else "Off")
        layout.operator(
            KRAIMPORTER_OT_reload.bl_idname,
            text=bpy.app.translations.pgettext_iface("Reload KRA"),
            icon="FILE_REFRESH",
        )


def menu_func_import(self: bpy.types.Menu, context: bpy.types.Context) -> None:
    self.layout.operator(IMPORT_SCENE_OT_kra.bl_idname, text="Krita (.kra)")


CLASSES = (
    KRAIMPORTER_APT_preferences,
    IMPORT_SCENE_OT_kra,
    KRAIMPORTER_OT_reload,
    VIEW3D_PT_kra_import,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.app.translations.register(__package__, TRANSLATIONS)
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)


def unregister() -> None:
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    bpy.app.translations.unregister(__package__)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
