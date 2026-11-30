"""Test de non-régression : la progression de la mise à jour arrive sur le fil IHM.

Le bug réel (04/11, conditions réelles) : la progression était branchée sur
une lambda SANS objet récepteur, donc exécutée dans le thread ÉMETTEUR —
`dialogue.setValue` appelé depuis le thread réseau, fenêtre « ne réponds
plus » dès le premier bloc. Le fix route la progression par un slot de la
fenêtre ; ce test émet depuis un fil secondaire et vérifie que le slot
s'exécute bien sur le fil principal.
"""

import pathlib
import threading
import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from compteur import mise_a_jour  # noqa: E402
from interface.app import _InstallationMaj, FenetrePrincipale  # noqa: E402


@pytest.fixture
def application():
    app = QApplication.instance() or QApplication([])
    yield app


def test_la_progression_est_traitee_sur_le_fil_ihm(application):
    fenetre = FenetrePrincipale()
    try:
        vus: list[tuple[int, int]] = []  # (valeur, ident du fil)

        class DialogueFaux:
            def setValue(self, valeur):
                vus.append((valeur, threading.get_ident()))

        fenetre._dialogue_maj = DialogueFaux()
        worker = _InstallationMaj(
            {"version": "x", "url_zip": "", "taille_zip": 0,
             "sha256": "", "url_page": ""},
            pathlib.Path("."),
        )
        worker.progression.connect(fenetre._maj_progression)

        fil = threading.Thread(target=lambda: worker.progression.emit(1, 2))
        fil.start()
        fil.join()

        fin = time.monotonic() + 5.0
        while not vus and time.monotonic() < fin:
            QApplication.processEvents()

        assert vus, "la progression n'est jamais arrivée"
        assert vus[0][0] == 50
        assert vus[0][1] == threading.get_ident(), (
            "le slot s'est exécuté sur le fil ÉMETTEUR : toucher un widget "
            "Qt depuis le thread réseau gèle l'interface (bug réel du 04/11)"
        )
    finally:
        fenetre.close()


# -- Barrière SHA-256 de l'installation --------------------------------------
#
# C'est la barrière de sécurité la plus importante de la mise à jour : un zip
# dont l'empreinte ne correspond PAS à l'empreinte publiée doit être effacé
# et AUCUN maillon suivant (préparation du staging, lancement de l'échange)
# ne doit s'exécuter. Aucun test ne couvrait ce chemin avant le 30/11/2026.


def _worker_maj(tmp_path, sha256_publiee="f" * 64):
    dossier = tmp_path / "CompteurManifestation"
    dossier.mkdir(exist_ok=True)
    return _InstallationMaj(
        {"version": "9.9.9", "url_zip": "https://x/z.zip", "taille_zip": 15,
         "sha256": sha256_publiee, "url_page": ""},
        dossier,
    )


def test_installation_refusee_si_empreinte_fausse(application, tmp_path, monkeypatch):
    """Empreinte fausse : le zip est supprimé, staging et échange NON appelés."""
    zip_cible = tmp_path / ".maj-9.9.9.zip"
    appels: list[str] = []

    monkeypatch.setattr(mise_a_jour, "verifier_disque", lambda *a, **k: None)

    def faux_telecharger(url, dest, **kw):
        dest.write_bytes(b"contenu du zip")
        appels.append("telecharger")
        return dest

    def faux_sha(_p):
        appels.append("verifier")
        return "0" * 64  # ne correspond PAS à l'empreinte publiée

    monkeypatch.setattr(mise_a_jour, "telecharger", faux_telecharger)
    monkeypatch.setattr(mise_a_jour, "sha256_fichier", faux_sha)
    monkeypatch.setattr(
        mise_a_jour, "preparer_staging", lambda *a, **k: appels.append("staging")
    )
    monkeypatch.setattr(
        mise_a_jour, "lancer_echange", lambda *a, **k: appels.append("echange")
    )

    worker = _worker_maj(tmp_path)
    echouees: list[str] = []
    prets: list[str] = []
    worker.echouee.connect(echouees.append)
    worker.prete.connect(prets.append)
    worker.run()

    assert appels == ["telecharger", "verifier"], appels
    assert len(echouees) == 1 and "empreinte" in echouees[0], echouees
    assert prets == [], "jamais `prete` quand l'empreinte est fausse"
    assert not zip_cible.exists(), "le zip non vérifié doit être effacé"
    assert not (tmp_path / ".maj-9.9.9").exists(), "aucun staging ne doit exister"


def test_installation_complete_quand_empreinte_juste(application, tmp_path, monkeypatch):
    """Ordre « télécharger → vérifier → préparer → échanger », puis `prete`."""
    zip_cible = tmp_path / ".maj-9.9.9.zip"
    appels: list[str] = []

    monkeypatch.setattr(mise_a_jour, "verifier_disque", lambda *a, **k: None)

    def faux_telecharger(url, dest, **kw):
        dest.write_bytes(b"contenu du zip")
        appels.append("telecharger")
        return dest

    def faux_sha(_p):
        appels.append("verifier")
        return "f" * 64

    def faux_staging(zip_path, dossier_app, version, progression=None):
        appels.append("staging")
        return tmp_path / ".maj-9.9.9" / "mise-a-jour.bat"

    monkeypatch.setattr(mise_a_jour, "telecharger", faux_telecharger)
    monkeypatch.setattr(mise_a_jour, "sha256_fichier", faux_sha)
    monkeypatch.setattr(mise_a_jour, "preparer_staging", faux_staging)
    monkeypatch.setattr(
        mise_a_jour, "lancer_echange", lambda *a, **k: appels.append("echange")
    )

    # Empreinte publiée en MAJUSCULES : la comparaison se fait en minuscules.
    worker = _worker_maj(tmp_path, sha256_publiee="F" * 64)
    echouees: list[str] = []
    prets: list[str] = []
    worker.echouee.connect(echouees.append)
    worker.prete.connect(prets.append)
    worker.run()

    assert appels == ["telecharger", "verifier", "staging", "echange"], appels
    assert prets == ["9.9.9"]
    assert echouees == []
    assert not zip_cible.exists(), "le zip vérifié est nettoyé après la préparation"
