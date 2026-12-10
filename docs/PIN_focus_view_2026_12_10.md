# Pinned: the focus view (2026-12-10)

Not built. The owner asked to pin it and fix the list of smaller problems first.

## What it is

The view Carto's "Open in Brain Atlas" card button opens: presentation mode on one area or one network, with a few
actions, so the clinician sees the brain large (to look, or to explain it to the subject) without the side panel.

- Link: `brain_atlas.html#sel=area:Precuneus-L&view=focus` or `#sel=net:DMN&view=focus`.
- The dock's "Brain Atlas" row in Carto opens the normal atlas, not this view.

## As mocked

- Mockups, made on the real page with the new parts outlined in blue:
  `docs/mockups/focus_view_area_mockup.png`, `docs/mockups/focus_view_network_mockup.png`.
- Top-left pill: "Explore the full atlas →" in place of "Leave presentation · P"; it opens the normal atlas on the
  same area or network.
- Under the caption, an area: "Other side →", "Zoom in", and "Show alone" when the area is not already shown alone.
- Under the caption, a network: "▶ Take the tour".
- No toolbar, no side panel.

## Known before building

- The network caption runs to seven lines and covers the front of the brain: cut it to two sentences, as areas get.
- Browsers refuse full screen without a click on the page, so a link opens the view in the window, not full screen
  (setPresent already swallows the refusal).
- The `#sel=…` part of a `file://` link may be dropped by Windows when Carto hands the file to the browser: test on
  Windows; if it is dropped, Carto opens a small helper page that forwards to the atlas.

## Carto side (also not built)

- Card button: an icon button beside Copy in `qml/Components/LKarInfoCardBody.qml:73` (area and network cards);
  pass the atlas key (`roiName`, e.g. `Precuneus-L`), not the visible name.
- Dock row "Brain Atlas" above Carto Assistant in `qml/Docks/LKarAppDock.qml` (~:719); add it to the dock tour
  rows (`LKarAppDock.qml:1119-1121`).
- Ship `brain_atlas.html` as a plain file (Mac `Contents/Resources/atlas/`, Windows `atlas/` next to the exe), the
  way `licences/` is copied (`CMakeLists.txt:2888-2899`, Release only; hide the button when the file is missing).
- In-app view later: Qt 6.12 WebView (WebView2 on Windows, system web view on the Mac), only when WebView2 is found
  (registry `pv` under `EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}`); otherwise the browser.
