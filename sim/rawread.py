#!/usr/bin/env python3
"""Parse un fichier raw ngspice (format binaire) vers numpy.
Usage: python3 rawread.py fichier.raw  -> affiche var_names et permet d'importer.
"""
import sys
import numpy as np

def read_ngspice_raw(path):
    """Retourne (var_names, data_dict). data_dict[var] = ndarray."""
    with open(path, 'rb') as f:
        raw = f.read()

    # Header ASCII jusqu'a "Binary:"
    marker = b'Binary:'
    idx = raw.find(marker)
    assert idx >= 0, "marker Binary: introuvable"
    header = raw[:idx].decode('latin-1')
    binary = raw[idx + len(marker):]

    nvars = None
    npts = None
    var_names = []
    for line in header.splitlines():
        ls = line.strip()
        if ls.startswith('No. Variables:'):
            nvars = int(ls.split(':')[1])
        elif ls.startswith('No. Points:'):
            npts = int(ls.split(':')[1])
        elif ls and ls[0].isdigit() and '\t' in ls:
            # ex: "0\ttime\ttime"
            parts = ls.split('\t')
            if len(parts) >= 2:
                var_names.append(parts[1])

    # Donnees: chaque variable = npts doubles (8 octets), concatenees
    # L'ordre dans le fichier est par variable (toutes les valeurs de var0, puis var1, ...)
    assert nvars is not None and npts is not None, "header incomplet"
    data = {}
    offset = 0
    for i, vn in enumerate(var_names[:nvars]):
        arr = np.frombuffer(binary, dtype='<f8', count=npts, offset=offset)
        data[vn] = arr
        offset += npts * 8
    return var_names, data


if __name__ == '__main__':
    path = sys.argv[1]
    var_names, data = read_ngspice_raw(path)
    print("Variables:", var_names)
    for vn in var_names:
        arr = data[vn]
        print(f"  {vn}: n={len(arr)} min={arr.min():.6g} max={arr.max():.6g} last={arr[-1]:.6g}")
