import pcbnew, glob
# tester la methode sur FootprintLibTable / cache
t = pcbnew.GetFootprintLibraries()
print("type table:", type(t))
for f in sorted(glob.glob("libs/_t_y*.kicad_mod")) + ["libs/synth.pretty/PJ-603.kicad_mod"]:
    try:
        fp = t.LoadFootprint(f)
        print(f, "=> OK,", fp.GetPadCount(), "pads")
    except Exception as e:
        print(f, "=> ERREUR:", str(e)[:80])
