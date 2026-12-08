"""The figures of the final report, drawn by the code of notebooks/17_report_figures.ipynb.

The submission notebook (NBA_Kalshi_Analysis.ipynb) shows the same eight figures as the
report. Their code lives in notebook 17 and is not copied anywhere. This module reads that
notebook, runs its code cells in order in one namespace, and keeps each figure as the PNG
that the notebook's own `save` function writes (200 dpi, tight bounding box).

The files in results/report_figures/ are not touched: while the cells run, the notebook's
output folder `OUT` points to a temporary folder. The working directory, the import path and
the matplotlib settings are put back as they were.

    figures = report_figures.load()
    figures.show("fig1_calibration.png")     # in a notebook: the image and the cell's printout
    figures.values["top_share"]              # a number the notebook computed
"""
from __future__ import annotations

import contextlib
import io
import re
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib.pyplot as plt
import nbformat

REPO_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "17_report_figures.ipynb"
FIGURE_DIR = REPO_ROOT / "results" / "report_figures"

SAVE_CALL = re.compile(r'save\(fig, "([^"]+)"\)')
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def figure_name(source: str) -> str | None:
    """The file name a code cell saves its figure under, or None for a cell without a figure."""
    found = SAVE_CALL.search(source)
    return found.group(1) if found else None


def png_width(png: bytes) -> int:
    """Width in pixels, from the PNG header."""
    if png[:8] != PNG_SIGNATURE:
        raise ValueError("Not a PNG image")
    return int.from_bytes(png[16:20], "big")


@dataclass
class ReportFigures:
    """The figures of notebook 17 after one run of its cells."""
    images: dict[str, bytes] = field(default_factory=dict)      # file name -> PNG bytes
    printed: dict[str, str] = field(default_factory=dict)       # file name -> the cell's printout
    values: dict = field(default_factory=dict)                  # the notebook's variables

    @property
    def names(self) -> list[str]:
        return list(self.images)

    def matches_saved_file(self, name: str, figure_dir: Path = FIGURE_DIR) -> bool:
        """True when the figure has the same bytes as the committed file of the report."""
        path = figure_dir / name
        return path.exists() and path.read_bytes() == self.images[name]

    def show(self, name: str) -> None:
        """Display one figure at half its pixel width, then what its cell printed."""
        from IPython.display import Image, display

        png = self.images[name]
        display(Image(data=png, format="png", width=png_width(png) // 2))
        if self.printed[name]:
            print(self.printed[name])
        same = "the same bytes as" if self.matches_saved_file(name) else "NOT the same bytes as"
        print(f"{name}: {same} results/report_figures/{name}")


def load(notebook_path: Path = NOTEBOOK_PATH) -> ReportFigures:
    """Run the code cells of notebook 17 and return its figures, printouts and variables."""
    notebook_path = Path(notebook_path).resolve()
    sources = [cell.source for cell in nbformat.read(notebook_path, as_version=4).cells
               if cell.cell_type == "code"]
    out = ReportFigures()
    namespace: dict = {"__name__": "report_figures_notebook"}
    path_before = list(sys.path)
    try:
        # ignore_cleanup_errors: on Windows a virus scanner can still hold a new PNG for a
        # moment when the temporary folder is removed.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, \
                plt.rc_context(), contextlib.chdir(notebook_path.parent):
            for source in sources:
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    exec(compile(source, str(notebook_path), "exec"), namespace)
                if "OUT" in namespace and namespace["OUT"] != Path(tmp):
                    namespace["OUT"] = Path(tmp)     # set by the first cell; save() reads it
                name = figure_name(source)
                if name is not None:
                    out.images[name] = (Path(tmp) / name).read_bytes()
                    lines = [line for line in printed.getvalue().splitlines()
                             if not line.startswith("saved ")]
                    out.printed[name] = "\n".join(lines)
                plt.close("all")
    finally:
        sys.path[:] = path_before
    out.values = namespace
    return out
