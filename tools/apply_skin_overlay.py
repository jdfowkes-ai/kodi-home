#!/usr/bin/env python3
"""Apply the Kodi Home information-panel overlay to an Arctic Fuse 3.4.18 checkout."""

import argparse
import base64
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE_VERSION = "3.4.18"
CUSTOM_ADDON_ID = "skin.arctic.fuse.3.kodihome"
CUSTOM_ADDON_NAME = "Arctic Fuse 3 Kodi Home"
CUSTOM_ADDON_VERSION = "0.5.124"
OVERLAY_FILES = (
    Path("1080i/Includes_Info.xml"),
    Path("shortcuts/skinvariables-startup.json"),
)
BADGE_BUNDLE = PROJECT_ROOT / "skin/assets/uk-certification-badges.json"


def row_available(n):
    return ("[Integer.IsGreater(Container(%d).NumItems,0) + "
            "![Integer.IsEqual(Container(%d).NumItems,1) + String.IsEqual(Container(%d).ListItemAbsolute(0).Label,$LOCALIZE[31046])]]") % (n, n, n)


def skin_version(addon_xml: Path) -> str:
    root = ET.parse(addon_xml).getroot()
    return root.attrib.get("version", "")


def validate_overlay() -> tuple[dict[Path, bytes], dict[str, bytes]]:
    overlay_files = {}
    for relative_path in OVERLAY_FILES:
        source = PROJECT_ROOT / "skin" / relative_path
        payload = source.read_bytes()
        if relative_path.suffix == ".xml":
            ET.fromstring(payload)
        elif relative_path.suffix == ".json":
            json.loads(payload)
        overlay_files[relative_path] = payload

    bundle = json.loads(BADGE_BUNDLE.read_text(encoding="utf-8"))
    assets = {
        f"media/flags/color/mpaa/{name}": base64.b64decode(encoded, validate=True)
        for name, encoded in bundle["files"].items()
    }
    # Modern BBFC source artwork: Wikimedia Commons, BBFC 2019 classification symbols.
    # Download at build time; never substitute approximate lettering.
    import hashlib
    import urllib.request
    import subprocess
    import tempfile
    for kind in ("U", "PG", "12", "12A", "15", "18"):
        filename = "BBFC_%s_2019.svg" % kind
        digest = hashlib.md5(filename.encode("utf-8")).hexdigest()
        url = "https://upload.wikimedia.org/wikipedia/commons/%s/%s/%s" % (digest[0], digest[:2], filename)
        request = urllib.request.Request(url, headers={"User-Agent": "KodiHome/0.5.96 (https://github.com/jdfowkes-ai/kodi-home)"})
        with urllib.request.urlopen(request, timeout=30) as response:
            svg = response.read(100000)
        if not ET.fromstring(svg).tag.endswith("}svg"):
            raise RuntimeError("Invalid BBFC source: " + filename)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "badge.svg"
            target = Path(tmp) / "badge.png"
            source.write_bytes(svg)
            subprocess.run(["rsvg-convert", "--width", "256", "--height", "256", "--keep-aspect-ratio", "--output", str(target), str(source)], check=True)
            png = target.read_bytes()
            if not png.startswith(bytes.fromhex("89504e470d0a1a0a")):
                raise RuntimeError("Invalid converted badge: " + filename)
            assets["media/flags/color/mpaa/UK %s.png" % kind] = png
    return overlay_files, assets



def apply_app_tile_overlay(skin_root: Path) -> None:
    """Add a grey, white-logo presentation to Kodi Home app tiles in square views."""
    views_file = skin_root / "1080i/Includes_Views_List.xml"
    source = views_file.read_text(encoding="utf-8")
    start_marker = '    <include name="View_Media_Square">'
    end_marker = '    <include name="View_Media_Poster">'
    start = source.find(start_marker)
    end = source.find(end_marker, start + len(start_marker))
    if start < 0 or end < 0 or source.find(start_marker, start + 1) >= 0:
        raise RuntimeError("Could not locate the expected Arctic Fuse square tile include")

    block = source[start:end]
    group_open = '        <control type="group">'
    if block.count(group_open) < 1 or "KodiHome.AppTile" in block:
        raise RuntimeError("Arctic Fuse square tile include has an unexpected structure")
    block = block.replace(
        group_open,
        group_open + '\n            <visible>!String.IsEqual(ListItem.Property(KodiHome.AppTile),true)</visible>',
        1,
    )

    tile = """        <control type="group">
            <visible>String.IsEqual(ListItem.Property(KodiHome.AppTile),true)</visible>
            <height>612</height>
            <width>612</width>
            <control type="image">
                <texture colordiffuse="55444444">common/white.png</texture>
            </control>
            <control type="image">
                <width>76%</width>
                <height>62%</height>
                <centerleft>50%</centerleft>
                <centertop>50%</centertop>
                <aspectratio align="center" aligny="center">keep</aspectratio>
                <texture>$INFO[ListItem.Art(clearlogo)]</texture>
                <visible>String.IsEqual(ListItem.Property(KodiHome.HasClearLogo),true)</visible>
            </control>
            <control type="label">
                <width>85%</width>
                <height>120</height>
                <centerleft>50%</centerleft>
                <centertop>50%</centertop>
                <align>center</align>
                <aligny>center</aligny>
                <font>font_main_bold</font>
                <textcolor>FFFFFFFF</textcolor>
                <label>$INFO[ListItem.Label]</label>
                <visible>!String.IsEqual(ListItem.Property(KodiHome.HasClearLogo),true)</visible>
            </control>
        </control>
"""
    closing = '    </include>'
    close_at = block.rfind(closing)
    if close_at < 0:
        raise RuntimeError("Could not close the Arctic Fuse square tile include")
    block = block[:close_at] + tile + block[close_at:]
    updated = source[:start] + block + source[end:]
    ET.fromstring(updated)
    views_file.write_text(updated, encoding="utf-8")



def apply_app_widget_tile_overlay(skin_root: Path) -> None:
    """Style Kodi Home app tiles in Arctic Fuse's square Home widget layout."""
    layouts_file = skin_root / "1080i/Includes_Layouts.xml"
    source = layouts_file.read_text(encoding="utf-8")
    start_marker = '    <include name="Layout_Square">'
    end_marker = '    <include name="Layout_Circle">'
    start = source.find(start_marker)
    end = source.find(end_marker, start + len(start_marker))
    if start < 0 or end < 0 or source.find(start_marker, start + 1) >= 0:
        raise RuntimeError("Could not locate the expected Arctic Fuse square widget layout")

    block = source[start:end]
    icon_start = block.find('                    <include content="Object_Layout_Image_Icon">')
    icon_end = block.find('                    <include content="Object_ProgressLine">', icon_start)
    if icon_start < 0 or icon_end < 0 or "KodiHome.AppTile" in block:
        raise RuntimeError("Arctic Fuse square widget layout has an unexpected structure")
    original_icon = block[icon_start:icon_end]
    # Suppress the native opaque selection backing only for launcher tiles.
    backing = '<include content="Object_Control" condition="$PARAM[selected]">'
    if block.count(backing) != 1:
        raise RuntimeError("Unexpected square selection backing")
    # Apply after the icon replacement so offsets remain valid.
    tile = """                    <control type="group">
                        <visible>!String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
"""+original_icon+"""                    </control>
                    <control type="group">
                        <visible>String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
                        <width>$PARAM[item_w]</width>
                        <height>$PARAM[item_h]</height>
                        <control type="image">
                            <texture colordiffuse="10303030">$PARAM[diffuse]</texture>
                            <visible>![$PARAM[selected]]</visible>
                        </control>
                        <control type="image">
                            <texture colordiffuse="10303030">$PARAM[diffuse]</texture>
                            <visible>$PARAM[selected]</visible>
                        </control>
                        <control type="image">
                            <left>4</left><right>4</right><top>4</top><bottom>4</bottom>
                            <texture colordiffuse="04000000">$PARAM[diffuse]</texture>
                        </control>
                        <control type="image">
                            <width>76%</width>
                            <height>62%</height>
                            <centerleft>50%</centerleft>
                            <centertop>50%</centertop>
                            <aspectratio align="center" aligny="center">keep</aspectratio>
                            <texture>$INFO[$PARAM[listitem].Art(clearlogo)]</texture>
                            <visible>!String.IsEmpty($PARAM[listitem].Art(clearlogo))</visible>
                        </control>
                        <control type="label">
                            <width>85%</width>
                            <height>120</height>
                            <centerleft>50%</centerleft>
                            <centertop>50%</centertop>
                            <align>center</align>
                            <aligny>center</aligny>
                            <font>font_main_bold</font>
                            <textcolor>FFFFFFFF</textcolor>
                            <label>$INFO[$PARAM[listitem].Label]</label>
                            <visible>String.IsEmpty($PARAM[listitem].Art(clearlogo))</visible>
                        </control>
                    </control>
"""
    block = block[:icon_start] + tile + block[icon_end:]
    # Include conditions are resolved when the skin loads; item properties
    # must instead be evaluated by a runtime control visibility condition.
    import re
    for native in ("Object_Control", "Object_ItemBack", "Object_SelectBox"):
        pattern = r'<include content="' + native + r'"(?: condition="[^"]*")?>.*?</include>'
        # Object_Control contains a nested include; match its outer closing indentation.
        pattern = r'(?m)^( +)<include content="' + native + r'"(?: condition="[^"]*")?>[\s\S]*?^\1</include>'
        def wrap_native(match):
            indent = match.group(1)
            return (indent + '<control type="group">\n' +
                    indent + '    <visible>!String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>\n' +
                    match.group(0) + '\n' + indent + '</control>')
        block, count = re.subn(pattern, wrap_native, block, count=1)
        if count != 1:
            raise RuntimeError("Missing native square layer: " + native)
    block = block.replace('                    <include content="Object_ProgressLine">', '''                    <control type="image">
                        <visible>$PARAM[selected] + String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
                        <left>0</left><top>0</top><width>100%</width><height>8</height>
                        <texture colordiffuse="FFFFFFFF">common/white.png</texture>
                    </control>
                    <control type="image">
                        <visible>$PARAM[selected] + String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
                        <bottom>0</bottom><width>100%</width><height>8</height>
                        <texture colordiffuse="FFFFFFFF">common/white.png</texture>
                    </control>
                    <control type="image">
                        <visible>$PARAM[selected] + String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
                        <left>0</left><top>0</top><bottom>0</bottom><width>8</width>
                        <texture colordiffuse="FFFFFFFF">common/white.png</texture>
                    </control>
                    <control type="image">
                        <visible>$PARAM[selected] + String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
                        <right>0</right><top>0</top><bottom>0</bottom><width>8</width>
                        <texture colordiffuse="FFFFFFFF">common/white.png</texture>
                    </control>
                    <include content="Object_ProgressLine">''', 1)
    updated = source[:start] + block + source[end:]
    ET.fromstring(updated)
    layouts_file.write_text(updated, encoding="utf-8")


