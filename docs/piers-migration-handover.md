# Kodi 22 Piers migration handover

Last updated: 6 December 2026

## Separate Shield test runtime

The protected Omega installation will not be upgraded for initial testing. Model P2897 is the 2017 Shield TV and supports ARM64. The selected test runtime is Kodinerds Piers 22.0 RC2 for `arm64-v8a`, Android package `net.kodinerds.maven.kodi22`, version code `2190902`.

Validated APK details:

- File: `net.kodinerds.maven.kodi22.arm64-v8a-202612060153-dd29de03-Piers.apk`
- SHA-256: `542762339a769ac6913d34678cf4f2067042d247e6c419870db1af0a84b445fd`
- Minimum SDK: 24
- Target SDK: 37
- Archive integrity: passed
- Manifest/package identity: passed
- APK signer certificate SHA-256: `E5:DD:3A:8A:28:A7:27:04:DA:EE:94:17:B5:36:4B:BA:4E:4A:B4:83:6D:C4:ED:90:7A:CD:15:2B:25:E9:23:2C`

This package has separate Android data and does not convert the official `org.xbmc.kodi` Omega databases.

## Protected recovery baseline

- Kodi Home 0.5.149
- Arctic Fuse Kodi Home 0.5.102
- Kodi 21 Omega remains on `main` and in the published repository channel
- Estuary remains the emergency recovery skin
- Do not install a Piers build on the Shield until runtime testing is explicitly started

Kodi database upgrades can make a return to Omega difficult. A successful GitHub build is not Shield runtime validation.

## Isolated migration state

- Branch: `migration/kodi-22-piers`
- Arctic Fuse 3.6.3: `e0a5f3a0b3203e51fee5d74bfa2c379336f4837f`
- Skin Variables 2.3.16: `7d0ce4471bd12fcfa6af2223ed59a68e8ed74ec7`
- Skin GUI API: 5.18.0
- TMDb Helper dependency: 6.22.2
- Piers build workflow: publishes only to the isolated `piers-repository` raw-content branch
- Repository publication workflow: push to `main` only and still pins the Omega dependencies

## Build repair

Build #246 failed in full repository packaging because `tools/build_kodi_repository.py` hardcoded Skin Variables 2.2.14. The migration correctly packages 2.3.16, so the validator rejected the selected Piers dependency.

The validator now reads the Skin Variables requirement from the selected skin's `addon.xml` and checks the packaged dependency against that exact version. This keeps the Omega and Piers packaging rules tied to their selected skin rather than to a global hardcoded version.

Build #247 passed all steps at commit `9dd0a38e99d9fabc98984f4cd6d991299d28cad4`. Artifact `skin.arctic.fuse.3.kodihome` was created with SHA-256 digest `e2a88d30d7abd0cc4b2b44fa7e1ce670b4a519b404e59b52387598dd6f867ad8`.

Build #248 passed all steps at commit `34aa5f24c539017a6383bfac5d6be734c7ae9704` and published the isolated repository to orphan branch `piers-repository`. Repository metadata, MD5, repository ZIP and every declared package URL were downloaded and validated after publication.

## Compatibility checklist

- [x] Isolated Piers branch
- [x] Main/Omega branch left unchanged
- [x] Piers dependencies pinned to verified upstream commits
- [x] Skin Variables checkout repaired
- [x] Square app tile artwork ported to the Piers shared media frame
- [x] Hide Left Navigation ported to Skin Variables JSON settings
- [x] Full Piers overlay application passes in GitHub Actions
- [x] Full Piers repository packaging passes in GitHub Actions
- [x] Installable Piers skin artifact is produced
- [x] Separate Piers Android runtime selected and APK identity/integrity verified
- [x] Isolated Piers repository published and all package URLs validated
- [x] Python unit suite passes locally: 20 tests
- [x] Python compile validation passes locally
- [x] Migration diff has no whitespace errors
- [x] Piers publication is excluded from the Omega repository channel
- [x] Piers packages publish to a separate repository ID and raw-content branch
- [x] Experimental poster progress functions are dormant and are not invoked by the Piers overlay
- [ ] Shield runtime launch test on Kodi 22
- [ ] Shield navigation and approved visual regression test
- [ ] Umbrella playback/resume/context-menu runtime test
- [ ] Kodi Home playback recording and widget refresh runtime test
- [ ] Database-upgrade recovery decision before installing Kodi 22

## Playback-data investigation

Piers exposes live native values such as `ListItem.PercentPlayed`, `ListItem.IsResumable`, `ListItem.PlayCount`, `ListItem.Overlay`, and `ListItem.Property(UnWatchedEpisodes)`. Arctic Fuse reads those values directly in its indicator expressions.

Skin Variables maps and `$LOOKUP` templates are generation-time shortcut/menu lookups. They do not continuously query Kodi Home's playback database and cannot mutate arbitrary Umbrella or future provider list items after those widgets have been built.

Skin Variables can build new list items from Kodi JSON-RPC results. Its JSON-RPC metadata layer includes resume position, total time, calculated percent played, and playcount. That is useful for Skin Variables-owned directories, but it does not turn a static XML map into a live cross-provider playback lookup.

The viable cross-widget runtime bridge is therefore:

1. Kodi Home records canonical playback state in its own database.
2. Its service publishes changing state through Home window properties and a revision value.
3. The skin matches a visible item's stable identity to that state at render time.
4. Widget refresh/reload is used only when a provider list item itself must be rebuilt.

The current bounded `KodiHome.ProgressSlot.*` service properties are a prototype of that bridge. The old circle implementation and the approved thin bar/stacked badge implementation remain in source but are deliberately not called during migration. They must not be enabled until identity matching and live refresh are verified on Piers without replacing native Umbrella actions or context menus.

## Approved eventual appearance

- Thin rounded horizontal progress bar at the bottom of posters
- Stacked remaining-unwatched episode badge at top right
- Watched tick at top right
- Clean posters when unwatched
- No circular progress indicators

## Next safe stage

Do not merge to `main`, deploy to the Omega repository, or recommend a Shield upgrade. The next stage is a controlled Piers runtime test with Estuary available, followed by identity/refresh diagnostics before the approved progress design is enabled.
