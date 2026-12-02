"""Lecture de l'historique des résultats (page classement-historique), sur une page fictive :
python -m unittest discover -s tests -t ."""
import unittest

from bs4 import BeautifulSoup

from tests import donnees_fictives  # noqa: F401  (ajoute le dossier du projet au chemin)
import historique_joueurs as hj  # noqa: E402


def ligne_match(adversaire, club_adverse, classement, cote, score_moi, score_adv, gagne):
    """une ligne de match fictive au format myffbad (le vainqueur en haut)"""
    moi = '<div><span><span>Alice TESTEUR</span></span></div>'
    adv = f'<div><a data-testid="app-link" href="/joueur/00000001">{adversaire}<span></span></a></div>'
    noms = (moi + adv) if gagne else (adv + moi)
    club_moi, club_adv = '<div><a data-testid="app-link">GAB38</a></div>', f'<div><a data-testid="app-link">{club_adverse}</a></div>'
    clubs = (club_moi + club_adv) if gagne else (club_adv + club_moi)
    rangs = f'<div><div data-testid="badge-ranking">D7</div></div><div><div data-testid="badge-ranking">{classement}</div></div>'
    rangs = rangs if gagne else f'<div><div data-testid="badge-ranking">{classement}</div></div><div><div data-testid="badge-ranking">D7</div></div>'
    cotes = f'<div><span>1400</span></div><div><span>{cote}</span></div>' if gagne else f'<div><span>{cote}</span></div><div><span>1400</span></div>'
    haut, bas = (score_moi, score_adv) if gagne else (score_adv, score_moi)
    score = '<table data-testid="row-details-score"><tbody><tr>' + ''.join(f'<td>{x}</td>' for x in haut) + '</tr><tr>' + ''.join(f'<td>{x}</td>' for x in bas) + '</tr></tbody></table>'
    return (f'<tr><td><div></div></td><td>Poule A</td><td><div data-testid="row-details-club">{clubs}</div></td>'
            f'<td><div data-testid="row-details-points"><div><span>10</span></div><div><span>-8</span></div></div></td>'
            f'<td><div data-testid="row-details-ranking">{rangs}</div></td><td><div data-testid="row-details-rate">{cotes}</div></td>'
            f'<td><div data-testid="row-details-name">{noms}</div></td><td>{score}</td></tr>')


PAGE = f'''<div data-testid="player-results"><table data-testid="table"><tbody>
<tr><td>04 janvier 2026</td><td>Tournoi Fictif de Testville</td><td>D7</td><td><span>Voir les matchs</span></td></tr>
<tr><td colspan="5"><div data-testid="row-details"><table data-testid="table"><tbody>
{ligne_match("Bob EXEMPLE", "ABC38", "R6", 1600, [21, 21], [15, 18], True)}
{ligne_match("Carl MODELE", "XYZ74", "D8", 1250, [18, 15], [21, 21], False)}
</tbody></table></div></td></tr>
<tr><td>09 novembre 2025</td><td>Interclubs Fictifs Régionaux</td><td>01-AAA-1 contre 38-GAB-3</td><td><span>Voir les matchs</span></td></tr>
</tbody></table></div>'''


class TestHistorique(unittest.TestCase):
    def test_evenements_a_quatre_colonnes_et_matchs_avec_club_et_classement_adverses(self):
        evenements = hj.parse_resultats_historique(BeautifulSoup(PAGE, "html.parser"), "Alice TESTEUR")
        self.assertEqual([e["evenement"] for e in evenements], ["Tournoi Fictif de Testville", "Interclubs Fictifs Régionaux"])
        self.assertTrue(evenements[1]["est_interclub"])
        matchs = evenements[0]["matchs"]
        self.assertEqual(len(matchs), 2)
        self.assertEqual(matchs[0]["noms_adverses"], ["Bob EXEMPLE"])
        self.assertTrue(matchs[0]["victoire"])
        self.assertEqual(matchs[0]["classements_adverses"], ["R6"])
        self.assertFalse(matchs[1]["victoire"])
        self.assertEqual(matchs[1]["noms_adverses"], ["Carl MODELE"])
        self.assertEqual(matchs[1]["classements_adverses"], ["D8"])

    def test_resume_pour_le_jeu(self):
        resume = hj.resumer(hj.parse_resultats_historique(BeautifulSoup(PAGE, "html.parser"), "Alice TESTEUR"), "Simple")
        self.assertEqual(resume[0]["date"], "2026-01-04")
        self.assertEqual(resume[0]["tableau"], "Simple")
        self.assertEqual(resume[0]["matchs"][0]["cote"], 1600)


if __name__ == "__main__":
    unittest.main()
