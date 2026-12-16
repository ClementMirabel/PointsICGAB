"""
Saisons passées des joueurs suivis (les deux précédentes), pour comparer leur
activité et leurs résultats d'une année sur l'autre.

Une saison terminée ne change plus : chaque joueur n'est lu qu'une fois sur
myffbad (page /joueur/<licence>/classement-historique, bouton « Depuis
<année> »), puis gardé dans saisons_passees.json.gz (branche "donnees"). Un
export ne lit donc que les nouveaux joueurs suivis et, en septembre, tout le
monde une fois pour la saison qui vient de se terminer.

Fichier : {"v": 1, "joueurs": {licence: {"2025": [match, ...], ...}}}, la
saison étant désignée par son année de septembre. Un match est une liste
(voir CHAMPS) ; les licences sont celles des joueurs, sans leur nom.
"""
import gzip
import hashlib
import json
import os
import re
import time
from datetime import date

import results
import stats

FICHIER = "saisons_passees.json.gz"
NB_SAISONS = 2
TABLEAUX = ("Simple", "Double", "Mixte")
CHAMPS = ("date", "tableau", "victoire", "interclub", "interne", "ma_cote", "cote_adverse", "evenement", "cle")
# au plus une heure de lecture par export : le reste attend le suivant
DUREE_MAX = 3600


def annees(annee_courante):
    """saisons passées à comparer, de la plus récente à la plus ancienne"""
    return [annee_courante - i for i in range(1, NB_SAISONS + 1)]


def saison_de(iso):
    """année de septembre de la saison d'une date AAAA-MM-JJ"""
    an, mois = int(iso[:4]), int(iso[5:7])
    return an if mois >= 9 else an - 1


# ---------------------------------------------------------------- fichier

def charger(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("joueurs"), dict):
            return d
    except (OSError, ValueError, EOFError):
        pass
    return {"v": 1, "joueurs": {}}


