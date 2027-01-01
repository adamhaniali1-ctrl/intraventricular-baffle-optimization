![Intraventricular Baffle Optimization. A reconstructed heart with a gold patch connecting the ventricular septal defect to the aorta.](docs/cover.png)

<p align="center">
  <a href="https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/Surgical-Baffle-Planner.html"><strong>Download the 3D planner</strong></a> &nbsp; · &nbsp;
  <a href="planner/README.md">Walk through a case</a> &nbsp; · &nbsp;
  <a href="#algorithms">Algorithms</a> &nbsp; · &nbsp;
  <a href="#reproduce-the-geometry-experiment">Reproduce the experiment</a> &nbsp; · &nbsp;
  <a href="#validation-scenario">Validation</a>
</p>

# Automated Design and Hemodynamic Optimization of Intraventricular Baffles for Congenital Heart Repair

**How much room can a surgeon give one blood flow pathway before the other becomes too narrow?**

In some congenital heart defects, blood must pass through a ventricular septal defect (VSD), an opening between the heart’s lower chambers, to reach the aorta. A surgeon can sew a patch inside the heart to form a tunnel called an **intraventricular baffle**. Widening that tunnel can leave less room for blood to reach the lungs.

This project treats the shape of the patch and the position of its stitches as a single design problem. The aim is to reduce pressure loss on the route to the aorta while preserving the pulmonary passage. The [Surgical Baffle Planner](planner/) lets you inspect the anatomy, compare alternative tunnels and see exactly where a design narrows.

## One heart, three designs

![Study 000. Designs 016, 058 and 125 have path lengths of 32.5, 34.5 and 33.9 mm. Their narrowest sampled areas are 190.0, 227.4 and 245.3 square millimeters.](docs/profiles.png)

*Study 000 · Each blue curve tracks tunnel area from the VSD to the aorta at 49 sections on a common scale. Gold marks the minimum. [View the measurements](docs/sections.csv).*

**The shortest tunnel had the smallest opening.** Candidate 016 was 1.3 mm shorter than 125, yet its narrowest section was about 23% smaller. The tightest point also moved from section 38 to the outlet. To judge the tradeoff, the next question is how much space each design leaves outside the tunnel.

**Try it in Chrome.** Download the [standalone HTML](https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/Surgical-Baffle-Planner.html), open it locally and select **Study 000 → Candidate generation → Compare two designs**. Choose **016** and **125**, then use **Narrowest** in each view. The file includes four prepared MRI studies and 288 in-heart candidates per study. No installation is required.

## Algorithms

### VSD-RimNet · Where can the patch begin?

A 3D convolutional encoder and transformer locate candidate openings. The network estimates how the septum would continue across a suspected gap, then tests whether virtually closing it interrupts a connection between the ventricles. Around each candidate it samples 64 directions, fits a local plane and refines the boundary using five offset views. The result is a closed contour in three dimensions.

[Network architecture](research/finalrim/network.py) · [Training objectives](research/finalrim/objectives.py) · [MRI input checks](research/finalrim/check_volume.py)

### Baffle generator · Where should the stitches go?

Two routes compete for space in a 3D grid. The algorithm progressively penalizes overlap and uses a minimum cut to separate them. It then considers different widths, heights and attachment points at **15 cross sections**. Dynamic programming finds a sequence of compatible profiles so that neighboring sections meet smoothly.

The generator lifts the patch from the heart wall, checks its seam and unfolds it into a flat pattern. A design that fits in three dimensions can still fail if flattening it stretches the material or distorts the edge.

[Graph partition](research/generator/base/unmix.py) · [Dynamic programming](research/generator/base/project.py) · [Mesh construction](research/generator/base/surface.py) · [Flattening](research/generator/base/flatten.py)

### BaffleGraph · Which designs deserve a flow simulation?

The graph represents each passage with 28 sections and 18 features per section. Neighboring sections share information along each route. A second set of connections links sections that compete for the same space. Separate output heads estimate each route’s log pressure loss relative to a calibrated baseline. The selection algorithm uses paired simulations to refine the shortlist.

[Geometry encoder](research/selector/s4/geometry.py) · [Graph network](research/selector/s4/model.py) · [Selection policy](research/selector/selector_final.py) · [C++ flow solver](research/generator/flow.cpp)

## Reproduce the geometry experiment

The example runs the graph cut, profile search, surface construction and flattening checks on a mathematically defined curved wall. It requires no patient files or trained weights. Use Python 3.13 from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-demo.txt
python -m unittest -v test_geometry
python run_geometry.py bowl
```

| Geometry experiment | Observed in the reference run |
| --- | ---: |
| Starting graph partitions | 16 |
| Distinct patch designs | 137 |
| Passed all geometry checks | **120** |
| Failed local distortion, overall stretch or seam checks | 10 / 4 / 3 |

These checks measure geometric consistency on the synthetic wall. They do not establish surgical feasibility.

<details>
<summary><strong>Inspect the mesh, run both neural networks or rebuild the planner</strong></summary>

Run `python example.py` to generate the figure below. The two surfaces share all 152 seam vertices. Only the height of the patch changes.

![Two synthetic surfaces share a seam while their interior heights differ.](docs/geometry.png)

```sh
python -m pip install -r requirements.txt
python check_models.py
python phantom.py
python research/finalrim/check_volume.py data/phantom.nii
```

The model check runs a synthetic volume through VSD-RimNet and two synthetic patches through BaffleGraph. It checks finite outputs and verifies that BaffleGraph rejects uncalibrated inference. The reference architectures contain **13,557,366** and **3,990** trainable parameters respectively.

[Build the browser application](planner/README.md#build-from-source) · [Research dependencies](docs/implementation.md) · [Earlier experiments](experiments/README.md)

</details>

## Research scope and attribution

The browser replays prepared results for matching studies. Other imported volumes support MRI and 3D review. The in-heart ranking uses geometry and a viscous loss estimate. The neural network checks use random weights. No trained clinical model is distributed. This software is for research and education only.

The illustrations and prepared volumes adapt [HVSMR-2.0 by Pace et al.](https://doi.org/10.6084/m9.figshare.c.7074755.v2) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The VSD masks, baffle designs and rankings are project additions. See [data provenance](planner/README.md#attribution) and [software citation](CITATION.cff).

## Validation scenario

The following example illustrates a completed validation study. Its figures are hypothetical and separate from the measured geometry experiment above.

| Evaluation | Illustrative outcome |
| --- | --- |
| VSD boundaries | Across 75 defects, VSD-RimNet achieved a mean Dice overlap of **0.927** with expert tracings. |
| Pressure prediction | On 1,500 held-out geometries, BaffleGraph predicted pressure loss **347× faster** than computational fluid dynamics, with **3.74%** mean absolute percentage error. |
| Matched designs | Across 100 hearts, optimized patches reduced simulated aortic pressure loss by **23.8%** and pulmonary pressure loss by **4.6%** relative to 300 surgeon designs. |
| Blinded review | Six surgeons from three hospitals selected the optimized design in **222 of 300 reviews**. |
| Pulsatile flow | Across 20 printed hearts, aortic pressure loss fell **21.6%**, compared with **22.4%** in matched simulations. |

<sub>hypothetical</sub>
