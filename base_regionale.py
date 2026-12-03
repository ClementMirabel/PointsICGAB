"""
Base régionale (Gabiste Simulateur) : profils complets des joueurs de la
région depuis 2017, pour figer une base de données que le jeu exploitera
(progression, potentiel, tableau favori, partenaires, changements de club,
tournois et clubs organisateurs).

Étape 1 - l'échantillon, pour vérifier qu'on récupère tout avant le long run :

    python base_regionale.py --echantillon [licence ...]

Sans licence : trois joueurs publics du GAB classés D9 ou mieux (le mieux
classé, un du milieu, le moins bien classé). Pour chacun : la page classement-historique entière
(évolution du classement semaine par semaine) et ses résultats depuis 2017
dans les 3 tableaux, puis quelques fiches de compétition (« Voir la
compétition »). Les pages brutes vont dans debug/echantillon/ (pour écrire
les parseurs manquants), le résumé dans base_echantillon.json, avec le temps
passé par joueur pour estimer la durée du run complet.

Données publiques uniquement : les profils privés (refus de publication
myffbad) ne sont jamais visités.
"""
import json
import os
import re
import sys
import time
from datetime import datetime

from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException

import results
from historique_joueurs import TABLEAUX, parse_resultats_historique

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DOSSIER_ECHANTILLON = os.path.join(APP_DIR, "debug", "echantillon")
FICHIER_ECHANTILLON = "base_echantillon.json"
MAX_COMPETITIONS_ECHANTILLON = 8

# on ne va chercher que les joueurs classés D9 ou mieux dans au moins un tableau
ORDRE_CLASSEMENTS = ["NC", "P12", "P11", "P10", "D9", "D8", "D7", "R6", "R5", "R4", "N3", "N2", "N1"]
CLASSEMENT_MIN = "D9"


def assez_classe(classements):
    """au moins un tableau à D9 ou mieux"""
    seuil = ORDRE_CLASSEMENTS.index(CLASSEMENT_MIN)
    return any(c in ORDRE_CLASSEMENTS and ORDRE_CLASSEMENTS.index(c) >= seuil for c in classements if c)


