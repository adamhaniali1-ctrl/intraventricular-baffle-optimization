# Implementation notes

## From image to candidate

1. The MRI worker estimates a contour around the ventricular septal defect. The earlier trained network and the proposed network in [finalrim](../research/finalrim/) are distinct. The proposed network has only undergone software checks.
2. A fixed wall supports different candidate patches. A boundary check rejects disconnected seams or inconsistent orientation. The [synthetic example](../example.py) exercises this geometry in isolation.
3. [BaffleGraph](../research/selector/s4/model.py) is the pressure surrogate. The research design uses it in place of CFD for every pressure evaluation. It estimates losses along both routes for each patch at the specified flow rate. CFD supplies training data and an independent reference for validation.
4. The planner uses the predicted pulmonary loss to check eligibility, then minimizes predicted aortic loss among the eligible patches. If none qualify, the case goes to review. No simulation is required for final selection.

## Which code runs where?

The [reference network](../research/selector/s4/model.py) uses one output head per passage. It needs fitted calibration coefficients and weights for meaningful predictions. [The software check](../check_models.py) tests the tensor operations with synthetic inputs. The public browser uses saved study geometry and a separate scoring rule described in the [planner guide](../planner/README.md).

The [earlier selection experiment](../research/selector/selector_final.py) studied a different question about search under a limited simulation budget. Its selector calls a [lattice Boltzmann solver](../research/generator/flow.cpp) for paired tests on a local chamber in nominal units. The [experimental interface](../frontend/search.html) reports those tests. That policy is separate from BaffleGraph's two pressure predictions.

## Working with the source

The [Surgical Baffle Planner](../planner/) is the current standalone application. The [earlier viewer](../viewer/) is retained for its synthetic volume and optional label import tests. The [Python server](../app.py) and [integration checks](../tests/) belong to the study-specific application. The server requires prepared cases, fitted profiles, wall charts, search settings and trained weights. The MRI and flow experiments also depend on local case directories. No trained weights, scan archives, case geometries, native binaries or bundled Python environments are included.

The Python experiment dependencies are listed in [requirements.txt](../requirements.txt). The Slicer bridge uses the Slicer Python environment, including VTK and MRML. The original bridge targets macOS. Build the local simulation kernel with a C++17 compiler from the repository root.

```sh
cd research/generator
sh compile.sh
```

Compilation produces a local `flow.so` and does not run a simulation. The original analyses depend on fixtures and precomputed inputs outside this repository.

## Sources and acknowledgments

The original research pipeline used [HVSMR-2.0, Pace et al.](https://doi.org/10.6084/m9.figshare.c.7074755.v2), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Python examples generate their inputs mathematically. The [separate release bundle](../planner/README.md) contains adaptations of four public studies. The source preserves the [Slicer](../frontend/SlicerLicense.txt) and [SlicerHeart](../SlicerHeart-LICENSE.txt) notices. The viewer uses [dicom-parser](https://github.com/cornerstonejs/dicomParser) under its MIT license.
