import pcbnew
print("version:", pcbnew.Version() if hasattr(pcbnew,"Version") else "?")
# tester les signatures
import inspect
for name in ["FootprintLoad", "FootprintLibCreate"]:
    try:
        print(name, "=>", pcbnew.GetDocstring(name) if hasattr(pcbnew,"GetDocstring") else "ok")
    except Exception as e:
        print(name, "=>", e)
# essayer differentes manieres
import traceback
try:
    f = pcbnew.FootprintLibCreate()
    print("LibCreate OK:", f)
except Exception as e:
    print("LibCreate ERREUR:", e)
try:
    fp = pcbnew.FootprintLoad("libs/synth.pretty/PJ-603.kicad_mod")
    print("Load(1 arg) OK")
except Exception as e:
    print("Load(1 arg):", e)
try:
    fp = pcbnew.FootprintLoad("libs/synth.pretty/PJ-603.kicad_mod", "PJ-603")
    print("Load(2 args) OK")
except Exception as e:
    print("Load(2 args):", e)
