import pcbnew, glob, re
# trouver tous les objets/modules avec une methode de chargement d'empreinte
cands = []
for modname in dir(pcbnew):
    obj = getattr(pcbnew, modname)
    if isinstance(obj, type):
        for m in dir(obj):
            if m in ("LoadFootprint","FootprintLoad","load","Load") and "ootprint" in modname or (m=="LoadFootprint"):
                cands.append((modname, m))
print("classes:", sorted(set(cands))[:20])
