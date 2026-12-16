# PointsICGAB — stats et interclubs du GAB38

Statistiques des joueurs du Grenoble Alpes Badminton (GAB38), suivi des interclubs et planificateur de compositions, mis à jour automatiquement chaque semaine à partir de [myffbad.fr](https://myffbad.fr) et [icbad.ffbad.org](https://icbad.ffbad.org/instance/GAB38).

## 🌐 La page web

**[clementmirabel.github.io/PointsICGAB](https://clementmirabel.github.io/PointsICGAB/)** — même adresse chaque semaine, mise à jour dans la nuit de mercredi à jeudi.

| Onglet | Contenu |
|---|---|
| **Club** | Aperçu (avec l'évolution depuis la semaine précédente), résultats du week-end (une carte par tournoi et par rencontre, détail des matchs au clic), bilans par trimestre (de saison ou civil) ou par mois avec export Excel et présentation PowerPoint pour le directeur sportif, comparatif avec les deux saisons précédentes à la même période (activité et % de victoire, par mois, par tableau et par joueur, export Excel), actualités de la semaine (résultats, montées de classement, joueurs brûlés, exploits, séries), classement de forme, compétitions et tournois, stats par catégorie (chaque chiffre ouvre la liste des matchs concernés), profil de jeu, records et rivalités internes, suivi (progression depuis septembre, joueurs proches du classement supérieur, potentiel des jeunes, joueurs sans match récent), meilleures paires de double et de mixte |
| **Interclubs** | Équipes 1 à 6 : rencontres, joueurs alignés sur chaque match, bilans par match et par joueur, classement de poule, fiche de chaque adversaire (résultats de poule, composition type, effectif, confrontations avec le GAB), calendriers à ajouter à son agenda ; page **Pilotage** : enjeux de poule (projection, rencontres clés), profondeur d'effectif par équipe, charge et présence des joueurs, classés jamais alignés, bilan par poste et par adversaire |
| **Planificateur** | Affectation des joueurs par week-end d'interclubs, composition des rencontres, contrôles réglementaires, export Excel |
| **Joueurs** | Une fiche par joueur : attributs notés sur 20 (radar), préparation jour par jour (modèle condition – fatigue, voir plus bas), rythme et série en cours, comparaison avec ses deux saisons précédentes, forme par tableau, évolution de la cote et de l'indice de forme semaine après semaine, faits marquants, confrontations avec les autres joueurs du club, partenaires, matchs, interclubs ; comparateur de 2 ou 3 joueurs (radars superposés, face-à-face, résultats en paire) |

### Le planificateur, en bref

- **Par week-end** : glisser les joueurs vers les équipes (ou choisir l'équipe dans leur ligne). Un joueur ne peut jouer que dans une équipe par week-end. Le bouton « Copier les effectifs du week-end précédent » reprend les équipes de la semaine d'avant.
- **Par rencontre** : choisir les joueurs de chaque match parmi ceux affectés à l'équipe, ou cliquer « Proposer une composition » (placement automatique qui respecte toutes les règles et maximise les écarts de cote, à ajuster ensuite) ; la composition type de l'adversaire (icbad) est préremplie. La hiérarchie utilise les cotes de J-10 dès qu'elles sont publiées.
- **Contrôles** :
  - valeur d'équipe (3 meilleurs joueurs + 3 meilleures joueuses), ICN pour l'équipe 1, ICR pour les autres, et hiérarchie des valeurs entre équipes (règlement ICR AURA art. 5) ;
  - 2 matchs maximum par joueur et pas deux dans la même discipline ; hiérarchie des cotes (SH1 ≥ SH2…) ;
  - joueurs « brûlés » : ICR AURA art. 12 pour les équipes régionales, CD38 art. 8 pour les équipes départementales (bandeau rouge si interdit, jaune si le faire jouer le bloquera ensuite) ;
  - 2 joueurs mutés maximum par rencontre (ICR art. 13, CD38 art. 11-4).
- **Pronostic** : probabilité de victoire de chaque match et score attendu, d'après un modèle calibré chaque semaine sur les matchs du club (écart de cote → % de victoires). Les rencontres jouées ont un rapport : score attendu contre score réel, joueur du match, exploits et contre-performances.
- **Week-ends passés** : affichage de ce qui s'est réellement joué (feuilles icbad), avec les valeurs des joueurs figées à l'export qui a suivi le week-end.
- **Sauvegarde** : le plan est enregistré **dans le navigateur** de chacun ; il est conservé d'une semaine à l'autre mais n'est pas partagé. Pour l'échanger entre capitaines : « Exporter le plan », puis « Importer un plan » de l'autre côté.
- **Export Excel** d'un week-end, au format du classeur « INTERCLUBS » (propositions d'équipe, valeurs, compositions).

Les jeunes (Minibad à Junior, catégorie d'âge myffbad) portent un badge U9 à U19 partout où leur nom apparaît, et le sélecteur Tous / Jeunes / Adultes (U19 compris) des pages Club filtre le classement, le profil de jeu et le suivi. Dans Records, tournois adultes et tournois jeunes (circuits jeunes, ou seuls des jeunes du club engagés) sont séparés.

## 📈 Préparation des joueurs

Courbe jour par jour sur chaque fiche, reprise dans Interclubs → Pilotage, le planificateur (valeur la veille du week-end) et le comparateur. Modèle « fitness – fatigue » : chaque match (charge = points joués, un 3e set ou des sets serrés pèsent plus) construit une **condition** lente (~4 semaines) et une **fatigue** rapide (~5 jours) ; préparation = condition − fatigue, avec une fatigue qui s'alourdit quand on enchaîne (usure). Échelle 0-100 centrée sur **50 = entraînement seul** (les entraînements ne sont pas connus) : la compétition fait monter jusqu'à 100 (pic autour de 6 à 8 matchs par semaine réguliers), la fatigue et l'usure font descendre sous 50.

Références : Banister et al. (1975), *A systems model of training for athletic performance* ; Busso (2003), *Variable dose-response relationship between exercise training and performance* (fatigue non linéaire) ; Allen & Coggan, *Training and Racing with a Power Meter* (condition/fatigue/forme) ; Gabbett (2016), *The training–injury prevention paradox* (ratio charge récente / de fond), avec la critique d'Impellizzeri et al. (2020).

## 🎯 Objectifs de saison

À saisir dans [`objectifs.json`](objectifs.json) (bouton crayon sur GitHub, puis « Commit changes ») : la page est régénérée en 2 minutes et les affiche dans Club → Objectifs, sur la fiche des joueurs concernés et dans Interclubs → Pilotage.

```json
{
  "equipes": { "2": { "objectif": "Montée", "rang_vise": 1 }, "5": { "objectif": "Maintien", "rang_vise": 4 } },
  "joueurs": { "Prénom NOM": { "Simple": "N2" }, "Autre JOUEUR": { "Double": "R4", "Mixte": "R5" } }
}
```

Équipes : numéro → libellé libre et rang à atteindre en fin de poule. Joueurs : nom (tel qu'affiché sur la page) ou licence → classement visé par tableau. Un nom mal écrit ou un fichier invalide est signalé sur la page.

## 📅 Calendriers des interclubs

À ajouter à son agenda (Google Agenda : « Autres agendas » → « À partir de l'URL », pour une mise à jour automatique) : [toutes les équipes](https://clementmirabel.github.io/PointsICGAB/calendrier-interclubs.ics), ou une équipe : `https://clementmirabel.github.io/PointsICGAB/calendrier-equipe-N.ics` (N de 1 à 6).

## ⬇️ Fichiers Excel

Liens fixes, toujours vers la dernière version :

- [**statsJoueurs.xlsx**](https://github.com/ClementMirabel/PointsICGAB/releases/download/weekly-data/statsJoueurs.xlsx) — export complet des stats joueurs et club ;
- [**pointsIC.xlsx**](https://github.com/ClementMirabel/PointsICGAB/releases/download/weekly-data/pointsIC.xlsx) — Valeur IC de tous les joueurs du club (Valeur IC ≥ 24), triée.

---

## Pour la maintenance

### Fonctionnement

Le workflow [`weekly-export.yml`](.github/workflows/weekly-export.yml) a trois modes :

- **export complet** — chaque jeudi à 01:00 UTC, ou lancement manuel (Actions → « Run workflow ») : étapes ci-dessous, ~35 min. Certaines machines GitHub n'arrivent pas à joindre myffbad.fr : un test de connexion (30 s) le détecte et l'export est relancé une fois sur une autre machine ([`export-complet`](.github/actions/export-complet/action.yml), utilisé par les deux tentatives) ;
- **résultats** — chaque lundi à 11:23 UTC, ou lancement manuel avec le mode « resultats » : même récupération que l'export complet (~35 min), pour intégrer les tournois du week-end dès qu'ils sont sur myffbad, y compris « en attente » de validation (signalés sur la fiche joueur, leurs points peuvent encore changer). Les repères hebdomadaires restent ceux du jeudi (écarts de l'Aperçu, évolutions, cotes J-10, valeurs figées) et la release Excel n'est pas remplacée. GitHub lance souvent ces tâches avec plusieurs heures de retard ;
- **régénération** — à chaque push sur `main` qui touche le code, chaque lundi à 05:00 UTC, ou en lancement manuel avec le mode « page » : tests, puis page et Excel recalculés depuis le dump du dernier export complet (`--from-json --icbad`), sans accès à myffbad (~3 min). Les interclubs sont relus sur icbad, ce qui intègre les rencontres du week-end dès le lundi ; les points de cote, eux, attendent l'export du jeudi (myffbad). Si aucun dump n'existe encore, c'est un export complet.

Export complet :

1. `pointsIC.py` : roster public du club → `pointsIC.xlsx`.
2. `statsJoueurs.py` :
   - roster du club (`roster.py`) et interclubs des équipes 1 à 6 (`icbad.py`, pages publiques) ;
   - connexion à myffbad (Selenium) et récupération des résultats de la saison, de la cote et de l'historique de classement des joueurs classés R6 ou mieux (D7 ou mieux pour les jeunes), puis résultats seuls des autres joueurs d'interclubs (points de cote) ;
   - deux saisons précédentes des joueurs suivis, lues une seule fois par joueur (`saisons.py`) : nouveaux joueurs, et tout le monde en septembre (~30 s par joueur, ~40 min de plus ce jour-là) ;
   - calcul des stats (`stats.py`), de l'Excel (`export_excel.py`) et de la page (`export_web.py` + gabarit [`web/statsJoueurs.template.html`](web/statsJoueurs.template.html)) ;
   - valeurs des joueurs figées pour les week-ends d'interclubs terminés (`historique_ic.py`).
3. Publication : la page sur **GitHub Pages**, les fichiers Excel dans la release `weekly-data` (remplacée seulement par un export complet réussi ; une régénération ne publie que la page).

Données conservées entre deux runs :

| Donnée | Où | Rôle |
|---|---|---|
| `historique_valeurs.json` | branche `donnees` du dépôt | valeurs figées par week-end d'interclubs, et instantané de chaque export (cotes de tout l'effectif → cotes J-10 ; indices de forme → tendances) |
| `resume.json` | publié avec la page | chiffres clés, comparés par l'export suivant (Aperçu) |
| `statsJoueurs.json.gz` | branche `donnees` | dump de la dernière récupération myffbad (jeudi ou lundi), utilisé par les régénérations |
| `statsJoueurs_hebdo.json` | branche `donnees` | résumé du dernier export complet : référence de l'export suivant, republié tel quel entre deux jeudis |
| `saisons_passees.json.gz` | branche `donnees` | matchs des deux saisons précédentes des joueurs suivis (terminées, donc jamais relues) |
| `statsJoueurs_precedent.json` | branche `donnees` | résumé auquel ce dump a été comparé : une régénération garde les mêmes écarts dans l'Aperçu |

### Tests et alertes

- `python -m unittest discover -s tests -t .` : règles de calcul et parcours de la page dans Chrome, sur des données **entièrement fictives** (`tests/donnees_fictives.py`). Lancés à chaque push (workflow `tests.yml`) et avant chaque export ou régénération, qui s'arrête si un test échoue.
- Si l'export échoue (y compris sa seconde tentative), une issue « Export hebdomadaire en échec » est ouverte (notification GitHub par mail), puis fermée automatiquement au premier export réussi.
- La page tient dans un seul fichier HTML (~1,4 Mo mi-novembre, ~200 Ko transférés grâce à la compression) ; un test alerte au-delà de 8 Mo.

### Prérequis du dépôt

- Secrets `MYFFBAD_LICENCE` et `MYFFBAD_PASSWORD` (compte myffbad utilisé pour la connexion).
- Settings → Pages → Source : **GitHub Actions**.
- Issues activées (alertes d'échec de l'export).

### En local

```
pip install -r requirements.txt
python pointsIC.py                       # -> pointsIC.xlsx
python statsJoueurs.py                   # export complet (~35 min, demande licence et mot de passe myffbad)
python statsJoueurs.py --sans-suivi      # idem, sans toucher aux repères hebdomadaires (mode « resultats »)
python statsJoueurs.py 06627061 00123456 # juste ces licences (test rapide)
python statsJoueurs.py --from-json statsJoueurs.json  # régénère Excel + page depuis un dump, sans scraper
python statsJoueurs.py --from-json statsJoueurs.json --icbad  # idem, interclubs relus sur icbad
python icbad.py                          # interclubs seuls -> icbad.json
```

Pour itérer sur la page : récupérer `statsJoueurs.json.gz` sur la branche `donnees`, le décompresser, puis `--from-json`.
