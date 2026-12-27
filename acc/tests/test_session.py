"""session.py against made-up folders: what goes into the game folder comes out again, and every setting is as before. No game, no OBS."""
import json, os, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "tools")); import session as S

class Session(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); d = Path(t.name); self.d = d
        for p in ("win", "Config", "Drivers", "loc", "root/ipc", "root/logs", "root/backup", "root/python", "root/film_settings", "obs/basic/profiles", "obs/basic/scenes", "ue"): (d / p).mkdir(parents=True)
        shutil.copytree(ROOT / "obs_profile", d / "root/obs_profile"); shutil.copy(ROOT / "film_settings/film.json", d / "root/film_settings")
        (d / "win/AC2-Win64-Shipping.exe").write_text("game"); (d / "ue/dwmapi.dll").write_text("loader")
        q = dict(contactShadows=1, frameLimit=165, shadowDistanceQuality=3, volumetricFog=1); g = dict(resolution=dict(x=3440, y=1440), shadowDistanceQuality=3, volumetricFog=1)
        self.menu = json.dumps(dict(singlePlayerSeason="x", customGraphicOptions=q, graphicOptions=g), indent="\t"); (d / "Config/menuSettings.json").write_text(self.menu)
        self.ini = "[/Script/Engine.GameUserSettings]\n" + "".join(f"{k}=0\n" for k in json.loads((ROOT / "film_settings/film.json").read_text())["GameUserSettings.ini"]) + "AudioQualityLevel=0\n"; (d / "loc/GameUserSettings.ini").write_text(self.ini)
        (d / "obs/user.ini").write_text("mine")
        P = dict(ROOT=str(d / "root"), W=str(d / "win"), LOC=str(d / "loc"), OBS=str(d / "obs"), UE4SS=str(d / "ue"), STATE=str(d / "root/ipc/session.json"), FILM=str(d / "root/film_settings/film.json"),
                 SAVE={"Config": str(d / "Config"), "Drivers": str(d / "Drivers"), "WindowsNoEditor": str(d / "loc")}, running=lambda e: False)
        for k, v in P.items(): p = mock.patch.object(S, k, v); p.start(); self.addCleanup(p.stop)
        for n in ("subprocess.Popen", "subprocess.run", "time.sleep"): p = mock.patch("session." + n, mock.Mock(return_value=mock.Mock(pid=999999))); p.start(); self.addCleanup(p.stop)
        p = mock.patch("session.os.startfile", create=True); p.start(); self.addCleanup(p.stop)

    def test_start_then_stop_leaves_nothing(self):
        d = self.d; S.start()
        self.assertEqual(sorted(S.loader()), ["dwmapi.dll", "override.txt"]); self.assertTrue((d / "win/override.txt").read_text().endswith("/ue/ue4ss"))
        m = json.loads((d / "Config/menuSettings.json").read_text()); self.assertEqual((m["graphicOptions"]["resolution"], m["customGraphicOptions"]["frameLimit"], m["singlePlayerSeason"]), ({"x": 2560, "y": 1600}, 60, "x"))
        t = (d / "loc/GameUserSettings.ini").read_text(); self.assertIn("ResolutionSizeX=2560\n", t); self.assertIn("AudioQualityLevel=0", t)
        self.assertIn(str(d / "root").replace("\\", "/") + "/obs", (d / "obs/basic/profiles/ACC_Director/basic.ini").read_text("utf-8-sig"))
        with self.assertRaises(SystemExit): S.start()                      # never two sessions
        (d / "Drivers/driver1.json").write_text("written by the game"); (d / "obs/user.ini").write_text("changed")
        self.assertTrue(S.stop()); self.assertEqual(S.loader(), []); self.assertEqual([f.name for f in (d / "win").iterdir()], ["AC2-Win64-Shipping.exe"])
        self.assertEqual((d / "Config/menuSettings.json").read_text(), self.menu); self.assertEqual((d / "loc/GameUserSettings.ini").read_text(), self.ini)
        self.assertEqual((d / "obs/user.ini").read_text(), "mine"); self.assertFalse((d / "obs/basic/profiles/ACC_Director").exists()); self.assertFalse(os.path.exists(S.STATE))

    def test_a_change_in_the_game_folder_is_not_clean(self):
        S.start(); (self.d / "win/other.dll").write_text("?"); self.assertFalse(S.stop()); self.assertTrue(os.path.exists(S.STATE))

if __name__ == "__main__": unittest.main()
