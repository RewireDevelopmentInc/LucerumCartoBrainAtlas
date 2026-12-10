# The focus view (2026-12-10)

**Page side BUILT 2026-12-10** (screenshots `docs/mockups/focus_view_area_built.png`, `focus_view_network_built.png`).
The Carto side below is still not built.

**PAUSED 2026-12-10 (owner):** before the Carto side, the atlas/template line and the AAL ↔ Brodmann plan come
first: `LucerumCarto/docs/PLAN_atlas_template_brodmann_2026_12_10.md`. Resume the Carto side from "Carto side" below.

## Built: what the caption shows (what Carto's own card shows)

Read from Carto: `src/qeeg/atlasinformationprovider.cpp` (nodeContent, networkContent), `src/utils/infocontent.cpp`
(forArea, forNetwork), the card pills in `qml/Components/delegates/LKarBrainAreasDelegate.qml:48` and
`LKarAssemblyDelegate.qml:42`.

- Area: hemisphere · division (Carto's hemisphere and lobe pills), the anatomical name, the visible name and the atlas
  name (Carto's title and names), the full description, "Belongs to networks" (ABBR — name, each opens that network
  in the view), RDoC sub-domains (folded). Actions: Zoom in, Right side → / ← Left side. "← DMN" when the area was
  opened from a network.
- Network: tagline (Carto's pill), name, abbreviation and area count, the description (two sentences, "Read more"),
  ▶ Take the tour, member areas (folded; each opens the area in the view, under the network), RDoC sub-domains with
  how many member areas carry each (folded).
- Not shown, as in Carto: no grades, citations or percentages.

## What it is

The view Carto's "Open in Brain Atlas" card button opens: presentation mode on one area or one network, with a few
actions, so the clinician sees the brain large (to look, or to explain it to the subject) without the side panel.

- Link: `brain_atlas.html#sel=area:Precuneus-L&mode=focus` or `#sel=net:DMN&mode=focus`. Not `view=focus`: `view=`
  already names a compass view (left, top, …) in the address.
- Area keys are the AAL names Carto already uses (`resources/atlas/ICBM152_AAL_area_classes.json`, e.g.
  `Temporal_Sup-L`, `Precuneus-L`): the same 166 names as the atlas.
- The dock's "Brain Atlas" row in Carto opens the normal atlas, not this view.

## As mocked

- Mockups, made on the real page with the new parts outlined in blue:
  `docs/mockups/focus_view_area_mockup.png`, `docs/mockups/focus_view_network_mockup.png`.
- Top-left pill: "Explore the full atlas →" in place of "Leave presentation · P"; it opens the normal atlas on the
  same area or network.
- Under the caption, an area: "Zoom in" and "Right side →" / "← Left side". Show alone no longer exists (2026-12-10
  navigation): a chosen area is always shown alone. The focus view shows it alone even when the reader turned
  "Fade the rest around an area" off in Display.
- Under the caption, a network: "▶ Take the tour".
- No toolbar, no side panel.

## Known before building

- Esc in the focus view does what "Explore the full atlas →" does (the normal atlas on the same choice, its path in
  the panel), not "leave presentation" into a page the reader never saw.
- The focus view's first page has no history behind it: the browser's Back there leaves the atlas. Nothing to build.

- The network caption runs to seven lines and covers the front of the brain: cut it to two sentences, as areas get.
- Browsers refuse full screen without a click on the page, so a link opens the view in the window, not full screen
  (setPresent already swallows the refusal).
- The `#sel=…` part of a `file://` link is dropped on the Mac (tested 2026-12-10, see "How Carto opens it"): Carto
  always opens a small forwarding page.

## Carto side (also not built)

- Card button: an icon button beside Copy in `qml/Components/LKarInfoCardBody.qml:73` (area and network cards);
  pass the atlas key (`roiName`, e.g. `Precuneus-L`), not the visible name.
- Dock row "Brain Atlas" above Carto Assistant in `qml/Docks/LKarAppDock.qml` (~:719); add it to the dock tour
  rows (`LKarAppDock.qml:1119-1121`).
- **Where the page ships (owner, 2026-12-10): in Carto's data folder, not in the program or in Carto's git:**
  `Lucerum/ICBM152/BrainAtlas/brain_atlas.html`, beside that template's atlases. Windows: the `Lucerum` folder next
  to `LucerumCarto.exe`; Mac: `LucerumCarto.app/Contents/Resources/Lucerum/` (filled from `~/Data/Lucerum` when the
  installer is made); dev: `~/Data/Lucerum` (`lkaranalysisproject.cpp:81-110`). `source/build.py` writes that copy
  itself whenever `<data>/ICBM152` exists. Placed 2026-12-10 in `~/Data/Lucerum` and the dev Release bundle.
- **How Carto finds it:** as `lkarqeegreviewstore.cpp:340-347` finds the template's files: the study's template
  configuration from `NeuroTemplateManager` (`filter().byType(project->dataConfiguration())`), then
  `cfg->absoluteFilename(project->templateDataFolder(), cfg->atlasFilename())` gives
  `…/Lucerum/ICBM152/Atlas/AAL/ICBM152_AAL.atl`; the template folder is the one holding `Atlas/`, and the page is
  `<template folder>/BrainAtlas/brain_atlas.html`. No folder name written in code. File missing, or the study's atlas
  is not AAL3 (the page's keys are AAL3 names): the button is hidden. A Manager `Q_INVOKABLE` returns the path (or
  empty); QML never builds it.
- **How Carto opens it, tested 2026-12-10 on the Mac:** `QDesktopServices::openUrl` on a `file://` link with
  `#sel=area:Precuneus-L&mode=focus` opened the default browser **without** the `#…` part (a test page reported an
  empty hash). A forwarding page works: Carto writes a small `open_atlas.html` in its temp folder holding
  `location.replace("<page file URL>#sel=…&mode=focus")` and opens that; the test page received the whole hash. So
  the forwarding page is used on every system, not only if Windows drops it. Still to test on Windows.
- In-app view later: Qt 6.12 WebView (WebView2 on Windows, system web view on the Mac), only when WebView2 is found
  (registry `pv` under `EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}`); otherwise the browser.
