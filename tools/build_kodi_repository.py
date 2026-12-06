#!/usr/bin/env python3
"""Build Kodi Home packages and a Kodi-compatible add-on repository site."""

import hashlib
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_BASE_URL = os.environ.get(
    "KODI_REPOSITORY_BASE_URL", "https://jdfowkes-ai.github.io/kodi-home"
).rstrip("/")
REPOSITORY_ID = os.environ.get("KODI_REPOSITORY_ID", "repository.kodihome")
REPOSITORY_NAME = os.environ.get("KODI_REPOSITORY_NAME", "Kodi Home Repository")
REPOSITORY_VERSION = os.environ.get("KODI_REPOSITORY_VERSION", "1.0.1")


def addon_metadata(path):
    root = ET.parse(path).getroot()
    return root, root.attrib["id"], root.attrib["version"]


def package_addon(source, output, addon_id):
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file() and ".git" not in path.parts:
                archive.write(path, Path(addon_id) / path.relative_to(source))


def repository_addon_xml():
    root = ET.Element("addon", {
        "id": REPOSITORY_ID,
        "name": REPOSITORY_NAME,
        "version": REPOSITORY_VERSION,
        "provider-name": "jdfowkes-ai",
    })
    requires = ET.SubElement(root, "requires")
    ET.SubElement(requires, "import", {"addon": "xbmc.addon", "version": "12.0.0"})
    extension = ET.SubElement(root, "extension", {
        "point": "xbmc.addon.repository",
        "name": REPOSITORY_NAME,
    })
    directory = ET.SubElement(extension, "dir")
    ET.SubElement(directory, "info", {"compressed": "false"}).text = REPOSITORY_BASE_URL + "/addons.xml"
    ET.SubElement(directory, "checksum", {"verify": "md5"}).text = REPOSITORY_BASE_URL + "/addons.xml.md5"
    ET.SubElement(directory, "datadir").text = REPOSITORY_BASE_URL + "/"
    ET.SubElement(directory, "hashes").text = "false"
    metadata = ET.SubElement(root, "extension", {"point": "xbmc.addon.metadata"})
    ET.SubElement(metadata, "summary", {"lang": "en_GB"}).text = "Kodi Home add-ons"
    ET.SubElement(metadata, "description", {"lang": "en_GB"}).text = (
        "Install and update Kodi Home for local playback lists, Shield app groups, "
        "and the Arctic Fuse visual package."
    )
    ET.SubElement(metadata, "platform").text = "all"
    return root


