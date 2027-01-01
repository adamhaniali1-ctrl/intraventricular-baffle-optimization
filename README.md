# Automated Design and Hemodynamic Optimization of Intraventricular Baffles for Congenital Heart Repair

## The surgical problem

A patch inside a child’s heart can open a path for blood to reach the body while narrowing the path to the lungs. How should a surgeon shape that patch, and where should the stitches go?

In some congenital heart defects, blood from the left ventricle must pass through an opening between the heart’s two lower chambers to reach the aorta. That opening is a **ventricular septal defect (VSD)**. A surgeon can sew a patch to the heart wall to form a tunnel called an **intraventricular baffle**. Blood bound for the lungs must still pass beside that tunnel.

![Cutaway of the same heart before and after repair. The gold patch connects the opening in the ventricular wall to the aorta.](docs/plates/anatomy.png)

*The rim of the VSD sets the entrance to the tunnel. The curve of the patch determines how much room remains on either side.*

A surgeon can sketch several alternatives, but moving the stitch line changes the shape of the entire tunnel. A computational fluid dynamics (CFD) simulation estimates the pressure drop along each passage. At the same flow rate, a smaller drop means less pressure is needed to move blood through. Running a simulation for every variation makes a large search expensive.

This project asks whether geometric optimization can lower pressure loss toward the aorta without increasing pressure loss toward the lungs, and whether a neural network can replace CFD throughout that search.

## Surgical Baffle Planner

<a name="how-to-use-the-planner"></a>

[Download the planner](https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/Surgical-Baffle-Planner.html), open the file in desktop Chrome and choose **Study 000** in the top right. Follow the four tabs from left to right to compare patch designs for the same heart.

### MRI segmentation

This page color codes the heart’s chambers and major blood vessels on the MRI so you can locate the opening between the lower chambers. Click **Focus on VSD** to see the opening outlined in pink from three angles. Select **Standard** to return to the full scan.

![Three MRI planes centered on the pink VSD mask beside a cutaway view of the heart.](docs/planner/vsd.jpg)

### 3D heart reconstruction

The 3D model shows how the opening lines up with the aorta and how much room the tunnel has between them. Click **Whole heart**, then drag to rotate and scroll to zoom. Look for the pink VSD outline and the orange aorta.

![Study 000 reconstructed in 3D with the VSD outlined in pink and the aorta shown in orange.](docs/planner/heart.jpg)

### Candidate generation

This page lets you compare patch shapes inside the same heart and see where each tunnel narrows. Select **#016**, click **Compare two designs**, then select **#125**. Choose **Oblique** for a close-up. Select **A** or **B** and click **Narrowest** to mark that tunnel’s tightest point.

![The planner compares design 016 in gold and 125 in green. The MRI panel shows section 38 of 49 for design 016, with an area of 190.0 mm².](docs/planner/comparison.jpg)

### Candidate ranking

This page ranks 288 saved designs by how well each tunnel fits inside the right ventricle, its volume and its estimated resistance to flow. Lower scores appear first. Click **Close comparison**, open **Candidate ranking** and select a design to inspect its measurements. Click **Export 3D model** to save the heart and tunnel.

![Candidate ranking with design 016 selected, the tunnel inside the heart, and the corresponding MRI section and measurements.](docs/planner/ranking.jpg)

![Study 000 with the VSD, baffle and aortic end labeled. Designs 016, 058 and 125 have minimum areas of 190.0, 227.4 and 245.3 square millimeters.](docs/plates/heart-and-patches.png)

*Each curve tracks the tunnel’s area from the VSD to the aorta across [49 cross sections](docs/sections.csv). The gold dot marks the narrowest point. Design 016 is 1.3 mm shorter than 125, yet its narrowest opening is about 23% smaller.*

## Algorithms

### VSD-RimNet locates the opening

A 3D convolutional network and a transformer identify up to three possible openings on cardiac MRI. Drawing on geological imaging, the model follows the wall on either side of each gap to estimate where the missing tissue would lie. It virtually closes the gap and tests whether that interrupts the connection between the ventricles more than closing nearby sites.

![Virtual closure, radial sampling of the opening and reconstruction of a closed three-dimensional rim.](docs/plates/rim.png)

Inspired by light-field imaging, the model compares five views of the same edge in each of 64 directions. It joins the resulting **64 points in three dimensions** to define the entrance for the baffle generator.

### The baffle generator designs the patch and its stitch line

The generator maps two routes through the same ventricular space. One carries blood through the VSD to the aorta. The other leads to the pulmonary artery. The algorithm progressively raises the cost of sharing grid cells. A minimum cut assigns each cell to one route, producing a boundary that becomes the patch. Its intersection with the heart wall defines the stitch line.

![The red and blue routes initially share cells. As overlap decreases, a black boundary forms between them.](docs/plates/partition.png)

