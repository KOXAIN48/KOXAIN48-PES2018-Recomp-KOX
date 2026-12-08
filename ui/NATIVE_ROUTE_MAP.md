# KOX Native Launcher Route Map

The Claude HTML file is a visual prototype only. The Android launcher continues to use the existing native Activities and repositories from PES2018 Recomp 0.3.2.

| Launcher page / action | Native Android route | Real backing path |
| --- | --- | --- |
| Kick Off | `MainActivity` | Checks `Prefs.gameDirectory` and `NativeBridge.nativeGameInstalled`; routes to `GameFolderActivity` or `InstallActivity` when setup is needed, then starts the game through the existing launcher path. |
| Patches | `PatchesActivity` | Uses `PatchesRepository` and `PatchInstallService`; replace, restore and remove actions remain attached to the existing patch transaction and backup logic. |
| Settings | `SettingsActivity` | Reads and writes the existing `Prefs` keys and invokes the native settings actions already present in the Activity. |
| Graphics Driver | `DriverActivity` | Uses `DriverStore` and `DriverDownloader`; driver suitability and installation remain handled by the native driver subsystem. |
| Log | `MainActivity` log action | Opens the existing launcher diagnostics/log viewer; no prototype-only in-memory log is substituted. |
| Check for Updates | `MainActivity` update action | Uses the existing update feed and Android `DownloadManager` flow. |
| Quit | `MainActivity` | Calls the existing Activity/task exit path. |
| Game folder / game files | `GameFolderActivity` and existing Settings actions | Uses Android's document-tree picker and the stored game directory; no hardcoded sample path is used. |

## Porting constraints

- Do not embed the HTML prototype in a WebView as a replacement launcher.
- Do not replace native Activity click listeners, patch repositories, driver store, preferences, game-folder validation, update download, or save/backup code with simulated JavaScript.
- Keep existing resource IDs used by the native Activities.
- The shared submenu header preserves `@id/back_button`, which existing Activities already bind.
- Graphics driver support is determined by the existing device/GPU compatibility logic; do not label unsupported driver packages as installable.
- No APK build is part of this source-only pass.