def build(site_dir, skin_source):
    site_dir.mkdir(parents=True, exist_ok=True)
    addon_source = PROJECT_ROOT / "addon"
    browse_source = PROJECT_ROOT / "browse-series"
    plugin_xml, plugin_id, plugin_version = addon_metadata(addon_source / "addon.xml")
    browse_xml, browse_id, browse_version = addon_metadata(browse_source / "addon.xml")
    skin_xml, skin_id, skin_version = addon_metadata(skin_source / "addon.xml")

    plugin_zip = site_dir / (plugin_id + "-" + plugin_version + ".zip")
    browse_zip = site_dir / (browse_id + "-" + browse_version + ".zip")
    skin_zip = site_dir / skin_id / (skin_id + "-" + skin_version + ".zip")
    package_addon(addon_source, plugin_zip, plugin_id)
    package_addon(browse_source, browse_zip, browse_id)
    package_addon(skin_source, skin_zip, skin_id)

    # Kodi resolves downloads as <datadir>/<addon id>/<package zip>.
    # Keep a root copy of the small plugin ZIP for manual installation, but
    # publish the larger skin ZIP only in its repository directory to avoid
    # duplicating it in the Pages artifact.
    plugin_package_dir = site_dir / plugin_id
    plugin_package_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(plugin_zip, plugin_package_dir / plugin_zip.name)

    browse_package_dir = site_dir / browse_id
    browse_package_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(browse_zip, browse_package_dir / browse_zip.name)

    repo_id = REPOSITORY_ID
    repo_version = REPOSITORY_VERSION
    repo_root = PROJECT_ROOT / "repository" / repo_id
    repo_root.mkdir(parents=True, exist_ok=True)
    repo_xml = repository_addon_xml()
    ET.indent(repo_xml, space="    ")
    repo_xml_path = repo_root / "addon.xml"
    ET.ElementTree(repo_xml).write(repo_xml_path, encoding="UTF-8", xml_declaration=True)
    repo_zip = site_dir / (repo_id + "-" + repo_version + ".zip")
    package_addon(repo_root, repo_zip, repo_id)

    dependency_source = PROJECT_ROOT / "upstream" / "script.skinvariables"
    dependency_xml = dependency_source / "addon.xml"
    _, dependency_id, dependency_version = addon_metadata(dependency_xml)
    required_skinvariables = next((node.attrib.get("version", "")
                                   for node in skin_xml.findall("./requires/import")
                                   if node.attrib.get("addon") == "script.skinvariables"), "")
    if dependency_id != "script.skinvariables" or dependency_version != required_skinvariables:
        raise RuntimeError(
            "Skin Variables package %s %s does not match skin requirement %s" %
            (dependency_id, dependency_version, required_skinvariables or "<missing>")
        )
    package_addon(dependency_source, site_dir / dependency_id / (dependency_id + "-" + dependency_version + ".zip"), dependency_id)

    repository_dependencies = []
    dependency_root = PROJECT_ROOT / "upstream" / "repository-dependencies"
    if dependency_root.exists():
        for extra_source in sorted(path for path in dependency_root.iterdir() if path.is_dir()):
            extra_xml = extra_source / "addon.xml"
            if not extra_xml.exists():
                continue
            _, extra_id, extra_version = addon_metadata(extra_xml)
            package_addon(
                extra_source,
                site_dir / extra_id / (extra_id + "-" + extra_version + ".zip"),
                extra_id,
            )
            repository_dependencies.append(extra_xml)

    addons = ET.Element("addons")
    source_manifests = (
        addon_source / "addon.xml",
        browse_source / "addon.xml",
        skin_source / "addon.xml",
        dependency_xml,
        *repository_dependencies,
        repo_xml_path,
    )
    for source_xml in source_manifests:
        addons.append(ET.parse(source_xml).getroot())
    ET.indent(addons, space="    ")
    addons_path = site_dir / "addons.xml"
    ET.ElementTree(addons).write(addons_path, encoding="UTF-8", xml_declaration=True)
    checksum = hashlib.md5(addons_path.read_bytes()).hexdigest()
    (site_dir / "addons.xml.md5").write_text(checksum, encoding="ascii")

    links = (
        repo_zip.name,
        plugin_zip.name,
        browse_zip.name,
        skin_id + "/" + skin_zip.name,
        "addons.xml",
        "addons.xml.md5",
    )
    newline = chr(10)
    items = newline.join(
        '      <li><a href="{0}">{0}</a></li>'.format(name)
        for name in links
    )
    (site_dir / "index.html").write_text(
        '<!doctype html>' + newline
        + '<html lang="en">' + newline
        + '<head><meta charset="utf-8"><title>Kodi Home Repository</title></head>' + newline
        + '<body>' + newline
        + '<h1>' + REPOSITORY_NAME + '</h1>' + newline
        + '<p>Repository base URL: <code>' + REPOSITORY_BASE_URL + '/</code></p>' + newline
        + '<p>Install the Kodi Home Repository ZIP below, then install Kodi Home from '
        + 'Kodi Home Repository.</p>' + newline
        + '<ul>' + newline + items + newline + '</ul>' + newline
        + '</body>' + newline + '</html>' + newline,
        encoding="utf-8",
    )
    print("Built repository site for Kodi Home %s, Browse Series %s, and skin %s" % (
        plugin_version, browse_version, skin_version
    ))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: build_kodi_repository.py SITE_DIRECTORY SKIN_SOURCE_DIRECTORY")
    build(Path(sys.argv[1]), Path(sys.argv[2]))
