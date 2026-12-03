"""Historique complet des résultats des joueurs du club depuis 2017
(page myffbad /joueur/<licence>/classement-historique, onglet « Depuis
2017 »), pour le jeu Gabiste Simulateur : tournois récurrents, adversaires
fréquents (avec leur club), habitudes de déplacement.

Script séparé de l'export hebdomadaire : il ne touche ni à statsJoueurs.json
ni au workflow. Il réutilise la connexion et la navigation de
statsJoueurs.py, et le parseur de lignes de match de results.py.

    python historique_joueurs.py                    # tous les joueurs classés au profil public
    python historique_joueurs.py 06627061 00123456  # juste ces licences (test rapide)
    python historique_joueurs.py --depuis-debug     # relit les pages de debug/ (sans connexion)

Sortie : historique_joueurs.json (non versionné). Les joueurs au profil privé
sont ignorés ; le fichier garde les licences pour le rapprochement, le jeu
les retire à l'import.
"""
import glob
import json
import os
import re
import sys
from datetime import datetime

from bs4 import BeautifulSoup

import results

APP_DIR = os.path.dirname(os.path.abspath(__file__))
FICHIER = "historique_joueurs.json"
TABLEAUX = ("Simple", "Double", "Mixte")


def _badges(cellule):
    """classements de chaque côté d'un match (row-details-ranking) : [[classements du côté 1], [côté 2]]"""
    div = cellule.find(attrs={"data-testid": "row-details-ranking"}) if cellule else None
    if div is None:
        return []
    return [[b.get_text(strip=True) for b in cote.find_all(attrs={"data-testid": "badge-ranking"})]
            for cote in div.find_all("div", recursive=False)]


def parse_resultats_historique(soup, mon_nom):
    """Panneau « Résultats » de la page classement-historique pour le tableau
    affiché : comme results.parse_results, mais les lignes d'événement n'ont
    que 4 cellules (date, événement, tableau ou rencontre, action), sans la
    colonne des points. Chaque match garde aussi le classement des
    adversaires au moment du match."""
    section = soup.find(attrs={"data-testid": "player-results"})
    table = section.find(attrs={"data-testid": "table"}) if section else None
    tbody = table.find("tbody") if table else None
    if tbody is None:
        return []
    evenements, courant = [], None
    for ligne in tbody.find_all("tr", recursive=False):
        cellules = ligne.find_all("td", recursive=False)
        if len(cellules) >= 4:
            nom = cellules[1].get_text(strip=True)
            courant = {
                "date": cellules[0].get_text(strip=True),
                "evenement": nom,
                "est_interclub": nom.startswith("Interclubs"),
                "tableau_ou_rencontre": cellules[2].get_text(strip=True),
                "matchs": [],
            }
            evenements.append(courant)
            continue
        detail = ligne.find(attrs={"data-testid": "row-details"})
        if detail is None or courant is None:
            continue
        corps = detail.find(attrs={"data-testid": "table"})
        corps = corps.find("tbody") if corps else None
        if corps is None:
            continue
        for tr in corps.find_all("tr", recursive=False):
            match = results.parse_match_row(tr, mon_nom)
            if match is None:
                continue
            cellules_match = tr.find_all("td", recursive=False)
            badges = _badges(cellules_match[4] if len(cellules_match) > 4 else None)
            # parse_match_row repère « moi » ; l'autre côté est l'adversaire
            mien = 0 if match["mes_noms"] and badges and len(badges) == 2 and _meme_cote(tr, match["mes_noms"], 0) else 1
            match["classements_adverses"] = badges[1 - mien] if len(badges) == 2 else []
            courant["matchs"].append(match)
    return evenements


def _meme_cote(tr, mes_noms, indice):
    """le côté `indice` (0 ou 1) d'une ligne de match est-il celui du joueur ?"""
    div = tr.find(attrs={"data-testid": "row-details-name"})
    cotes = div.find_all("div", recursive=False) if div else []
    if len(cotes) <= indice:
        return False
    texte = cotes[indice].get_text(" ", strip=True)
    return any(nom in texte for nom in mes_noms)


def _date_iso(texte):
    """« 04 janvier 2026 » -> « 2026-01-04 » (None si illisible)"""
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    m = re.match(r"(\d{1,2})\s+(\S+)\s+(\d{4})", texte.strip())
    if not m or m.group(2).lower() not in mois:
        return None
    return f"{m.group(3)}-{mois.index(m.group(2).lower()) + 1:02d}-{int(m.group(1)):02d}"


