"""Compatibility entry point for Kodi Home's local Browse Series route."""
import sys

import xbmcplugin


KODI_HOME_SERIES = "plugin://plugin.video.kodihome/?action=browse_series"


def main():
    handle = int(sys.argv[1])
    import xbmcgui
    item = xbmcgui.ListItem(label="Browse Series")
    item.setInfo("video", {
        "title": "Browse Series",
        "plot": "Open independently tracked local series progress in Kodi Home.",
    })
    item.setArt({"icon": "DefaultFolder.png", "thumb": "DefaultFolder.png"})
    xbmcplugin.addDirectoryItem(
        handle=handle,
        url=KODI_HOME_SERIES,
        listitem=item,
        isFolder=True,
    )
    xbmcplugin.setContent(handle, "tvshows")
    xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)


if __name__ == "__main__":
    main()
