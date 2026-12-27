"""Find the ac-ai-director checkout (env ACD_HOME, else walk up from this file) and load its path config.
Every project script does `import acd` first; that also makes sum_style and premiere_titles importable."""
import os, sys
for _f in (sys.stdout, sys.stderr):
    if hasattr(_f, "reconfigure"): _f.reconfigure(encoding="utf8", errors="replace")   # Vietnamese text in any console
def _home():
    h = os.environ.get("ACD_HOME")
    if h: return h
    import configparser; c = configparser.ConfigParser(interpolation=None); c.read("project.ini", encoding="utf8")
    h = c.get("project", "acd_home", fallback="")       # written by new_project.py for projects outside the checkout
    if h and os.path.isdir(h): return h
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isfile(os.path.join(d, "pipeline", "acd_core.py")): return d
        n = os.path.dirname(d)
        if n == d: raise SystemExit("ac-ai-director not found: set ACD_HOME to your checkout")
        d = n
_h = _home()
for p in ("pipeline/premiere_panel", "pipeline/sum_style", "pipeline"):
    p = os.path.join(_h, *p.split("/"))
    if p not in sys.path: sys.path.insert(0, p)
from acd_core import *
