# Rôles de garde des assistants – urgences

Application web de planification des rôles de garde des assistants (sites NDB et ST).

**Site en ligne (démonstration anonymisée) : https://dralbertseh-ux.github.io/roles-de-garde/**

- **Grille NetPlanning** : encodages existants et postes ajoutés, avec les codes couleur du service.
- **Postes par jour** : B1, B2, B3, C et A par site, et B2 supplémentaires.
- **Équipes de nuit** : senior, junior, SMUR et coordination par site, avec les écarts entre NetPlanning et le rôle PDF.
- **Heures par semaine** : avant et après, objectif de 48h de moyenne et plafond de 60h.
- **D+ et ajouts** : desiderata obtenus, et raison de ceux qui ne le sont pas.

## Données personnelles (RGPD)

Le site publié ne contient **que des données de démonstration anonymisées** (`data/demo.json`).
Le planning réel se charge dans le navigateur avec le bouton **« Charger un planning (.json) »**.
Le fichier est lu localement et n'est envoyé nulle part.

Le dossier `prive/` contient les encodages, les desiderata et le rôle de garde nominatifs. Il est exclu par `.gitignore` : ne le committez jamais.

## Mettre le site en ligne

1. Créez un dépôt sur GitHub (privé conseillé) et poussez ce dossier sur la branche `main`.
2. Dans le dépôt : **Settings → Pages → Source : GitHub Actions**.
3. Le workflow `.github/workflows/pages.yml` publie `index.html` et `data/demo.json` à chaque push.

> Sur un compte GitHub gratuit, un site Pages est **public**, même si le dépôt est privé. C'est pourquoi aucune donnée nominative n'y est publiée.

## Recalculer le planning

```bash
pip install -r requirements.txt
python solveur/exporter.py      # écrit prive/planning.json
```

Ouvrez ensuite le site et chargez `prive/planning.json`.

### Règles du solveur (`solveur/poste_solve.py`, OR-Tools CP-SAT)

- Les encodages NetPlanning existants ne sont jamais modifiés.
- **Chaque jour de semaine :**
  - NDB : B1 (8h–17h30), B2 (10h–20h) et A (8h–17h30) ;
  - ST : B1, B3, C et A (8h–17h30), et B2 (10h–20h).
- **Déjà tenus dans le rôle de garde :** les nuits, les SMUR et les tards. Le week-end, les postes de jour sont tenus par les gardes de jour.
- **B2 supplémentaires :** ils visent 48h de moyenne par semaine, puis s'approchent de 60h, jamais au-delà sur une semaine.
- **Repos :** 12h après une nuit (17h–8h30 en semaine, 18h–9h le week-end). Le lendemain d'un tard qui finit à 24h, seul un B2 (10h) est permis.
- **Desiderata :** rien sur un D-, un souhait de repos, un congé ou une activité. Un D+ est prioritaire. Un jour « stop 17h30 », seuls B1, B3, C ou A sont permis.

Pour un autre mois, mettez à jour les fichiers de `prive/` : `quota_data.py` (encodages et desiderata), `janvier_data.py` et `nuits_data.py` (rôle de garde).
