set(MODULE_NAME VSDBafflePlanning)
set(MODULE_PYTHON_SCRIPTS ${MODULE_NAME}.py)
set(MODULE_PYTHON_RESOURCES
    Resources/Cases/000.npz
    Resources/Cases/025.npz
    Resources/Cases/034.npz
    Resources/Cases/035.npz
    Resources/Cases/index.json
    Resources/FullMRI/pat0_orig.nii.gz
    Resources/FullMRI/pat25_orig.nii.gz
    Resources/FullMRI/pat34_orig.nii.gz
    Resources/FullMRI/pat35_orig.nii.gz
    Resources/FullMRI/sources.json
    Resources/Icons/VSDBafflePlanning.svg
    Resources/Prediction/000.json
    Resources/Prediction/025.json
    Resources/Prediction/034.json
    Resources/Prediction/035.json
    Resources/RimNet/aligned.py
    Resources/RimNet/architecture.py
    Resources/RimNet/automatic.py
    Resources/RimNet/coarse.pt
    Resources/RimNet/controlled.py
    Resources/RimNet/engine.py
    Resources/RimNet/fine.pt
    Resources/RimNet/focus.py
    Resources/RimNet/infer.py
    Resources/RimNet/locator.py
    Resources/RimNet/model.py
    Resources/RimNet/mri.py
    Resources/RimNet/phantom.py
    Resources/RimNet/plane.py
    Resources/RimNet/requirements.txt
    Resources/RimNet/ring.py
    Resources/RimNet/robustness.py
    Resources/RimNet/run_case.py
    Resources/RimNet/runs/paired_12.pt
    Resources/RimNet/scan.py
    Resources/RimNet/selective.py
    Resources/RimNet/shape.py
    Resources/RimNet/train.py
    Resources/RimNet/trial.py
    Resources/RimNet/uncertainty.py
    Resources/RimNet/vote12.pt
    Resources/RimNet/votes.py
    Resources/FlowReview.py
    Resources/PlanExport.py
    Resources/Boundary.py
    Resources/BaffleSearch.py
    Resources/RimReview.py
    Resources/Workspace.py
)
slicerMacroBuildScriptedModule(
    NAME ${MODULE_NAME}
    SCRIPTS ${MODULE_PYTHON_SCRIPTS}
    RESOURCES ${MODULE_PYTHON_RESOURCES}
    WITH_GENERIC_TESTS
)
