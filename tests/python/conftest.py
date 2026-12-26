import os, sys
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for p in ("pipeline", "pipeline/sum_style", "examples/turn1_survival/_files/scripts"):
    sys.path.insert(0, os.path.join(HOME, *p.split("/")))
