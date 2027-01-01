# Development experiments

These research scripts document how the imaging, geometry and design-selection methods evolved. For runnable examples with synthetic inputs, start with the [main guide](../README.md).

| Research question | Implementation |
| --- | --- |
| How do alternative MRI localization methods compare? | [Localization](localization/) includes training, split definitions, inference and the [synthetic input checks](localization/test_inputs.py). |
| How can alternative patches be compared in a 3D planning environment? | The [3D Slicer module](slicer/VSD-Planning/Module/VSDBafflePlanning.py) connects image review, geometry and export. |
| Can a transport score distinguish candidate designs with similar scores? | [Transport](transport/) contains the [scoring model](transport/score.py), search and simulation code. |
| How did earlier search policies perform under a fixed simulation budget? | [Selection](selection/) includes comparisons with prior policies and the [legacy selection algorithm](selection/selector_final.py). |

## Scope and provenance

The historical selection experiments paired predictions with additional simulations. In the current research design, BaffleGraph replaces CFD for both pressure predictions through final design selection. See the [implementation notes](../docs/implementation.md) for the distinction.

These directories preserve the local imports used in the research experiments. The localization directory combines the MRI locator investigation with supporting scripts from the architecture, selective-correction and MRI-only studies. The selection directory combines the final architecture with earlier experiments from stages 5–7. Where two snapshots used the same filename, the final architecture or latest investigation takes precedence. Some helpers overlap with those in the integrated application.

These are source records. Repeating the historical runs requires the corresponding study fixtures, intermediate files and weights. The [localization manifest](localization/orig_hashes.json) contains checksums for the public HVSMR-2.0 data. Review [data attribution and dependencies](../docs/implementation.md) before using the scripts. Keep outputs in a separate working copy because the experimental scripts can replace previous results.
