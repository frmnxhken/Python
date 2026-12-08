"""Zip the research package + cached CSVs for a one-file upload to Colab.

Local:
    .\\venv\\Scripts\\python.exe -m research.data --download
    .\\venv\\Scripts\\python.exe -m research.pack_data

Then upload research_colab.zip in the Colab notebook.
"""

import zipfile
from pathlib import Path

try:                                    # works as a package or as a script
    from . import config as C
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]


def pack(output: Path | None = None) -> Path:
    output = output or C.PROJECT_DIR / "research_colab.zip"
    skip_dirs = {"__pycache__", "models", ".ipynb_checkpoints"}
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(C.RESEARCH_DIR.rglob("*")):
            if any(part in skip_dirs for part in path.parts):
                continue
            if path.is_file():
                zf.write(path, path.relative_to(C.RESEARCH_DIR.parent))
    print(f"packed -> {output}  ({output.stat().st_size / 1e6:.2f} MB)")
    return output


if __name__ == "__main__":
    pack()
