"""Tests des dossiers construits (`construit = true`) et de ce qu'ils demandent :
fichiers ignorés par git, racine du dépôt étudiant pour cible, droit d'exécution,
étapes sans la source, description de PR trop longue.
"""

import os
import shutil
import unittest

from test_cycle import CycleBase, sortie_git
from test_publier_etudiant import DOSSIER, Base, ecrire, git, pe

CONSTRUIT = '[[dossier]]\nsource = "out/pub"\ncible = "."\nmiroir = true\nconstruit = true\n'
ARBRE = {"README.md": "nouvel accueil\n", ".gitignore": "*.pdf\n", "pdf/poly.pdf": "%PDF\n",
         "site/index.html": "site\n", "outils/reproduce": "#!/bin/sh\n"}


class Construit(CycleBase):
    """Le dépôt enseignant ignore out/, où l'arbre à publier est construit."""

    def setUp(self):
        super().setUp()
        ecrire(self.ens, {".gitignore": "out/\n"})
        ecrire(self.ens / "out/pub", ARBRE)
        (self.ens / "out/pub/outils/reproduce").chmod(0o755)
        self.cfg = self.config(CONSTRUIT)

    def cote_etudiant(self, chemins):
        ecrire(self.etu, chemins)
        git(self.etu, "add", "-f", "--", *chemins)
        git(self.etu, "commit", "-q", "-m", "avant")
        git(self.etu, "push", "-q", "origin", "HEAD:main")

    def suivis(self):
        return sorted(filter(None, sortie_git(self.cfg.worktree, "ls-files", "-z").split("\0")))

    def test_l_arbre_construit_devient_le_depot_etudiant(self):
        self.cote_etudiant({"vieux/cours.pdf": "x\n", "vieux/énoncé [1].txt": "x\n",
                            "vieux/a*.txt": "x\n"})
        rc, out, err = self.lancer("preparer")
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(self.suivis(), sorted(ARBRE))
        self.assertIn("Supprimés (3)", out)
        self.assertIn("vieux/énoncé [1].txt", out)
        for chemin, contenu in ARBRE.items():
            self.assertEqual((self.cfg.worktree / chemin).read_text(), contenu)

    def test_simuler_annonce_la_meme_chose_sans_rien_ecrire(self):
        rc, out, _ = self.lancer("simuler")
        self.assertEqual(rc, 0)
        self.assertIn("1 modifié(s), 4 ajouté(s)", out)
        self.assertIn("pdf/poly.pdf", out)
        self.assertIsNone(self.en_cours())

    def test_le_droit_d_execution_est_publie(self):
        self.lancer("preparer")
        self.assertTrue(sortie_git(self.cfg.worktree, "ls-files", "-s", "outils/reproduce")
                        .startswith("100755"))

    def test_une_selection_partielle_ne_supprime_rien(self):
        self.cote_etudiant({"vieux.txt": "x\n"})
        rc, out, _ = self.lancer("simuler", "pdf/*")
        self.assertEqual(rc, 0)
        self.assertNotIn("Supprimés", out)
        self.assertIn("vieux.txt", out)

    def test_une_autre_entree_est_protegee_du_miroir(self):
        ecrire(self.ens, {"CNAME": "exemple.org\n"})
        self.cote_etudiant({"CNAME": "exemple.org\n"})
        self.config(CONSTRUIT, '[[fichier]]\nsource = "CNAME"\ncible = "CNAME"\n')
        self.assertEqual(self.lancer("preparer")[0], 0)
        self.assertIn("CNAME", self.suivis())

    def test_exclure(self):
        ecrire(self.ens / "out/pub", {"site/.DS_Store": "x"})
        self.config(CONSTRUIT + 'exclure = [".DS_Store"]\n')
        self.lancer("preparer")
        self.assertEqual(self.suivis(), sorted(ARBRE))

    def test_un_depot_modifie_est_signale(self):
        self.assertNotIn("Avertissements", self.lancer("simuler")[1])
        ecrire(self.ens, {"site/index.html": "retouche\n"})
        self.assertIn("out/pub est construit, et le dépôt enseignant a des modifications non "
                      "commitées", self.lancer("simuler")[1])

    def test_la_source_ne_sert_plus_apres_preparer(self):
        self.lancer("preparer")
        shutil.rmtree(self.ens / "out")
        self.assertRefus(self.lancer("simuler"), "à construire d'abord")
        for commande in (["etat"], ["deployer"], ["finaliser", "--force"], ["vider"]):
            with self.subTest(commande):
                rc, _, err = self.lancer(*commande)
                self.assertEqual((rc, err), (0, ""))

    def test_vider_dit_que_le_reste_est_gere(self):
        self.cote_etudiant({"a.txt": "a\n"})
        rc, out, _ = self.lancer("vider", "a.txt")
        self.assertEqual(rc, 0)
        self.assertIn("Conservés, gérés par publication.toml (1)", out)


