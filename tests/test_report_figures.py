"""src/report_figures.py: the figures of notebook 17, run from another folder, with no file
written and nothing left changed."""
import os
import sys

import matplotlib

matplotlib.use("Agg")     # no window system is needed to draw to a file

import nbformat  # noqa: E402
import pytest  # noqa: E402
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook  # noqa: E402

import report_figures  # noqa: E402

SETUP = """
from pathlib import Path
import matplotlib.pyplot as plt
OUT = Path("figures_out")
plt.rcParams.update({"font.size": 3})
import sys
sys.path.insert(0, "../somewhere")

def save(fig, name):
    fig.savefig(OUT / name, dpi=50)
    print("saved", name)
"""
FIGURE = """
fig, ax = plt.subplots(figsize=(2, 1))
ax.plot([0, 1], [0, 1])
answer = 42
save(fig, "tiny.png")
print("answer:", answer)
"""


@pytest.fixture
def notebook(tmp_path):
    folder = tmp_path / "notebooks"
    folder.mkdir()
    path = folder / "figures.ipynb"
    nbformat.write(new_notebook(cells=[new_markdown_cell("# test"), new_code_cell(SETUP),
                                       new_code_cell(FIGURE), new_code_cell("print(1)")]), path)
    return path


def test_figure_name_reads_the_save_call():
    assert report_figures.figure_name('save(fig, "fig1_calibration.png")') == "fig1_calibration.png"
    assert report_figures.figure_name("print(1)") is None


def test_load_keeps_figures_printouts_and_values(notebook):
    figures = report_figures.load(notebook)
    assert figures.names == ["tiny.png"]
    png = figures.images["tiny.png"]
    assert png[:8] == report_figures.PNG_SIGNATURE
    assert report_figures.png_width(png) == 100            # 2 inches at 50 dpi
    assert figures.printed["tiny.png"] == "answer: 42"     # the "saved" line is left out
    assert figures.values["answer"] == 42


def test_load_writes_no_file_and_restores_the_state(notebook):
    cwd, path, font = os.getcwd(), list(sys.path), matplotlib.rcParams["font.size"]
    report_figures.load(notebook)
    assert not (notebook.parent / "figures_out").exists()  # OUT pointed to a temporary folder
    assert os.getcwd() == cwd
    assert sys.path == path
    assert matplotlib.rcParams["font.size"] == font


def test_matches_saved_file(notebook, tmp_path):
    figures = report_figures.load(notebook)
    (tmp_path / "tiny.png").write_bytes(figures.images["tiny.png"])
    assert figures.matches_saved_file("tiny.png", tmp_path)
    (tmp_path / "tiny.png").write_bytes(b"other")
    assert not figures.matches_saved_file("tiny.png", tmp_path)
    assert not figures.matches_saved_file("tiny.png", tmp_path / "missing")


def test_the_report_notebook_has_eight_figures():
    sources = [c.source for c in nbformat.read(report_figures.NOTEBOOK_PATH, as_version=4).cells
               if c.cell_type == "code"]
    names = [n for n in map(report_figures.figure_name, sources) if n]
    assert names == ["fig1_calibration.png", "fig2_injury_event.png", "fig3_seasonal_fitted.png",
                     "fig4_slope_by_month.png", "figB1_price_moves.png",
                     "figB2_polymarket_gap.png", "figB3_horizons_brier.png",
                     "figB4_popularity_scatter.png"]
