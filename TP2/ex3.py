personnes = {"Amine": 20, "Salma": 19, "Youssef": 22, "Nora": 21, "Omar": 23}

personnes["Lina"] = 20
del personnes["Omar"]

print("Noms :", list(personnes.keys()))
print("Âges :", list(personnes.values()))
