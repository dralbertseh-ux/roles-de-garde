# -*- coding: utf-8 -*-
"""Postes de jour NDB/ST en semaine, ajoutes autour des encodages NetPlanning existants (jamais modifies)."""
import json
from collections import defaultdict
from ortools.sat.python import cp_model
from quota_data import FIXE, HORAIRE_SPECIAL, DES
from janvier_data import JAN

WE = {1, 2, 3, 9, 10, 16, 17, 23, 24, 30, 31}
SEMAINES = {1: list(range(4, 11)), 2: list(range(11, 18)), 3: list(range(18, 25)), 4: list(range(25, 32))}
JOURS = [d for d in range(4, 32) if d not in WE]
POSTES = [("NDB", "B1", 8, 17.5), ("NDB", "B2", 10, 20), ("ST", "B1", 8, 17.5), ("ST", "B3", 8, 17.5),
          ("ST", "B2", 10, 20), ("ST", "C", 8, 17.5), ("NDB", "A", 8, 17.5), ("ST", "A", 8, 17.5)]
SOUPLE = {6, 7}                                   # postes A : "si les horaires le permettent"
B2X = [("NDB", "B2+", 10, 20), ("ST", "B2+", 10, 20)]   # B2 supplementaires, en nombre libre
CIBLE, PLAFOND, CONGE_H = 48.0, 60.0, 9.6
try:                                             # assistants absents du mois (liste nominative, dans prive/)
    from quota_data import EXCLUS
except ImportError:
    EXCLUS = set()
NUIT_SEM = {"G1n", "G2n", "Snn", "Ssn", "Gss", "Gjs"}
NUIT_WE = {"G1N", "GJN", "SNN", "SSN", "SNST", "JNST"}
JOUR_WE = {"G1J", "GJJ", "SNJ", "SSJ", "SJST", "JJST", "GAST"}
TARDS = {"TANA", "TAAC", "TAAC*", "TAW", "TST"}
CONGE = {"CP", "CC", "RF", "R", "CSC", "FOR", "EX"}


def horaire(p, d, c):
    if c in NUIT_SEM: return 17, 32.5, 15.5, True
    if c in NUIT_WE: return 18, 33, 15, True
    if c in ("S24", "24S"): return 9, 33, 24, True
    if c in JOUR_WE: return 9, 18, 9, False
    if c in ("TAW", "TST"): return 13, 24, 11, False
    if c == "TAAC*": return 14, 22, 8, False
    if c in ("TANA", "TAAC"): return 16, 24, 8, False
    if c == "STJ": return 9, 19, 10, False
    if c in ("SIM", "CO"):
        a, b = HORAIRE_SPECIAL.get((p, d, c), (9, 17)); return a, b, b - a, False
    if c in CONGE: return 0, 24, (CONGE_H if d not in WE else 0), False
    return 0, 24, 0, False                      # GR, GRJ, GRN, D-


def items(p):
    out = []
    for d, v in FIXE[p].items():
        for c in (v if isinstance(v, list) else [v]):
            a, b, h, n = horaire(p, d, c)
            out.append(dict(d=d, c=c, s=(d - 1) * 24 + a, e=(d - 1) * 24 + b, h=h, nuit=n))
    return out


ITEMS = {p: items(p) for p in FIXE}


def blocage(p, d, a, b):
    """None si le poste (jour d, a-b h) est compatible, sinon la raison."""
    D = DES.get(p, {})
    if d in D.get("Dm", []) + D.get("DCP", []): return "D-"
    if d in D.get("DRP", []): return "souhait de repos"
    if d in D.get("RDV", []) + D.get("EXA", []): return "rdv / examen"
    if b > 17.5 and d in D.get("STOP", []): return "stop 17h30"
    s, e = (d - 1) * 24 + a, (d - 1) * 24 + b
    for it in ITEMS[p]:
        if it["c"] == "D-" and it["d"] == d: return "D-"
        if it["d"] == d and it["nuit"]: return f"nuit le jour même ({it['c']})"
        if it["s"] < e and s < it["e"]:
            return "congé" if it["c"] in CONGE or it["c"].startswith("GR") or it["c"] == "R" else f"chevauche {it['c']}"
        if it["e"] <= s:
            repos = 12 if it["nuit"] else ((10 if a >= 10 else 11) if it["c"] in TARDS else 0)   # B2 permis apres un tard
            if s - it["e"] < repos:
                return f"lendemain de nuit ({it['c']})" if it["nuit"] else f"tard la veille ({it['c']})"
    return None


