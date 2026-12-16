"""Règles de calcul (sans réseau, données fictives) :  python -m unittest discover tests"""
import os
import tempfile
import unittest
from datetime import date, datetime, timezone

from tests import donnees_fictives as df

import export_web  # noqa: E402  (chemin ajouté par donnees_fictives)
import historique_ic  # noqa: E402
import results  # noqa: E402
import roster  # noqa: E402
import stats  # noqa: E402


class TestRegles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_stats, cls.ic, cls.effectif, cls.hist = df.construire(date(2026, 11, 13))
        cls.noms_club = {p["nom"] for p in cls.effectif}

    # --- comptage des matchs du club
    def test_double_a_deux_joueurs_du_club_compte_une_fois(self):
        d, ev, tableau, gagnants, perdants, _ = df.CAS["double_deux_club"]
        uniques = [(m, joueurs) for m, _, joueurs in export_web.matchs_club_uniques(self.all_stats)
                   if m["date"] == d and m["evenement"] == ev and sorted(m["noms_adverses"]) == sorted(perdants)]
        self.assertEqual(len(uniques), 1)
        self.assertEqual(sorted(uniques[0][1]), sorted(gagnants))  # vu par les deux joueurs du club

    def test_match_interne_exclu_des_stats_club(self):
        d, ev, *_ = df.CAS["interne_paires"]
        self.assertFalse([m for m, _, _ in export_web.matchs_club_uniques(self.all_stats) if m["date"] == d and m["evenement"] == ev])

    # --- rivalités
    def test_rivalites(self):
        riv = export_web.rivalites(self.all_stats, self.noms_club)
        paires = {(r["a"], r["b"]) for r in riv["Double"]}
        self.assertIn(("Arthur ALPHA / Basile BRAVO", "Cyril CHARLIE / Denis DELTA"), paires)
        # partenaire extérieur : jamais dans une paire, mais compté en 1 contre 1
        self.assertFalse(any("ORION" in a + b or "PLUTON" in a + b for a, b in paires))
        tous = {(r["a"], r["b"]): r for r in riv["Tous"]}
        arthur_cyril = tous[("Arthur ALPHA", "Cyril CHARLIE")]
        self.assertEqual(arthur_cyril["total"], 3)  # simple interne + double interne + double avec partenaires extérieurs
        self.assertEqual(arthur_cyril["va"] + arthur_cyril["vb"], arthur_cyril["total"])
        self.assertFalse(any(n not in self.noms_club for r in riv["Tous"] for n in (r["a"], r["b"])))

    # --- interclubs : feuilles icbad
    def test_colonnes_interclubs_depuis_icbad(self):
        club = next(c for c in export_web._club_payload(self.all_stats, self.ic, self.effectif)["categories"]
                    if c["categorie"] == "Club (tous tableaux)")
        nb_feuilles = sum(1 for e in self.ic["equipes"] for r in e["rencontres"] for m in r["matchs"] if m["victoire"] is not None)
        self.assertEqual(club["matchs_ic"], nb_feuilles)

    def test_equipes_suivies_interclubs_seulement(self):
        import icbad
        self.assertTrue(icbad.equipe_suivie("Interclubs Nationaux N2 - Championnat de France Interclubs N2 - Poule 4", "38-GAB-1"))
        self.assertTrue(icbad.equipe_suivie("Interclubs Comité 38 Pré-Régional - PR2 - Phase 1 - Poule B", "38-GAB-6"))
        self.assertFalse(icbad.equipe_suivie("Coupe Comité 38 Coupe Jeunes - Mix'Team 1 - Division 2 Minime", "GAB38 Mi-1"))
        self.assertFalse(icbad.equipe_suivie("Interclubs Régionaux AURA R1 - RÉGIONALE 1 A", "GAB38 Mi-1"))

    def test_equipe_club(self):
        self.assertEqual(results.equipe_club("38-GAB-3 contre 74-ABC-2"), 3)
        self.assertEqual(results.equipe_club("13-BCF-2 contre 38-GAB-12"), 12)
        self.assertIsNone(results.equipe_club("38-HP-1 contre 38-EB-1"))

    # --- indices, forfaits, barèmes
    def test_forfait_sans_points_de_cote(self):
        self.assertTrue(stats._est_forfait({"points_cote": None, "sets_detail": [(21, 0), (0, 21)]}))
        self.assertFalse(stats._est_forfait({"points_cote": None, "sets_detail": [(15, 0), (15, 3)]}))

    def test_rang_percentile(self):
        items = [{"v": 1}, {"v": 2}, {"v": 3}, {"v": None}]
        stats.rang_percentile(items, "v", "p")
        self.assertEqual([i["p"] for i in items], [0.0, 50.0, 100.0, None])

    def test_bareme_icr(self):
        self.assertEqual(roster.valeur_icr("N1"), 57)
        self.assertEqual(roster.valeur_icr("R4"), 30)
        self.assertEqual(roster.valeur_icn("N1", "H", 4500, 0, 0), 93)

    # --- historique : valeurs figées et cotes de J-10
    def test_week_end_passe_fige(self):
        self.assertTrue(self.hist["weekends"])

    def test_cotes_j10(self):
        h = {"v": 1, "weekends": {}}
        for jour in ("2026-11-12", "2026-11-19", "2026-11-26"):
            historique_ic.ajouter_export(h, [], self.effectif, datetime.fromisoformat(jour + "T01:05:00+00:00"))
        self.assertEqual(historique_ic.cotes_j10(h, "2026-11-28")[0], "2026-11-26T01:05Z")
        self.assertIsNone(historique_ic.cotes_j10(h, "2026-12-19"))

    # --- fiches complètes : R6 ou mieux, D7 ou mieux pour les jeunes
    def test_eligibilite_scraping(self):
        import statsJoueurs
        self.assertTrue(statsJoueurs.joueur_est_eligible({"Meilleur tableau": "R6", "Categorie": "Senior"}))
        self.assertFalse(statsJoueurs.joueur_est_eligible({"Meilleur tableau": "D7", "Categorie": "Senior"}))
        self.assertTrue(statsJoueurs.joueur_est_eligible({"Meilleur tableau": "D7", "Categorie": "Minime 2"}))
        self.assertFalse(statsJoueurs.joueur_est_eligible({"Meilleur tableau": "D8", "Categorie": "Cadet 1"}))
        self.assertFalse(statsJoueurs.joueur_est_eligible({"Meilleur tableau": None}))

    def test_tournoi_jeunes(self):
        self.assertTrue(export_web.tournoi_jeunes("Circuit Jeune Départemental 38 - TDJ38 Voiron", ["Senior"]))
        self.assertTrue(export_web.tournoi_jeunes("PromoGAB n°1", ["Junior 1", "Junior 2", "Cadet 1"]))
        self.assertFalse(export_web.tournoi_jeunes("PLUMAIX 6", ["Junior 2"]))  # que des juniors : tournoi adultes
        self.assertFalse(export_web.tournoi_jeunes("Back To Bad XI", ["Senior", "Cadet 2", "Minime 1"]))
        self.assertFalse(export_web.tournoi_jeunes("Smashes et Châtaignes", []))

    def test_seuils_de_classement(self):
        # extrait au format de la page myffbad (données embarquées, guillemets échappés)
        bs = chr(92)
        html = ('<script>self.__next_f.push([1,"23:[' + bs + '"$' + bs + '",{' + bs + '"rankingLevels' + bs + '":[{'
                + ",".join(f'{bs}"{k}{bs}":{bs}"{v}{bs}"' for k, v in (
                    ("SubLevel", "N1"), ("MenSingleRate", "3251.00"), ("WomenSingleRate", "2573.00"),
                    ("MenDoubleRate", "3267.00"), ("WomenDoubleRate", "2719.00"),
                    ("MenMixteRate", "3267.00"), ("WomenMixteRate", "3267.00")))
                + '}]}]"])</script>')
        seuils = roster.parse_seuils(html)
        self.assertEqual(seuils["H"]["Simple"]["N1"], 3251.0)
        self.assertEqual(seuils["F"]["Double"]["N1"], 2719.0)
        self.assertIsNone(roster.parse_seuils("<html></html>"))

    # --- pronostics
    def test_logistique(self):
        # données construites : plus l'écart est grand, plus on gagne
        points = [(x / 10, 1 if (x * 7919) % 100 < 50 + x * 4 else 0) for x in range(-10, 11) for _ in range(5)]
        a, b = export_web._logistique(points)
        self.assertGreater(b, 0)
        self.assertLess(abs(a), 1)

    def test_modele_victoire(self):
        modele = export_web.modele_victoire(self.all_stats, minimum=1)
        self.assertTrue(modele)
        for m in modele.values():
            self.assertEqual(set(m), {"a", "b", "n"})

    def test_instantanes(self):
        h = {"v": 1, "weekends": {}}
        for jour in ("2026-11-05", "2026-11-12"):
            historique_ic.ajouter_export(h, [], self.effectif, datetime.fromisoformat(jour + "T01:05:00+00:00"))
        inst = export_web._instantanes(h)
        self.assertEqual(inst["precedent"]["cle"], "2026-11-05T01:05Z")
        self.assertTrue(inst["precedent"]["classements"])

    def test_objectifs(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = os.path.join(tmp, "objectifs.json")
            self.assertIsNone(export_web.charger_objectifs(chemin))
            with open(chemin, "w", encoding="utf-8") as f:
                f.write('{"equipes": {"2": {"objectif": "Montée", "rang_vise": 1}}}')
            self.assertEqual(export_web.charger_objectifs(chemin)["equipes"]["2"]["rang_vise"], 1)
            with open(chemin, "w", encoding="utf-8") as f:
                f.write('{"equipes": ')
            self.assertIn("erreur", export_web.charger_objectifs(chemin))

    # --- sorties : calendriers et page
    def test_calendriers(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemins = export_web.calendriers_ics(self.ic, tmp)
            self.assertEqual(len(chemins), len(self.ic["equipes"]) + 1)
            with open(chemins[0], encoding="utf-8") as f:
                contenu = f.read()
            self.assertEqual(contenu.count("BEGIN:VEVENT"), len(self.ic["equipes"][0]["rencontres"]))
            self.assertIn("TZID=Europe/Paris", contenu)

    def test_resultat_en_attente(self):
        from bs4 import BeautifulSoup
        ligne = ('<tr><td>13 décembre 2026</td><td>Tournoi fictif</td><td>N2</td><td><div><span>90</span>'
                 '<span title="{}"><svg data-testid="result-status-icon"></svg></span></div></td><td>Voir les matchs</td></tr>')
        html = ('<div data-testid="player-results"><table data-testid="table"><tbody>'
                + ligne.format("Résultat en attente, intégré le 13/12/2026") + ligne.format("Résultat validé")
                + "</tbody></table></div>")
        events = results.parse_results(BeautifulSoup(html, "html.parser"))
        self.assertEqual([e["en_attente"] for e in events], [True, False])
        self.assertEqual(events[0]["points"], "90")

    def test_resume_hebdo_republie_tel_quel(self):
        import json
        hebdo = {"genere_le": "10/12/2026 15:36", "matchs": 1}
        with tempfile.TemporaryDirectory() as tmp:
            export_web.write_stats_html(self.all_stats, os.path.join(tmp, "page.html"), interclubs=self.ic,
                                        effectif=self.effectif, precedent={}, resume_hebdo=hebdo)
            with open(os.path.join(tmp, export_web.RESUME_NOM), encoding="utf-8") as f:
                self.assertEqual(json.load(f), hebdo)

    def test_mise_a_jour_sans_suivi(self):
        """Lundi : données récupérées, mais historique et résumé hebdomadaire inchangés ; jeudi : les deux avancent."""
        import json
        import pathlib
        from unittest import mock
        import statsJoueurs as sj
        lire = lambda nom: json.loads(pathlib.Path(tmp, nom).read_text(encoding="utf-8"))
        hebdo = {"genere_le": "10/12/2026 15:36", "matchs": 1}
        ancien = {"genere_le": "03/12/2026 09:00", "matchs": 0}
        with tempfile.TemporaryDirectory() as tmp:
            for nom, contenu in ((export_web.HEBDO_NOM, hebdo), (export_web.PRECEDENT_NOM, ancien),
                                 (historique_ic.FICHIER, self.hist)):
                with open(os.path.join(tmp, nom), "w", encoding="utf-8") as f:
                    json.dump(contenu, f)
            avant = lire(historique_ic.FICHIER)
            session = mock.MagicMock()
            with mock.patch.multiple(sj, APP_DIR=tmp, new_driver=mock.Mock(), login=mock.Mock(return_value=True),
                                     get_credentials=mock.Mock(return_value=("x", "x")),
                                     scrape_all=mock.Mock(return_value=self.all_stats),
                                     completer_points_cote_ic=mock.Mock(), saisons=mock.Mock(
                                         charger=mock.Mock(return_value=None), FICHIER="saisons.gz"),
                                     collecter_interclubs=mock.Mock(return_value=self.ic)), \
                    mock.patch.multiple(sj.roster, new_session=mock.Mock(return_value=session),
                                        build_players=mock.Mock(return_value=[]), fetch_seuils=mock.Mock(return_value=None)), \
                    mock.patch.object(sj.export_web, "effectif_payload", return_value=self.effectif):
                sj.main(None, suivi=False)
                self.assertEqual(lire(historique_ic.FICHIER), avant)
                self.assertEqual(lire(export_web.HEBDO_NOM), hebdo)
                self.assertEqual(lire(export_web.RESUME_NOM), hebdo)
                self.assertEqual(lire(export_web.PRECEDENT_NOM), ancien)
                sj.main(None)
                self.assertEqual(lire(export_web.PRECEDENT_NOM), hebdo)  # le jeudi se compare au jeudi précédent
                self.assertNotEqual(lire(historique_ic.FICHIER), avant)
                self.assertEqual(lire(export_web.HEBDO_NOM), lire(export_web.RESUME_NOM))
                self.assertNotEqual(lire(export_web.HEBDO_NOM), hebdo)

    def test_saisons_passees_lues_une_seule_fois(self):
        import saisons
        lus = []

        def lire(driver, licence, nom, voulues):
            lus.append(licence)
            if licence == "C":
                raise saisons.LectureIncomplete("page coupée")
            return {str(a): [saisons.ligne(f"{a}-10-04", "Double", True, False, False, 1500, 1600, "Tournoi fictif", ["X", "Y"], [(15, 9)])] for a in voulues}

        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, saisons.FICHIER)
            joueurs = [("A", "Alice"), ("B", "Bob"), ("C", "Carl")]
            saisons.completer(None, joueurs, f, 2026, lire=lire)
            self.assertEqual(lus, ["A", "B", "C"])
            with open(f, "rb") as x:
                avant = x.read()
            lus.clear()
            saisons.completer(None, joueurs, f, 2026, lire=lire)
            self.assertEqual(lus, ["C"])  # seul l'échec est réessayé
            with open(f, "rb") as x:
                self.assertEqual(x.read(), avant)  # rien de nouveau : fichier identique
            # même double chez les deux partenaires : repéré comme commun ; écart de cote seulement depuis 2025
            p = saisons.payload(saisons.charger(f), ["A", "B", "C"], 2026)
            self.assertEqual([x["annee"] for x in p], [2025, 2024])
            self.assertEqual(p[0]["joueurs"], {"A": "33,1,1,100,0,0", "B": "33,1,1,100,0,0"})
            self.assertEqual(p[1]["joueurs"]["A"], "33,1,1,,0,0")
            lus.clear()  # saison suivante : tout le monde est relu une fois, et un profil devenu privé est retiré
            saisons.completer(None, joueurs[:1], f, 2027, licences_privees={"B"}, lire=lire)
            self.assertEqual(lus, ["A"])
            self.assertEqual({k: sorted(v) for k, v in saisons.charger(f)["joueurs"].items()}, {"A": ["2025", "2026"]})

    def test_dates_de_l_historique(self):
        import saisons
        self.assertEqual(saisons.date_iso("04 janvier 2026"), "2026-01-04")
        self.assertEqual(saisons.date_iso("04 to 05 janvier 2026"), "2026-01-05")
        self.assertIsNone(saisons.date_iso("bientôt"))
        self.assertEqual([saisons.saison_de(d) for d in ("2025-08-31", "2025-09-01")], [2024, 2025])

    def test_resume_garde_la_date_des_donnees(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            chemin = os.path.join(tmp, "statsJoueurs.json")
            export_web.write_stats_json(self.all_stats, chemin, self.ic, self.effectif)
            date = export_web.date_dump(chemin)
            self.assertRegex(date, r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$")
            export_web.write_stats_html(self.all_stats, os.path.join(tmp, "page.html"), interclubs=self.ic,
                                        effectif=self.effectif, precedent={}, date_donnees="26/11/2026 09:40")
            with open(os.path.join(tmp, export_web.RESUME_NOM), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["genere_le"], "26/11/2026 09:40")

    def test_page_generee(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = df.ecrire_page(tmp)
            with open(chemin, encoding="utf-8") as f:
                html = f.read()
            self.assertNotIn("/*__DATA__*/null", html)
            # alerte de taille (voir README) : à surveiller si la page grossit
            self.assertLess(os.path.getsize(chemin), 8_000_000, "page HTML > 8 Mo : envisager de découper les données")


if __name__ == "__main__":
    unittest.main()
