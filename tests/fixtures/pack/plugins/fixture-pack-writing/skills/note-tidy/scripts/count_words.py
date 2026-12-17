"""Print the number of words in a text file."""
import sys
from pathlib import Path

print(len(Path(sys.argv[1]).read_text(encoding="utf-8").split()))