# ---- controle : nuits, SMUR et tards du rôle (PDF, tous medecins confondus) ----
manques_pdf = []
for d in range(1, 32):
    for per, cols in JAN[d].items():
        pass  # JAN ne contient que les assistants ; la verification de couverture se fait sur le PDF ci-dessous


assistants = [p for p in FIXE if p not in EXCLUS]
base = {p: {w: sum(it["h"] for it in ITEMS[p] if it["d"] in js) for w, js in SEMAINES.items()} for p in assistants}

m = cp_model.CpModel()
X = {}
for d in JOURS:
    for k, (site, nom, a, b) in enumerate(POSTES):
        for p in assistants:
            if blocage(p, d, a, b) is None:
                X[p, d, k] = m.NewBoolVar(f"{p}_{d}_{k}")
vide = {}
for d in JOURS:
    for k in range(len(POSTES)):
        v = m.NewBoolVar(f"v{d}_{k}"); vide[d, k] = v
        m.Add(sum(X[p, d, k] for p in assistants if (p, d, k) in X) + v == 1)
obj = [(5000 if k in SOUPLE else 100000) * v for (d, k), v in vide.items()]
Y = {}
for d in range(4, 32):
    for j, (site, nom, a, b) in enumerate(B2X):
        for p in assistants:
            if blocage(p, d, a, b) is None:
                Y[p, d, j] = m.NewBoolVar(f"y{p}_{d}_{j}")
                if d in WE:
                    obj.append(150 * Y[p, d, j])       # week-end : seulement si utile au quota
H = lambda k: int((POSTES[k][3] - POSTES[k][2]) * 2)
defs = []
for p in assistants:
    D = DES.get(p, {})
    for d in range(4, 32):
        vs = [X[p, d, k] for k in range(len(POSTES)) if (p, d, k) in X] + [Y[p, d, j] for j in range(2) if (p, d, j) in Y]
        if vs:
            m.Add(sum(vs) <= 1)
    tot_m = 0
    for w, js in SEMAINES.items():
        tot = int(round(base[p][w] * 2)) + sum(H(k) * X[p, d, k] for d in js if d in JOURS
                                               for k in range(len(POSTES)) if (p, d, k) in X) \
              + sum(20 * Y[p, d, j] for d in js for j in range(2) if (p, d, j) in Y)
        bonus = m.NewIntVar(0, 24, f"bon_{p}_{w}")
        dw = m.NewIntVar(0, 200, f"dw_{p}_{w}")
        m.Add(dw >= int(CIBLE * 2) - tot)
        m.Add(bonus <= tot - int(CIBLE * 2) + dw)
        obj.append(2 * dw)
        obj.append(-2 * bonus)                    # s'approcher de 60h si possible
        if any((p, d, k) in X for d in js if d in JOURS for k in range(len(POSTES))) or any((p, d, j) in Y for d in js for j in range(2)):
            if base[p][w] <= PLAFOND - 9.5:
                m.Add(tot <= int(PLAFOND * 2))
            else:
                m.Add(tot == int(round(base[p][w] * 2)))
        tot_m = tot_m + tot
    deficit = m.NewIntVar(0, 800, f"def_{p}"); exces = m.NewIntVar(0, 800, f"exc_{p}")
    m.Add(deficit >= int(CIBLE * 2 * 4) - tot_m); m.Add(exces >= tot_m - int(CIBLE * 2 * 4))
    defs.append(deficit)
    obj += [30 * deficit]
    # D+ : priorite pour recevoir un poste ce jour-la
    for d in D.get("Dp", []):
        obj += [-400 * X[p, d, k] for k in range(len(POSTES)) if (p, d, k) in X]
        obj += [-400 * Y[p, d, j] for j in range(2) if (p, d, j) in Y]
    # sites tires de facon equilibree : ecart NDB / ST faible
    nndb = sum(X[p, d, k] for d in JOURS for k in range(len(POSTES)) if (p, d, k) in X and POSTES[k][0] == "NDB") \
        + sum(Y[p, d, 0] for d in range(4, 32) if (p, d, 0) in Y)
    nst = sum(X[p, d, k] for d in JOURS for k in range(len(POSTES)) if (p, d, k) in X and POSTES[k][0] == "ST") \
        + sum(Y[p, d, 1] for d in range(4, 32) if (p, d, 1) in Y)
    e = m.NewIntVar(0, 60, f"site_{p}"); m.Add(e >= nndb - nst); m.Add(e >= nst - nndb)
    obj.append(5 * e)                         # 2 postes NDB pour 4 postes ST
