import sys
from pathlib import Path


def main() -> None:
    """Launch the root-level Streamlit app."""
    from streamlit.web.cli import main as streamlit_main

    app_path = Path(__file__).resolve().parents[2] / "app.py"
    sys.argv = ["streamlit", "run", str(app_path), *sys.argv[1:]]
    streamlit_main()
