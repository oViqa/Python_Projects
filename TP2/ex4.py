from pathlib import Path
from shutil import copyfile
from string import ascii_uppercase


def ecrire_fichier(chemin):
    nombres = " ".join(str(nombre) for nombre in range(1, 21))
    lettres = " ".join(ascii_uppercase)
    chemin.write_text(f"{nombres}\n{lettres}\n", encoding="utf-8")


def lire_fichier(chemin):
    print(chemin.read_text(encoding="utf-8"), end="")


def copier_fichier(source, destination):
    copyfile(source, destination)


if __name__ == "__main__":
    source = Path("nombres_et_lettres.txt")
    destination = Path("copie_nombres_et_lettres.txt")

    try:
        ecrire_fichier(source)
        lire_fichier(source)
        copier_fichier(source, destination)
        print(f"Copie créée dans {destination}.")
    except (OSError, UnicodeError) as erreur:
        print(f"Erreur de fichier : {erreur}")