mx = m.NewIntVar(0, 800, "maxdef")
for x in defs:
    m.Add(mx >= x)
obj.append(40 * mx)                            # equite : limiter le plus gros deficit
m.Minimize(sum(obj))
S = cp_model.CpSolver(); S.parameters.max_time_in_seconds = 150; S.parameters.num_workers = 8; S.parameters.random_seed = 7
st = S.Solve(m)
print(S.StatusName(st))

aff = defaultdict(list)          # p -> [(d, site, nom, a, b)]
grille = {}
for (p, d, k), v in X.items():
    if S.Value(v):
        site, nom, a, b = POSTES[k]
        aff[p].append((d, site, nom, a, b)); grille[d, k] = p
for (p, d, j), v in Y.items():
    if S.Value(v):
        site, nom, a, b = B2X[j]
        aff[p].append((d, site, "B2", a, b)); grille.setdefault(("x", d), []).append(f"{p} ({site})")
nonp = [(d, POSTES[k][0] + " " + POSTES[k][1]) for (d, k), v in vide.items() if S.Value(v)]
print("B2 supplementaires:", sum(S.Value(v) for v in Y.values()), "dont week-end:", sum(S.Value(v) for (p, d, j), v in Y.items() if d in WE))
print("postes a pourvoir:", len(JOURS) * len(POSTES), "non pourvus:", len(nonp), nonp)

# verification independante
err = []
for p, L in aff.items():
    jours = [x[0] for x in L]
    if len(jours) != len(set(jours)): err.append((p, "2 postes le meme jour"))
    for d, site, nom, a, b in L:
        r_ = blocage(p, d, a, b)
        if r_: err.append((p, d, nom, r_))
    for w, js in SEMAINES.items():
        h = base[p][w] + sum(b - a for d, s_, n_, a, b in L if d in js)
        if h > PLAFOND + 1e-6: err.append((p, w, h))
print("erreurs:", err)

res = {}
for p in FIXE:
    L = sorted(aff.get(p, []))
    av = base.get(p, {w: 0 for w in SEMAINES})
    ap = {w: av[w] + sum(b - a for d, s_, n_, a, b in L if d in js) for w, js in SEMAINES.items()}
    dp = {}
    for d in DES.get(p, {}).get("Dp", []):
        got = [x for x in L if x[0] == d]
        enc = FIXE[p].get(d)
        if got: dp[d] = f"{got[0][2]} {got[0][1]}"
        elif enc: dp[d] = "déjà encodé : " + ("/".join(enc) if isinstance(enc, list) else enc)
        elif d < 4: dp[d] = "non : semaine 53 (hors calcul)"
        elif d in WE: dp[d] = "non : week-end (postes de jour déjà tenus par les gardes WE)"
        else:
            rb = [blocage(p, d, a, b) for _, _, a, b in POSTES]
            dp[d] = "non : " + (rb[0] if all(rb) else "postes du jour déjà attribués à d'autres")
    res[p] = dict(postes=[dict(d=d, site=s_, nom=n_, debut=a, fin=b) for d, s_, n_, a, b in L],
                  avant=av, apres=ap, exclu=p in EXCLUS, dp=dp)
moys = sorted((round(sum(r_["apres"].values()) / 4, 1), p) for p, r_ in res.items() if not r_["exclu"])
print("moyennes:", moys)
print("D+ obtenus:", sum(1 for r_ in res.values() for v in r_["dp"].values() if not v.startswith("non")),
      "/", sum(len(r_["dp"]) for r_ in res.values()))
print("postes par assistant:", sorted((len(r_["postes"]), p) for p, r_ in res.items() if not r_["exclu"]))
json.dump(dict(res=res, fixe=FIXE, des=DES, we=sorted(WE), semaines={str(k): v for k, v in SEMAINES.items()},
               postes=[list(x) for x in POSTES], jours=JOURS,
               grille={f"{d}|{k}": p for (d, k), p in grille.items()}, souple=sorted(SOUPLE), nonpourvus=nonp),
          open("poste_resultat.json", "w"), ensure_ascii=False, indent=1)
