import pcbnew
lib = pcbnew.FootprintLibCreate("test")
print("lib:", type(lib))
fns = [f for f in dir(lib) if 'oad' in f or 'dp' in f]
print("methods:", fns)
try:
    fp = lib.Load("libs/synth.pretty/PJ-603.kicad_mod", "PJ-603")
    print("lib.Load OK")
except Exception as e:
    print("lib.Load:", e)