At **15 cross sections**, the generator varies patch width, height and stitch position. A good fit at one section can create a sharp bend at the next. Dynamic programming finds a sequence that fits the wall and curves smoothly along the tunnel. The generator then unfolds the patch and checks for excessive stretch, inadequate clearance and contact with protected structures.

![A curved patch unfolds into a flat cutting pattern. Four numbered points identify matching locations along the edge.](docs/plates/pattern.png)

*Matching points on the curved surface and the flat pattern let the planner measure how much the material would have to stretch.*

### BaffleGraph replaces CFD during design evaluation

BaffleGraph is a graph neural network designed to predict **aortic and pulmonary pressure loss directly for every candidate**. It takes the flow rate and 18 shape measurements at each of 28 sections per route. Connections along each route capture changes in shape. Connections across the patch tell the model where widening one route could squeeze the other.

![Two rows of linked sections represent the aortic and pulmonary routes. The network groups neighboring sections and produces one pressure estimate per route.](docs/plates/graph.png)

The planner excludes designs whose predicted pulmonary loss exceeds the limit, then selects the remaining design with the lowest predicted aortic loss. If none qualify, it flags the case for review. **No CFD run is needed to compare designs or select the final patch.** CFD supplies training examples and an independent reference for validation.

## Results

*The validation study below is hypothetical. The [public software and reproducible experiment](#software-and-reproducibility) are documented separately.*

### Comparison with surgeon designs

The study compares one optimized patch with three surgeon designs for each of **100 hearts**. All four patches face the same three flow rates. Each heart contributes equally to the comparison, and all 300 surgeon designs remain outside training and selection.

![Mean changes from surgeon designs. Aortic pressure loss falls 23.8%, pulmonary loss falls 4.6%, minimum pulmonary area rises 12.7%, energy dissipation falls 19.4% and peak aortic speed falls 14.2%.](docs/plates/loss.png)

The optimized patch lowers aortic pressure loss relative to the surgeon average in **91 of 100 hearts**. Both routes improve in **82**. In **78**, aortic pressure loss is lower than with all three surgeon designs for that heart (95% Wilson interval, 68.9% to 85.0%).

### Reconstruction and pressure prediction

The imaging dataset contains 700 scans, one per patient. VSD-RimNet detects 73 of 75 defects in a test set of 105 scans, with one false positive. Its mean Dice score is **0.927**, where 1 indicates perfect overlap with an expert tracing. On the 62 openings that all five models detect, mean rim error falls from 1.62 mm with nnU-Net to 1.08 mm with VSD-RimNet.

![U-Net, 3D U-Net, UNETR, nnU-Net and VSD-RimNet compared on overlap across 75 defects and rim distance across 62 shared cases.](docs/plates/tracing.png)

BaffleGraph predicts both pressure losses in **0.50 seconds** per design and flow rate, compared with **173.5 seconds** for CFD on the same hardware. The comparison covers 1,500 held-out designs at three flow rates each. The test holds out complete designs from a pool of 10,000 patches, with all three flow rates kept together. The same 100 hearts contribute designs to the dataset.

| Pressure prediction against CFD | Aortic route | Pulmonary route |
| --- | ---: | ---: |
| Mean absolute error | 0.18 mmHg | 0.14 mmHg |
| Mean absolute percentage error | 3.50% | 3.98% |
| R² | 0.984 | 0.980 |

The mean absolute percentage error across both routes is **3.74%**. The **347-fold speedup** reduces sequential evaluation of 100 designs at three flow rates from 14.5 hours to 2.5 minutes, excluding training and setup.

### Blinded review and physical testing

Six congenital heart surgeons from three hospitals review the designs without knowing their source. Three reviewers assess each heart. They prefer the optimized patch in **222 of 300 decisions (74%)**, choose a surgeon design in 63 and reject all four in 15. At least two reviewers judge the optimized patch feasible in 96 of 100 hearts.

![Surgeon ratings out of five for anatomical fit, feasibility of implantation and access to the stitch line. The largest difference is in fit, 4.72 versus 4.48.](docs/plates/surgeons.png)

In the physical comparison, a pulsatile pump drives fluid through 20 printed hearts. The team changes the patch while keeping each heart and its sensors fixed. The pressure difference between the inlet and outlet measures the loss along each route.

![Pulsatile flow loop with a pump, a reservoir, a printed heart and pressure sensors on both sides of each passage.](docs/plates/loop.png)

![Pressure loss reductions for the same 20 hearts. Aortic reductions are 22.4% in CFD and 21.6% on the bench. Pulmonary reductions are 4.2% and 3.9%, respectively.](docs/plates/bench.png)

*For these 20 hearts, the measured reduction in aortic pressure loss is 0.8 percentage points below the CFD estimate. The 23.8% figure above covers all 100 hearts.*

## Data analysis

### What changes when the stitch line can move?

With a fixed stitch line, 70.6% of generated patches pass every fit check. Allowing the attachment points to move raises that share to 94.6%. Across 10,000 attempts per method, that gives the planner **2,400 additional usable patches**. The gap at the seam and the distortion caused by flattening also decrease.

![Fixed and optimized stitch lines compared. The mean seam gap falls from 1.46 to 0.78 mm and area distortion falls from 5.52% to 3.20%.](docs/plates/fit.png)

### Why model both passages together?

Removing the connections across the patch raises BaffleGraph’s prediction error against CFD from 3.74% to 5.10%. The shape of one passage helps predict pressure loss in the other.

Against pressure sensors in printed hearts, the full model’s error is 5.81%. The difference matters because reproducing CFD and predicting measured pressures are distinct tests.

![Mean absolute percentage error is 6.50% for conventional regression, 5.10% without links between routes, 4.46% without the initial pressure estimate and 3.74% for the complete model.](docs/plates/coupling.png)

### Does the prediction lead to the same choice?

In a separate comparison of 45 anatomy and flow combinations, BaffleGraph selects the same eligible patch as CFD in 41. Three more choices meet the pulmonary limit and fall within 2% of the best eligible aortic loss.

![In the 24-patch example, the blue region marks designs within the pulmonary limit of 0.40. Design 16 has the lowest aortic loss in that region.](docs/plates/choice.png)

*In this dimensionless example, design 01 has the lowest aortic loss but exceeds the pulmonary limit. Design 16 gives the lowest aortic loss among the 11 eligible patches.*

A small error near the pulmonary limit can change which designs qualify. In the 100-heart comparison, three selected patches exceed the pulmonary limit in independent CFD validation despite BaffleGraph predicting values within it. Testing on new anatomies should measure how often the model misses that limit.

## Conclusions and impact

Patch shape and stitch placement work together. Moving the seam changes both the curvature of the tunnel and the space beside it. Optimizing them together gives surgeons more ways to reduce resistance toward the body while preserving the passage to the lungs.

Replacing repeated CFD calculations with direct pressure predictions could make it practical to compare hundreds of alternatives during planning. Surgeons could inspect where each design narrows, choose between feasible options and use the same 3D view to explain the repair to families.

The clinical question is whether these choices prevent obstruction as children grow. Answering it requires independent patient data, tests of patch deformation and follow-up after surgery. Fewer repeat operations could reduce risk for children and costs for families and hospitals.

## Software and reproducibility

[Download the Surgical Baffle Planner](https://github.com/adamhaniali1-ctrl/intraventricular-baffle-optimization/releases/download/v1.0.0/Surgical-Baffle-Planner.html) and open the file in desktop Chrome. Follow the [illustrated walkthrough](#surgical-baffle-planner) to compare designs 016 and 125.

The browser includes four prepared MRI studies with 288 saved candidates each. It ranks these using geometry and a viscous loss estimate. The public release contains reference networks without trained clinical weights. It supports research and education only.

| Component | Source |
| --- | --- |
| VSD-RimNet | [Network](research/finalrim/network.py) · [Training objectives](research/finalrim/objectives.py) · [MRI input checks](research/finalrim/check_volume.py) |
| Baffle generator | [Graph partition](research/generator/base/unmix.py) · [Dynamic programming](research/generator/base/project.py) · [Surface](research/generator/base/surface.py) · [Flattening](research/generator/base/flatten.py) |
| BaffleGraph | [Geometry encoder](research/selector/s4/geometry.py) · [Graph network](research/selector/s4/model.py) · [Training](research/selector/s4/train.py) |
| Surgical Baffle Planner | [Build instructions](planner/README.md#build-from-source) · [Implementation notes](docs/implementation.md) · [Earlier experiments](experiments/README.md) |

<details>
<summary><strong>Reproduce the geometry experiment</strong></summary>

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

</details>

<details>
<summary><strong>Inspect the mesh and test both network architectures</strong></summary>

Run `python example.py` to generate the figure below. The two surfaces share all 152 seam vertices. Only the height of the patch changes.

![Two synthetic surfaces share a seam while their interior heights differ.](docs/geometry.png)

```sh
python -m pip install -r requirements.txt
python check_models.py
python phantom.py
python research/finalrim/check_volume.py data/phantom.nii
```

The model check runs a synthetic volume through VSD-RimNet and two synthetic patches through BaffleGraph. It checks finite outputs and verifies that BaffleGraph rejects uncalibrated inference. The reference architectures contain **13,557,366** and **3,990** trainable parameters respectively.

</details>

### Attribution

The Study 000 rendering and prepared volumes adapt [HVSMR-2.0 by Pace et al.](https://doi.org/10.6084/m9.figshare.c.7074755.v2) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The VSD masks, baffle designs and rankings are project additions. See [data provenance](planner/README.md#attribution) and [software citation](CITATION.cff).
