import sys
from pathlib import Path

# Lets tests import main, config and bot from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