def apply_app_landscape_tile_overlay(skin_root: Path) -> None:
    """Apply the same centred app branding when the Home row uses Landscape."""
    layouts_file = skin_root / "1080i/Includes_Layouts.xml"
    source = layouts_file.read_text(encoding="utf-8")
    start_marker = '    <include name="Layout_Landscape">'
    end_marker = '    <include name="Layout_Flyer">'
    start = source.find(start_marker)
    end = source.find(end_marker, start + len(start_marker))
    if start < 0 or end < 0:
        raise RuntimeError("Could not locate the Arctic Fuse landscape layout")
    block = source[start:end]
    if "KodiHome.AppLandscapeTile" in block:
        raise RuntimeError("Landscape app layout already patched")

    rectangle = '                <include content="Object_Layout_Image_Rectangle" condition="'
    block = block.replace(
        rectangle,
        '                <include content="Object_Layout_Image_Rectangle" condition="!String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true) + ',
        2,
    )
    clearlogo_visible = '<visible>[String.IsEqual($PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[listitem].DBType,tvshow)]'
    block = block.replace(
        clearlogo_visible,
        '<visible>!String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true) + [String.IsEqual($PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[listitem].DBType,tvshow)]',
        1,
    )
    progress = '                <include content="Object_ProgressLine">'
    app_logo = '''                <control type="group">
                    <visible>String.IsEqual($PARAM[listitem].Property(KodiHome.AppTile),true)</visible>
                    <description>KodiHome.AppLandscapeTile</description>
                    <width>$PARAM[item_w]</width>
                    <height>$PARAM[item_h]</height>
                    <control type="image">
                        <texture colordiffuse="10303030">$PARAM[diffuse]</texture>
                    </control>
                    <control type="image">
                        <width>76%</width>
                        <height>62%</height>
                        <centerleft>50%</centerleft>
                        <centertop>50%</centertop>
                        <aspectratio align="center" aligny="center">keep</aspectratio>
                        <texture>$INFO[$PARAM[listitem].Art(clearlogo)]</texture>
                        <visible>!String.IsEmpty($PARAM[listitem].Art(clearlogo))</visible>
                    </control>
                    <control type="label">
                        <width>85%</width>
                        <height>80%</height>
                        <centerleft>50%</centerleft>
                        <centertop>50%</centertop>
                        <align>center</align>
                        <aligny>center</aligny>
                        <font>font_main_bold</font>
                        <textcolor>FFFFFFFF</textcolor>
                        <label>$INFO[$PARAM[listitem].Label]</label>
                        <visible>String.IsEmpty($PARAM[listitem].Art(clearlogo))</visible>
                    </control>
                </control>
'''
    if progress not in block:
        raise RuntimeError("Could not locate landscape progress layer")
    block = block.replace(progress, app_logo + progress, 1)
    updated = source[:start] + block + source[end:]
    ET.fromstring(updated)
    layouts_file.write_text(updated, encoding="utf-8")


def apply_app_background_overlay(skin_root: Path) -> None:
    """Use Kodi Home app or library item fanart as the focused background."""
    images_file = skin_root / "1080i/Includes_Images.xml"
    source = images_file.read_text(encoding="utf-8")
    marker = '    <variable name="Image_Foreground">'
    if source.count(marker) != 1:
        raise RuntimeError("Could not locate the Arctic Fuse foreground image variable")
    if "KodiHome.AppTile" in source[source.index(marker):source.index("</variable>", source.index(marker))]:
        raise RuntimeError("Kodi Home app background rule is already present")
    values = (
        '        <value condition="Window.IsActive(home) + String.IsEqual(Container.ListItem.Property(KodiHome.AppTile),true) + !String.IsEmpty(Container(301).ListItem.Art(fanart))">$INFO[Container(301).ListItem.Art(fanart)]</value>\n'
        '        <value condition="Window.IsActive(home) + String.IsEqual(Container.ListItem.Property(KodiHome.AppTile),true) + !String.IsEmpty(Container(301).ListItem.Art(tvshow.fanart))">$INFO[Container(301).ListItem.Art(tvshow.fanart)]</value>\n'
        '        <value condition="Window.IsActive(home) + String.IsEqual(Container.ListItem.Property(KodiHome.AppTile),true)">$VAR[Image_SimpleBackground]</value>\n'
        '        <value condition="String.IsEqual(Container.ListItem.Property(KodiHome.LibraryItem),true) + !String.IsEmpty(Container.ListItem.Art(fanart))">$INFO[Container.ListItem.Art(fanart)]</value>\n'
    )
    updated = source.replace(marker, marker + "\n" + values, 1)
    ET.fromstring(updated)
    images_file.write_text(updated, encoding="utf-8")




