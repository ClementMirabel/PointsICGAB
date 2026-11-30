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