class RefusConstruit(Base):
    def setUp(self):
        super().setUp()
        ecrire(self.ens, {".gitignore": "out/\n"})
        ecrire(self.ens / "out/pub", ARBRE)

    def refuse(self, dossier, message):
        with self.assertRaisesRegex(pe.Erreur, message):
            self.config(dossier)

    def test_un_dossier_ignore_reste_refuse_sans_l_option(self):
        self.refuse('[[dossier]]\nsource = "out/pub"\ncible = "x"\n', "est vide")

    def test_la_racine_demande_un_miroir(self):
        self.refuse(CONSTRUIT.replace("miroir = true", "miroir = false"), "refusée")

    def test_construit_non_booleen(self):
        self.refuse(CONSTRUIT.replace("construit = true", 'construit = "oui"'), "true ou false")

    def test_un_dossier_construit_vide(self):
        shutil.rmtree(self.ens / "out/pub")
        (self.ens / "out/pub/site").mkdir(parents=True)
        self.refuse(CONSTRUIT, "est vide")

    def test_un_lien_symbolique(self):
        ecrire(self.ens, {"prive.txt": "x\n"})
        for cible, lien in ((self.ens / "prive.txt", "site/lien.txt"), (self.ens / "site", "lien")):
            with self.subTest(lien):
                os.symlink(cible, self.ens / "out/pub" / lien)
                self.refuse(CONSTRUIT, "lien symbolique")
                (self.ens / "out/pub" / lien).unlink()

    def test_le_dossier_lui_meme_est_un_lien(self):
        (self.ens / "out/pub").rename(self.ens / "out/ailleurs")
        os.symlink(self.ens / "out/ailleurs", self.ens / "out/pub")
        self.refuse(CONSTRUIT, "lien symbolique")

    def test_un_dossier_git(self):
        ecrire(self.ens / "out/pub", {"site/.git/config": "x\n"})
        self.refuse(CONSTRUIT, r"\.git")


class DroitDExecution(Base):
    def test_un_droit_change_seul_est_une_modification(self):
        self.fusionner(self.config(DOSSIER))
        (self.ens / "site/js/a.js").chmod(0o755)
        cfg = self.config(DOSSIER)
        r = self.rapport(cfg)
        self.assertEqual(len(r.modifies), 1)
        self.assertIn("site/js/a.js : droit d'exécution ajouté", r.modifies[0])
        self.fusionner(cfg)
        (self.ens / "site/js/a.js").chmod(0o644)
        r = self.rapport(self.config(DOSSIER))
        self.assertIn("droit d'exécution retiré", r.modifies[0])


class NomsParticuliers(Base):
    def test_un_miroir_supprime_un_nom_accentue(self):
        ecrire(self.ens, {"site/été.html": "x\n"})
        self.fusionner(self.config(DOSSIER))
        (self.ens / "site/été.html").unlink()
        cfg = self.config(DOSSIER)
        self.assertEqual(self.rapport(cfg).supprimes, ["site/été.html"])
        self.preparer(cfg)

    def test_un_nom_a_etoile_n_emporte_pas_les_autres(self):
        ecrire(self.ens, {"site/a*.txt": "x\n", "site/ab.txt": "x\n"})
        ecrire(self.etu, {"site/a*.txt": "x\n", "site/ab.txt": "x\n"})
        git(self.etu, "add", "-A")
        git(self.etu, "commit", "-q", "-m", "avant")
        git(self.etu, "push", "-q", "origin", "HEAD:main")
        (self.ens / "site/a*.txt").unlink()
        cfg = self.config(DOSSIER + 'exclure = ["ab.txt"]\n')
        wt = self.preparer(cfg)
        self.assertFalse((wt / "site/a*.txt").exists())
        self.assertTrue((wt / "site/ab.txt").exists())


class DescriptionLongue(unittest.TestCase):
    def texte(self, ajoutes, supprimes):
        return ("Source : ens@abc.\n\n"
                f"Ajoutés ({ajoutes})\n" + "".join(f"  site/a{i:05}.html\n" for i in range(ajoutes))
                + f"\nSupprimés ({supprimes})\n"
                + "".join(f"  vieux/s{i:05}.html\n" for i in range(supprimes)))

    def test_courte_elle_est_complete(self):
        corps = pe.rapport_markdown(self.texte(300, 20))
        self.assertIn("- site/a00299.html", corps)
        self.assertNotIn("abrégé", corps)

    def test_longue_elle_garde_les_suppressions(self):
        corps = pe.rapport_markdown(self.texte(10000, 20))
        self.assertLessEqual(len(corps), 65536)
        self.assertIn("### Ajoutés (10000)", corps)
        self.assertIn("autres : voir le message du commit", corps)
        self.assertIn("abrégé", corps)
        self.assertIn("- vieux/s00019.html", corps)

    def test_meme_les_suppressions_trop_longues(self):
        corps = pe.rapport_markdown(self.texte(10000, 10000))
        self.assertLessEqual(len(corps), 65536)
        self.assertIn("### Supprimés (10000)", corps)


if __name__ == "__main__":
    unittest.main()
