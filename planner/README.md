# Surgical Baffle Planner

[Download the offline planner](https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/Surgical-Baffle-Planner.html) and open the downloaded HTML in desktop Chrome with WebGL 2 enabled. No server or sign-in is required. The prepared study data travel with the file.

## Compare three designs in Study 000

1. Select **Study 000**. Under **MRI segmentation**, use **Focus on VSD** to see the opening face on. Under **3D heart reconstruction**, select **Whole heart** to place it in context.
2. Open **Candidate generation → In heart**. Search for `016` and select the result. Choose **Compare two designs**, select **B**, then search for and select `125`. Choose **Oblique** to see both patches from the same angle.
3. Select **A** and press **Narrowest**. The section counter should read **38 / 49** and the area **190.0 mm²**. Select **B** and press **Narrowest** again to locate its minimum of **245.3 mm²**. To compare a third design, replace B with `058`.
4. Use **Scan** to move along the tunnel. **Inspect on MRI** overlays the candidate on the image.
5. Close the comparison and open **Candidate ranking** to view scores. **Export 3D model** saves a GLB containing translucent red anatomy and individually named tunnel components. OBJ and STL exports are for geometric inspection. The 1 mm display thickness is an illustration.

![The planner shows the narrowest section of design 016 alongside design 125.](../docs/planner/comparison.jpg)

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
