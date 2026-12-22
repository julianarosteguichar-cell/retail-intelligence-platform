"""Community Cloud entry point. Seed a dedicated synthetic database per server."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import streamlit as st

ROOT = Path(__file__).resolve().parent
os.environ["DATABASE_URL"] = "sqlite:///" + (ROOT / "database/cloud_demo.db").as_posix()


@st.cache_resource(show_spinner="Preparando el catálogo y el histórico de precios ficticios…")
def prepare():
    for command in [
        ["generate_dataset.py", "--rows", "600", "--seed", "42"],
        ["migrate_database.py"],
        ["run_etl.py"],
        ["run_pipeline.py", "--collector", "demo", "--start", "2026-06-15",
         "--end", "2026-07-14", "--seed", "42"],
    ]:
        subprocess.run([sys.executable, str(ROOT / "scripts" / command[0]), *command[1:]],
                       cwd=ROOT, check=True, timeout=180)
    return True


prepare()
runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
