# LucerumCarto Brain Atlas

An interactive 3D atlas of the brain, given to people with the Carto report. One self-contained page,
`brain_atlas.html`: it opens in any recent browser, offline, with nothing to install.

It shows Carto's ICBM152 template brain with the AAL areas, Carto's divisions and Carto's 22 networks:
guided tours, search that lights the brain, network lines, comparing two networks, cutting through the
brain, names on the brain, an exploded view and a presentation mode.

## Files

| Path | What it is |
|---|---|
| `brain_atlas.html` | The page people get. Everything is inside it: the anatomy, the texts, three.js, the Poppins font, the Carto logo. |
| `brain_atlas.payload.json` | The anatomy the page was built from, kept so the page can be rebuilt without rebuilding the anatomy. |
| `source/template.html` | The page's source: layout, styles and all the code. |
| `source/build.py`, `source/surfacenets.py` | Build the anatomy from Carto's ICBM152 data and write the page. |
| `source/vendor/` | three.js 0.170 and three-mesh-bvh 0.8.3, written into the page so it runs offline. |
| `source/assets/` | Carto's Poppins font and logo. |
| `source/data/ICBM152_AAL_area_classes.json` | Which areas are cortex, deep structures or cerebellum. |

`source/assets/` and `source/data/` are copies from LucerumCarto (`assets/fonts/Poppins`, `assets/logos`,
`resources/atlas/ICBM152_AAL_area_classes.json`). If Carto changes them, copy them here again.

## Rebuilding the page

Needs Python 3 with numpy, scipy, nibabel and fonttools.

After changing `source/template.html`, rewrite the page from the kept anatomy (a few seconds):

```bash
python3 source/build.py --page-only
```

Without `--page-only` the build makes the anatomy again from `~/Data/Lucerum/ICBM152` (slow) and rewrites
`brain_atlas.payload.json` too. The same source always gives the same page, byte for byte.

## The brain in Carto's report

Carto's Live HTML report draws the same folded brain, made by the same build. `--report` builds the anatomy
in full (slow) and writes only that brain, no page:

```bash
python3 source/build.py --report ../LucerumCarto/resources/report/brain/template_brain_v1.json
```

`--report` does nothing together with `--page-only`.

## Licences

The page includes three.js and three-mesh-bvh (MIT) and the Poppins font (SIL Open Font License); their
notices are in the page's source. Everything else is © 2026 Lucerum, Inc. All rights reserved.
