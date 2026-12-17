fruits = ["pomme", "banane", "orange", "poire", "fraise"]

fruits.extend(["kiwi", "mangue"])
del fruits[2]
fruits.sort()

print("Fruits par ordre alphabétique :")
for fruit in fruits:
    print(fruit)