def apply_library_widget_preset(skin_root: Path) -> None:
    """Add an opt-in Kodi Home Library preset to Arctic Fuse's setup wizard."""
    wizard_file = skin_root / "1080i/Dialog_DialogSetupWizard.xml"
    wizard = wizard_file.read_text(encoding="utf-8")
    library_card = """            <include content="DialogSetupWizard_Widget_Preset">
                <param name="preset">library</param>
                <param name="icon">film</param>
                <param name="label">$LOCALIZE[31761]</param>
                <param name="label2">$LOCALIZE[31764]</param>
            </include>"""
    kodihome_card = """            <include content="DialogSetupWizard_Widget_Preset">
                <param name="preset">kodihome</param>
                <param name="icon">film</param>
                <param name="label">Kodi Home Library</param>
                <param name="label2">Movies and TV library widgets</param>
                <param name="visible">System.AddonIsEnabled(plugin.video.kodihome)</param>
            </include>"""
    if wizard.count(library_card) != 1 or '<param name="preset">kodihome</param>' in wizard:
        raise RuntimeError("Could not safely locate the Arctic Fuse widget preset list")
    wizard = wizard.replace(library_card, library_card + "\n" + kodihome_card, 1)
    ET.fromstring(wizard)
    wizard_file.write_text(wizard, encoding="utf-8")

    preset_file = skin_root / "shortcuts/builtins/skinvariables-setupwizard-preset.json"
    setup = json.loads(preset_file.read_text(encoding="utf-8"))
    parts = setup.get("parts", {})
    if "preset_library" not in parts or "preset_kodihome" in parts:
        raise RuntimeError("Could not safely extend the Arctic Fuse setup wizard preset")
    parts["preset_kodihome"] = parts["preset_library"]
    preset_file.write_text(json.dumps(setup, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

    library_dir = skin_root / "shortcuts/presets/library"
    kodihome_dir = skin_root / "shortcuts/presets/kodihome"
    if not library_dir.is_dir() or kodihome_dir.exists():
        raise RuntimeError("Could not safely create the Kodi Home Library widget preset")
    shutil.copytree(library_dir, kodihome_dir)

    widget_rows = {
        "skinvariables-shortcut-1101widgets.json": {
            "label": "Kodi Home Movies Library",
            "path": "plugin://plugin.video.kodihome/?action=library_items&media_type=movie",
        },
        "skinvariables-shortcut-1102widgets.json": {
            "label": "Kodi Home TV Library",
            "path": "plugin://plugin.video.kodihome/?action=library_items&media_type=tvshow",
        },
    }
    for filename, row in widget_rows.items():
        widget_file = kodihome_dir / filename
        widgets = json.loads(widget_file.read_text(encoding="utf-8"))
        widgets.insert(0, {
            "label": row["label"],
            "icon": "",
            "path": row["path"],
            "target": "videos",
            "widget_style": "Poster",
        })
        widget_file.write_text(json.dumps(widgets, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")



def apply_keep_changes_focus_overlay(skin_root: Path) -> None:
    """Give Kodi's Keep Changes button the initial focus after a skin switch."""
    dialog_file = skin_root / "1080i/DialogConfirm.xml"
    source = dialog_file.read_text(encoding="utf-8")
    marker = "<window>"
    focused = '<window>\n    <defaultcontrol always="true">9010</defaultcontrol>'
    if source.count(marker) != 1 or "<defaultcontrol" in source:
        raise RuntimeError("Could not safely set the Arctic Fuse confirmation dialog focus")
    updated = source.replace(marker, focused, 1)
    ET.fromstring(updated)
    dialog_file.write_text(updated, encoding="utf-8")


def apply_kodi_favourites_refresh_overlay(skin_root: Path) -> None:
    """Keep widget focus free of Python launcher refresh invocations."""
    lists_file = skin_root / "1080i/Includes_Lists.xml"
    source = lists_file.read_text(encoding="utf-8")
    marker = '''            <control type="$PARAM[control]" id="$PARAM[id]">
                <nested />'''
    list_core = source.find('    <include name="List_Core">')
    marker_at = source.find(marker, list_core)
    if list_core < 0 or marker_at < 0:
        raise RuntimeError("Could not safely locate the Arctic Fuse core widget control")
    updated = source
    ET.fromstring(updated)
    lists_file.write_text(updated, encoding="utf-8")


def apply_episode_art_fallback(skin_root: Path) -> None:
    """Use episode stills when Umbrella local progress items have no poster art."""
    images_file = skin_root / "1080i/script-skinvariables-images-includes.xml"
    source = images_file.read_text(encoding="utf-8")
    fallbacks = (
        (
            "Image_Poster_C450",
            '<value condition="!String.IsEmpty(Container(450).ListItem.Icon)">$INFO[Container(450).ListItem.Icon]</value>',
            '<value condition="!String.IsEmpty(Container(450).ListItem.Art(thumb))">$INFO[Container(450).ListItem.Art(thumb)]</value>\n        <value condition="!String.IsEmpty(Container(450).ListItem.Art(landscape))">$INFO[Container(450).ListItem.Art(landscape)]</value>\n        <value condition="!String.IsEmpty(Container(450).ListItem.Icon)">$INFO[Container(450).ListItem.Icon]</value>',
        ),
        (
            "Image_Poster",
            '<value condition="!String.IsEmpty(ListItem.Icon)">$INFO[ListItem.Icon]</value>',
            '<value condition="!String.IsEmpty(ListItem.Art(thumb))">$INFO[ListItem.Art(thumb)]</value>\n        <value condition="!String.IsEmpty(ListItem.Art(landscape))">$INFO[ListItem.Art(landscape)]</value>\n        <value condition="!String.IsEmpty(ListItem.Icon)">$INFO[ListItem.Icon]</value>',
        ),
        (
            "Image_Poster_Container",
            '<value condition="!String.IsEmpty(Container.ListItem.Icon)">$INFO[Container.ListItem.Icon]</value>',
            '<value condition="!String.IsEmpty(Container.ListItem.Art(thumb))">$INFO[Container.ListItem.Art(thumb)]</value>\n        <value condition="!String.IsEmpty(Container.ListItem.Art(landscape))">$INFO[Container.ListItem.Art(landscape)]</value>\n        <value condition="!String.IsEmpty(Container.ListItem.Icon)">$INFO[Container.ListItem.Icon]</value>',
        ),
    )
    for name, old, new in fallbacks:
        opening = '<variable name="%s">' % name
        start = source.find(opening)
        end = source.find("</variable>", start + len(opening))
        if start < 0 or end < 0:
            raise RuntimeError("Could not locate Arctic Fuse poster variable %s" % name)
        block = source[start:end]
        if block.count(old) != 1:
            raise RuntimeError("Could not safely locate poster fallback in %s" % name)
        # Prefer parent-series art for episode items, even if the provider
        # supplies its own generic poster or season artwork.
        prefix = {"Image_Poster_C450": "Container(450).ListItem", "Image_Poster": "ListItem", "Image_Poster_Container": "Container.ListItem"}[name]
        parent = '<value condition="String.IsEqual(%s.DBType,episode) + !String.IsEmpty(%s.Art(tvshow.poster))">$INFO[%s.Art(tvshow.poster)]</value>' % (prefix, prefix, prefix)
        marker = '<value condition="!String.IsEmpty(%s.Art(poster))">' % prefix
        if marker not in block:
            raise RuntimeError("Missing poster priority marker in %s" % name)
        block = block.replace(marker, parent + "\n        " + marker, 1)
        source = source[:start] + block.replace(old, new, 1) + source[end:]
    ET.fromstring(source)
    images_file.write_text(source, encoding="utf-8")


def apply_hub_back_navigation(skin_root: Path) -> None:
    """Return from hub widgets to Home without remapping global Back."""
    actions = skin_root / "1080i/Includes_Actions.xml"
    source = actions.read_text(encoding="utf-8")
    start = source.index('    <include name="Action_Widget_OnBack">')
    end = source.index('</include>', start)
    block = source[start:end]
    # This shared action is also used outside hubs; limit the override to
    # the Home window and Arctic Fuse's custom hub window range.
    scope = "[Window.IsActive(home) | " + " | ".join("Window.IsActive(%d)" % i for i in range(11101, 11120)) + "]"
    block = block.replace('condition="$PARAM[enable] + ', 'condition="!' + scope + ' + $PARAM[enable] + ')
    top_widget = "[[Control.IsVisible(501) + Control.HasFocus(501)] | [!Control.IsVisible(501) + Control.IsVisible(502) + Control.HasFocus(502)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + Control.IsVisible(503) + Control.HasFocus(503)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + Control.IsVisible(504) + Control.HasFocus(504)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + !Control.IsVisible(504) + Control.IsVisible(505) + Control.HasFocus(505)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + !Control.IsVisible(504) + !Control.IsVisible(505) + Control.IsVisible(506) + Control.HasFocus(506)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + !Control.IsVisible(504) + !Control.IsVisible(505) + !Control.IsVisible(506) + Control.IsVisible(507) + Control.HasFocus(507)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + !Control.IsVisible(504) + !Control.IsVisible(505) + !Control.IsVisible(506) + !Control.IsVisible(507) + Control.IsVisible(508) + Control.HasFocus(508)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + !Control.IsVisible(504) + !Control.IsVisible(505) + !Control.IsVisible(506) + !Control.IsVisible(507) + !Control.IsVisible(508) + Control.IsVisible(509) + Control.HasFocus(509)] | [!Control.IsVisible(501) + !Control.IsVisible(502) + !Control.IsVisible(503) + !Control.IsVisible(504) + !Control.IsVisible(505) + !Control.IsVisible(506) + !Control.IsVisible(507) + !Control.IsVisible(508) + !Control.IsVisible(509) + Control.IsVisible(510) + Control.HasFocus(510)]]"
    first = "Integer.IsEqual(Container($PARAM[id]).CurrentItem,1)"
    active = "$PARAM[enable] + !Player.HasMedia + " + scope
    block = block.replace('<definition>', '<definition>\n'
        '            <onback condition="' + active + ' + !' + first + '">Container.Refresh</onback>\n'
        '            <onback condition="' + active + ' + !' + first + '">SetFocus($PARAM[id],0,absolute)</onback>\n'
        '            <onback condition="' + active + ' + ' + first + ' + !'+ top_widget +'">$VAR[Hub_Action_Reset]</onback>\n'
        '            <onback condition="' + active + ' + ' + first + ' + '+ top_widget +'">ReplaceWindow(Home)</onback>', 1)
    # A list navigates internally until its edge; self-targeting wraps it.
    # Limit this to the standard hub row controls, not wall panels.
    row_scope = scope + " + [" + " | ".join("Control.HasFocus(%d)" % i for i in range(501, 511)) + "]"
    block = block.replace('<definition>', '<definition>\n'
        '            <onleft condition="' + row_scope + '">$PARAM[id]</onleft>\n'
        '            <onright condition="' + row_scope + '">$PARAM[id]</onright>', 1)
    source = source[:start] + block + source[end:]
    ET.fromstring(source)
    actions.write_text(source, encoding="utf-8")
    hubs = skin_root / "1080i/Includes_Hubs.xml"
    source = hubs.read_text(encoding="utf-8")
    for old in ('<onback condition="!Control.IsVisible(301) + !Player.HasMedia">$PARAM[onup]</onback>', '<onback condition="Control.IsVisible(301) + !Player.HasMedia">301</onback>', '<onback condition="!Player.HasMedia">300</onback>'):
        condition = old.split('"')[1]
        replacement = old.replace(condition, condition + " + !" + scope) + '\n                    <onback condition="' + condition + " + " + scope + '">ReplaceWindow(Home)</onback>'
        source = source.replace(old, replacement)
    source = source.replace('<onback condition="$EXP[Exp_Navigation_OnParent] + !Player.HasMedia">', '<onback condition="$EXP[Exp_Navigation_OnParent] + !Player.HasMedia + !' + scope + '">')
    ET.fromstring(source)
    hubs.write_text(source, encoding="utf-8")


def apply_home_back_menu(skin_root: Path) -> None:
    """Reveal native navigation from Home widgets, leaving other hubs unchanged."""
    for name in ("Includes_Actions.xml", "Includes_Hubs.xml"):
        path = skin_root / "1080i" / name
        source = path.read_text(encoding="utf-8")
        import re
        def split(match):
            condition = match.group(1)
            return ('<onback condition="' + condition + ' + !Window.IsActive(home)">ReplaceWindow(Home)</onback>\n'
                    '            <onback condition="' + condition + ' + Window.IsActive(home)">ActivateWindow(1170)</onback>')
        source, count = re.subn(r'<onback condition="([^"]+)">ReplaceWindow\(Home\)</onback>', split, source)
        if not count:
            raise RuntimeError("Expected hub Back action in " + name)
        ET.fromstring(source)
        path.write_text(source, encoding="utf-8")


def apply_home_transition_overlay(skin_root: Path) -> None:
    """Keep Home vertical movement reversible and avoid outgoing hero overlap."""
    hubs = skin_root / "1080i/Includes_Hubs.xml"
    source = hubs.read_text(encoding="utf-8")
    for name in ("Hub_Spotlight_Content_Slide", "Hub_Window_Slide_OnSpotlight"):
        start = source.index('<include name="' + name + '">')
        end = source.index('</include>', start)
        block = source[start:end]
        # Preserve the original timing and movement outside Home.
        import re
        def split_animation(match):
            original = match.group(0)
            home = original.replace('time="400"', 'time="220"').replace('reversible="false"', 'reversible="true"')
            home = home.replace('condition="', 'condition="Window.IsActive(home) + ', 1)
            original = original.replace('condition="', 'condition="!Window.IsActive(home) + ', 1)
            return original + '\n        ' + home
        block = re.sub(r'<animation effect="slide"[^>]*>Conditional</animation>', split_animation, block)
        source = source[:start] + block + source[end:]
    start = source.index('<include name="Hub_Spotlight_Info">')
    end = source.index('<include name="Hub_Spotlight_Button">', start)
    block = source[start:end]
    block = block.replace('reversible="false">Hidden</animation>', 'reversible="false" condition="!Window.IsActive(home)">Hidden</animation>')
    source = source[:start] + block + source[end:]
    ET.fromstring(source)
    hubs.write_text(source, encoding="utf-8")


def apply_native_apps_spotlight(skin_root: Path) -> None:
    hubs = skin_root / "1080i/Includes_Hubs.xml"
    source = hubs.read_text(encoding="utf-8")
    active = "Window.IsActive(home) + String.IsEqual(Container.ListItem.Property(KodiHome.AppTile),true)"
    # Keep the actual widget focused while directing metadata to the spotlight.
    widget_app = "Window.IsActive(home) + String.IsEqual(Container($PARAM[id]).ListItem.Property(KodiHome.AppTile),true)"
    focus_action = '<onfocus>SetProperty(TMDbHelper.WidgetContainer,$PARAM[id])</onfocus>'
    if source.count(focus_action) != 2:
        raise RuntimeError("Unexpected widget focus handlers")
    source = source.replace(focus_action,
        '<onfocus condition="![' + widget_app + ']">SetProperty(TMDbHelper.WidgetContainer,$PARAM[id])</onfocus>'
        '<onfocus condition="' + widget_app + '">SetProperty(TMDbHelper.WidgetContainer,301)</onfocus>')
    # Do not treat Apps metadata targeting as actual spotlight focus.
    animation_start = source.index('<include name="Hub_Window_Slide_OnSpotlight">')
    animation_end = source.index('</include>', animation_start)
    animation = source[animation_start:animation_end]
    animation = animation.replace('Integer.IsEqual(Window.Property(TMDbHelper.WidgetContainer),301)',
        '[Integer.IsEqual(Window.Property(TMDbHelper.WidgetContainer),301) + ![' + active + ']]')
    source = source[:animation_start] + animation + source[animation_end:]
    start = source.index('<include name="Hub_Spotlight_Info">')
    end = source.index('</include>\n\n    <include name="Hub_Spotlight_Button">', start)
    block = source[start:end]
    block = block.replace('<visible>$EXP[Hub_Spotlight_Visible_Expression]</visible>', '<visible>[$EXP[Hub_Spotlight_Visible_Expression] | [' + active + ']]</visible>')
    block = block.replace('String.IsEmpty(Window(Home).Property(Background.ShowOverlay))</param>', '[String.IsEmpty(Window(Home).Property(Background.ShowOverlay)) | [' + active + ']]</param>')
    normal = block.replace('<visible>!$EXP[Exp_InfoDialogs]</visible>', '<visible>!$EXP[Exp_InfoDialogs] + ![' + active + ']</visible>')
    compact = (
        '<control type="group"><top>105</top><left>80</left><width>1050</width>'
        '<visible>[' + active + '] + !$EXP[Exp_InfoDialogs]</visible>'
        '<control type="image"><width>520</width><height>125</height><aspectratio align="left">keep</aspectratio>'
        '<texture>$INFO[Container(301).ListItem.Art(clearlogo)]</texture></control>'
        '<control type="label"><width>1050</width><height>100</height><font>font_main_bold</font>'
        '<visible>String.IsEmpty(Container(301).ListItem.Art(clearlogo))</visible>'
        '<label>$INFO[Container(301).ListItem.Title]</label></control>'
        '<control type="group"><top>135</top>'
        '<include content="Info_Line"><param name="container">Container(301).</param><param name="listitem">ListItem</param><param name="colordiffuse">main_fg</param><param name="visible">true</param></include></control>'
        '<control type="textbox"><top>215</top><width>1050</width><height>105</height><font>font_main</font>'
        '<autoscroll delay="3000" time="3000" repeat="5000">true</autoscroll>'
        '<label>$INFO[Container(301).ListItem.Plot]</label></control>'
        '<control type="group"><top>330</top><width>1050</width><height>60</height>'
        '<include content="Info_Meta"><param name="container">Container(301).</param><param name="listitem">ListItem</param><param name="service">ListItem</param><param name="metadata_match">[[!String.IsEmpty(Container(301).ListItem.UniqueId(tmdb)) + String.IsEqual(Container(301).ListItem.UniqueId(tmdb),Window(Home).Property(TMDbHelper.ListItem.monitor.tmdb_id))] | [String.IsEmpty(Container(301).ListItem.UniqueId(tmdb)) + !String.IsEmpty(Container(301).ListItem.Property(tmdb_id)) + String.IsEqual(Container(301).ListItem.Property(tmdb_id),Window(Home).Property(TMDbHelper.ListItem.monitor.tmdb_id))]] + [[String.IsEqual(Container(301).ListItem.DBType,movie) + String.IsEqual(Window(Home).Property(TMDbHelper.ListItem.monitor.tmdb_type),movie)] | [String.IsEqual(Container(301).ListItem.DBType,tvshow) + String.IsEqual(Window(Home).Property(TMDbHelper.ListItem.monitor.tmdb_type),tv)]]</param></include>'
        '</control>'
        '</control>'

    )
    source = source[:start] + normal + compact + source[end:]
    # Capture actual widget focus independently of the metadata target.
    source = source.replace('<onfocus>SetProperty(Background.ShowOverlay,True,Home)</onfocus>',
        '<onfocus>SetProperty(KodiHome.FocusedWidget,$PARAM[id],Home)</onfocus><onfocus>SetProperty(Background.ShowOverlay,True,Home)</onfocus>')
    source = source.replace('<onfocus>ClearProperty(Background.ShowOverlay,Home)</onfocus>',
        '<onfocus>SetProperty(KodiHome.FocusedWidget,$PARAM[id],Home)</onfocus><onfocus>ClearProperty(Background.ShowOverlay,Home)</onfocus>')
    # Apply revisions at runtime, including widgets generated before this update.
    content_end = '$PARAM[content]</content>'
    if source.count(content_end) != 2:
        raise RuntimeError("Unexpected widget content controls")
    source = source.replace(content_end,
        '$PARAM[content]$INFO[Window(Home).Property(KodiHome.WatchlistWidgetRevision.$PARAM[id]),&amp;revision=,]$INFO[Window(Home).Property(KodiHome.ProgressWidgetRevision.$PARAM[id]),&amp;khprogress=,]$INFO[Window(Home).Property(KodiHome.ManualWidgetRefresh.$PARAM[id]),&amp;khrefresh=,]</content>')
    # Spotlight uses a separate dynamic content include (control 301).
    list_start = source.index('<include name="Hub_Spotlight_List">')
    list_end = source.index('</definition>', list_start)
    list_block = source[list_start:list_end]
    original_content = '<param name="content">$PARAM[content]</param>'
    if list_block.count(original_content) != 1:
        raise RuntimeError("Unexpected Spotlight content binding")
    list_block = list_block.replace(original_content,
        '<param name="content">$PARAM[content]$INFO[Window(Home).Property(KodiHome.ProgressWidgetRevision.301),&amp;khprogress=,]</param>')
    source = source[:list_start] + list_block + source[list_end:]
    # Metadata targeting is not equivalent to actual Spotlight focus.
    spotlight_start = source.index('<include name="Hub_Spotlight">')
    spotlight_end = source.index('<variable name="Hub_Action_Down">', spotlight_start)
    spotlight = source[spotlight_start:spotlight_end]
    spotlight = spotlight.replace('<visible>$EXP[Hub_Spotlight_Visible_Expression]</visible>',
        '<visible>$EXP[Hub_Spotlight_Visible_Expression] + ![' + active + ']</visible>')
    # Insert a Watchlist toggle between Play and Information.
    info_button = '<param name="id">312</param>'
    pos = spotlight.index(info_button)
    start_button = spotlight.rfind('<include content="Hub_Spotlight_Button_Circle">', 0, pos)
    if start_button < 0:
        raise RuntimeError("Spotlight information button not found")
    bookmark = """
                    <include content="Hub_Spotlight_Button_Circle">
                        <param name="id">318</param>
                        <param name="groupid">328</param>
                        <param name="label">$INFO[Window(Home).Property(KodiHome.SpotlightWatchlistLabel)]</param>
                        <param name="image">$INFO[Window(Home).Property(KodiHome.SpotlightWatchlistIcon)]</param>
                        <param name="size">60</param>
                        <param name="bordersize">0</param>
                        <param name="left">20</param>
                        <param name="max">160</param>
                        <onclick>RunPlugin(plugin://plugin.video.kodihome/?action=spotlight_watchlist)</onclick>
                        <include content="Hub_Spotlight_Button">
                            <param name="id">318</param>
                            <param name="window">$PARAM[window]</param>
                        </include>
                        <onleft>311</onleft>
                        <onright>312</onright>
                    </include>
                    """
    spotlight = spotlight[:start_button] + bookmark + spotlight[start_button:]
    spotlight = spotlight.replace('<onright>312</onright>', '<onright>318</onright>', 1)
    source = source[:spotlight_start] + spotlight + source[spotlight_end:]
    expression = '<expression name="Hub_Spotlight_Visible_Expression">'
    expression_start = source.index(expression) + len(expression)
    expression_end = source.index('</expression>', expression_start)
    source = source[:expression_start] + '[' + source[expression_start:expression_end] + '] + ![' + active + ']' + source[expression_end:]
    start = source.index('<include name="Hub_Combined_Info">')
    pos = source.index('<control type="group">', start) + len('<control type="group">')
    source = source[:pos] + '\n            <visible>![' + active + ']</visible>' + source[pos:]
    # Spotlight Up wraps to the last visible Home widget.
    import re
    rows = range(501, 511)
    scope = "Window.IsActive(home) + [" + " | ".join(row_available(n) for n in rows) + "]"
    pattern = r'(<onup condition="Skin.HasSetting\(HomeSwitcher.Vertical\)">SetProperty\(Bumper.Direction,Up,Home\)</onup>\s*<onup condition="Skin.HasSetting\(HomeSwitcher.Vertical\)">ActivateWindow\(1180\)</onup>\s*<onup condition="!Skin.HasSetting\(HomeSwitcher.Vertical\)">300</onup>)'
    def spotlight_up(match):
        original = match.group(0).replace('condition="', 'condition="!Window.IsActive(home) + ')
        actions = []
        higher = []
        for control in range(510, 500, -1):
            condition = "Window.IsActive(home) + " + row_available(control)
            if higher:
                condition += " + ![" + " | ".join(higher) + "]"
            actions.append('<onup condition="%s">SetFocus(%d)</onup>' % (condition, control))
            higher.append(row_available(control))
        actions.append('<onup condition="Window.IsActive(home) + ![' + ' | '.join(higher) + ']">SetFocus(602)</onup>')
        return "\n".join(actions) + "\n" + original
    start = source.index('<include name="Hub_Spotlight">')
    end = source.index('<variable name="Hub_Action_Down">', start)
    block, count = re.subn(pattern, spotlight_up, source[start:end])
    if count != 2:
        raise RuntimeError("Unexpected Spotlight navigation handlers")
    # The Info button is a separate focusable control, not the Play button.
    info_button = '<param name="id">312</param>'
    if info_button not in block:
        raise RuntimeError("Missing Spotlight Info button")
    native_up = re.search(pattern, (skin_root / "1080i/Includes_Hubs.xml").read_text(encoding="utf-8"))
    if native_up is None:
        raise RuntimeError("Missing native Spotlight Up")
    block = block.replace(info_button, info_button + "\n" + spotlight_up(native_up), 1)
    source = source[:start] + block + source[end:]
    ET.fromstring(source)
    hubs.write_text(source, encoding="utf-8")
    # The shared slide expression also controls widget vertical positioning.
    expressions = skin_root / "1080i/Includes_Expressions.xml"
    expr_source = expressions.read_text(encoding="utf-8")
    original = '<expression name="Exp_Hubs_Spotlight_SlideDown">[Integer.IsEqual(Window.Property(TMDBHelper.WidgetContainer),301)]</expression>'
    if expr_source.count(original) != 1:
        raise RuntimeError("Unexpected Spotlight slide expression")
    expr_source = expr_source.replace(original,
        '<expression name="Exp_Hubs_Spotlight_SlideDown">[Integer.IsEqual(Window.Property(TMDBHelper.WidgetContainer),301) + ![' + active + ']]</expression>')
    ET.fromstring(expr_source)
    expressions.write_text(expr_source, encoding="utf-8")
    # Launcher logos must not leak through the asynchronous cropped-logo cache.
    info = skin_root / "1080i/Includes_Info.xml"
    source = info.read_text(encoding="utf-8")
    start = source.index('<include name="Info_Title">')
    end = source.index('<include name="Info_Line">', start)
    title = source[start:end]
    crop = '[!String.IsEmpty($PARAM[croplogo]) + $EXP[Exp_TMDbHelper_IsCrop]]'
    title = title.replace(crop, '[' + crop + ' + !Window.IsActive(home)]')
    marker = '<height>info_title_h</height>'
    title = title.replace(marker, marker + '<visible>!String.IsEqual($PARAM[container]$PARAM[listitem].Property(KodiHome.AppTile),true)</visible>', 1)
    source = source[:start] + title + source[end:]
    ET.fromstring(source)
    info.write_text(source, encoding="utf-8")


def apply_launcher_context_overlay(skin_root: Path) -> None:
    dialog = skin_root / "1080i/DialogContextMenu.xml"
    source = dialog.read_text(encoding="utf-8")
    marker = "<onload>AlarmClock(Refocus,SetFocus(1001),00:00,silent)</onload>"
    if source.count(marker) != 1:
        raise RuntimeError("Unexpected context dialog")
    active = "String.IsEqual(Container.ListItem.Property(KodiHome.AppTile),true)"
    rows = range(501, 511)
    checks = [(i, "String.IsEqual(Container(%d).ListItemAbsolute(0).Property(KodiHome.AppTile),true)" % i) for i in rows]
    target_actions = "\n".join(
        '<onload condition="' + check + ' + Integer.IsEqual(Window(Home).Property(TMDbHelper.WidgetContainer),' + str(i) + ')">SetProperty(KodiHome.ContextTarget,$INFO[Container(' + str(i) + ').ListItem.FileNameAndPath],Home)</onload>'
        for i, check in checks
    )
    replacement = (
        '<onload>ClearProperty(KodiHome.ContextTarget,Home)</onload>\n' + target_actions + '\n' +
        '<onload condition="!' + active + '">AlarmClock(Refocus,SetFocus(1001),00:00,silent)</onload>\n'
        '    <onload condition="' + active + '">SetProperty(KodiHome.ContextTarget,$INFO[Container.ListItem.FileNameAndPath],Home)</onload>\n'
        '    <onload condition="!String.IsEmpty(Window(Home).Property(KodiHome.ContextTarget))">AlarmClock(KodiHomeContext,RunPlugin(plugin://plugin.video.kodihome/?action=launcher_context),00:00,silent)</onload>\n'
        '    <onload condition="!String.IsEmpty(Window(Home).Property(KodiHome.ContextTarget))">Dialog.Close(contextmenu)</onload>'
    )
    updated = source.replace(marker, replacement)
    ET.fromstring(updated)
    dialog.write_text(updated, encoding="utf-8")


def apply_hide_left_menu(skin_root: Path) -> None:
    """Optional left navigation suppression; keep the native Options dialog."""
    flag = "Skin.HasSetting(KodiHome.HideLeftMenu)"
    settings = skin_root / "1080i/Includes_SkinSettings.xml"
    source = settings.read_text(encoding="utf-8")
    start = source.index('<include name="SkinSettings_Items_Home">')
    pos = source.index('<include content="Settings_Button" description="Position">', start)
    toggle = """<include content="Settings_Button" description="Hide left navigation">
            <param name="help">Hide the left menu. Use Back on the top Home widget to open Options.</param>
            <param name="window">skinsettings</param>
            <param name="baseid">$PARAM[baseid]</param>
            <param name="id">098</param>
            <param name="control">radiobutton</param>
            <label>Hide left navigation menu</label>
            <selected>Skin.HasSetting(KodiHome.HideLeftMenu)</selected>
            <onclick>Skin.ToggleSetting(KodiHome.HideLeftMenu)</onclick>
        </include>
        """
    source = source[:pos] + toggle + source[pos:]
    ET.fromstring(source)
    settings.write_text(source, encoding="utf-8")
    home = skin_root / "1080i/Includes_Home.xml"
    source = home.read_text(encoding="utf-8")
    start = source.index('<include name="Home_Switcher_Vert">')
    pos = source.index('<control type="group">', start) + len('<control type="group">')
    source = source[:pos] + '<visible>!' + flag + '</visible>' + source[pos:]
    # If native navigation receives focus, immediately return to widgets.
    marker = '<onfocus>SetProperty(HomeSwitcher.IsVisible,True,Home)</onfocus>'
    source = source.replace(marker, '<onfocus condition="!' + flag + '">' + 'SetProperty(HomeSwitcher.IsVisible,True,Home)</onfocus>\n                <onfocus condition="' + flag + '">ClearProperty(HomeSwitcher.IsVisible,Home)</onfocus>\n                <onfocus condition="' + flag + '">$VAR[Hub_Action_Reset]</onfocus>', 1)
    ET.fromstring(source)
    home.write_text(source, encoding="utf-8")
    hubs = skin_root / "1080i/Includes_Hubs.xml"
    source = hubs.read_text(encoding="utf-8")
    for name in ("Hub_VertMenu", "Hub_Window_Side_Slide", "Hub_Submenu_Fade"):
        start = source.index('<include name="' + name + '">')
        end = source.index('</include>\n    </include>', start) if name == "Hub_Window_Side_Slide" else source.index('    </include>\n\n    <include name=', start)
        block = source[start:end]
        block = block.replace('!String.IsEmpty(Window(Home).Property(HomeSwitcher.IsVisible))', '[!' + flag + ' + !String.IsEmpty(Window(Home).Property(HomeSwitcher.IsVisible))]')
        source = source[:start] + block + source[end:]
    source = source.replace('<onleft condition="Skin.HasSetting(HomeSwitcher.Vertical)">SetFocus(300)</onleft>', '<onleft condition="Skin.HasSetting(HomeSwitcher.Vertical) + !' + flag + '">SetFocus(300)</onleft>')
    ET.fromstring(source)
    hubs.write_text(source, encoding="utf-8")


def apply_local_progress_indicators(skin_root: Path) -> None:
    """Use local playback state without replacing native widget items."""
    path = skin_root / "1080i/Includes_Objects.xml"
    source = path.read_text(encoding="utf-8")
    start = source.index('<include name="Object_Indicator_Visible">')
    end = source.index('<include name="Object_Indicator_Selected">', start)
    block = source[start:end]
    item = "$PARAM[listitem]"
    matches = []
    active = []
    completed = []
    for index in range(64):
        prop = "Window(Home).Property(KodiHome.ProgressSlot.%d." % index
        def eq(field, label):
            return "String.IsEqual(" + item + "." + label + "," + prop + field + "))"
        movie = "[String.IsEqual(" + prop + "Type),movie) + String.IsEqual(" + item + ".DBType,movie) + " + eq("Title", "Title") + " + " + eq("Year", "Year") + "]"
        episode = "[String.IsEqual(" + prop + "Type),episode) + String.IsEqual(" + item + ".DBType,episode) + " + eq("Show", "TVShowTitle") + " + " + eq("Season", "Season") + " + " + eq("Episode", "Episode") + "]"
        match = "[" + movie + " | " + episode + "]"
        matches.append(match)
        series = "[String.IsEqual(" + prop + "Type),episode) + String.IsEqual(" + item + ".DBType,tvshow) + !String.IsEmpty(" + prop + "Show)) + " + eq("Show", "Title") + "]"
        # Rows arrive newest first. Only the newest in-progress episode
        # supplies the series poster ring; never mark an entire series watched.
        series_active = "[" + series + " + String.IsEqual(" + prop + "LatestSeries),true)]"
        active.append("[[" + match + " + String.IsEqual(" + prop + "State),in_progress)] | " + series_active + "]")
        completed.append("[" + match + " + String.IsEqual(" + prop + "State),completed)]")
    # Expressions are parameter-expanded in the existing indicator include.
    import re
    for name, states in (("progress", active), ("watched", completed)):
        pattern = r'(<param name="' + name + r'">)(.*?)(</param>)'
        def replace(m):
            setting = "Progress" if name == "progress" else "Watched"
            return m[1] + "!Skin.HasSetting(Indicator.Disable" + setting + ") + [[" + " | ".join(states) + "] | [![" + " | ".join(matches) + "] + [" + m[2] + "]]]" + m[3]
        block, count = re.subn(pattern, replace, block, count=1)
        if count != 1:
            raise RuntimeError("Missing indicator parameter: " + name)
    source = source[:start] + block + source[end:]
    # Keep the native percentage texture as fallback for unmatched items.
    start = source.index('<include name="Object_Indicator">')
    end = source.index('</definition>', start)
    block = source[start:end]
    import re
    pattern = r'(<include content="Object_Control">\s*<param name="control">image</param>\s*<texture[^>]*>)(\$VAR\[Defs_PercentPlayed\$PARAM\[affix\],progress/circle/p,\.png\])(</texture>.*?</include>\s*</include>)'
    def rings(m):
        original = m.group(0)
        fallback = original.replace('<param name="control">image</param>', '<param name="control">image</param><visible>![' + " | ".join(active) + ']</visible>', 1)
        local = []
        for index, condition in enumerate(active):
            texture = "$INFO[Window(Home).Property(KodiHome.ProgressSlot.%d.Percent),progress/circle/p,.png]" % index
            ring = original.replace(m[2], texture).replace('<param name="control">image</param>', '<param name="control">image</param><visible>' + condition + '</visible>', 1)
            local.append(ring)
        return fallback + "\n" + "\n".join(local)
    block, count = re.subn(pattern, rings, block, count=1, flags=re.S)
    if count != 1:
        raise RuntimeError("Missing native progress ring")
    source = source[:start] + block + source[end:]
    ET.fromstring(source)
    path.write_text(source, encoding="utf-8")


def apply_poster_progress_design(skin_root: Path) -> None:
    """Use one native progress control and a separate episode badge."""
    path = skin_root / "1080i/Includes_Objects.xml"
    source = path.read_text(encoding="utf-8")
    start = source.index('<include name="Object_Indicator">')
    end = source.index('<include name="Object_Indicator_List">', start)
    block = source[start:end]
    # Keep non-progress indicators in their original group.
    a = block.index('                <!-- Percentage -->')
    b = block.index('                <!-- Timers -->', a)
    block = block[:a] + block[b:]
    a = block.index('                <!-- Progress -->')
    b = block.index('                <!-- Watched -->', a)
    block = block[:a] + block[b:]
    marker = '        <definition>'
    slot_controls = []
    item = "$PARAM[listitem]"
    for index in range(64):
        prop = "Window(Home).Property(KodiHome.ProgressSlot.%d." % index
        movie = "[String.IsEqual(" + prop + "Type),movie) + String.IsEqual(" + item + ".DBType,movie) + String.IsEqual(" + item + ".Title," + prop + "Title)) + String.IsEqual(" + item + ".Year," + prop + "Year))]"
        episode = "[String.IsEqual(" + prop + "Type),episode) + String.IsEqual(" + item + ".DBType,episode) + String.IsEqual(" + item + ".TVShowTitle," + prop + "Show)) + String.IsEqual(" + item + ".Season," + prop + "Season)) + String.IsEqual(" + item + ".Episode," + prop + "Episode))]"
        series = "[String.IsEqual(" + prop + "Type),episode) + [String.IsEqual(" + item + ".DBType,tvshow) | String.IsEqual(" + item + ".DBType,season)] + String.IsEqual(" + item + ".Title," + prop + "Show))]"
        match = "[" + movie + " | " + episode + " | " + series + "]"
        slot_controls.append("""
            <control type="progress">
                <left>12</left><right>12</right><bottom>10</bottom><height>8</height>
                <texturebg colordiffuse="main_fg_30" border="12,0,12,0">progress/progress-nib.png</texturebg>
                <include content="Texture_Progress_Mid"><param name="colordiffuse">main_fg_90</param></include>
                <info>%(prop)sPercent)</info>
                <visible>String.IsEmpty(%(item)s.Property(KodiHome.ProgressPercent)) + %(match)s + String.IsEqual(%(prop)sState),in_progress) + Integer.IsGreater(%(prop)sPercent),0) + Integer.IsLess(%(prop)sPercent),100)</visible>
            </control>
            <control type="group">
                <right>12</right><top>12</top><width>62</width><height>48</height>
                <visible>String.IsEmpty(%(item)s.Property(KodiHome.HistoryRemaining)) + %(series)s + Integer.IsGreater(%(prop)sRemaining),0)</visible>
                <control type="image"><left>8</left><top>0</top><width>54</width><height>38</height><texture colordiffuse="ff8096aa" border="8">progress/progress-nib.png</texture></control>
                <control type="image"><left>4</left><top>5</top><width>54</width><height>38</height><texture colordiffuse="ffbdcbd6" border="8">progress/progress-nib.png</texture></control>
                <control type="image"><left>0</left><top>10</top><width>54</width><height>38</height><texture colordiffuse="ffffffff" border="8">progress/progress-nib.png</texture></control>
                <control type="label"><left>0</left><top>10</top><width>54</width><height>38</height><font>font_hint_bold</font><align>center</align><aligny>center</aligny><textcolor>ff182b40</textcolor><label>$INFO[%(prop)sRemaining),+]</label></control>
            </control>
""" % {"prop": prop, "item": item, "match": match, "series": series})
    addition = """
            <control type="progress">
                <left>12</left><right>12</right><bottom>10</bottom><height>8</height>
                <texturebg colordiffuse="main_fg_30" border="12,0,12,0">progress/progress-nib.png</texturebg>
                <include content="Texture_Progress_Mid"><param name="colordiffuse">main_fg_90</param></include>
                <info>$PARAM[listitem].PercentPlayed</info>
                <visible>String.IsEmpty($PARAM[listitem].Property(KodiHome.ProgressPercent)) + !Skin.HasSetting(Indicator.DisableProgress) + Integer.IsGreater($PARAM[listitem].PercentPlayed,0) + Integer.IsLess($PARAM[listitem].PercentPlayed,100)</visible>
            </control>
            <control type="progress">
                <left>12</left><right>12</right><bottom>10</bottom><height>8</height>
                <texturebg colordiffuse="main_fg_30" border="12,0,12,0">progress/progress-nib.png</texturebg>
                <include content="Texture_Progress_Mid"><param name="colordiffuse">main_fg_90</param></include>
                <info>$PARAM[listitem].Property(KodiHome.ProgressPercent)</info>
                <visible>!Skin.HasSetting(Indicator.DisableProgress) + Integer.IsGreater($PARAM[listitem].Property(KodiHome.ProgressPercent),0) + Integer.IsLess($PARAM[listitem].Property(KodiHome.ProgressPercent),100)</visible>
            </control>
            <control type="group">
                <right>12</right><top>12</top><width>62</width><height>48</height>
                <visible>!Skin.HasSetting(Indicator.DisableEpisodes) + Integer.IsGreater($PARAM[listitem].Property(KodiHome.HistoryRemaining),0)</visible>
                <control type="image"><left>8</left><top>0</top><width>54</width><height>38</height><texture colordiffuse="ff8096aa" border="8">progress/progress-nib.png</texture></control>
                <control type="image"><left>4</left><top>5</top><width>54</width><height>38</height><texture colordiffuse="ffbdcbd6" border="8">progress/progress-nib.png</texture></control>
                <control type="image"><left>0</left><top>10</top><width>54</width><height>38</height><texture colordiffuse="ffffffff" border="8">progress/progress-nib.png</texture></control>
                <control type="label"><left>0</left><top>10</top><width>54</width><height>38</height><font>font_hint_bold</font><align>center</align><aligny>center</aligny><textcolor>ff182b40</textcolor><label>$INFO[$PARAM[listitem].Property(KodiHome.HistoryRemaining),+]</label></control>
            </control>
""" + "".join(slot_controls)
    block = block.replace(marker, marker + addition, 1)
    # Do not display the old circular backing solely for progress or counts.
    block = block.replace('<param name="listitem">$PARAM[listitem]</param>\n                </include>\n\n                <!-- Focused Item -->', '<param name="listitem">$PARAM[listitem]</param>\n                </include>\n                <visible>false</visible>\n\n                <!-- Focused Item -->', 1)
    source = source[:start] + block + source[end:]
    ET.fromstring(source)
    path.write_text(source, encoding="utf-8")


def apply_umbrella_stream_switch(skin_root: Path) -> None:
    """Add an OSD source button for reselecting the active Umbrella stream."""
    path = skin_root / "1080i/VideoOSD.xml"
    source = path.read_text(encoding="utf-8")
    marker = "                        <!-- Button 8 -->"
    if source.count(marker) != 1:
        raise RuntimeError("Unexpected Video OSD button layout")
    button = """                        <!-- Kodi Home Umbrella source selector -->
                        <control type="button" id="6010">
                            <include>Defs_OSD_Button</include>
                            <visible>Player.HasVideo + System.HasAddon(plugin.video.umbrella)</visible>
                            <onclick>CancelAlarm(osd_timeout,true)</onclick>
                            <onclick>RunPlugin(plugin://plugin.video.kodihome/?action=switch_stream)</onclick>
                            <onup>RunPlugin(plugin://plugin.video.kodihome/?action=switch_stream)</onup>
                        </control>
                        <include content="OSD_Button_Icon_Overlay">
                            <param name="icon">special://skin/extras/icons/server.png</param>
                            <param name="id">6010</param>
                            <param name="groupid">6110</param>
                            <param name="itemgap">osd_itemgap</param>
                        </include>

"""
    source = source.replace(marker, button + marker)
    ET.fromstring(source)
    path.write_text(source, encoding="utf-8")


def apply_overlay(skin_root: Path) -> None:
    addon_xml = skin_root / "addon.xml"
    if not addon_xml.is_file():
        raise FileNotFoundError(f"No addon.xml in skin source: {skin_root}")
    actual_version = skin_version(addon_xml)
    if actual_version != BASE_VERSION:
        raise RuntimeError(
            f"Expected Arctic Fuse {BASE_VERSION}; found {actual_version or 'unknown'}. "
            "Refusing to overlay an unverified skin base."
        )

    overlay_files, assets = validate_overlay()

    for relative_path, payload in overlay_files.items():
        destination = skin_root / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)

    # Empty unload includes are not useful to Kodi's include resolver.
    # Keep the generated include valid without changing cleanup actions.
    unload_template = skin_root / "shortcuts/generator/data/parts/widgets_standard_include.xmltemplate"
    unload_source = unload_template.read_text(encoding="utf-8")
    unload_marker = "    {combined_widget_unload}"
    if unload_source.count(unload_marker) != 1:
        raise RuntimeError("Unexpected widget unload template")
    unload_template.write_text(unload_source.replace(unload_marker, "    <onunload>noop</onunload>\n" + unload_marker), encoding="utf-8")

    # Supply a noninteractive placeholder only to combined-info includes.
    combined_data = skin_root / "shortcuts/generator/data/base/home_widgets_combined_info.xml"
    combined_source = combined_data.read_text(encoding="utf-8")
    combined_marker = "<template>generator/data/parts/basic_include.xmltemplate</template>"
    if combined_source.count(combined_marker) != 1:
        raise RuntimeError("Unexpected combined info template")
    combined_template = combined_data.parent.parent / "parts/widgets_combined_info_include.xmltemplate"
    combined_template.write_text(
        '<include name="{includes_name}">\n'
        '    <control type="group"><visible>false</visible></control>\n'
        '    {includes_part}\n    {includes_misc}\n</include>\n', encoding="utf-8")
    combined_data.write_text(combined_source.replace(combined_marker,
        "<template>generator/data/parts/widgets_combined_info_include.xmltemplate</template>"), encoding="utf-8")

    # Remove the obsolete unresolved Settings include (previously rendered nothing).
    settings_path = skin_root / "1080i/Settings.xml"
    settings_source = settings_path.read_text(encoding="utf-8")
    obsolete = "<include>Settings_InfoText</include>"
    if settings_source.count(obsolete) != 1:
        raise RuntimeError("Unexpected obsolete Settings include")
    settings_source = settings_source.replace(obsolete, "")
    ET.fromstring(settings_source)
    settings_path.write_text(settings_source, encoding="utf-8")
    browser_path = skin_root / "1080i/AddonBrowser.xml"
    browser_source = browser_path.read_text(encoding="utf-8")
    if browser_source.count(obsolete) != 1:
        raise RuntimeError("Unexpected obsolete AddonBrowser include")
    browser_source = browser_source.replace(obsolete, "")
    ET.fromstring(browser_source)
    browser_path.write_text(browser_source, encoding="utf-8")

    # Avoid known missing studio textures without probing storage on focus.
    images_path = skin_root / "1080i/Includes_Images.xml"
    images_source = images_path.read_text(encoding="utf-8")
    images_root = ET.fromstring(images_source)
    for variable in images_root.findall("variable"):
        for value in list(variable.findall("value")):
            payload = value.text or ""
            if ",resource://resource.images.studios." not in payload or not payload.startswith("$INFO["):
                continue
            label = payload[6:].split(",", 1)[0]
            condition = value.get("condition", "")
            missing = f"[String.IsEqual({label},Apple TV) | String.IsEqual({label},Topic Studios) | String.IsEqual({label},Lucasfilm)]"
            fallback = ET.Element("value", {"condition": (condition + " + " if condition else "") + missing})
            fallback.text = "DefaultStudios.png"
            variable.insert(list(variable).index(value), fallback)
    images_path.write_text(ET.tostring(images_root, encoding="unicode"), encoding="utf-8")

    apply_launcher_context_overlay(skin_root)
    apply_app_tile_overlay(skin_root)
    apply_app_widget_tile_overlay(skin_root)
    apply_app_landscape_tile_overlay(skin_root)
    apply_kodi_favourites_refresh_overlay(skin_root)
    apply_keep_changes_focus_overlay(skin_root)
    apply_app_background_overlay(skin_root)
    apply_native_apps_spotlight(skin_root)
    apply_home_transition_overlay(skin_root)
    apply_poster_progress_design(skin_root)
    apply_umbrella_stream_switch(skin_root)
    # Prefer explicit date formatting supplied by TMDbHelper.
    labels_path = skin_root / "1080i" / "Includes_Labels.xml"
    labels = labels_path.read_text(encoding="utf-8")
    for scope in ("ListItem", "Player"):
        for field in ("Next_Aired", "Last_Aired"):
            prop = f"Window(Home).Property(TMDbHelper.{scope}.{field})"
            custom = f"Window(Home).Property(TMDbHelper.{scope}.{field}.custom)"
            original = f'<value condition="!String.IsEmpty({prop})">$INFO[{prop}]</value>'
            preferred = f'<value condition="!String.IsEmpty({custom})">$INFO[{custom}]</value>'
            if labels.count(original) != 1:
                raise RuntimeError(f"Unexpected status date label: {prop}")
            labels = labels.replace(original, preferred + "\n        " + original)
    ET.fromstring(labels)
    labels_path.write_text(labels, encoding="utf-8")

    apply_episode_art_fallback(skin_root)
    apply_hub_back_navigation(skin_root)
    apply_home_back_menu(skin_root)
    apply_hide_left_menu(skin_root)

    # Expose Kodi's existing favourites listing in the root shortcut picker.
    shortcut_config = skin_root / "shortcuts/skinvariables-shortcut-config.json"
    config = json.loads(shortcut_config.read_text(encoding="utf-8"))
    # The native video node already exposes Favourites in the video picker.
    # Keep a single direct entry at the shortcut root, not in every subgroup.
    favourite_paths = (
        "plugin://plugin.video.kodihome/?action=kodi_favourites",
        "plugin://plugin.video.kodihome/?action=kodi_favourites_browse",
    )
    for grouping, choices in config.items():
        if not grouping.startswith("grouping://shortcuts/") or not isinstance(choices, list):
            continue
        choices[:] = [entry for entry in choices if not (
            isinstance(entry, dict) and entry.get("path") in favourite_paths)]
    config["grouping://shortcuts/"].insert(0, {
        "name": "Kodi Favourites", "path": favourite_paths[0],
        "icon": "DefaultFavourites.png", "link": "false", "node": "videos"})
    shortcut_config.write_text(json.dumps(config, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")

    # Standard rows are generated directly, not through Hub_Combined_Widget.
    row_template = skin_root / "shortcuts/generator/data/parts/widgets_row.xmltemplate"
    template = row_template.read_text(encoding="utf-8")
    # Do not put Skin Variables' dynamic JSON providers through a second
    # Python directory provider.  Kodi serialises those nested providers and
    # the Home hub then waits behind every Umbrella widget before Originals,
    # Documentary Shows, etc. can even start.  The setup rules below retain
    # the native Skin Variables path and proxy only feeds that need Kodi Home
    # progress enrichment/cache handling.
    template = template.replace('{widget_path}</content>',
        '{widget_content_path}</content>')
    row_template.write_text(template, encoding="utf-8")
    widgets = skin_root / "1080i/Includes_Widgets.xml"
    widget_source = widgets.read_text(encoding="utf-8")
    focus = '<onfocus>SetProperty(TMDbHelper.WidgetContainer,$PARAM[id])</onfocus>'
    if widget_source.count(focus) != 1:
        raise RuntimeError("Unexpected standard widget focus")
    widget_source = widget_source.replace(focus, focus + '<onfocus>SetProperty(KodiHome.FocusedWidget,$PARAM[id],Home)</onfocus>')
    # Keep populated widget rows visible while their content refreshes.
    # Empty rows retain the native loading animation.
    busy = "[Container($PARAM[id]).IsUpdating | $PARAM[busy_isupdating]] + $PARAM[busy_visible]"
    for suffix in (" + ![$PARAM[categorydebounce]]", " + $PARAM[categorydebounce]"):
        original = 'condition="' + busy + suffix + '"'
        if widget_source.count(original) != 1:
            raise RuntimeError("Unexpected widget refresh fade condition")
        widget_source = widget_source.replace(original, 'condition="' + busy + suffix + ' + Integer.IsEqual(Container($PARAM[id]).NumItems,0)"')
    ET.fromstring(widget_source)
    widgets.write_text(widget_source, encoding="utf-8")

    # Native grouplists handle Down at their boundary.
    hubs = skin_root / "1080i/Includes_Hubs.xml"
    hub_source = hubs.read_text(encoding="utf-8")
    # Integer.IsEqual requires two operands; show busy only for empty rows.
    hub_source = hub_source.replace("Integer.IsEqual(Container($PARAM[id]).NumItems)",
                                    "Integer.IsEqual(Container($PARAM[id]).NumItems,0)")
    app_checks = [
        "[" + row_available(n) + " + String.IsEqual(Container(%d).ListItem.Property(KodiHome.AppTile),true)]" % n
        for n in range(501, 511)
    ]
    scope = "Window.IsActive(home) + [" + " | ".join(app_checks) + "]"
    actions = []
    for n, check in enumerate(app_checks, 501):
        condition = "Window.IsActive(home) + " + check
        condition += "".join(" + !" + earlier for earlier in app_checks[:n - 501])
        actions.append('<ondown condition="' + condition + '">SetFocus(%d)</ondown>' % n)
    actions.append('<ondown condition="![' + scope + ']">ActivateWindow(1180)</ondown>')
    for name in ("Hub_Widgets_Grouplist", "Hub_Combined_Widgets_Grouplist"):
        start = hub_source.index('<include name="' + name + '">')
        end = hub_source.index('</include>', start)
        block = hub_source[start:end]
        native = '<ondown>ActivateWindow(1180)</ondown>'
        if block.count(native) != 1:
            raise RuntimeError("Unexpected grouplist Down handler: " + name)
        hub_source = hub_source[:start] + block.replace(native, "\n            ".join(actions)) + hub_source[end:]
    ET.fromstring(hub_source)
    hubs.write_text(hub_source, encoding="utf-8")

    # Give only launcher widget paths a dynamic revision suffix.
    row_setup = skin_root / "shortcuts/generator/data/setup/widgets_row.xml"
    source = row_setup.read_text(encoding="utf-8")
    marker = '<rules name="widget_path">'
    if source.count(marker) != 1:
        raise RuntimeError("Unexpected widget path generator")
    source = source.replace(marker, marker + '''
        <rule>
            <condition>{item_path}&lt;&lt;plugin://plugin.video.kodihome/?action=app_group</condition>
            <value>{item_path}$INFO[Window(Home).Property(KodiHome.LauncherRevision.{widget_id}),&amp;amp;revision=,]</value>
        </rule>''', 1)
    widget_path_end = source.index('</rules>', source.index(marker)) + len('</rules>')
    source = source[:widget_path_end] + '''
    <rules name="widget_content_path">
        <rule>
            <condition>{item_path}&lt;&lt;plugin://script.skinvariables/</condition>
            <value>{widget_path}</value>
        </rule>
        <rule>
            <condition>{item_path}&lt;&lt;plugin://plugin.video.kodihome/</condition>
            <value>{widget_path}$INFO[Window(Home).Property(KodiHome.WatchlistWidgetRevision.{widget_id}),&amp;amp;revision=,]$INFO[Window(Home).Property(KodiHome.ProgressWidgetRevision.{widget_id}),&amp;amp;khprogress=,]$INFO[Window(Home).Property(KodiHome.ManualWidgetRefresh.{widget_id}),&amp;amp;khrefresh=,]</value>
        </rule>
        <rule>
            <condition>True</condition>
            <value>{widget_path}</value>
        </rule>
    </rules>''' + source[widget_path_end:]
    ET.fromstring(source)
    row_setup.write_text(source, encoding="utf-8")

    for relative_path, payload in assets.items():
        destination = skin_root / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)

    addon_tree = ET.parse(addon_xml)
    addon_root = addon_tree.getroot()
    addon_root.set("id", CUSTOM_ADDON_ID)
    addon_root.set("name", CUSTOM_ADDON_NAME)
    addon_root.set("version", CUSTOM_ADDON_VERSION)
    addon_tree.write(addon_xml, encoding="UTF-8", xml_declaration=True)

    print(
        f"Applied Kodi Home info, app tile, and app spotlight overlays to Arctic Fuse {BASE_VERSION}: "
        f"{len(overlay_files)} files and {len(assets)} certificate badges."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "skin_root",
        type=Path,
        help="Path to a complete Arctic Fuse 3.4.18 source checkout",
    )
    args = parser.parse_args()
    try:
        apply_overlay(args.skin_root.resolve())
    except (ET.ParseError, OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