def resumer(evenements, tableau):
    """événements myffbad -> forme compacte pour le jeu (date ISO, tableau, matchs utiles)"""
    sortie = []
    for e in evenements:
        sortie.append({
            "date": _date_iso(e["date"]) or e["date"],
            "evenement": e["evenement"],
            "interclub": e["est_interclub"],
            "tableau": tableau,
            "serie": e["tableau_ou_rencontre"],
            "matchs": [{
                "adversaires": m["noms_adverses"],
                "clubs": m["clubs_adverses"],
                "classements": m.get("classements_adverses", []),
                "cote": m["adversaire_cote"],
                "partenaire": m["partenaire_nom"],
                "victoire": m["victoire"],
                "tour": m["tour"],
            } for m in e["matchs"]],
        })
    return sortie


# ---------------------------------------------------------------- navigation (myffbad)

def scrape_historique(driver, joueur):
    """les résultats des 3 tableaux depuis 2017 d'un joueur (profil public)"""
    import statsJoueurs as sj
    sj._charger_page_joueur(driver, f"https://myffbad.fr/joueur/{joueur['Licence']}/classement-historique")
    sj.expand_section_by_text(driver, "Résultats")
    sj.click_buttons_by_text(driver, "Depuis 2017", container_testid="seasons-buttons")
    evenements = []
    for tableau in TABLEAUX:
        if tableau != "Simple":
            sj.click_buttons_by_text(driver, tableau, container_testid="player-results")
        # tout l'historique : beaucoup plus de « Voir plus » qu'une saison
        sj.charger_tous_les_resultats(driver, max_clics=300)
        lus = sj._stabilise(lambda: parse_resultats_historique(sj._soup(driver), joueur["Nom"]),
                            lambda evs: sum(len(e["matchs"]) for e in evs), 6, 0.5)
        evenements += resumer(lus, tableau)
    return evenements


def ecrire(joueurs, chemin=None):
    chemin = chemin or os.path.join(APP_DIR, FICHIER)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"genere_le": datetime.now().strftime("%Y-%m-%dT%H:%M"), "joueurs": joueurs}, f, ensure_ascii=False)
    nb = sum(len(j["evenements"]) for j in joueurs)
    print(f"{chemin} : {len(joueurs)} joueur(s), {nb} événement(s).")


def depuis_debug():
    """relit les pages enregistrées dans debug/ (une saison chacune), pour tester sans connexion"""
    joueurs = {}
    for chemin in sorted(glob.glob(os.path.join(APP_DIR, "debug", "joueur_*_historique_*.html"))):
        licence, tableau = re.search(r"joueur_(\d+)_historique_(\w+)\.html", chemin).groups()
        soup = BeautifulSoup(open(chemin, encoding="utf-8", errors="replace").read(), "html.parser")
        nom = soup.find(attrs={"data-testid": "hero-title"})
        nom = nom.get_text(" ", strip=True) if nom else None
        j = joueurs.setdefault(licence, {"Licence": licence, "Nom": nom, "evenements": []})
        j["evenements"] += resumer(parse_resultats_historique(soup, nom), tableau.capitalize())
    return list(joueurs.values())


def main(licences):
    import roster
    import statsJoueurs as sj
    with roster.new_session() as session:
        joueurs = roster.build_players(session)
    joueurs = [j for j in joueurs if not j.get("Prive")]
    if licences:
        joueurs = [j for j in joueurs if j["Licence"] in licences]
    else:
        # les joueurs classés (au moins un classement au-dessus de P12)
        joueurs = [j for j in joueurs if any(c and c not in ("P12", "NC") for c in (j.get("Classement Actuel") or {}).values())]
    print(f"{len(joueurs)} joueur(s) à relire.")
    if not joueurs:
        print("Aucun joueur public classé trouvé dans le roster : rien à relire.")
        return
    licence, mot_de_passe = sj.get_credentials()
    driver = sj.new_driver()
    sortie = []
    try:
        if not sj.login(driver, licence, mot_de_passe):
            print("Connexion échouée.")
            sys.exit(1)
        for i, j in enumerate(joueurs, 1):
            try:
                evenements = scrape_historique(driver, j)
            except Exception as e:  # un joueur en échec n'arrête pas le run
                print(f"  {j['Nom']} : échec ({e})")
                continue
            print(f"[{i}/{len(joueurs)}] {j['Nom']} : {len(evenements)} événement(s)")
            sortie.append({"Licence": j["Licence"], "Nom": j["Nom"], "Sexe": j.get("Sexe"), "evenements": evenements})
    finally:
        driver.quit()
    ecrire(sortie)


if __name__ == "__main__":
    if "--depuis-debug" in sys.argv:
        ecrire(depuis_debug())
    else:
        main([a for a in sys.argv[1:] if a.isdigit()])
