# The focus view (2026-12-10)

**Page side BUILT 2026-12-10** (screenshots `docs/mockups/focus_view_area_built.png`, `focus_view_network_built.png`).
Carto side BUILT 2026-12-10 (see "Carto side"); on-screen check pending.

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
  opens a copy of the page that sets it itself.

## Carto side (built 2026-12-10)

- Card button "Open in Brain Atlas" (atlas icon) beside Copy in `qml/Components/LKarInfoCardBody.qml`, on area and
  network cards: the Parcelation dialog, the network selection dialog and the Dashboard's area and network lists. An
  area opens by its AAL3 name (`roiName`, e.g. `Precentral-L`), a network by its networks.json `uniqueId` (the card's
  `assemblyUnitId`, e.g. `SalNAI`; three networks' abbreviations differ from their ids).
- Dock row "Brain Atlas" above Carto Assistant (`qml/Docks/LKarAppDock.qml`), in the dock tour's third step; it opens
  the atlas with nothing chosen. Shown only with a company, as the Assistant, and only when the page is there.
- **Where the page ships (owner, 2026-12-10): in Carto's data folder, not in the program or in Carto's git:**
  `Lucerum/ICBM152/BrainAtlas/brain_atlas.html`, beside that template's atlases. Windows: the `Lucerum` folder next
  to `LucerumCarto.exe`; Mac: `LucerumCarto.app/Contents/Resources/Lucerum/` (filled from `~/Data/Lucerum` when the
  installer is made); dev: `~/Data/Lucerum` (`lkaranalysisproject.cpp:81-110`). `source/build.py` writes that copy
  itself whenever `<data>/ICBM152` exists. Placed 2026-12-10 in `~/Data/Lucerum` and the dev Release bundle.
- **How Carto finds it (as built):** `atlasdata::AtlasTables` (told the data root once in main.cpp) knows each
  template's AAL3 ↔ Brodmann table; the page is `<Lucerum>/<table's template>/BrainAtlas/brain_atlas.html`, and the
  table must keep its atlases in that template's folder (checked when it loads). The study configurations were not
  used: they are read when a study opens, and the dock row has no study. A card gets the page only when its atlas is
  the table's AAL3 atlas (the page's area keys); a Brodmann study's cards have no button. Managers return the path
  (`brainAtlasPage()`), QML never builds it; the `BrainAtlasStore` (Flux) writes the page's copy and opens it.
- **How Carto opens it, tested 2026-12-10 on the Mac (Safari, the default browser):**
  - `QDesktopServices::openUrl` on a `file://` link with `#sel=…` opens the page **without** the `#…` part.
  - A forwarding page (location.replace to the page with `#…`) fails in Safari: "Ignoring request to load this main
    resource because it is outside the sandbox". Safari only lets a local page open the file it was handed (an
    earlier passing test was spoiled: Safari had opened that test file before). The dock row, a direct open, works.
  - What works and is built: Carto writes a copy of the page to the temp folder
    (`lucerum_brain_atlas_open.html`) whose first `<head>` script sets `#sel=…&mode=focus` with
    `history.replaceState` before the page reads it (`atlasdata::pageOpeningOn`), and opens that copy. Checked in
    Safari on a never-opened file: the focus view on Precentral gyrus.
  - Still to test on Windows (BX-106).
- **Owner, 2026-12-10: the browser stays for 1.3.0.0; the in-app view comes with the move to Qt 6.12 in the next
  version** (Qt WebView's WebView2 backend arrived in Qt 6.10; Carto is on 6.9.3).
- In-app view later: Qt 6.12 WebView (WebView2 on Windows, system web view on the Mac), only when WebView2 is found
  (registry `pv` under `EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}`); otherwise the browser.
