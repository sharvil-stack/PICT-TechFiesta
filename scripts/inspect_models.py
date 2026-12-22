"""Print type, features, shapes and library versions of every model in models/."""
from __future__ import annotations

import sys
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent.parent / "models"
for lib in ("scikit-learn", "joblib", "numpy", "pandas"):
    print(f"{lib}=={version(lib)}")
print("python", sys.version.split()[0])
for path in sorted(root.glob("*/*.joblib")):
    model, cols = joblib.load(path)  # trusted files only
    steps = [s[1].__class__.__name__ for s in getattr(model, "steps", [])]
    x = pd.DataFrame(np.zeros((1, len(cols))), columns=cols)
    out = model.predict_proba(x) if hasattr(model, "predict_proba") else model.predict(x)
    print(f"\n== {path.parent.name}: {type(model).__name__} {steps}")
    print(f"format=joblib (model, feature_list)  features={len(cols)}  output shape={out.shape} dtype={out.dtype}")
    print(cols)
