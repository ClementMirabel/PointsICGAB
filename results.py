"""
Parsing des sections de la page joueur qui nécessitent une connexion
(Résultats de la saison, Évolution du classement).

Ces fonctions travaillent sur du HTML déjà chargé (BeautifulSoup), obtenu
via Selenium après connexion (voir statsJoueurs.py). Le format est validé
contre des dumps réels enregistrés dans debug/ (voir tests_results.py).
"""
import re
from datetime import date

MY_CLUB = "GAB38"

# "GAB38" -> "38-GAB-<n>" : c'est sous cette forme que le site désigne une
# équipe du club dans la colonne rencontre d'un interclub, ex.
# "38-GAB-3 contre 74-ABC-2" (vérifié sur les dumps de debug/).
_EQUIPE_CLUB = re.compile(
    rf"(?<![\w-]){re.escape(MY_CLUB[-2:])}-{re.escape(MY_CLUB[:-2])}-(\d+)(?![\w-])")


def equipe_club(rencontre):
    """Numéro de l'équipe du club dans une rencontre d'interclub
    ("38-GAB-3 contre 74-ABC-2" -> 3), None si le club n'y figure pas
    (joueur prêté à un autre club, format inattendu)."""
    m = _EQUIPE_CLUB.search(rencontre or "")
    return int(m.group(1)) if m else None


def _parse_date_slash(text):
    """'01/09/2026' -> date(2026, 9, 1)."""
    jour, mois, annee = text.split("/")
    return date(int(annee), int(mois), int(jour))


def _parse_date_iso(text):
    """'2026-09-01' -> date(2026, 9, 1)."""
    annee, mois, jour = text.split("-")
    return date(int(annee), int(mois), int(jour))


def _dernier_span(cell):
    """Texte du dernier <span> d'une cellule, ou le texte brut de la cellule
    s'il n'y a pas de <span> (voir parse_journal_complet - une cellule peut
    empiler plusieurs <span>, un par résultat regroupé sur la même
    semaine)."""
    spans = cell.find_all("span")
    return spans[-1].get_text(strip=True) if spans else cell.get_text(strip=True)


def _somme_spans(cell):
    """Somme des valeurs numériques de tous les <span> d'une cellule (voir
    parse_journal_complet). None si aucune valeur numérique trouvée."""
    valeurs = []
    for span in (cell.find_all("span") or [cell]):
        try:
            valeurs.append(float(span.get_text(strip=True)))
        except ValueError:
            continue
    return sum(valeurs) if valeurs else None


def parse_journal_complet(soup):
    """Panel "Nombre de points / Classement" en mode tableau (bouton "Journal
    de suivi" cliqué, data-testid='player-ranking-elo'), pour le tableau
    (Simple/Double/Mixte) actuellement affiché -> liste de {date, points,
    cote}, une entrée par ligne du journal. [] si le bouton "Journal de
    suivi" n'a pas été cliqué (la section est encore en mode graphique) ou
    si le tableau est vide.

    Une ligne peut regrouper PLUSIEURS résultats de la même semaine
    (constaté sur un joueur actif : plusieurs <span> empilés dans les
    cellules Date/Commentaire/Points, mais une seule Cote résultante pour
    toute la ligne) - la date de cette ligne, sans grande importance ici
    (elle ne sert à aucun calcul), prend le dernier <span> ; les points
    prennent la SOMME de tous les <span> (vérifié : le total colle
    exactement à la variation de cote entre deux lignes consécutives, ex.
    35+92+35=162 pour une ligne où la cote est passée de 2268 à 2430).
    Concaténer bêtement le texte de la cellule (l'ancienne approche) cassait
    le parsing de points ET faisait échouer le parsing de la date (qui
    devenait illisible), perdant silencieusement la ligne entière.

    Plus fin que parse_classement_evolution (qui n'a qu'une poignée de
    points de mesure sur toute la saison, une tous les ~2 mois environ) -
    sert à calculer des stats (min/max/moyenne de cote) sur la saison en
    cours plutôt que juste deux points (1er septembre et aujourd'hui)."""
    section = soup.find(attrs={"data-testid": "player-ranking-elo"})
    if section is None:
        return []
    table = section.find(attrs={"data-testid": "table"})
    if table is None:
        return []
    tbody = table.find("tbody")
    if tbody is None:
        return []

    entries = []
    for row in tbody.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 8:
            continue
        try:
            entry_date = _parse_date_iso(_dernier_span(cells[2]))
        except ValueError:
            continue
        points = _somme_spans(cells[6])
        try:
            cote = float(cells[7].get_text(strip=True))
        except ValueError:
            cote = None
        entries.append({"date": entry_date, "points": points, "cote": cote})
    return entries


