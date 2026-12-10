# Lucerum Brain Atlas

An interactive 3D atlas of the brain, given to people with the Carto report. One self-contained page,
`brain_atlas.html`: it opens in any recent browser, offline, with nothing to install.

It shows Carto's ICBM152 template brain with the AAL areas, Carto's divisions and Carto's 22 networks:
guided tours, search that lights the brain, network lines, comparing two networks, cutting through the
brain, names on the brain, an exploded view and a presentation mode.

## Files

| File | What it is |
|---|---|
| `brain_atlas.html` | The page people get. Everything is inside it: the anatomy, the texts, three.js, the Poppins font, the Carto logo. |
| `brain_atlas.payload.json` | The anatomy the page was built from. Kept so the page can be rebuilt without rebuilding the anatomy. |

## Rebuilding the page

The page's source lives in LucerumCarto, in `prototypes/brain_explorer_web/` (`template.html`, `build.py`),
because the same build also writes the brain that Carto's own reports use.

After changing `template.html`, rewrite the page from the kept anatomy:

```bash
python3 ../LucerumCarto/prototypes/brain_explorer_web/build.py --page-only --out brain_atlas.html
```

Without `--page-only` the build makes the anatomy again from `~/Data/Lucerum/ICBM152` (slow) and rewrites
`brain_atlas.payload.json` too.

## Licences

The page includes three.js and three-mesh-bvh (MIT) and the Poppins font (SIL Open Font License); their
notices are in the page's source. Everything else is © Lucerum Inc.
