villes = ("Tanger", "Tétouan", "Rabat", "Fès", "Marrakech")

print("Deuxième ville :", villes[1])
print("Dernière ville :", villes[-1])

villes += ("Casablanca", "Agadir")
print("Tuple complété :", villes)

ville = input("Quelle ville voulez-vous chercher ? ").strip()
if ville.casefold() in (nom.casefold() for nom in villes):
    print(f"{ville} est présente dans le tuple.")
else:
    print(f"{ville} est absente du tuple.")