def parse_classement_evolution(soup):
    """Panel "Évolution classement" (data-testid='player-classement-
    evolution', page /joueur/<licence>/classement-historique) -> liste de
    {date, Simple: {rang, classement, points}, Double: {...}, Mixte: {...}}
    triée du plus récent au plus ancien (ordre du site). Identique quel que
    soit l'état des boutons Simple/Double/Mixte de la page (vérifié) : les
    3 tableaux sont toujours présents sur chaque ligne."""
    section = soup.find(attrs={"data-testid": "player-classement-evolution"})
    if section is None:
        return []
    table = section.find(attrs={"data-testid": "table"})
    if table is None:
        return []
    tbody = table.find("tbody")
    if tbody is None:
        return []

    entries = []
    for row in tbody.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 4:
            continue
        try:
            entry = {"date": _parse_date_slash(cells[0].get_text(strip=True))}
        except ValueError:
            continue

        for i, tableau in enumerate(("Simple", "Double", "Mixte"), start=1):
            texte = cells[i].get_text(" ", strip=True)
            badge = cells[i].find(attrs={"data-testid": "badge-ranking"})
            rang = None
            premier_mot = texte.split(" ", 1)[0] if texte else ""
            if premier_mot.isdigit():
                rang = int(premier_mot)
            points_match = re.search(r"([\d.]+)\s*points", texte)
            entry[tableau] = {
                "rang": rang,
                "classement": badge.get_text(strip=True) if badge else None,
                "points": float(points_match.group(1)) if points_match else None,
            }
        entries.append(entry)
    return entries


def find_september_1(entries, annee):
    """Ligne du 1er septembre <annee> (départ de saison) dans la liste
    renvoyée par parse_classement_evolution, ou None si absente."""
    cible = date(annee, 9, 1)
    return next((e for e in entries if e["date"] == cible), None)


def parse_player_ranking_cards(soup):
    """Panneau "Nombre de points / Classement" (page principale du joueur,
    data-testid='player-ranking', une carte par tableau) -> {"Simple":
    {"points", "classement", "rang"}, "Double": {...}, "Mixte": {...}}.

    Source la plus directe possible pour la cote/le classement/le rang
    fédéral actuels : sur la page PRINCIPALE du joueur (déjà visitée, pas
    besoin de naviguer vers la page séparée classement-historique comme
    pour parse_classement_evolution), donc moins de points de défaillance
    - à privilégier comme source principale plutôt qu'en secours (la
    dernière ligne de l'historique de classement donne en théorie la même
    valeur, mais dépend d'une navigation + un panel supplémentaires qui
    peuvent échouer indépendamment)."""
    section = soup.find(attrs={"data-testid": "player-ranking"})
    if section is None:
        return {}

    resultat = {}
    for card in section.find_all(attrs={"data-testid": "player-ranking-card"}):
        h2 = card.find("h2")
        tableau = h2.get_text(strip=True) if h2 else None
        if tableau not in ("Simple", "Double", "Mixte"):
            continue
        recto = card.find(attrs={"data-testid": "player-ranking-card-recto-face"})
        if recto is None:
            continue

        points_div = recto.find("div", class_="text-5xl")
        points_text = points_div.get_text(strip=True) if points_div else ""
        badge = recto.find(attrs={"data-testid": "badge-ranking"})

        rang = None
        rang_bloc = recto.find(attrs={"data-testid": "player-ranks-federal"})
        if rang_bloc is not None:
            span = rang_bloc.find("span")
            rang_text = span.get_text(strip=True) if span else ""
            if rang_text.isdigit():
                rang = int(rang_text)

        resultat[tableau] = {
            "points": float(points_text) if points_text else None,
            "classement": badge.get_text(strip=True) if badge else None,
            "rang": rang,
        }
    return resultat


