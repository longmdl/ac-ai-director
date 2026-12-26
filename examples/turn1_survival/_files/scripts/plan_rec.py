"""v6 final: re-record the takes behind the choppy clips (AC lag in the first recording), same cameras and replay moments.
r2_<shot> = the v2 camera of <shot> (raw_v2_unused/plan_v2.py; source of the x.. alt clips), r_<shot> = the main plan.py camera.
Use with  PLAN=plan_rec python scripts/gates.py|scout.py|record.py <ids>"""
import plan, plan_v2
V2 = ["s09a_speed", "s05_weave", "s12_gap", "s10_clean", "s11_wide", "s06_hold", "s07a_follow", "s13_hold", "s08a_tow", "s08b_pass"]
S = {}
for k in V2: S["r2_" + k] = dict(plan_v2.S[k], id="r2_" + k)
MAIN = ["s07a_follow", "m2_spin9", "s02_bunch", "s06_hold", "s09b_hit", "s10_clean", "s11_wide", "s12_gap"]   # main-plan takes with stutter runs
for k in MAIN: S["r_" + k] = dict(plan.S[k], id="r_" + k)
# which edit clip each take feeds (raw/<clip>.* are replaced by the new take)
USES = {"r2_s09a_speed": ["x02_pre", "x09b_pre"], "r2_s05_weave": ["x03_pre", "x05b_post"], "r2_s12_gap": ["x04_post"],
        "r2_s10_clean": ["x05_post", "x10_pre"], "r2_s11_wide": ["x06_pre", "x13_post"], "r2_s06_hold": ["x11b_pre", "x11c_pre"],
        "r2_s07a_follow": ["x12a_post"], "r2_s13_hold": ["x13b_post"], "r2_s08a_tow": ["x13c_post"], "r2_s08b_pass": ["x14b_pre"],
        "r_s07a_follow": ["s07a_follow"]}
for k in MAIN[1:]: USES["r_" + k] = [k]
