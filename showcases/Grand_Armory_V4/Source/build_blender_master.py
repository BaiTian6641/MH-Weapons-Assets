"""One unified assembly pass writes the master first, followed by eleven snapshots."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('build_blender_armory.py')),run_name='__main__')
