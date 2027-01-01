"""VSD Baffle Planning, Stage 5. A local scripted module for 3D Slicer 5.12."""

from pathlib import Path
import importlib.util
import logging, os, subprocess, tempfile, json
import qt
import slicer
from slicer.ScriptedLoadableModule import (
    ScriptedLoadableModule,
    ScriptedLoadableModuleWidget,
)


class VSDBafflePlanning(ScriptedLoadableModule):
    def __init__(self, parent):
        super().__init__(parent)
        parent.title = "VSD Baffle Planning"
        parent.categories = ["Cardiac"]
        parent.contributors = ["Adam Ali"]
        parent.dependencies = [
            "Volumes",
            "Models",
            "Cameras",
            "Segmentations",
            "VolumeRendering",
        ]
        parent.helpText = "Inspect MRI-only RimNet baseline proposals against ventricular label contact. Training cases. No expert reference rims. Explore geometry using the predicted or contact-based VSD center and scale. Research only."
        parent.acknowledgementText = "Pace et al., HVSMR-2.0 (2024), CC BY 4.0. Reoriented scans, derived surfaces and estimated contact contours."


class VSDBafflePlanningWidget(ScriptedLoadableModuleWidget):
    def setup(self):
        super().setup()
        resources = (
            Path(slicer.util.modulePath("VSDBafflePlanning")).parent / "Resources"
        )
        spec = importlib.util.spec_from_file_location(
            "VSDPlanningScene", str(resources / "Workspace.py")
        )
        self.base = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.base)
        self.scene = slicer.mrmlScene
        self.work = self.base.Workspace(self.scene, resources / "Cases")
        reviewSpec = importlib.util.spec_from_file_location(
            "VSDReview", str(resources / "RimReview.py")
        )
        reviewModule = importlib.util.module_from_spec(reviewSpec)
        reviewSpec.loader.exec_module(reviewModule)
        self.review = reviewModule.RimReview(self.work, self.base)
        bs = importlib.util.spec_from_file_location(
            "BaffleSearch", str(resources / "BaffleSearch.py")
        )
        self.search = importlib.util.module_from_spec(bs)
        bs.loader.exec_module(self.search)
        self.bv = self.search.BaffleView(self.work, self.base)

        def loadLocal(name):
            spec = importlib.util.spec_from_file_location(
                name, str(resources / (name + ".py"))
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        self.flow = loadLocal("FlowReview")
        self.exporter = loadLocal("PlanExport")
        self.mapView = self.flow.Map(self.bv, self.search.boundary, self.search.tube)
        self.analysis = None
        self.slot = "B"
        self.field = 0
        self.sweepTimer = qt.QTimer()
        self.sweepTimer.connect("timeout()", self.advanceFlow)
        self.keys = list(self.work.index)
        self.busy = False
        self.currentPage = 0
        self.layoutIndex = 2
        self.fitTimer = qt.QTimer()
        self.fitTimer.setSingleShot(True)
        self.fitTimer.connect("timeout()", self.afterLayout)
        self.patch = "A"
        self.focus = False
        self.last = 0
        self.entered = False
        self.root = qt.QWidget()
        self.root.setObjectName("vsdRoot")
        self.root.setStyleSheet("""
        QWidget#vsdRoot {background:#232a33; color:#edf3fa; border-radius:5px;}
        QWidget#vsdRoot QLabel, QWidget#vsdRoot QCheckBox {color:#edf3fa;background:transparent;font-size:13px;}
        QWidget#vsdRoot QPushButton, QWidget#vsdRoot QComboBox {background:#35414f; color:#edf4fb; border:1px solid #526071; border-radius:4px; min-height:24px; padding:1px 6px; font-size:13px;}
        QWidget#vsdRoot QPushButton:checked {background:#244c6b; border:1px solid #69adda; color:#f0f9ff;}
        QWidget#vsdRoot QPushButton:hover {background:#465c70;}
        QWidget#vsdRoot QPushButton:disabled {color:#8c9aa9;}
        QWidget#vsdRoot QComboBox QAbstractItemView {color:#e7edf6; background:#2d3742; selection-background-color:#245787;}
        QWidget#vsdRoot QCheckBox {spacing:7px; min-height:20px;}
        QWidget#vsdRoot QCheckBox::indicator {width:13px;height:13px;border:1px solid #8190a2;border-radius:3px;background:#242a33;}
        QWidget#vsdRoot QCheckBox::indicator:checked {background:#92d0fa;border:2px solid #304359;}
        QWidget#vsdRoot QSlider::groove:horizontal {height:4px;background:#47576b;}
        QWidget#vsdRoot QSlider::sub-page:horizontal {background:#8abce5;}
        QWidget#vsdRoot QSlider::handle:horizontal {width:14px;margin:-5px 0;background:#cfebff;border-radius:7px;}
        """)
        self.layout.addWidget(self.root)
        self.outer = qt.QVBoxLayout(self.root)
        self.outer.setContentsMargins(12, 12, 12, 12)
        self.outer.setSpacing(5)
        self.label(
            self.outer, "VSD Baffle Planning", "font-size:18px;font-weight:bold;"
        )
        self.label(
            self.outer,
            "HVSMR-2.0    /    STAGE 5    /    RESEARCH ONLY",
            "font-size:11px; color:#9dc5e9; font-weight:600;",
        )
        row = self.row(self.outer)
        self.combo = qt.QComboBox()
        for key in self.keys:
            self.combo.addItem("Case " + key + "   ·   Cardiac MRI")
        row.addWidget(self.combo, 1)
        for delta, arrow in [(-1, "‹"), (1, "›")]:
            step = self.button(
                row,
                arrow,
                lambda d=delta: self.combo.setCurrentIndex(
                    (self.combo.currentIndex + d) % len(self.keys)
                ),
            )
            step.setFixedWidth(28)
            step.setToolTip("Previous case" if delta < 0 else "Next case")
        self.loadButton = self.button(row, "Open", self.openCurrent)
        self.loadButton.setFixedWidth(56)
        self.status = self.label(
            self.outer, "Choose a study and click Open.", "color:#c8d4df;"
        )
        self.body = qt.QWidget()
        self.outer.addWidget(self.body)
        main = qt.QVBoxLayout(self.body)
        main.setContentsMargins(0, 2, 0, 0)
        main.setSpacing(6)
        row = self.row(main)
        self.layoutButtons = [
            self.button(row, title, lambda i=i: self.setLayout(i), True)
            for i, title in enumerate(["Linked", "Four-up", "3D"])
        ]
        self.mark(self.layoutButtons[self.layoutIndex], True)
        self.tabButtons = []
        self.rule(main)
        row = self.row(main)
        for i, title in enumerate(["Anatomy", "VSD", "Baffles", "Results"]):
            self.tabButtons.append(
                self.button(row, title, lambda i=i: self.page(i), True)
            )
        self.pages = []
        for i in range(4):
            pane = qt.QWidget()
            main.addWidget(pane)
            layout = qt.QVBoxLayout(pane)
            layout.setContentsMargins(0, 1, 0, 0)
            layout.setSpacing(7)
            self.pages.append((pane, layout))
        an, vs, ba, results = [x[1] for x in self.pages]
        self.mode = "Color"
        self.axis = None
        self.preset = "Oblique"
        self.flip = False
        self.viewButtons = {}
        row = self.row(an)
        for key, title in [
            ("Color", "Structures"),
            ("Ivory", "Ivory"),
            ("MRI", "MRI volume"),
        ]:
            self.viewButtons[key] = self.button(
                row, title, lambda k=key: self.renderAs(k), True
            )
        self.viewButtons["MRI"].setToolTip(
            "Render MRI signal within the selected blood pools"
        )
        self.hint = self.label(an, "", "color:#bfd1df;font-size:12px;")
        self.rule(an)
        self.label(an, "Section plane", "font-weight:bold;")
        row = self.row(an)
        self.planeButtons = {}
        for axis, title in [
            (None, "Off"),
            (2, "Axial"),
            (1, "Coronal"),
            (0, "Sagittal"),
        ]:
            self.planeButtons[axis] = self.button(
                row, title, lambda a=axis: self.plane(a), True
            )
        self.sectionTools = qt.QWidget()
        an.addWidget(self.sectionTools)
        tools = qt.QVBoxLayout(self.sectionTools)
        tools.setContentsMargins(0, 0, 0, 0)
        row = self.row(tools)
        self.depth = qt.QSlider(qt.Qt.Horizontal)
        self.depth.setRange(0, 200)
        self.depth.setValue(100)
        self.depth.connect("valueChanged(int)", self.movePlane)
        row.addWidget(self.depth, 1)
        self.depthText = self.label(row, "0 mm")
        self.depthText.setMinimumWidth(62)
        row = self.row(tools)
        self.flipButton = self.button(row, "Flip side", self.flipPlane, True)
        self.button(row, "At estimate", lambda: self.plane(self.axis))
        self.sectionTools.hide()
        self.rule(an)
        row = self.row(an)
        self.label(row, "Camera", "font-weight:bold;")
        self.angles = qt.QComboBox()
        for name in ["Oblique", "Front", "Back", "Right", "Left", "Top"]:
            self.angles.addItem(name)
        self.angles.connect("currentIndexChanged(int)", self.angle)
        row.addWidget(self.angles, 1)
        self.button(row, "Fit", lambda: self.frame(False))
        self.info = self.label(an, "", "color:#a9bed0;font-size:11px;")
        self.reviewModes = {}
        row = self.row(vs)
        for k in ("RimNet", "Contact", "Compare"):
            self.reviewModes[k] = self.button(
                row, k, lambda k=k: self.selectRim(k), True
            )
        self.reviewModes["RimNet"].setToolTip(
            "Trained VSD-RimNet baseline · Full MRI input only"
        )
        self.reviewModes["Contact"].setToolTip(
            "Largest contact between the left and right ventricular labels"
        )
        self.rimStats = []
        for color in ("#66edff", "#ff98de"):
            self.rimStats.append(
                self.label(
                    vs, "", "font-size:12px; font-weight:600; color:" + color + ";"
                )
            )
        self.label(
            vs,
            "Projected area   /   Perimeter   /   Max span",
            "font-size:11px; color:#b3c6da;",
        )
        self.reviewAngles = {}
        row = self.row(vs)
        for k, title in [
            ("Face", "Face on"),
            ("Reverse", "Reverse"),
            ("Edge", "Trace edge"),
        ]:
            self.reviewAngles[k] = self.button(
                row, title, lambda k=k: self.selectView(k), True
            )
        self.walk = qt.QWidget()
        vs.addWidget(self.walk)
        walk = qt.QVBoxLayout(self.walk)
        walk.setContentsMargins(0, 0, 0, 0)
        row = self.row(walk)
        self.button(row, "−", lambda: self.stepRim(-1)).setFixedWidth(28)
        self.sample = qt.QSlider(qt.Qt.Horizontal)
        self.sample.setRange(0, 63)
        self.sample.connect("valueChanged(int)", self.traceRim)
        row.addWidget(self.sample, 1)
        self.button(row, "+", lambda: self.stepRim(1)).setFixedWidth(28)
        self.sampleID = self.label(row, "01 / 64", "color:#ffd074;")
        self.sampleID.setMinimumWidth(53)
        self.label(
            walk,
            "Gold point · Green cuts across the rim. Yellow follows its edge.",
            "color:#d6e0eb; font-size:12px;",
        )
        row = self.row(vs)
        self.contextButton = self.button(row, "Hide heart", self.toggleContext)
        self.bandButton = self.button(row, "Shape range", self.toggleSpread, True)
        self.bandButton.setToolTip(
            "5th–95th percentile radial estimates with the plane and center fixed. Uncalibrated."
        )
        self.reliability = self.label(vs, "", "font-size:12px; color:#c6d3e0;")
        self.reviewNote = self.label(
            vs, "Training case · No expert rim trace", "color:#efbf86; font-size:12px;"
        )
        self.runButton = self.button(vs, "Run RimNet on full MRI", self.runRim)
        self.runMessage = self.label(vs, "", "color:#b4c8dd; font-size:12px;")
        self.job = None
        self.pollTimer = qt.QTimer()
        self.pollTimer.connect("timeout()", self.pollRim)
        self.reviewKey = None
        self.context = True
        self.previousOpacity = 100
        row = self.row(ba)
        self.label(row, "Start")
        self.anchor = qt.QComboBox()
        self.anchor.addItems(["RimNet", "Contact"])
        self.anchor.setToolTip(
            "Estimated VSD center and scale. The outlet uses the RV–aorta label contact."
        )
        row.addWidget(self.anchor, 1)
        self.anchor.connect("currentIndexChanged(int)", self.generateBaffles)
        self.button(row, "Generate", self.generateBaffles)
        row = self.row(ba)
        self.parts = {}
        for title in ("Joined", "Patch", "Support", "Passage"):
            self.parts[title] = self.button(
                row, title, lambda k=title: self.selectPart(k), True
            )
        self.parts["Support"].setToolTip(
            "Approximate boundary of the MRI right-ventricular blood pool. Tissue and suture sites are unverified."
        )
        self.parts["Passage"].setToolTip(
            "Single mesh with two open ends. The white line follows section midpoints."
        )
        self.label(
            ba,
            '<span style="color:#5ee4ff">VSD side</span> → <span style="color:#ff997f">Aortic side</span> · RV support estimated',
            "font-size:12px;",
        )
        row = self.row(ba)
        self.edges = self.button(row, "Seams", self.toggleSeams, True)
        self.isolate = self.button(row, "Isolate", self.isolatePatches, True)
        self.showBad = self.button(row, "Conflicts", self.conflicts, True)
        self.showBad.setToolTip(
            "Red marks samples outside RV. Orange marks nearby labels, long steps or possible seam deviations."
        )
        self.sectionBtn = self.button(row, "Section", self.inspectPatch, True)
        row = self.row(ba)
        self.family = qt.QComboBox()
        self.family.addItems(["All shapes", *self.search.FAMILIES])
        self.sortBy = qt.QComboBox()
        self.sortBy.addItems(list(self.search.SORTS))
        for cb in (self.family, self.sortBy):
            row.addWidget(cb, 1)
            cb.connect("currentIndexChanged(int)", self.changeFilter)
        row = self.row(ba)
        self.picker = qt.QComboBox()
        self.picker.setMaxVisibleItems(12)
        self.picker.connect("currentIndexChanged(int)", self.chooseB)
        row.addWidget(self.picker, 1)
        for delta, title in [(-1, "Prev"), (1, "Next")]:
            self.button(row, title, lambda d=delta: self.browseB(d)).setFixedWidth(49)
        row = self.row(ba)
        self.pin = self.button(row, "Pin B as A", self.pinB)
        self.button(row, "Find contrast", self.newContrast).setToolTip(
            "Choose a different surface from the top fifth by sampled mask fit, including ties."
        )
        row = self.row(ba)
        self.patchButtons = {}
        for k, title in [("A", "A"), ("B", "B"), ("AB", "Overlay"), ("", "Hide")]:
            self.patchButtons[k] = self.button(
                row, title, lambda k=k: self.setPatch(k), True
            )
        self.table = qt.QLabel()
        self.table.setStyleSheet("QLabel {color:#deebf5; font-size:12px;}")
        ba.addWidget(self.table)
        self.separation = self.label(ba, "", "color:#c2d9eb; font-size:12px;")
        self.sectionRow = qt.QWidget()
        ba.addWidget(self.sectionRow)
        sections = qt.QHBoxLayout(self.sectionRow)
        sections.setContentsMargins(0, 0, 0, 0)
        self.label(sections, "VSD")
        self.station = qt.QSlider(qt.Qt.Horizontal)
        self.station.setRange(0, self.search.STRIPS - 1)
        self.station.setValue(24)
        self.station.connect("valueChanged(int)", self.slideStation)
        sections.addWidget(self.station, 1)
        self.label(sections, "Aorta")
        self.sectionRow.hide()
        self.fitNote = self.label(ba, "", "color:#f5bd83; font-size:12px;")

        self.buildResults(results)
        self.baffleReturn = 100
        self.rule(main)
        row = self.row(main)
        self.cut = self.check(row, "RV cutaway", True)
        self.rim = self.check(row, "Contact rim", True)
        self.outline = self.check(main, "MRI contours", True)
        row = self.row(main)
        self.label(row, "Opacity")
        self.slider = qt.QSlider(qt.Qt.Horizontal)
        self.slider.setRange(5, 100)
        self.slider.setValue(100)
        row.addWidget(self.slider, 1)
        self.amount = self.label(row, "100%")
        self.slider.connect("valueChanged(int)", self.updateDisplay)
        self.rule(main)
        row = self.row(main)
        self.label(row, "Anatomy layers", "font-weight:bold;")
        row.addStretch(1)
        self.button(row, "All", lambda: self.setLayers(8))
        self.button(row, "LV + RV", lambda: self.setLayers(2))
        self.button(row, "Outflows", lambda: self.setLayers(4))
        self.toggles = []
        grid = qt.QGridLayout()
        grid.setHorizontalSpacing(7)
        grid.setVerticalSpacing(2)
        main.addLayout(grid)
        for j, title in enumerate(
            [
                "Left ventricle",
                "Right ventricle",
                "Left atrium",
                "Right atrium",
                "Aorta",
                "Pulm. artery",
                "SVC",
                "IVC",
            ]
        ):
            cb = self.check(None, title, True)
            cb.setToolTip(self.base.NAMES[j])
            cb.setStyleSheet(
                "QCheckBox::indicator:checked {background:"
                + self.base.COLORS[j]
                + ";border:1px solid #abbaca;}"
            )
            self.toggles.append(cb)
            grid.addWidget(cb, j // 2, j % 2)
        row = self.row(main)
        self.button(row, "Whole heart", lambda: self.frame(False))
        self.button(row, "Focus VSD", lambda: self.frame(True))
        self.body.hide()
        self.layout.addStretch(1)
        self.combo.connect("currentIndexChanged(int)", self.studyChanged)
        self.obs = [
            self.scene.AddObserver(ev, self.sceneReset)
            for ev in (self.scene.EndCloseEvent, self.scene.EndImportEvent)
        ]

    def label(self, layout, text, style=""):
        label = qt.QLabel(text)
        label.setWordWrap(True)
        if style:
            label.setStyleSheet("QLabel {" + style + "}")
        layout.addWidget(label)
        return label

    def rule(self, layout):
        line = qt.QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#445361;")
        layout.addWidget(line)

    def row(self, layout):
        h = qt.QHBoxLayout()
        h.setSpacing(5)
        layout.addLayout(h)
        return h

    def button(self, layout, name, fn, checkable=False):
        b = qt.QPushButton(name)
        b.setAutoDefault(False)
        if checkable:
            self.mark(b, False)
        b.connect("clicked()", lambda *args: fn())
        layout.addWidget(b, 1)
        return b

    def mark(self, button, selected):
        # Native push buttons also work with the macOS accessibility Press action.
        button.setStyleSheet(
            "QPushButton {background:#244c6b; border:1px solid #69adda; color:#f0f9ff; font-weight:600;}"
            if selected
            else ""
        )
        button.setAccessibleDescription("Selected" if selected else "Available")

    def check(self, layout, name, on):
        b = qt.QCheckBox(name)
        b.setChecked(on)
        b.connect("toggled(bool)", self.updateDisplay)
        if layout is not None:
            layout.addWidget(b)
        return b

    def cleanup(self):
        if hasattr(self, "sweepTimer"):
            self.sweepTimer.stop()
        if hasattr(self, "fitTimer"):
            self.fitTimer.stop()
        if getattr(self, "job", None):
            self.pollTimer.stop()
            proc, key, out, tmp = self.job
            if proc.poll() is None:
                proc.terminate()
            tmp.cleanup()
            self.job = None
        for tag in getattr(self, "obs", []):
            self.scene.RemoveObserver(tag)
        self.obs = []

    def sceneReset(self, *args):
        if self.busy:
            return
        self.reviewKey = None
        self.stopFlow()
        self.analysis = None
        self.review.nodes = {}
        self.bv.g = None
        self.work.nodes = {}
        self.work.key = None
        self.body.hide()
        self.status.setText("Select a case and click Open to start reviewing.")
        self.loadButton.setText("Open")

    def enter(self):
        self.entered = True
        if not hasattr(self, "work"):
            return
        if self.work.valid():
            if self.currentPage == 1 and self.reviewKey != self.work.key:
                self.page(1)
            if self.currentPage >= 2 and self.bv.g is None:
                self.page(self.currentPage)
            return
        if not any(
            not self.scene.GetNthNodeByClass(i, cls).GetHideFromEditors()
            for cls in (
                "vtkMRMLVolumeNode",
                "vtkMRMLModelNode",
                "vtkMRMLSegmentationNode",
                "vtkMRMLMarkupsNode",
            )
            for i in range(self.scene.GetNumberOfNodesByClass(cls))
        ):
            qt.QTimer.singleShot(0, self.firstOpen)

    def firstOpen(self):
        if self.entered and not self.work.valid() and not self.scene.IsClosing():
            self.openCurrent()

    def exit(self):
        self.stopFlow()
        self.entered = False
        self.fitTimer.stop()

    def studyChanged(self, *args):
        if not self.busy and self.work.key is not None:
            self.openCurrent()

    def openCurrent(self):
        if self.busy:
            return
        self.busy = True
        index = self.combo.currentIndex
        key = self.keys[index]
        self.status.setText("Opening MRI " + key + "…")
        self.root.setEnabled(False)
        slicer.app.pauseRender()
        try:
            info = self.work.activate(key)
            self.last = index
            self.busy = False
            self.setLayout(self.layoutIndex, False)
            self.busy = True
            self.loadButton.setText("Reset")
            self.body.show()
            self.status.setText("Study " + key + "    /    8 MRI reference surfaces")
            self.info.setText(
                " × ".join(map(str, info["shape"]))
                + " voxels\n"
                + " × ".join("%.2f" % x for x in info["spacing"])
                + " mm"
            )
            self.reviewKey = None
            self.context = True
            self.previousOpacity = 100
            self.bv.hide()
            self.bv.g = None
            self.baffleReturn = 100
            for cb in self.toggles + [self.outline, self.rim]:
                cb.setChecked(True)
            self.slider.setValue(100)
            self.patch = "A"
            self.axis = None
            self.flip = False
            self.depth.setValue(100)
            self.mode = "Color"
            self.preset = "Oblique"
            self.angles.setCurrentIndex(0)
            self.busy = False
            self.page(self.currentPage if hasattr(self, "didLoad") else 0)
            self.didLoad = True
        except Exception as e:
            logging.exception("Cannot open VSD study")
            self.combo.setCurrentIndex(self.last)
            self.status.setText("Study " + key + " could not open. " + str(e))
        finally:
            self.root.setEnabled(True)
            self.busy = False
            slicer.app.resumeRender()

    def setLayout(self, i, fit=True):
        self.layoutIndex = i
        opts = slicer.vtkMRMLLayoutNode
        layouts = (
            opts.SlicerLayoutConventionalWidescreenView,
            opts.SlicerLayoutFourUpView,
            opts.SlicerLayoutOneUp3DView,
        )
        slicer.app.layoutManager().setLayout(layouts[i])
        for j, btn in enumerate(self.layoutButtons):
            self.mark(btn, i == j)
        if fit:
            self.frame(self.focus)
        # Native view sizes are updated on the next layout pass.
        self.fitTimer.start(150)

    def afterLayout(self):
        if self.entered and not self.busy and self.work.valid():
            self.frame(self.focus)

    def page(self, index):
        self.stopFlow()
        oldPage = self.currentPage
        self.currentPage = index
        self.busy = True
        self.review.hide()
        self.bv.hide()
        self.bv.rendered = None
        if oldPage >= 2 and index < 2:
            self.slider.setValue(self.baffleReturn)
        if index == 1:
            if oldPage != 1:
                self.previousOpacity = self.slider.value
            if self.reviewKey != self.work.key or any(
                not n.GetScene() or not n.GetDisplayNode()
                for n in self.review.nodes.values()
            ):
                self.review.load()
                self.reviewKey = self.work.key
            if oldPage != 1 or self.slider.value == 100:
                self.slider.setValue(22)
        elif oldPage == 1:
            self.slider.setValue(self.previousOpacity)
        self.rim.setText("Contact rim")
        if index >= 2:
            try:
                self.prepareBaffles()
                if index == 3:
                    self.prepareResults()
                else:
                    self.bv.pos = self.station.value
                if oldPage < 2:
                    self.baffleReturn = self.slider.value
                if oldPage < 2 or self.slider.value == 100:
                    self.slider.setValue(19)
            except Exception as err:
                logging.exception("Could not generate designs")
                self.busy = False
                self.page(0)
                self.status.setText("Generation failed · " + str(err))
                return
        for j, (pane, _) in enumerate(self.pages):
            pane.setVisible(j == index)
            self.mark(self.tabButtons[j], j == index)
        self.cut.setChecked(index >= 2)
        self.rim.setChecked(index != 0)
        if index == 2 and not self.patch:
            self.patch = "A"
        self.busy = False
        self.syncTools()
        self.setPatch(self.patch)
        if index == 1:
            self.reviewLabels()
        self.frame(index in (1, 2, 3))

    def selectPart(self, part):
        self.bv.layer = part
        self.setPatch(self.patch or "B")

    def toggleSeams(self):
        self.bv.seamOn = not self.bv.seamOn
        self.baffleLabels()
        self.updateDisplay()

    def setPatch(self, mode):
        if mode == "AB" and self.bv.g and self.bv.g.a == self.bv.g.b:
            mode = "B"
        self.patch = mode
        if self.work.key and self.currentPage != 3:
            self.status.setText(
                "Study "
                + self.work.key
                + "    /    "
                + (
                    [
                        "MRI and 8 reference surfaces",
                        "VSD location estimated",
                        {
                            "A": "Baffle A",
                            "B": "Baffle B",
                            "AB": "Baffle overlay",
                            "": "Baffles hidden",
                        }[mode],
                    ][self.currentPage]
                )
            )
        for name, btn in self.patchButtons.items():
            self.mark(btn, mode == name)
        if self.currentPage == 2 and self.bv.g:
            self.baffleLabels()
        self.updateDisplay()

    def setLayers(self, n):
        self.busy = True
        for j, b in enumerate(self.toggles):
            b.setChecked(j in (0, 1, 4, 5) if n == 4 else j < n)
        self.busy = False
        self.updateDisplay()

    def updateDisplay(self, *args):
        if self.busy:
            return
        if not self.work.valid():
            self.status.setText("Study layers changed. Click Reset to restore them.")
            return
        self.amount.setText(str(self.slider.value) + "%")
        enabled = [k for k, b in zip(self.base.NAMES, self.toggles) if b.checked]
        self.shading()
        anatomy = self.currentPage == 0
        try:
            self.work.display(
                enabled,
                self.cut.checked and not anatomy,
                self.outline.checked,
                self.rim.checked
                and (
                    anatomy or (self.currentPage == 2 and self.bv.g.source == "Contact")
                ),
                self.patch if self.currentPage == 2 else "",
                self.slider.value / 100.0,
                self.mode if anatomy else "Color",
                self.axis if anatomy else None,
                self.depth.value / 200.0,
                self.flip,
            )
            if self.currentPage == 1:
                if not self.context:
                    for k in self.base.NAMES:
                        self.work.nodes[k].GetDisplayNode().SetVisibility(False)
                self.review.display()
            if self.currentPage == 2:
                self.bv.draw(self.patch, self.rim.checked)
            if self.currentPage == 3:
                self.drawFlow()
            if anatomy:
                self.status.setText(
                    "Study "
                    + self.work.key
                    + "    /    "
                    + str(len(enabled))
                    + " of 8 structures visible"
                )
        except Exception as error:
            logging.exception("Display update failed")
            if anatomy and self.mode == "MRI":
                self.renderAs("Color")
            self.status.setText("Display error · " + str(error))

    def frame(self, focus):
        if not self.work.valid():
            return
        self.focus = focus
        lm = slicer.app.layoutManager()
        self.work.locate(focus)
        if self.currentPage == 1 and focus:
            self.review.planes()
        if self.currentPage >= 2 and focus and self.bv.g:
            self.bv.planes()
        if self.currentPage == 0 and self.axis is not None:
            self.movePlane()
        if lm.threeDViewCount:
            v = lm.threeDWidget(0).threeDView()
            view = v.mrmlViewNode()
            camera = slicer.modules.cameras.logic().GetViewActiveCameraNode(view)
            if camera:
                self.work.aim(
                    view,
                    camera.GetCamera(),
                    focus,
                    v.width / max(1, v.height),
                    self.preset if self.currentPage == 0 else "Oblique",
                )
                if self.currentPage == 1 and focus:
                    self.review.aim(
                        view, camera.GetCamera(), v.width / max(1, v.height)
                    )
                if self.currentPage >= 2 and focus and self.bv.g:
                    self.bv.aim(view, camera.GetCamera(), v.width / max(1, v.height))
                camera.Modified()
                v.renderWindow().GetRenderers().GetFirstRenderer().ResetCameraClippingRange()

    def angle(self, *args):
        if self.busy:
            return
        self.preset = str(self.angles.currentText)
        self.frame(False)

    def renderAs(self, key):
        self.mode = key
        self.syncTools()
        self.updateDisplay()

    def syncTools(self):
        for k, b in self.viewButtons.items():
            self.mark(b, self.mode == k)
        for a, b in self.planeButtons.items():
            self.mark(b, self.axis == a)
        self.mark(self.flipButton, self.flip)
        self.sectionTools.setVisible(self.axis is not None)
        self.hint.setText(
            {
                "Color": "Eight blood pools reconstructed from MRI labels.",
                "Ivory": "Single material for inspecting surface shape.",
                "MRI": "MRI signal inside the selected blood pools.",
            }[self.mode]
        )
        self.cut.setVisible(self.currentPage >= 2)
        self.cut.setEnabled(self.currentPage >= 2)
        self.rim.setVisible(self.currentPage in (0, 2))

    def shading(self):
        lm = slicer.app.layoutManager()
        if lm.threeDViewCount:
            v = lm.threeDWidget(0).threeDView().mrmlViewNode()
            if hasattr(v, "SetShadowsVisibility"):
                active = (
                    self.currentPage == 0
                    and self.mode != "MRI"
                    and self.slider.value == 100
                )
                if v.GetShadowsVisibility() != active:
                    # MRML's projection refresh can change zoom when shading changes.
                    node = slicer.modules.cameras.logic().GetViewActiveCameraNode(v)
                    scale = node.GetCamera().GetParallelScale() if node else None
                    v.SetShadowsVisibility(active)
                    if active:
                        v.SetAmbientShadowsSizeScale(0.26)
                        v.SetAmbientShadowsIntensityScale(1.1)
                    if scale is not None:
                        node.GetCamera().SetParallelScale(scale)

    def plane(self, axis):
        self.axis = axis
        self.flip = False
        self.busy = True
        self.depth.setValue(100)
        self.busy = False
        self.syncTools()
        if axis is None:
            self.work.locate(self.focus)
        self.movePlane()

    def flipPlane(self):
        self.flip = not self.flip
        self.mark(self.flipButton, self.flip)
        self.movePlane()

    def movePlane(self, *args):
        if self.busy or not self.work.valid():
            return
        if self.axis is not None:
            level = self.work.sectionLevel(self.axis, self.depth.value / 200.0)
            self.depthText.setText("%.1f mm" % level)
            self.work.alignSlice(self.axis, level)
        self.updateDisplay()

    def reviewLabels(self):
        r = self.review
        for k, b in self.reviewModes.items():
            self.mark(b, k == r.style)
            b.setEnabled(k == "Contact" or r.available)
        for k, b in self.reviewAngles.items():
            self.mark(b, k == r.side)
        self.walk.setVisible(r.side == "Edge")
        self.bandButton.setEnabled(r.style != "Contact")
        self.mark(self.bandButton, r.spread and r.style != "Contact")
        self.contextButton.setText("Hide heart" if self.context else "Show heart")
        for name, lab in zip(("RimNet", "Contact"), self.rimStats):
            active = r.style in (name, "Compare")
            lab.setVisible(active)
            if active:
                lab.setText(
                    name
                    + "    %.1f mm²   /   %.1f mm   /   %.1f mm"
                    % tuple(r.metrics[name])
                )
        self.sample.blockSignals(True)
        self.sample.setRange(0, len(r.points) - 1)
        self.sample.setValue(r.index)
        self.sample.blockSignals(False)
        self.sampleID.setText("%02d / %02d" % (r.index + 1, len(r.points)))
        if not r.available:
            hint = "Model withheld a rim. Showing label contact only."
        elif r.style == "Contact":
            hint = "Pink · Ventricular label contact, also used in Baffles."
        else:
            shift = r.result["location_stress"]["max_movement_mm"]
            hint = "Max center shift under test     " + (
                "unavailable" if shift is None else "%.1f mm" % shift
            )
            if r.spread:
                hint += "\nShading shows uncalibrated shape variation at a fixed center and plane."
        self.reliability.setText(hint)
        if not self.job:
            self.runMessage.setText(
                "Recomputed in this session"
                if self.work.key in r.runs
                else "Saved MRI-only prediction · Trained baseline"
            )
        self.status.setText(
            "Study " + self.work.key + "    /    VSD review · Unverified"
        )

    def selectRim(self, mode):
        r = self.review
        if (
            self.busy
            or not self.work.valid()
            or (mode != "Contact" and not r.available)
        ):
            return
        if (mode == "Contact") != (r.style == "Contact"):
            r.index = 0
        r.style = mode
        r.updateFrame()
        self.reviewLabels()
        self.updateDisplay()
        self.frame(True)

    def selectView(self, side):
        if not self.work.valid():
            return
        self.review.side = side
        if side == "Edge":
            self.setLayout(1, False)
        self.selectRim(self.review.style)

    def stepRim(self, delta):
        self.sample.setValue((self.review.index + delta) % len(self.review.points))

    def traceRim(self, *args):
        if self.busy or self.currentPage != 1 or not self.work.valid():
            return
        r = self.review
        r.index = self.sample.value
        r.updateMarker()
        r.planes()
        self.sampleID.setText("%02d / %02d" % (r.index + 1, len(r.points)))

    def toggleContext(self):
        self.context = not self.context
        self.reviewLabels()
        self.updateDisplay()

    def toggleSpread(self):
        self.review.spread = not self.review.spread
        self.reviewLabels()
        self.updateDisplay()

    def runRim(self):
        if self.job or not self.work.valid():
            return
        key = self.work.key
        runner = self.review.root / "RimNet" / "run_case.py"
        executable = next(
            (
                str(p)
                for p in (
                    runner.parent / ".venv/bin/python3",
                    Path(
                        "/Library/Frameworks/Python.framework/Versions/3.13/bin/python3"
                    ),
                    Path("/opt/homebrew/bin/python3"),
                )
                if p.is_file()
            ),
            None,
        )
        if not executable:
            self.runMessage.setText(
                "Install the optional Python runner to recompute. Saved results remain available."
            )
            return
        tmp = tempfile.TemporaryDirectory(prefix="rimnet-")
        out = Path(tmp.name) / "result.json"
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("PYTHON", "DYLD_", "QT_", "SLICER_"))
        }
        try:
            with (out.parent / "diagnostics.txt").open("w") as log:
                proc = subprocess.Popen(
                    [executable, "-B", str(runner), key, str(out)],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    cwd=str(runner.parent),
                )
            self.job = (proc, key, out, tmp)
            self.runButton.setEnabled(False)
            self.runMessage.setText("Running full MRI " + key + " locally…")
            self.pollTimer.start(250)
        except Exception:
            tmp.cleanup()
            logging.exception("RimNet runner could not start")
            self.runMessage.setText("Runner unavailable. Previous result retained.")

    def pollRim(self):
        if not self.job:
            return
        proc, key, out, tmp = self.job
        if proc.poll() is None:
            return
        self.pollTimer.stop()
        self.job = None
        self.runButton.setEnabled(True)
        try:
            if proc.returncode != 0:
                raise RuntimeError((out.parent / "diagnostics.txt").read_text()[-1100:])
            result = json.loads(out.read_text())
            self.review.validate(key, result)
            self.review.runs[key] = result
            if key == self.work.key and self.work.valid():
                self.reviewKey = None
                self.bv.g = None
                if self.currentPage in (1, 2, 3) and self.entered:
                    self.page(self.currentPage)
            self.runMessage.setText(
                "Study "
                + key
                + " rerun complete · "
                + (
                    "Candidate"
                    if result["status"] == "candidate"
                    else "Review required"
                )
            )
        except Exception:
            logging.exception("RimNet inference failed")
            self.runMessage.setText(
                "Run failed for "
                + key
                + ". Previous result retained. Check the Slicer log."
            )
        finally:
            tmp.cleanup()

    def prepareBaffles(self):
        # Reuse the current prediction, including an explicit withheld result.
        key = self.work.key
        if self.reviewKey != key:
            self.review.load()
            self.reviewKey = key
        self.review.hide()
        default = (
            "RimNet"
            if self.review.available and self.review.style != "Contact"
            else "Contact"
        )
        if self.bv.g and self.bv.g.key == key and self.review.available:
            default = self.bv.g.source
        self.anchor.blockSignals(True)
        self.anchor.clear()
        if self.review.available:
            self.anchor.addItem("RimNet")
        self.anchor.addItem("Contact")
        self.anchor.setCurrentIndex(self.anchor.findText(default))
        self.anchor.blockSignals(False)
        if not self.bv.g or self.bv.g.key != key or self.bv.g.source != default:
            self.computeBaffles(default)
        self.bv.rendered = None

    def computeBaffles(self, source):
        self.analysis = None
        self.mapView.cache = None
        self.bv.load(
            source, self.review.loop if source == "RimNet" else self.review.contact
        )
        self.patch = "A"
        if self.work.key == "025" and 2 in self.bv.g.unique:
            self.bv.g.b = 2
            self.patch = "B"
        for cb in (self.sortBy, self.family):
            cb.blockSignals(True)
            cb.setCurrentIndex(0)
            cb.blockSignals(False)
        self.station.blockSignals(True)
        self.station.setValue(self.bv.pos)
        self.station.blockSignals(False)
        self.fillChoices(True)

    def generateBaffles(self, *args):
        if self.busy or self.currentPage != 2 or not self.work.valid():
            return
        try:
            self.computeBaffles(str(self.anchor.currentText))
            self.setPatch(self.patch)
            self.frame(True)
        except Exception as error:
            logging.exception("Baffle search failed")
            if self.bv.g:
                self.anchor.blockSignals(True)
                self.anchor.setCurrentIndex(self.anchor.findText(self.bv.g.source))
                self.anchor.blockSignals(False)
            self.status.setText("Generation failed · " + str(error))

    def fillChoices(self, keep=False):
        g = self.bv.g
        g.sorted = g.order(self.sortBy.currentIndex, self.family.currentIndex - 1, g.a)
        if not keep or g.b not in g.sorted:
            g.b = int(next((j for j in g.sorted if j != g.a), g.sorted[0]))
        self.picker.blockSignals(True)
        self.picker.clear()
        for rank, j in enumerate(g.sorted, 1):
            self.picker.addItem(
                "B  #%03d   %s    ·   %d/%d"
                % (j + 1, self.search.FAMILIES[g.family[j]], rank, len(g.sorted))
            )
        self.picker.setCurrentIndex(list(g.sorted).index(g.b))
        self.picker.blockSignals(False)

    def changeFilter(self, *args):
        if self.busy or self.bv.g is None:
            return
        self.fillChoices()
        self.setPatch("AB" if self.patch == "AB" else "B")

    def chooseB(self, i):
        if self.busy or self.bv.g is None or i < 0:
            return
        self.bv.g.b = int(self.bv.g.sorted[i])
        self.setPatch("AB" if self.patch == "AB" else "B")

    def browseB(self, delta):
        if self.bv.g is None:
            return
        self.picker.setCurrentIndex(
            (self.picker.currentIndex + delta) % len(self.bv.g.sorted)
        )

    def pinB(self):
        if self.bv.g is None:
            return
        g = self.bv.g
        g.a, g.b = g.b, g.a
        self.fillChoices(True)
        self.setPatch("AB")

    def newContrast(self):
        g = self.bv.g
        if g is None:
            return
        g.b = g.contrast(g.a)
        self.family.blockSignals(True)
        self.family.setCurrentIndex(0)
        self.family.blockSignals(False)
        self.fillChoices(True)
        self.setPatch("AB")

    def baffleLabels(self):
        g = self.bv.g
        self.status.setText(
            "Study "
            + g.key
            + "    /    "
            + str(len(g.unique))
            + " designs · Geometry only"
        )
        self.rim.setText("Source rim")
        for name, btn in self.parts.items():
            self.mark(btn, self.bv.layer == name)
        self.mark(self.edges, self.bv.seamOn)
        self.mark(self.isolate, self.bv.isolate)
        self.mark(self.showBad, self.bv.markBad)
        self.mark(self.sectionBtn, self.bv.station)
        self.sectionRow.setVisible(self.bv.station)
        self.pin.setEnabled(g.a != g.b)
        names = [
            "Path",
            "Patch area",
            "Min. section",
            "Outside RV",
            "Near labels",
            "Flagged steps",
            "Max. mid-gap",
            "End offsets",
        ]
        entries = [["A  #%03d" % (g.a + 1), "B  #%03d" % (g.b + 1)]]
        for key, spec in [
            (g.path, "%.1f mm"),
            (g.area, "%.0f mm²"),
            (g.lumenArea.min(1), "%.1f mm²"),
            (g.bad, "%d / " + str(g.count)),
            (g.ambiguous.sum((1, 2)), "%d / 98"),
            (g.jumpCount, "%d / 96"),
            (g.midError.max((1, 2)), "%.2f mm"),
        ]:
            entries.append([spec % key[j] for j in [g.a, g.b]])
        entries.append(["%.1f / %.1f mm" % tuple(g.offset[j]) for j in [g.a, g.b]])
        self.table.setToolTip(
            "Mid-gap is the largest sampled seam midpoint distance to the RV surface. Offsets measure section mean to estimated VSD and aortic centers. Neither end is fitted to a valve rim."
        )
        html = '<table width="100%" cellspacing="1" cellpadding="0">'
        for label, (a, b) in zip([""] + names, entries):
            html += (
                "<tr><td>"
                + label
                + '</td><td align="right" style="color:#ffd183">'
                + a
                + '</td><td align="right" style="color:#68f1d2">'
                + b
                + "</td></tr>"
            )
        self.table.setText(html + "</table>")
        distance = self.search.meanDistance(g.skin[g.a], g.skin[g.b])
        self.separation.setText("Mean surface separation    %.1f mm" % distance)
        self.fitNote.setText(
            "Mesh check passed · two open ends\nUnverified tissue and end fit · No 3D CFD"
        )
        self.fitNote.setToolTip(
            "All seam vertices are shared. Temporary test caps close the mesh. This checks connectivity only."
        )

    def isolatePatches(self):
        self.bv.isolate = not self.bv.isolate
        self.baffleLabels()
        self.updateDisplay()

    def conflicts(self):
        self.bv.markBad = not self.bv.markBad
        self.baffleLabels()
        self.updateDisplay()

    def inspectPatch(self):
        self.bv.station = not self.bv.station
        self.baffleLabels()
        self.updateDisplay()
        self.setLayout(1 if self.bv.station else 2, False)
        self.frame(True)

    def slideStation(self, *args):
        if self.currentPage != 2 or not self.work.valid() or self.bv.g is None:
            return
        self.bv.pos = self.station.value
        self.bv.drawStation(self.patch)
        self.bv.planes()

    def buildResults(self, box):
        row = self.row(box)
        self.flowSlots = {}
        self.fields = {}
        for k in "AB":
            self.flowSlots[k] = self.button(row, k, lambda k=k: self.pickSlot(k), True)
        for k, title in enumerate(["Speed", "Pressure"]):
            self.fields[k] = self.button(
                row, title, lambda k=k: self.pickField(k), True
            )
        row = self.row(box)
        self.label(row, "Inflow")
        self.inflow = qt.QSpinBox()
        self.inflow.setRange(2, 40)
        self.inflow.setValue(15)
        self.inflow.setSuffix(" mL/s")
        self.inflow.setToolTip(
            "Assumed steady flow through every cross-section. This value is illustrative."
        )
        self.inflow.connect("valueChanged(int)", self.rateChanged)
        row.addWidget(self.inflow)
        self.contextFlow = self.button(row, "Heart", self.toggleHeart, True)
        self.saveReport = self.button(row, "Export…", self.exportResults)
        self.saveReport.setToolTip(
            "Choose a folder for two PDFs, two CSVs, four STL surfaces and settings."
        )
        self.flowHeart = False
        row = self.row(box)
        self.label(row, "0")
        scale = qt.QLabel()
        scale.setFixedHeight(9)
        scale.setStyleSheet(
            "QLabel {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #1c52ba,stop:0.25 #14bdd9,stop:0.5 #85deA1,stop:0.75 #ffc945,stop:1 #f74d24);}"
        )
        row.addWidget(scale, 1)
        self.high = self.label(row, "")
        row = self.row(box)
        self.scan = self.button(row, "Scan", self.toggleScan)
        self.scan.setToolTip(
            "Sweep the 49 cross-sections. Playback speed is arbitrary."
        )
        self.scan.setFixedWidth(66)
        self.sliceIndex = qt.QSlider(qt.Qt.Horizontal)
        self.sliceIndex.setRange(0, 48)
        self.sliceIndex.setValue(24)
        row.addWidget(self.sliceIndex, 1)
        self.sliceIndex.connect("valueChanged(int)", self.flowSlice)
        self.neck = self.button(row, "Narrowest", self.minSection)
        self.localValues = self.label(box, "", "font-size:12px;color:#d7e5ee;")
        self.rule(box)
        row = self.row(box)
        self.by = qt.QComboBox()
        self.by.addItems(list(self.flow.RANKS))
        row.addWidget(self.by, 1)
        self.by.connect("currentIndexChanged(int)", self.sortFlow)
        self.onlyFront = self.button(row, "Frontier", self.frontToggle, True)
        self.onlyFront.setToolTip(
            "Show designs for which no eligible alternative lowers loss or volume without worsening the other."
        )
        self.clean = self.button(row, "Zero flags", self.cleanToggle, True)
        self.clean.setToolTip(
            "Require zero sampled points outside the RV mask. Other cautions remain separate."
        )
        row = self.row(box)
        self.label(row, "Volume")
        self.weight = qt.QSlider(qt.Qt.Horizontal)
        self.weight.setRange(0, 100)
        self.weight.setValue(50)
        self.weight.connect("valueChanged(int)", self.sortFlow)
        row.addWidget(self.weight, 1)
        self.lossWeight = self.label(row, "Loss 50%")
        row = self.row(box)
        self.ranked = qt.QComboBox()
        self.ranked.setMaxVisibleItems(12)
        self.ranked.connect("currentIndexChanged(int)", self.selectRank)
        row.addWidget(self.ranked, 1)
        self.first = self.button(row, "Use #1", self.useFirst)
        self.first.setToolTip(
            "Load the first design by the selected metric in slot B. This does not indicate clinical suitability."
        )
        self.rankingNote = self.label(box, "", "font-size:12px;color:#f7be88;")
        self.metrics = qt.QLabel()
        self.metrics.setStyleSheet("QLabel {font-size:12px;color:#e3eef7;}")
        box.addWidget(self.metrics)
        self.label(box, "Loss (mmHg) vs. volume (mL)", "font-weight:600;")
        self.trade = qt.QLabel()
        box.addWidget(self.trade)
        self.label(
            box,
            "Teal points show the trade-off frontier. A and B use the table colors. Smaller values are at the lower left.",
            "font-size:12px;color:#bdccdb;",
        )
        self.label(
            box,
            "Steady viscous estimate · 3.5 mPa·s · Outlet 0 mmHg. No pulsatility, bend losses or tissue motion. Unverified anatomy. No clinical recommendations.",
            "font-size:12px;color:#f7be88;",
        )
        self.exportNote = self.label(box, "", "font-size:12px;color:#c8d9e9;")
        self.exportNote.setTextFormat(qt.Qt.PlainText)

    def stopFlow(self):
        self.sweepTimer.stop()
        if hasattr(self, "scan"):
            self.scan.setText("Scan")

    def prepareResults(self):
        g = self.bv.g
        if self.analysis is None or self.analysis.g is not g:
            self.analysis = self.flow.Analysis(g, self.inflow.value)
            self.exportNote.setText("")
        self.slot = "A" if self.patch == "A" else "B"
        self.patch = self.slot
        self.bv.pos = self.sliceIndex.value
        self.refreshRank()

    def refreshRank(self):
        m = self.analysis
        g = m.g
        ids = m.rank(self.weight.value, self.by.currentIndex, m.strict, m.frontOnly)
        self.weight.setEnabled(m.mode == 0)
        self.lossWeight.setText("Loss %d%%" % m.weight if m.mode == 0 else "Off")
        self.mark(self.onlyFront, m.frontOnly)
        self.mark(self.clean, m.strict)
        self.ranked.blockSignals(True)
        self.ranked.clear()
        for rank, j in enumerate(ids, 1):
            self.ranked.addItem(
                "%d/%d    B #%03d   %s"
                % (rank, len(ids), j + 1, self.search.FAMILIES[g.family[j]])
            )
        if not len(ids):
            self.ranked.addItem("No matching designs")
        elif g.b not in m.place:
            self.ranked.insertItem(0, "B #%03d outside filter" % (g.b + 1))
        self.ranked.setCurrentIndex(m.place.get(g.b, 1) - 1)
        self.ranked.blockSignals(False)
        self.ranked.setEnabled(bool(len(ids)))
        self.first.setEnabled(bool(len(ids)))
        self.rankingNote.setText(
            (
                "%d of %d on frontier · A/B retained for inspection"
                % (m.front.sum(), len(m.eligible))
            )
            if len(ids)
            else "No zero-flag designs. A/B remain visible and unranked."
        )
        self.resultLabels()
        self.tradePlot()

    def resultLabels(self):
        m = self.analysis
        g = m.g
        self.status.setText(
            "Study %s   /   %s   /   Estimates only · No CFD" % (g.key, g.source)
        )
        for slot, j in (("A", g.a), ("B", g.b)):
            self.flowSlots[slot].setText("%s #%03d" % (slot, j + 1))
            self.mark(self.flowSlots[slot], self.slot == slot)
        for k, b in self.fields.items():
            self.mark(b, self.field == k)
        self.mark(self.contextFlow, self.flowHeart)
        rows = [
            ("Rank", lambda j: str(m.place.get(j, "—"))),
            ("Loss · mmHg", lambda j: "%.4f" % m.loss[j]),
            ("Peak mean · m/s", lambda j: "%.3f" % m.peak[j]),
            ("Volume · mL", lambda j: "%.3f" % m.ml[j]),
            ("Outside RV", lambda j: "%d / %d" % (g.bad[j], g.count)),
            ("Near labels", lambda j: "%d / 98" % g.ambiguous[j].sum()),
        ]
        table = '<table width="100%" cellspacing="1" cellpadding="0">'
        for label, a, b in [("", "A #%03d" % (g.a + 1), "B #%03d" % (g.b + 1))] + [
            (name, fn(g.a), fn(g.b)) for name, fn in rows
        ]:
            table += (
                "<tr><td>"
                + label
                + '</td><td align="right" style="color:#ffcc80">'
                + a
                + '</td><td align="right" style="color:#e6b0ff">'
                + b
                + "</td></tr>"
            )
        self.metrics.setText(table + "</table>")
        self.localText()

    def tradePlot(self):
        m = self.analysis
        g = m.g
        pix = qt.QPixmap(344, 144)
        pix.fill(qt.QColor("#18212b"))
        p = qt.QPainter(pix)
        try:
            ids = g.unique
            x = 47 + 276 * self.exporter.normalizeAll(m.ml, ids)
            y = 118 - 103 * self.exporter.normalizeAll(m.loss, ids)
            p.setPen(qt.QColor("#9ab4c4"))
            p.drawLine(44, 10, 44, 121)
            p.drawLine(44, 121, 330, 121)
            p.drawText(3, 18, "%.2f" % m.loss[ids].max())
            p.drawText(3, 118, "%.2f" % m.loss[ids].min())
            p.drawText(44, 138, "%.2f" % m.ml[ids].min())
            p.drawText(296, 138, "%.2f" % m.ml[ids].max())
            for group, c, d in [
                (ids, "#7591a3", 2),
                (ids[m.front[ids]], "#4bd1b9", 4),
                ([g.a], "#ffcc80", 7),
                ([g.b], "#e6b0ff", 7),
            ]:
                col = qt.QColor(c)
                for j in group:
                    p.fillRect(int(x[j]) - d // 2, int(y[j]) - d // 2, d, d, col)
        finally:
            p.end()
        self.trade.setPixmap(pix)

    def activeIndex(self):
        g = self.analysis.g
        return g.a if self.slot == "A" else g.b

    def localText(self):
        m = self.analysis
        i = self.sliceIndex.value
        j = self.activeIndex()
        self.localValues.setText(
            "%02d / 49    %.1f mm²    %.3f m/s    %.3f mmHg"
            % (i + 1, m.g.lumenArea[j, i], m.speed[j, i], m.pressure[j, i])
        )

    def drawFlow(self):
        self.bv.hide()
        if not self.flowHeart:
            for name in self.base.NAMES + ["cut"]:
                self.work.nodes[name].GetDisplayNode().SetVisibility3D(False)
        hi = self.mapView.draw(
            self.analysis, self.activeIndex(), self.field, self.sliceIndex.value
        )
        self.high.setText("%.3f %s" % (hi, ("m/s", "mmHg")[self.field]))

    def pickSlot(self, k):
        self.slot = k
        self.patch = k
        self.resultLabels()
        self.updateDisplay()

    def pickField(self, k):
        self.field = k
        self.resultLabels()
        self.updateDisplay()

    def toggleHeart(self):
        self.flowHeart = not self.flowHeart
        self.resultLabels()
        self.updateDisplay()

    def rateChanged(self, *args):
        if self.busy or self.currentPage != 3:
            return
        self.analysis.setRate(self.inflow.value)
        self.refreshRank()
        self.updateDisplay()

    def frontToggle(self):
        self.analysis.frontOnly = not self.analysis.frontOnly
        self.refreshRank()

    def cleanToggle(self):
        self.analysis.strict = not self.analysis.strict
        self.refreshRank()

    def sortFlow(self, *args):
        if not self.busy and self.currentPage == 3:
            self.refreshRank()

    def selectRank(self, i):
        if self.busy or i < 0 or self.currentPage != 3:
            return
        m = self.analysis
        rank = i - int(m.g.b not in m.place)
        if 0 <= rank < len(m.order):
            self.loadRank(rank)

    def useFirst(self):
        if len(self.analysis.order):
            self.loadRank(0)

    def loadRank(self, i):
        g = self.analysis.g
        g.b = int(self.analysis.order[i])
        self.slot = "B"
        self.patch = "B"
        self.family.blockSignals(True)
        self.family.setCurrentIndex(0)
        self.family.blockSignals(False)
        self.fillChoices(True)
        self.refreshRank()
        self.updateDisplay()

    def minSection(self):
        self.stopFlow()
        self.sliceIndex.setValue(
            int(self.analysis.g.lumenArea[self.activeIndex()].argmin())
        )

    def toggleScan(self):
        if self.sweepTimer.isActive():
            self.stopFlow()
        else:
            self.scan.setText("Pause")
            self.sweepTimer.start(110)

    def advanceFlow(self):
        if (
            self.currentPage != 3
            or not self.entered
            or not self.work.valid()
            or not self.analysis
        ):
            self.stopFlow()
            return
        self.sliceIndex.setValue((self.sliceIndex.value + 1) % 49)

    def flowSlice(self, *args):
        if self.busy or self.currentPage != 3 or not self.work.valid():
            return
        self.bv.pos = self.sliceIndex.value
        self.mapView.mark(self.analysis, self.activeIndex(), self.bv.pos)
        self.localText()
        if self.layoutIndex != 2:
            self.bv.planes()

    def exportResults(self):
        self.stopFlow()
        if not self.work.valid() or self.bv.g is not self.analysis.g:
            return
        folder = qt.QFileDialog.getExistingDirectory(
            slicer.util.mainWindow(), "Save review in a new subfolder"
        )
        if not folder:
            return
        try:
            path = self.exporter.export(
                str(folder), self.analysis, self.search, self.flow.RANKS
            )
            self.exportNote.setText(str(path))
            self.status.setText("Saved review · " + path.name)
            qt.QDesktopServices.openUrl(qt.QUrl.fromLocalFile(str(path)))
        except Exception as err:
            logging.exception("Review export failed")
            self.status.setText("Export failed · " + str(err))