def _parse_score(score_table, mine_idx):
    """Table de score (data-testid='row-details-score') -> (sets_gagnes,
    sets_perdus, sets_detail) du point de vue de mon côté (mine_idx, 0 ou 1
    : PAS toujours la rangée du haut, voir _side_entries), ou None si
    illisible. sets_detail : liste de (mon_score, son_score) par set joué -
    sert à repérer les sets serrés (voir stats, indice de clutchness). Les
    scores non numériques (forfait...) sont ignorés set par set plutôt que
    de faire échouer tout le match."""
    if score_table is None:
        return None
    rows = score_table.find_all("tr")
    if len(rows) != 2:
        return None
    sides = [[c.get_text(strip=True) for c in r.find_all("td")] for r in rows]
    mine, theirs = sides[mine_idx], sides[1 - mine_idx]

    sets_gagnes = sets_perdus = 0
    sets_detail = []
    for m, t in zip(mine, theirs):
        try:
            m_val, t_val = int(m), int(t)
        except ValueError:
            continue
        sets_detail.append((m_val, t_val))
        if m_val > t_val:
            sets_gagnes += 1
        elif t_val > m_val:
            sets_perdus += 1
    if sets_gagnes == sets_perdus:
        return None  # score incomplet/illisible : match ignoré
    return sets_gagnes, sets_perdus, sets_detail


def _side_entries(div):
    """Un des deux blocs de row-details-name -> liste de (nom, est_moi,
    licence). est_moi=True si l'élément n'est pas un lien : le site ne
    linke jamais vers son propre profil, seulement vers celui des autres
    joueurs. licence=None pour "moi", ou si le lien ne suit pas le format
    /joueur/<licence>."""
    entries = []
    for el in div.find_all(["a", "span"], recursive=False):
        text = el.get_text(strip=True)
        if not text:
            continue
        licence = None
        if el.name == "a":
            href = el.get("href", "")
            if href.startswith("/joueur/"):
                licence = href.rsplit("/", 1)[-1]
        entries.append((text, el.name != "a", licence))
    return entries


def _side_clubs(div):
    return [a.get_text(strip=True) for a in div.find_all("a")]


def _normalise_nom(nom):
    return " ".join(nom.upper().split())


def _trouve_par_nom(sides, mon_nom):
    """Index du côté (ou de l'entrée) dont un des noms correspond à
    `mon_nom` (comparaison insensible à la casse/espaces), ou None."""
    if not mon_nom:
        return None
    cible = _normalise_nom(mon_nom)
    for i, side in enumerate(sides):
        if any(_normalise_nom(nom) == cible for nom, _, _ in side):
            return i
    return None


def _side_valeurs(div):
    """Valeurs numériques (peuvent être négatives) d'un des deux blocs d'une
    cellule "par côté" (row-details-points : points de cote gagnés/perdus ;
    row-details-rate : cote au moment du match). Autant de valeurs que
    d'entrées côté (1 en simple, 2 en double/mixte, souvent identiques pour
    row-details-points - même match, même résultat pour les 2 coéquipiers)."""
    valeurs = []
    for span in div.find_all("span"):
        try:
            valeurs.append(int(span.get_text(strip=True)))
        except ValueError:
            continue
    return valeurs


