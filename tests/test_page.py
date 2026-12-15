"""Parcours de la page web générée (données fictives) dans Chrome headless :
aucune erreur JavaScript, chaque page affiche du contenu, et les actions
principales du planificateur fonctionnent.

    python -m unittest tests.test_page
Nécessite Chrome (présent sur les runners GitHub ubuntu-latest)."""
import os
import pathlib
import tempfile
import time
import unittest

from tests import donnees_fictives as df

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
except ImportError:  # pragma: no cover
    webdriver = None


@unittest.skipIf(webdriver is None, "selenium absent")
class TestPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.url = pathlib.Path(df.ecrire_page(cls.tmp.name)).as_uri()
        o = Options()
        for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1360,1000"):
            o.add_argument(arg)
        o.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        cls.d = webdriver.Chrome(options=o)

    @classmethod
    def tearDownClass(cls):
        cls.d.quit()
        cls.tmp.cleanup()

    def aller(self, ancre, attente=0.5):
        self.d.get(self.url + ancre)
        time.sleep(attente)

    def js(self, code):
        return self.d.execute_script("return " + code)

    def verifier_sans_erreur(self, ancre):
        erreurs = [e["message"] for e in self.d.get_log("browser") if e["level"] == "SEVERE"]
        self.assertFalse(erreurs, f"{ancre} : {erreurs}")
        self.assertGreater(len(self.js("document.querySelector('#main').innerText").strip()), 40, f"{ancre} : page vide")

    def test_toutes_les_pages(self):
        joueur = df.CLUB["Arthur ALPHA"][1]
        pages = ["", "#club/classement", "#club/competitions", "#club/categories", "#club/profil", "#club/records",
                 "#club/detail/clutch/SH", "#club/detail/outsider/Club%20(tous%20tableaux)", "#club/detail/or/Club%20(tous%20tableaux)",
                 "#club/tournoi/0", "#club/suivi", "#club/paires", "#club/weekend", "#club/bilan", "#club/bilan/saison", "#club/actus", "#club/objectifs", f"#comparer/{joueur},{df.CLUB['Cyril CHARLIE'][1]}", "#ic", "#ic/pilotage", "#ic/1", "#ic/2", "#ic/adv/9100", "#plan", f"#joueur/{joueur}"]
        for ancre in pages:
            with self.subTest(page=ancre):
                self.aller(ancre)
                self.verifier_sans_erreur(ancre)

    def test_bilans_par_periode(self):
        self.aller("#club/bilan")
        for dec in ("saison", "civil", "mois"):
            with self.subTest(decoupage=dec):
                # les périodes se partagent la saison : leurs matchs s'additionnent, et la saison vaut l'Aperçu
                r = self.js("""(() => { const ps = periodesBilan('%s'), n = p => bilanPeriode(p).tous.j;
                    return [ps.filter(p => !p.total).map(n).reduce((a, b) => a + b, 0), n(ps.find(p => p.total)), matchsClubUniques().length]; })()""" % dec)
                self.assertEqual(r[0], r[2])
                self.assertEqual(r[1], r[2])
        trimestres = self.js("periodesBilan('saison').filter(p => !p.total).map(p => [p.k, [...p.mois].map(m => m.slice(5)).join()])")
        self.assertEqual(trimestres[0], ["T1", "09,10,11"])
        feuilles = self.js("""(() => { const ps = periodesBilan('saison'), b = new Map(ps.map(p => [p.k, bilanPeriode(p)]));
            return feuillesBilan(ps, b, ps[0]).map(f => [f.nom, f.lignes.length, f.lignes.every(l => l.length <= f.entetes.length)]); })()""")
        self.assertEqual([f[0] for f in feuilles][:3], ["Comparatif", "Joueurs T1", "Tournois T1"])
        self.assertTrue(all(n and ok for _, n, ok in feuilles))
        # présentation : messages calculés pour chaque période, sans valeur manquante, et filtre inchangé
        for textes in self.js("""(() => { const ps = periodesBilan('saison'), b = new Map(ps.map(p => [p.k, bilanPeriode(p)]));
                return ps.map(p => { const f = faitsBilan(ps, b, p); return [...Object.values(f.titres), ...f.essentiel, ...f.sujets.flat()]; }); })()"""):
            self.assertGreater(len(textes), 8)
            for t in textes:
                self.assertNotRegex(t, r"undefined|NaN|null|Infinity")
        self.assertEqual(self.js("state.publicClub"), "tous")
        self.d.execute_script("document.querySelector('#bilanDec [data-d=mois]').click()")
        time.sleep(0.4)
        self.verifier_sans_erreur("bilan par mois")
        self.d.execute_script("localStorage.removeItem('decoupageBilan')")

    def test_resultats_du_weekend(self):
        self.aller("#club/weekend")
        n = self.js("document.querySelectorAll('#weTournois a.carte-lien').length")
        while not n:  # dernier week-end d'interclubs seulement : remonter au précédent
            avant = self.js("[...document.querySelectorAll('#club .chips a')].find(a => a.innerText.startsWith('←'))?.getAttribute('href')")
            self.assertTrue(avant, "aucun week-end avec un tournoi")
            self.aller(avant, 0.2)
            n = self.js("document.querySelectorAll('#weTournois a.carte-lien').length")
        nom = self.js("document.querySelector('#weTournois a.carte-lien .t').innerText")
        self.d.execute_script("document.querySelector('#weTournois a.carte-lien').click()")
        time.sleep(0.5)
        texte = self.js("document.querySelector('#main').innerText")
        self.assertIn(nom, texte)
        self.assertIn("Matchs par joueur", texte)
        self.assertGreater(self.js("document.querySelectorAll('.carte-tournoi .mt').length"), 0)
        self.verifier_sans_erreur("détail d'un tournoi")

    def test_preparation(self):
        self.aller("#joueur/" + df.CLUB["Arthur ALPHA"][1])
        self.assertTrue(self.js("!!document.querySelector('#cPrepa svg circle')"), "courbe de préparation absente")
        valeurs = self.js("[...document.querySelectorAll('#cPrepa svg circle title')].map(t => +t.textContent.match(/préparation (\\d+)/)[1])")
        self.assertTrue(all(0 <= v <= 100 for v in valeurs))
        self.verifier_sans_erreur("préparation")

    def test_rapport_de_rencontre(self):
        self.aller("#ic/adv/9100")
        lien = self.js("[...document.querySelectorAll('a.eq')].find(a => a.innerText === 'feuille')?.getAttribute('href')")
        self.assertTrue(lien, "aucune rencontre jouée contre l'adversaire 9100")
        self.aller(lien)
        self.assertIn("Rapport de la rencontre", self.js("document.querySelector('#main').innerText"))
        self.verifier_sans_erreur(lien)

    def test_planificateur(self):
        self.aller("#plan")
        self.d.execute_script("localStorage.clear()")
        self.aller("#plan")
        futur = self.js("[...document.querySelectorAll('#planWes tbody tr')].map(tr => tr.dataset.href).find(h => h && document.querySelector(`tr[data-href='${h}']`).innerText.match(/prochain|à venir/))")
        self.assertTrue(futur, "aucun week-end à venir")
        self.aller(futur)
        # affecter trois hommes et trois femmes à l'équipe 2 via les menus
        for sexe in ("H", "F"):
            for _ in range(3):
                self.d.execute_script("""const s = [...document.querySelectorAll('#planPool select[data-affecter]')].find(x => !x.value && x.closest('tr').cells[1].innerText.trim() === arguments[0]);
                    if (s) { s.value = '2'; s.dispatchEvent(new Event('change', {bubbles: true})); }""", sexe)
                time.sleep(0.1)
        self.assertEqual(self.js("document.querySelectorAll('.plan-eq[data-equipe=\"2\"] .pj').length"), 6)
        self.verifier_sans_erreur(futur)
        # composition proposée automatiquement : complète et sans erreur réglementaire
        lien = self.js("document.querySelector('.plan-eq[data-equipe=\"2\"] a.renc-lien').getAttribute('href')")
        self.aller(lien)
        self.d.execute_script("document.querySelector('#planProposer').click()")
        time.sleep(1.5)
        self.assertEqual(self.js("[...document.querySelectorAll('select[data-cote=gab]')].filter(s => !s.value).length"), 0)
        self.assertFalse(self.js("[...document.querySelectorAll('#planChecks .chk.ko')].map(c => c.innerText)"))
        self.assertIn("score attendu", self.js("document.querySelector('#planPronostic').innerText"))
        self.verifier_sans_erreur(lien)
        # le plan survit au rechargement
        self.d.refresh()
        time.sleep(0.6)
        self.assertEqual(self.js("[...document.querySelectorAll('select[data-cote=gab]')].filter(s => !s.value).length"), 0)


if __name__ == "__main__":
    unittest.main()
