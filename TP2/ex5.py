import csv
import logging
from pathlib import Path


def afficher_csv(chemin, separateur):
    with chemin.open(encoding="utf-8-sig", newline="") as fichier:
        lignes = [ligne for ligne in csv.reader(fichier, delimiter=separateur, strict=True) if ligne]

    if not lignes:
        print("Le fichier CSV est vide.")
        return

    nombre_colonnes = max(len(ligne) for ligne in lignes)
    largeurs = [0] * nombre_colonnes
    for ligne in lignes:
        ligne.extend([""] * (nombre_colonnes - len(ligne)))
        for indice, valeur in enumerate(ligne):
            largeurs[indice] = max(largeurs[indice], len(valeur))

    for ligne in lignes:
        print(" | ".join(valeur.ljust(largeur) for valeur, largeur in zip(ligne, largeurs)))


def supprimer_fichiers(dossier):
    fichiers = sorted(chemin for chemin in dossier.iterdir() if chemin.is_file())
    if not fichiers:
        print("Aucun fichier à supprimer.")
        return

    for chemin in fichiers:
        print(chemin.name)
    confirmation = input(f"Supprimer ces {len(fichiers)} fichiers de {dossier.resolve()} ? (oui/non) ")
    if confirmation.strip().casefold() != "oui":
        print("Suppression annulée.")
        return

    for chemin in fichiers:
        try:
            chemin.unlink()
            print(f"Supprimé : {chemin.name}")
        except OSError as erreur:
            print(f"Impossible de supprimer {chemin.name} : {erreur}")


def chercher_mot_cle(chemin, mot_cle):
    trouve = False
    with chemin.open(encoding="utf-8") as fichier:
        for numero, ligne in enumerate(fichier, start=1):
            if mot_cle.casefold() in ligne.casefold():
                contenu = ligne.rstrip("\n")
                print(f"{numero} : {contenu}")
                trouve = True
    if not trouve:
        print("Aucune ligne correspondante.")


def creer_journal(chemin):
    logging.basicConfig(
        filename=chemin,
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    logging.info("Démarrage du programme.")
    logging.info("Calcul effectué : 2 + 3 = %s", 2 + 3)
    logging.info("Fin du programme.")
    print(f"Activités enregistrées dans {chemin}.")


def main():
    print("1. Afficher un fichier CSV")
    print("2. Supprimer les fichiers d'un dossier")
    print("3. Rechercher un mot clé")
    print("4. Enregistrer des activités dans un journal")
    choix = input("Votre choix : ").strip()

    try:
        if choix == "1":
            chemin = Path(input("Chemin du fichier CSV : ").strip())
            separateur = input("Séparateur [virgule par défaut] : ").strip() or ","
            if len(separateur) != 1:
                print("Le séparateur doit être un seul caractère.")
                return
            afficher_csv(chemin, separateur)
        elif choix == "2":
            dossier = input("Chemin du dossier : ").strip()
            if dossier:
                supprimer_fichiers(Path(dossier))
            else:
                print("Saisissez le chemin du dossier.")
        elif choix == "3":
            chemin = Path(input("Chemin du fichier texte : ").strip())
            mot_cle = input("Mot clé : ").strip()
            if mot_cle:
                chercher_mot_cle(chemin, mot_cle)
            else:
                print("Saisissez un mot clé.")
        elif choix == "4":
            creer_journal(Path("activites.log"))
        else:
            print("Choix invalide.")
    except (OSError, UnicodeError, csv.Error) as erreur:
        print(f"Erreur de fichier : {erreur}")


if __name__ == "__main__":
    main()