def _enregistrer(driver, nom):
    os.makedirs(DOSSIER_ECHANTILLON, exist_ok=True)
    chemin = os.path.join(DOSSIER_ECHANTILLON, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(driver.page_source)
    return chemin


def _attendre(driver, selecteur, delai=15):
    try:
        WebDriverWait(driver, delai).until(EC.presence_of_element_located((By.CSS_SELECTOR, selecteur)))
        return True
    except TimeoutException:
        return False


def identite(soup):
    """nom, club et catégorie affichés en tête de la fiche joueur (au mieux)"""
    titre = soup.find(attrs={"data-testid": "hero-title"})
    if titre is None:
        return {"nom": None, "categorie": None, "club": None}
    # en-tête constaté : « Nom | licence | catégorie | club »
    morceaux = [m for m in titre.parent.get_text("|", strip=True).split("|") if m.strip()]
    autres = [m for m in morceaux[1:] if not re.fullmatch(r"\d{6,}", m)]
    return {"nom": morceaux[0], "categorie": autres[0] if autres else None, "club": autres[1] if len(autres) > 1 else None}


def lire_joueur(driver, licence, nom=None):
    """classement semaine par semaine + résultats depuis 2017 (3 tableaux) d'un joueur public"""
    import statsJoueurs as sj
    debut = time.time()
    sj._charger_page_joueur(driver, f"https://myffbad.fr/joueur/{licence}/classement-historique")
    sj.expand_all_sections(driver)

    # évolution du classement : tout l'historique (« Voir plus » s'il y en a)
    sj.charger_tous_les_resultats(driver, container_testid="player-classement-evolution", max_clics=300)
    evolution = sj._parse_evolution_with_retry(driver)
    soup = sj._soup(driver)
    ident = identite(soup)
    nom = nom or ident["nom"]
    _enregistrer(driver, f"joueur_{licence}_evolution.html")

    # résultats depuis 2017, tableau par tableau
    sj.click_buttons_by_text(driver, "Depuis 2017", container_testid="seasons-buttons")
    evenements = []
    for tableau in TABLEAUX:
        if tableau != "Simple":
            sj.click_buttons_by_text(driver, tableau, container_testid="player-results")
        sj.charger_tous_les_resultats(driver, max_clics=300)
        lus = sj._stabilise(lambda: parse_resultats_historique(sj._soup(driver), nom),
                            lambda evs: sum(len(e["matchs"]) for e in evs), 6, 0.5)
        _enregistrer(driver, f"joueur_{licence}_resultats_{tableau.lower()}.html")
        for e in lus:
            e["tableau"] = tableau
        evenements += lus

    return {
        "licence": licence, "nom": nom, "identite": ident,
        "evolution": evolution, "evenements": evenements,
        "duree_s": round(time.time() - debut, 1),
    }


def lire_competition(driver, tournoi_id):
    """fiche d'une compétition : page brute enregistrée, et ce qu'on sait déjà en extraire"""
    driver.get(f"https://myffbad.fr/tournoi/resultats/{tournoi_id}")
    _attendre(driver, "[data-testid='hero-title']")
    time.sleep(1.5)
    _enregistrer(driver, f"competition_{tournoi_id}.html")
    soup = BeautifulSoup(driver.page_source, "html.parser")
    titre = soup.find(attrs={"data-testid": "hero-title"})
    texte = soup.get_text("\n", strip=True)
    # repères à confirmer : on garde les lignes qui suivent les libellés utiles
    reperes = {}
    lignes = texte.split("\n")
    for i, l in enumerate(lignes):
        for cle in ("Organisateur", "Club organisateur", "Lieu", "Adresse", "Date", "Séries", "Tableaux", "Inscrits", "Juge-arbitre"):
            if l.strip().rstrip(" :").lower() == cle.lower() and i + 1 < len(lignes):
                reperes.setdefault(cle, lignes[i + 1])
    onglets = [b.get_text(" ", strip=True) for b in soup.find_all(attrs={"data-testid": "button"})]
    return {"id": tournoi_id, "titre": titre.get_text(" ", strip=True) if titre else None,
            "reperes": reperes, "onglets": [o for o in onglets if o][:30],
            "testids": sorted({e["data-testid"] for e in soup.find_all(attrs={"data-testid": True})})}


def choisir_competitions(joueurs):
    """quelques compétitions variées : tournois récents et anciens, une rencontre d'interclubs"""
    vus, ic, tournois = set(), [], []
    for j in joueurs:
        for e in j["evenements"]:
            tid = next((m.get("tournoi_id") for m in e["matchs"] if m.get("tournoi_id")), None)
            if not tid or tid in vus:
                continue
            vus.add(tid)
            (ic if e["est_interclub"] else tournois).append((e["date"], tid))
    tournois.sort()
    pris = tournois[:2] + tournois[-4:] + tournois[len(tournois) // 2:len(tournois) // 2 + 1] + ic[:1]
    return list(dict.fromkeys(t for _, t in pris))[:MAX_COMPETITIONS_ECHANTILLON]


def bilan(joueurs, competitions):
    """ce qu'on a et ce qui manque, pour décider du run complet"""
    print("\n==== bilan de l'échantillon ====")
    for j in joueurs:
        matchs = [m for e in j["evenements"] for m in e["matchs"]]
        par_tableau = {t: sum(len(e["matchs"]) for e in j["evenements"] if e["tableau"] == t) for t in TABLEAUX}
        dates = [e["date"] for e in j["evenements"]]
        evo = j["evolution"]
        print(f"- {j['nom']} : {len(j['evenements'])} événements, {len(matchs)} matchs {par_tableau}, "
              f"{len(evo)} semaines de classement ({evo[-1]['date'] if evo else '?'} -> {evo[0]['date'] if evo else '?'}), "
              f"en {j['duree_s']} s")
        print(f"    événements du {min(dates) if dates else '?'} au {max(dates) if dates else '?'} ; "
              f"avec lien compétition : {sum(1 for m in matchs if m.get('tournoi_id'))}/{len(matchs)} ; "
              f"club du joueur : {sum(1 for m in matchs if m.get('mes_clubs'))}/{len(matchs)} ; "
              f"licence partenaire : {sum(1 for m in matchs if m.get('partenaire_licence'))}/{sum(1 for m in matchs if m.get('partenaire_nom'))} ; "
              f"licences adverses : {sum(1 for m in matchs if any(m.get('licences_adverses') or []))}/{len(matchs)}")
        clubs = sorted({c for m in matchs for c in (m.get("mes_clubs") or [])[:1]})
        print(f"    clubs successifs vus : {clubs}")
    for c in competitions:
        print(f"- compétition {c['id']} : {c['titre']} ; repères {c['reperes'] or 'AUCUN (parseur à écrire)'}")
    moyenne = sum(j["duree_s"] for j in joueurs) / max(1, len(joueurs))
    print(f"\nTemps moyen par joueur : {moyenne:.0f} s -> 1 000 joueurs ~ {moyenne * 1000 / 3600:.0f} h, "
          f"5 000 joueurs ~ {moyenne * 5000 / 3600:.0f} h (hors fiches de compétition).")


def echantillon(licences):
    import roster
    import statsJoueurs as sj
    with roster.new_session() as session:
        tous = roster.build_players(session)
    publics = {j["Licence"]: j for j in tous if not j.get("Prive")}
    if licences:
        prives = [l for l in licences if l not in publics and any(j["Licence"] == l for j in tous)]
        if prives:
            print(f"Ignorés (profil privé) : {prives}")
        cibles = [publics.get(l, {"Licence": l, "Nom": None}) for l in licences if l not in prives]
    else:
        classes = sorted((j for j in publics.values() if assez_classe((j.get("Classement Actuel") or {}).values())),
                         key=lambda j: -max(v or 0 for v in j["Points Actuel"].values()))
        cibles = [classes[0], classes[len(classes) // 2], classes[-1]] if len(classes) >= 3 else classes
    print("Échantillon : " + ", ".join(f"{c['Nom'] or c['Licence']}" for c in cibles))

    licence, mot_de_passe = sj.get_credentials()
    driver = sj.new_driver()
    joueurs, competitions = [], []
    try:
        if not sj.login(driver, licence, mot_de_passe):
            print("Connexion échouée.")
            sys.exit(1)
        for c in cibles:
            j = lire_joueur(driver, c["Licence"], c.get("Nom"))
            print(f"  {j['nom']} : {len(j['evenements'])} événements, {len(j['evolution'])} semaines de classement ({j['duree_s']} s)")
            joueurs.append(j)
        for tid in choisir_competitions(joueurs):
            competitions.append(lire_competition(driver, tid))
            print(f"  compétition {tid} : {competitions[-1]['titre']}")
    finally:
        driver.quit()

    chemin = os.path.join(APP_DIR, FICHIER_ECHANTILLON)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"genere_le": datetime.now().strftime("%Y-%m-%dT%H:%M"), "joueurs": joueurs, "competitions": competitions},
                  f, ensure_ascii=False, indent=1, default=str)
    bilan(joueurs, competitions)
    print(f"\n{chemin} écrit ; pages brutes dans {DOSSIER_ECHANTILLON}")


if __name__ == "__main__":
    if "--echantillon" in sys.argv:
        echantillon([a for a in sys.argv[1:] if re.fullmatch(r"\d+", a)])
    else:
        print(__doc__)