def parse_match_row(tr, mon_nom=None):
    """Une ligne <tr> de row-details (un match) -> dict, ou None si la ligne
    n'a pas de score exploitable (bye, forfait non chiffré...).

    Important : le site liste toujours le côté vainqueur en premier (rangée
    du haut), pas "moi" en premier. "moi" est identifié en priorité par
    correspondance de nom avec `mon_nom` (le nom du joueur dont on scrape
    la page, connu via le roster) ; à défaut, on retombe sur l'absence de
    lien (voir _side_entries - le site ne linke normalement pas vers son
    propre profil). Ce repli peut se tromper quand un AUTRE joueur (souvent
    hors-club ou invité) n'a pas non plus de profil "linkable" - constaté
    sur des matchs Mixte où l'adversaire ressortait comme "moi". D'où la
    priorité au nom quand on le connaît.

    Un tournoi/poule qui contient plusieurs matchs a sa dernière cellule
    (row-details-action, le lien "Voir la compétition") en rowspan sur
    toute la poule : elle n'apparaît QUE sur la première ligne <tr> du
    groupe (9 cellules), les suivantes n'en ont que 8. Un <tr> à 8 cellules
    est donc un match tout à fait valide, juste sans lien de compétition
    direct (tournoi_id reste None pour lui - sans conséquence : voir
    stats.build_tournois, qui ne cherche qu'UN match avec tournoi_id non
    None dans tout l'événement pour dédoublonner).
    """
    cells = tr.find_all("td", recursive=False)
    if len(cells) < 8:
        return None

    tour = cells[1].get_text(strip=True)

    club_div = cells[2].find(attrs={"data-testid": "row-details-club"})
    club_sides = club_div.find_all("div", recursive=False) if club_div else []
    clubs = [_side_clubs(side) for side in club_sides]

    name_div = cells[6].find(attrs={"data-testid": "row-details-name"})
    name_sides = name_div.find_all("div", recursive=False) if name_div else []
    entries = [_side_entries(side) for side in name_sides]

    mine_idx = _trouve_par_nom(entries, mon_nom)
    if mine_idx is None:
        mine_idx = next((i for i, side in enumerate(entries) if any(is_me for _, is_me, _ in side)), None)
    if mine_idx is None or len(entries) != 2:
        return None  # ne devrait pas arriver : on visite toujours sa propre page
    opp_idx = 1 - mine_idx
    mine_clubs = clubs[mine_idx] if len(clubs) > mine_idx else []

    # partenaire (double uniquement) : l'autre entrée de mon côté, celle qui
    # n'est pas "moi". None en simple (une seule entrée de mon côté).
    mine_side = entries[mine_idx]
    if mon_nom:
        cible = _normalise_nom(mon_nom)
        me_pos = next((i for i, (nom, _, _) in enumerate(mine_side) if _normalise_nom(nom) == cible), None)
    else:
        me_pos = None
    if me_pos is None:
        me_pos = next((i for i, (_, is_me, _) in enumerate(mine_side) if is_me), None)
    if me_pos is None:
        return None  # ne devrait vraiment pas arriver
    partner_pos = next((i for i in range(len(mine_side)) if i != me_pos), None)
    # anomalie constatée sur le site : parfois les deux entrées d'un même
    # côté ressortent "moi" (aucun lien) - on se retrouverait avec
    # partenaire = moi-même. On préfère ignorer le partenaire plutôt que de
    # mal l'attribuer.
    if partner_pos is not None and mine_side[partner_pos][0] == mine_side[me_pos][0]:
        partner_pos = None
    partenaire_nom = mine_side[partner_pos][0] if partner_pos is not None else None
    partenaire_licence = mine_side[partner_pos][2] if partner_pos is not None else None
    partenaire_club = (mine_clubs[partner_pos]
                        if partner_pos is not None and len(mine_clubs) > partner_pos else None)

    score = _parse_score(cells[7].find(attrs={"data-testid": "row-details-score"}), mine_idx)
    if score is None:
        return None
    sets_gagnes, sets_perdus, sets_detail = score

    points_div = cells[3].find(attrs={"data-testid": "row-details-points"})
    points_sides = points_div.find_all("div", recursive=False) if points_div else []
    points_valeurs = [_side_valeurs(side) for side in points_sides]
    points_cote = (points_valeurs[mine_idx][0]
                    if len(points_valeurs) > mine_idx and points_valeurs[mine_idx] else None)

    # cote de chaque côté AU MOMENT DU MATCH (row-details-rate) - sert à
    # repérer la meilleure victoire/pire défaite de la saison (adversaire le
    # mieux/moins bien classé) et la force du calendrier affronté. La mienne
    # est prise à la position me_pos (comme le nom), celle de l'adversaire
    # est la moyenne des deux joueurs du côté adverse en double/mixte.
    rate_div = cells[5].find(attrs={"data-testid": "row-details-rate"})
    rate_sides = rate_div.find_all("div", recursive=False) if rate_div else []
    rate_valeurs = [_side_valeurs(side) for side in rate_sides]
    ma_cote = (rate_valeurs[mine_idx][me_pos]
               if len(rate_valeurs) > mine_idx and len(rate_valeurs[mine_idx]) > me_pos else None)
    adversaire_cote = None
    if len(rate_valeurs) > opp_idx and rate_valeurs[opp_idx]:
        adversaire_cote = sum(rate_valeurs[opp_idx]) / len(rate_valeurs[opp_idx])

    tournoi_id = None
    if len(cells) > 8:
        action = cells[8].find(attrs={"data-testid": "row-details-action"})
        if action is not None:
            href = action.get("href", "")
            if href.startswith("/tournoi/resultats/"):
                tournoi_id = href.rsplit("/", 1)[-1]

    return {
        "tour": tour,
        "mes_clubs": mine_clubs,
        "clubs_adverses": clubs[opp_idx] if len(clubs) > opp_idx else [],
        "mes_noms": [n for n, _, _ in entries[mine_idx]],
        "partenaire_nom": partenaire_nom,
        "partenaire_licence": partenaire_licence,
        "partenaire_club": partenaire_club,
        "noms_adverses": [n for n, _, _ in entries[opp_idx]],
        "sets_gagnes": sets_gagnes,
        "sets_perdus": sets_perdus,
        "sets_detail": sets_detail,
        "victoire": sets_gagnes > sets_perdus,
        "points_cote": points_cote,
        "ma_cote": ma_cote,
        "adversaire_cote": adversaire_cote,
        "tournoi_id": tournoi_id,
    }


