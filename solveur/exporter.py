# -*- coding: utf-8 -*-
"""Recalcule le planning et ecrit prive/planning.json (a charger dans l'application).

Usage : python solveur/exporter.py        (depuis la racine du depot)
Les donnees nominatives (encodages, desiderata, role de garde) sont dans prive/,
dossier exclu de git : elles ne sont jamais publiees sur GitHub.
"""
import json, os, runpy, sys
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIVE = os.path.join(RACINE, "prive")
sys.path.insert(0, PRIVE)
os.chdir(PRIVE)
runpy.run_path(os.path.join(RACINE, "solveur", "poste_solve.py"), run_name="__main__")

from nuits_data import R
from quota_data import FIXE
WE = {1, 2, 3, 9, 10, 16, 17, 23, 24, 30, 31}
cols = ["cndb", "ndb1", "smur", "ndb2", "cst", "g1", "g2", "smst"]
EXP = {False: dict(ndb1={"G1n"}, smur={"Snn"}, ndb2={"G2n"}, g1={"Gss"}, g2={"Gjs"}, smst={"Ssn"}),
       True: dict(ndb1={"G1N"}, smur={"SNN", "S24", "24S"}, ndb2={"GJN"}, g1={"SNST"}, g2={"JNST"}, smst={"SSN", "24S"})}
nuits = []
for ligne in R.split("\n"):
    f = ligne.split("|"); d = int(f[0])
    row = dict(d=d, we=d in WE, horaire="18h–9h" if d in WE else "17h–8h30", code={}, ecarts={})
    for c, v in zip(cols, f[1:]):
        row[c] = v
        if v and c in EXP[False] and v in FIXE:
            enc = FIXE[v].get(d); enc = enc if isinstance(enc, list) else ([enc] if enc else [])
            hit = set(enc) & EXP[d in WE][c]
            if hit: row["code"][c] = hit.pop()
            else: row["ecarts"][c] = "/".join(enc) if enc else "rien d'encodé"
    nuits.append(row)
D = json.load(open("poste_resultat.json")); D["nuits"] = nuits
json.dump(D, open("planning.json", "w"), ensure_ascii=False)
os.remove("poste_resultat.json")
print("Ecrit :", os.path.join(PRIVE, "planning.json"))
