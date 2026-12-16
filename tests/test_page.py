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


# page « classement historique » fictive : mêmes attributs et même comportement que myffbad
PAGE_HISTORIQUE = """<!doctype html><meta charset="utf-8"><body><div data-testid="player-results">
<div data-testid="seasons-buttons"><button data-testid="button" data-variant="danger">Depuis 2023</button><button data-testid="button" data-variant="secondary">2024-2025</button><button data-testid="button" data-variant="default">2025-2026</button></div>
<div id="tab"></div><table data-testid="table"><tbody></tbody></table><div id="plus"></div></div><script>
let tableau = "Simple", depuis = false, n = 2;
const DATES = ["06 juin 2026", "07 to 08 mars 2026", "10 janvier 2026", "15 novembre 2025", "04 octobre 2025", "14 juin 2025", "01 février 2025", "07 décembre 2024", "05 octobre 2024", "20 mai 2024"];
const match = `<tr><td></td><td>Poule A</td><td><div data-testid="row-details-club"><div><a>GAB38</a></div><div><a>EXT38</a></div></div></td>
 <td><div data-testid="row-details-points"><div><span>10</span></div><div><span>-8</span></div></div></td><td></td>
 <td><div data-testid="row-details-rate"><div><span>1400</span></div><div><span>1600</span></div></div></td>
 <td><div data-testid="row-details-name"><div><span>Alice TESTEUR</span></div><div><a href="/joueur/00000002">Bob EXEMPLE</a></div></div></td>
 <td><table data-testid="row-details-score"><tbody><tr><td>15</td><td>15</td></tr><tr><td>10</td><td>12</td></tr></tbody></table></td></tr>`;
function rendre() {
  const ds = depuis ? DATES : DATES.slice(0, 5);
  document.querySelector("tbody").innerHTML = ds.slice(0, n).map(d => `<tr><td>${d}</td><td>Tournoi fictif</td><td>D7</td><td>Voir les matchs</td></tr>
    <tr><td colspan="4"><div data-testid="row-details"><table data-testid="table"><tbody>${match}</tbody></table></div></td></tr>`).join("");
  document.querySelector("#tab").innerHTML = ["Simple", "Double", "Mixte"].map(t => `<button data-testid="button" data-variant="${t === tableau ? "primary" : "default"}" onclick="tableau='${t}';n=2;rendre()">${t}</button>`).join("");
  document.querySelector("#plus").innerHTML = n < ds.length ? `<button data-testid="button" data-variant="primary" onclick="setTimeout(() => { n += 2; rendre(); }, 300)">Voir plus</button>` : "";
}
document.querySelector("[data-testid=seasons-buttons] button").onclick = e => { e.target.dataset.variant = "default";
  e.target.parentNode.querySelectorAll("button:not(:first-child)").forEach(b => b.dataset.variant = "secondary"); setTimeout(() => { depuis = true; n = 2; rendre(); }, 200); };
rendre();</script>"""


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
        self.assertNotIn("${", self.js("document.querySelector('#main').innerText"), f"{ancre} : code affiché")

    def test_toutes_les_pages(self):
        joueur = df.CLUB["Arthur ALPHA"][1]
        pages = ["", "#club/classement", "#club/competitions", "#club/categories", "#club/profil", "#club/records",
                 "#club/detail/clutch/SH", "#club/detail/outsider/Club%20(tous%20tableaux)", "#club/detail/or/Club%20(tous%20tableaux)",
                 "#club/tournoi/0", "#club/suivi", "#club/paires", "#club/weekend", "#club/bilan", "#club/bilan/saison", "#club/saisons", "#club/actus", "#club/objectifs", f"#comparer/{joueur},{df.CLUB['Cyril CHARLIE'][1]}", "#ic", "#ic/pilotage", "#ic/1", "#ic/2", "#ic/adv/9100", "#plan", f"#joueur/{joueur}"]
        for ancre in pages:
            with self.subTest(page=ancre):
                self.aller(ancre)
                self.verifier_sans_erreur(ancre)

    def test_navigation_club(self):
        # chaque page dans une famille et une seule
        self.aller("#club")
        self.assertEqual(self.js("SOUS_PAGES.map(([k]) => k).sort()"), self.js("FAMILLES.flatMap(([, ks]) => ks).sort()"))
        try:
            for largeur in (390, 1280):
                self.d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": largeur, "height": 800, "deviceScaleFactor": 1, "mobile": largeur < 900})
                for page in self.js("SOUS_PAGES.map(([k]) => k)"):
                    with self.subTest(largeur=largeur, page=page):
                        self.aller("#club/" + page, 0.2)
                        self.assertEqual(self.js("document.querySelector('.clubnav [aria-current=page]').getAttribute('href')"), "#club/" + page)
                        self.assertLessEqual(self.js("document.documentElement.scrollWidth - innerWidth"), 0, "page plus large que l'écran")
                        # navigation compacte : le contenu commence haut
                        self.assertLess(self.js("document.querySelector('#club').getBoundingClientRect().top"), 270 if largeur < 900 else 130)
            # Saisons : le filtre reste visible plus bas, et changer de tableau ne déplace pas la liste des joueurs
            self.aller("#club/saisons")
            self.d.execute_script("document.querySelector('#saiJ').scrollIntoView()")
            avant = self.js("[document.querySelector('#saiJ').getBoundingClientRect().top, document.querySelector('#saiCat').getBoundingClientRect().top]")
            self.assertAlmostEqual(avant[1], self.js("document.querySelector('header.top').offsetHeight"), delta=1)
            self.d.execute_script("document.querySelector('#saiCat [data-c=MX]').click()")
            self.assertAlmostEqual(self.js("document.querySelector('#saiJ').getBoundingClientRect().top"), avant[0], delta=2)
            self.verifier_sans_erreur("navigation")
        finally:
            self.d.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})

    def test_bilans_par_periode(self):
        self.aller("#club/bilan")
        for dec in ("saison", "civil", "mois"):
            with self.subTest(decoupage=dec):
                # les périodes se partagent la saison : leurs matchs s'additionnent, et la saison vaut l'Aperçu
                r = self.js("""(() => { const ps = periodesBilan('%s'), n = p => bilanPeriode(p).tous.j;
                    return [ps.filter(p => !p.total).map(n).reduce((a, b) => a + b, 0), n(ps.find(p => p.total)), matchsClubUniques().length]; })()""" % dec)
                self.assertEqual(r[0], r[2])
                self.assertEqual(r[1], r[2])
        # activité : même comptage que l'onglet Saisons, et les répartitions retombent sur le total
        self.assertTrue(self.js("""periodesBilan('saison').every(p => { const b = bilanPeriode(p), x = b.joues, s = o => Object.values(o).reduce((a, n) => a + n, 0);
            return x.j === x.tournoi + x.ic && x.j === s(x.parTableau) && x.parCat['H (tous tableaux)'] + x.parCat['F (tous tableaux)'] === x.j
              && ['SH', 'SD', 'DH', 'DD', 'MX'].reduce((a, c) => a + x.parCat[c], 0) === x.j && x.j >= b.tous.j
              && (!p.total || x.j === donneesSaisons().synthese.find(r => r.l.startsWith('Matchs joués')).v(AN0)); })"""))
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

    def test_comparatif_des_saisons(self):
        self.aller("#club/saisons")
        # données fictives : la saison passée est la copie de celle-ci, 52 semaines plus tôt, pour les joueurs lus
        r = self.js("""DATA.joueurs.map(j => { const c = comparerSaisons(j), a = c.par[AN0], b = c.par[AN0 - 1];
            return [j.licence, !!b, !!b && b.b.j > 0, b && a.b.j === b.b.j && a.b.v === b.b.v && a.comp === b.comp && Math.abs((a.ecart || 0) - (b.ecart || 0)) < 1, c.activite, c.perf]; })""")
        self.assertEqual(sum(1 for x in r if not x[1]), 1)  # pas encore lu
        self.assertEqual(sum(1 for x in r if x[1] and not x[2]), 1)  # n'a pas joué : aucune référence
        for licence, lu, joue, identique, activite, perf in r:
            with self.subTest(joueur=licence):
                if lu and joue:
                    self.assertTrue(identique)
                    self.assertNotEqual(activite, -1)
                else:
                    self.assertIsNone(activite)
                    self.assertIsNone(perf)
        # un double joué par deux joueurs du club compte une fois, pour toutes les saisons
        self.assertTrue(self.js("""(() => { const n = a => matchsClubAn(a).length, parJoueur = DATA.joueurs.reduce((s, j) => s + (matchsAn(j.licence, AN0 - 1) || []).filter(m => !m.intra_club).length, 0);
            return matchsClubAn(AN0).length === matchsClubUniques().length && n(AN0 - 1) < parJoueur && n(AN0 - 1) <= n(AN0) && n(AN0 - 2) < n(AN0 - 1); })()"""))
        # activité : matchs joués = somme des tableaux = somme des mois = moyenne par joueur x joueurs, pour chaque saison
        for an, total, tableaux, mois, moyenne in self.js("""(() => { const D = donneesSaisons(), v = (l, a) => D.synthese.find(r => r.l.startsWith(l)).v(a);
                return D.ans.map(a => [a, v('Matchs joués', a), T.reduce((s, t) => s + v('dont ' + t.toLowerCase(), a), 0),
                  a === AN0 ? D.moisJoues('tous').get(a).reduce((x, y) => x + y, 0) : null, v('Matchs par joueur', a) * v('Joueurs', a)]); })()"""):
            with self.subTest(saison=an):
                self.assertEqual(total, tableaux)
                self.assertAlmostEqual(total, moyenne, places=6)
                if mois is not None:
                    self.assertEqual(total, mois)
        feuilles = self.js("feuillesSaisons(donneesSaisons()).map(f => [f.nom, f.lignes.length, f.lignes.every(l => l.length === f.entetes.length || f.formatsLignes)])")
        self.assertEqual([f[0] for f in feuilles], ["Même période", "Par mois", "Joueurs"])
        self.assertTrue(all(n and ok for _, n, ok in feuilles))
        for cat in ("SD", "MX", "tous"):
            self.d.execute_script(f"document.querySelector('#saiCat [data-c={cat}]').click()")
            time.sleep(0.2)
            self.assertNotRegex(self.js("document.querySelector('#main').innerText"), r"undefined|NaN|Infinity")
        self.d.execute_script("document.querySelector('#saiFiltre [data-f=activite0]').click()")
        self.verifier_sans_erreur("comparatif des saisons")
        self.aller("#joueur/" + df.CLUB["Cyril CHARLIE"][1])
        self.assertTrue(self.js("!!document.querySelector('#jSaisonsCumul svg')"))
        self.assertIn("Par rapport aux saisons précédentes", self.js("document.querySelector('#main').innerText"))

    def test_lecture_des_saisons_passees(self):
        """saisons.lire_joueur sur une page fictive au fonctionnement de myffbad : dernière saison seule par défaut,
        « Depuis <année> » à cliquer, résultats chargés par lots avec « Voir plus »."""
        from unittest import mock
        import saisons
        import statsJoueurs as sj
        page = pathlib.Path(self.tmp.name, "historique.html")
        page.write_text(PAGE_HISTORIQUE, encoding="utf-8")

        def ouvrir(driver, url):
            driver.get(page.as_uri())
            return True

        with mock.patch.object(sj, "_charger_page_joueur", ouvrir):
            lu = saisons.lire_joueur(self.d, "00000001", "Alice TESTEUR", [2025, 2024])
        self.assertEqual({a: len(ms) for a, ms in lu.items()}, {"2025": 15, "2024": 12})  # 5 + 4 tournois, 3 tableaux ; 2023 ignoré
        self.assertEqual({m[1] for m in lu["2025"]}, {"S", "D", "M"})
        self.assertEqual(lu["2025"][0][5:7], [1400, 1600])
        self.assertTrue(all(m[2] for m in lu["2025"]))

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