def parse_results(soup, mon_nom=None, historique=False):
    """Section "Résultats" (data-testid='player-results') pour le tableau
    actuellement affiché (Simple/Double/Mixte) -> liste d'événements, chacun
    avec ses matchs imbriqués. Un "événement" est soit une rencontre
    d'Interclubs (evenement commence par "Interclubs"), soit un tournoi
    individuel. `mon_nom` (nom du joueur dont on scrape la page, ex:
    player["Nom"] du roster) permet d'identifier "moi" de façon fiable dans
    chaque match - voir parse_match_row. `historique` : page
    classement-historique, dont les lignes d'événement n'ont que 4 cellules
    (pas de colonne des points)."""
    section = soup.find(attrs={"data-testid": "player-results"})
    if section is None:
        return []
    table = section.find(attrs={"data-testid": "table"})
    if table is None:
        return []
    tbody = table.find("tbody")
    if tbody is None:
        return []

    events = []
    pending_event = None
    for row in tbody.find_all("tr", recursive=False):
        cells = row.find_all("td", recursive=False)
        if len(cells) >= (4 if historique else 5):
            # ligne d'événement (date / évènement / tableau / points / action)
            evenement = cells[1].get_text(strip=True)
            pending_event = {
                "date": cells[0].get_text(strip=True),
                "evenement": evenement,
                "est_interclub": evenement.startswith("Interclubs"),
                "tableau_ou_rencontre": cells[2].get_text(strip=True),
                "points": "" if historique else cells[3].get_text(strip=True),
                # triangle orange "Résultat en attente, intégré le 13/12/2026" :
                # compté comme les autres, mais ses points peuvent encore changer
                "en_attente": any("en attente" in x["title"].lower() for x in cells[3].find_all(title=True)),
                "matchs": [],
            }
            events.append(pending_event)
            continue

        # ligne de détail (row-details), rattachée au dernier événement lu
        detail = row.find(attrs={"data-testid": "row-details"})
        if detail is None or pending_event is None:
            continue
        detail_table = detail.find(attrs={"data-testid": "table"})
        if detail_table is None:
            continue
        detail_tbody = detail_table.find("tbody")
        if detail_tbody is None:
            continue
        for match_tr in detail_tbody.find_all("tr", recursive=False):
            match = parse_match_row(match_tr, mon_nom)
            if match is not None:
                pending_event["matchs"].append(match)

    return events
