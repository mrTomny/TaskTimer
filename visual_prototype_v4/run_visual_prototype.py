"""Direct, isolated Visual First runner. No TaskTimer.py imports."""
import sys
from pathlib import Path
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
    from visual_prototype_v4.launcher import main
    raise SystemExit(main())