def sauver(hist, path):
    # mtime=0 : contenu identique -> fichier identique (pas de commit inutile)
    texte = json.dumps(hist, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    with open(path, "wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", compresslevel=9, mtime=0) as z:
        z.write(texte.encode("utf-8"))


# ---------------------------------------------------------------- matchs

def cle_match(jour, evenement, tableau, adversaires, score):
    """la même pour deux partenaires du club : leur double ne compte qu'une fois pour le club"""
    brut = "#".join([jour, evenement, tableau, "|".join(sorted(adversaires)), score])
    return hashlib.md5(brut.encode("utf-8")).hexdigest()[:8]


def ligne(jour, tableau, victoire, interclub, interne, ma_cote, cote_adverse, evenement, adversaires, sets):
    score = " ".join(f"{a}-{b}" for a, b in sets)
    arrondi = lambda v: round(v) if v else None  # 0 = cote inconnue
    return [jour, tableau[0], int(bool(victoire)), int(bool(interclub)), int(bool(interne)),
            arrondi(ma_cote), arrondi(cote_adverse), evenement, cle_match(jour, evenement, tableau, adversaires, score)]


def date_iso(texte):
    """« 04 janvier 2026 » ou « 04 to 05 janvier 2026 » -> AAAA-MM-JJ (première date complète), None si illisible"""
    for jour, mois, an in re.findall(r"(\d{1,2})\s+(\S+)\s+(\d{4})", texte or ""):
        if mois.lower() in stats.MOIS_FR:
            return date(int(an), stats.MOIS_FR[mois.lower()], int(jour)).isoformat()
    return None


def par_saison(events_par_tableau, voulues):
    """événements lus sur la page historique -> {"2025": [matchs], ...} pour les saisons voulues
    (liste vide si aucun match : la saison est lue, on n'y revient pas). Un tournoi affiché deux
    fois par le site (constaté) n'est compté qu'une fois."""
    out = {str(a): [] for a in voulues}
    vus = set()
    for tableau, events in events_par_tableau.items():
        for e in events:
            jour = date_iso(e["date"])
            if jour is None or str(saison_de(jour)) not in out:
                continue
            for m in e["matchs"]:
                cle = (jour, e["evenement"], tableau, m["tour"], tuple(m["noms_adverses"]), str(m["sets_detail"]))
                if cle in vus:
                    continue
                vus.add(cle)
                club = results.MY_CLUB
                interne = bool(m["clubs_adverses"]) and all(c == club for c in m["clubs_adverses"]) and club in m["mes_clubs"]
                out[str(saison_de(jour))].append(ligne(jour, tableau, m["victoire"], e["est_interclub"], interne,
                                                       m["ma_cote"], m["adversaire_cote"], e["evenement"],
                                                       m["noms_adverses"], m["sets_detail"]))
    for ms in out.values():
        ms.sort(key=lambda m: (m[0], m[1], m[8]))
    return out


# ---------------------------------------------------------------- lecture sur myffbad (Selenium)

class LectureIncomplete(Exception):
    """la page n'a pas tout chargé : rien n'est enregistré, le prochain export réessaie"""


SELECTEUR = "div[data-testid='player-results']"


def _boutons_saisons(driver):
    # plusieurs sections ont des boutons de saisons : seulement ceux des résultats
    return driver.find_elements("css selector", f"{SELECTEUR} div[data-testid='seasons-buttons'] > button")


def _depuis_actif(driver):
    """vrai quand « Depuis <année> » est sélectionné : aucune saison seule n'est en variante « default »"""
    boutons = _boutons_saisons(driver)
    return bool(boutons) and (boutons[0].get_attribute("data-variant") == "default"
                              or all(b.get_attribute("data-variant") != "default" for b in boutons[1:]))


def _toutes_saisons(driver, essais=4):
    """clique « Depuis <année> » (le premier bouton ; l'année dépend du joueur) et vérifie qu'il est
    actif, sinon la page ne montre que la dernière saison. False si le joueur n'a pas de résultat."""
    import statsJoueurs as sj
    from selenium.common.exceptions import TimeoutException, WebDriverException
    from selenium.webdriver.support.ui import WebDriverWait
    try:
        WebDriverWait(driver, 15).until(_boutons_saisons)
    except TimeoutException:
        return False
    for _ in range(essais):
        try:
            if _depuis_actif(driver):
                return True
            bouton = _boutons_saisons(driver)[0]
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", bouton)
            sj.click(driver, bouton)
            WebDriverWait(driver, 10).until(_depuis_actif)
            time.sleep(1)  # le temps que les saisons passées se chargent
            return True
        except (WebDriverException, IndexError):  # bouton re-rendu entre-temps, ou clic sans effet
            pass
    raise LectureIncomplete("bouton « Depuis » sans effet")


def _voir_plus(driver):
    return next((b for b in driver.find_elements("css selector", f"{SELECTEUR} button[data-testid='button']")
                 if (b.get_attribute("textContent") or "").strip() == "Voir plus" and not b.get_attribute("disabled")), None)


def _tout_charger(driver, max_clics=300, attente=8):
    """clique « Voir plus » jusqu'au bout, en attendant les nouvelles lignes après chaque clic (des
    années de résultats : recompter aussitôt arrêterait la lecture au premier ralentissement)"""
    import statsJoueurs as sj
    from selenium.common.exceptions import TimeoutException, WebDriverException
    from selenium.webdriver.support.ui import WebDriverWait
    compter = lambda d: len(d.find_elements("css selector", f"{SELECTEUR} tbody > tr"))
    try:
        WebDriverWait(driver, attente).until(lambda d: compter(d) > 0)
    except TimeoutException:
        return  # tableau jamais joué
    echecs = 0
    for _ in range(max_clics):
        try:
            bouton = WebDriverWait(driver, 2).until(_voir_plus)
        except TimeoutException:
            return
        avant = compter(driver)
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", bouton)
            sj.click(driver, bouton)
            WebDriverWait(driver, attente).until(lambda d: compter(d) > avant)
            echecs = 0
        except WebDriverException:  # délai dépassé, ou bouton re-rendu pendant le clic
            echecs += 1
            if echecs >= 3:
                raise LectureIncomplete("« Voir plus » ne charge plus rien")


def lire_joueur(driver, licence, nom, voulues):
    import statsJoueurs as sj
    if not sj._charger_page_joueur(driver, f"https://myffbad.fr/joueur/{licence}/classement-historique"):
        raise LectureIncomplete("page non chargée")
    sj.expand_section_by_text(driver, "Résultats")
    if not _toutes_saisons(driver):
        return {str(a): [] for a in voulues}
    events = {}
    for tableau in TABLEAUX:
        if tableau != "Simple":
            sj.click_buttons_by_text(driver, tableau, container_testid="player-results")
        _tout_charger(driver)
        events[tableau] = sj._stabilise(lambda: results.parse_results(sj._soup(driver), nom, historique=True),
                                        lambda evs: sum(len(e["matchs"]) for e in evs))
    return par_saison(events, voulues)


def completer(driver, joueurs, path, annee_courante, licences_privees=(), lire=lire_joueur, duree_max=DUREE_MAX):
    """Lit les saisons passées manquantes des joueurs suivis ([(licence, nom)]) et met le fichier à
    jour. Un joueur en échec est ignoré (réessayé au prochain export) : jamais bloquant."""
    hist, voulues = charger(path), annees(annee_courante)
    avant = json.dumps(hist, sort_keys=True)
    for lic in licences_privees:  # profil devenu privé : on ne garde rien
        hist["joueurs"].pop(lic, None)
    for saisons in hist["joueurs"].values():  # saisons trop anciennes
        for an in [a for a in saisons if int(a) < min(voulues)]:
            del saisons[an]
    a_lire = [(lic, nom) for lic, nom in joueurs
              if any(str(a) not in hist["joueurs"].get(lic, {}) for a in voulues)]
    print(f"\nSaisons passées : {len(a_lire)} joueur(s) à lire sur {len(joueurs)}.")
    debut, lus = time.monotonic(), 0
    for i, (lic, nom) in enumerate(a_lire, 1):
        if time.monotonic() - debut > duree_max:
            print(f"  durée maximale atteinte : {len(a_lire) - i + 1} joueur(s) au prochain export.")
            break
        try:
            saisons = lire(driver, lic, nom, voulues)
        except Exception as e:  # un joueur en erreur ne doit pas bloquer l'export
            print(f"  [{i}/{len(a_lire)}] {nom} : [ERREUR] {type(e).__name__} {e}")
            continue
        hist["joueurs"].setdefault(lic, {}).update(saisons)
        lus += 1
        print(f"  [{i}/{len(a_lire)}] {nom} : " + ", ".join(f"{a}-{a + 1} {len(saisons[str(a)])} match(s)" for a in voulues))
    if json.dumps(hist, sort_keys=True) != avant or not os.path.exists(path):
        sauver(hist, path)
    return lus


# ---------------------------------------------------------------- page web

def payload(hist, licences, annee_courante):
    """Saisons passées des joueurs affichés, compactées pour la page :
    [{"annee", "evenements": [noms], "joueurs": {licence: "match;match"}}], un match étant
    "jour depuis le 1er septembre, tableau (0-2), drapeaux (1 victoire, 2 interclub, 4 interne),
    écart de cote adverse, n° d'événement, n° commun aux partenaires du club". None si aucune donnée.

    L'écart de cote (adversaire moins joueur) n'est donné qu'à partir de 2025-2026 : la FFBaD a
    changé d'échelle de cote en septembre 2025, les écarts d'avant ne se comparent pas."""
    out = []
    for an in annees(annee_courante):
        matchs = {lic: hist["joueurs"][lic][str(an)] for lic in licences if hist["joueurs"].get(lic, {}).get(str(an)) is not None}
        if not any(matchs.values()):
            continue
        occurrences, evenements, numeros = {}, {}, {}
        for ms in matchs.values():
            for m in ms:
                occurrences[m[8]] = occurrences.get(m[8], 0) + 1
        debut, joueurs = date(an, 9, 1), {}
        for lic, ms in sorted(matchs.items()):
            lignes = []
            for jour, t, v, ic, interne, ma, adv, evt, cle in ms:
                ecart = adv - ma if an >= 2025 and ma and adv else ""
                commun = numeros.setdefault(cle, len(numeros)) if occurrences[cle] > 1 else ""
                lignes.append(f"{(date.fromisoformat(jour) - debut).days},{'SDM'.index(t)},{v + 2 * ic + 4 * interne},"
                              f"{ecart},{evenements.setdefault(evt, len(evenements))},{commun}")
            joueurs[lic] = ";".join(lignes)
        out.append({"annee": an, "evenements": list(evenements), "joueurs": joueurs})
    return out or None
