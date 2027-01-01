# Surgical Baffle Planner

## How to use the planner

1. [Download the planner](https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/Surgical-Baffle-Planner.html), open the file in desktop Chrome and choose **Study 000** at the top right.
2. Click **Focus on VSD**. The pink outline shows the opening in the heart.
3. Open **3D heart reconstruction** and click **Whole heart**. Drag to rotate and scroll to zoom.
4. Open **Candidate generation**. Select **#016**, click **Compare two designs**, then select **#125**. Click **Oblique** for a close-up.
5. Choose **A** or **B** and click **Narrowest** to find the tightest part of that tunnel.

**To save a design**, close the comparison, open **Candidate ranking**, select a design and click **Export 3D model**.

![The planner shows the narrowest section of design 016 alongside design 125.](../docs/planner/comparison.jpg)

**Try it yourself.** Design 016 narrows to 190.0 mm² at section 38 of 49. Design 125 narrows to 245.3 mm². Click **Scan** to move along the tunnel or **Inspect on MRI** to see it on the scan.

## How the viewer works

The planner works offline in desktop Chrome with WebGL 2 enabled. The GLB export includes translucent red anatomy and the tunnel. The 1 mm display thickness is illustrative.

The [research design](../README.md#algorithms) uses BaffleGraph to predict pressure losses in place of CFD. This offline viewer does not run a trained BaffleGraph model.

The 288 in-heart candidates in each study are saved geometry. The ranking combines the fraction of samples outside the right ventricular mask (50%), an estimated viscous loss term (25%) and volume (25%). Each term is scaled within that study. A score cannot be compared across studies. **Local model** displays a distinct chamber experiment with its own IDs and units.

## Import behavior

Choose one NIfTI-1 volume in millimeters or the slices of one supported uncompressed DICOM series. Exact matches to a bundled volume open its saved results. Matching checks the dimensions, spatial transform and voxel values. Renaming a scan has no effect. Other scans support slice review and 3D volume viewing. The browser does not run trained VSD inference or a fresh simulation on import.

Use only public or synthetic files. Never attach identifiable medical data to a repository issue.

## Build from source

Download [studies.json.gz](https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/studies.json.gz) into the repository root. Leave it compressed. Python 3.10 or newer is sufficient.

```sh
python3 planner/build.py studies.json.gz
node planner/test.cjs Surgical-Baffle-Planner.html
```

The first command checks the archive digest and builds one HTML file. The optional second command uses Node.js 22 to check the script, four MRI grids, saved masks and candidate measurements. The JavaScript files share one script scope and are joined in the order in [build.py](build.py).

| Source | Responsibility |
| --- | --- |
| [slices.js](slices.js) and [render.js](render.js) | Linked MRI planes, the VSD mask and 3D rendering |
| [routes.js](routes.js) and [sheet.js](sheet.js) | Design comparison, cross sections and the local chamber |
| [workspace.js](workspace.js) | Study loading, navigation and result selection |
| [import.js](import.js) and [export.js](export.js) | File parsing, study matching, meshes and downloads |

## Attribution

The study bundle contains adaptations of studies 000, 025, 034 and 035 from [HVSMR-2.0, Pace et al.](https://doi.org/10.6084/m9.figshare.c.7074755.v2), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Adaptations include intensity conversion, surface extraction and reformatted volumes. The VSD overlays, patch geometry, rankings and chamber outputs were added by this project. They are not expert VSD annotations from HVSMR. The bundled [DICOM parser](dicom-parser.js) and [font data](fonts.css) retain their respective MIT and SIL Open Font License notices.
