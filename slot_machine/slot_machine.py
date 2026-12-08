import random # importing random module to generate random slot machine values
MAX_LINES = 3
MAX_BET = 100
MIN_BET = 1
ROWS = 3
COLUMNS = 3
# global constant : a variable defined at the module level (outside of any function or class) 
# that is intended to hold a value that should not change throughout the program's execution.


symbol_count = {
    "A" : 9,
    "B" : 5,
    "C" : 2,
    "D" : 1
}
symbol_value = {
    "A" : 2,
    "B" : 4,
    "C" : 8,
    "D" : 16
}

# dictionnary declaration for how many times we want a certain symbol to appear
# dict = {"name" : "Alex", "age" : 30}
# randomly select values by using a list that contains all different values
# and then choose a value that will be removed from the list

# VISUAL EXAMPLE OF THE RESULT : 
# A  D  C  ← Row 1
# B  A  D  ← Row 2
# C  B  A  ← Row 3

# 1 - looping through the dictionnary
# 2 - A = symbol, symbol count = 2
# 3 - in the second for loop, we add the symbol twice to the symbol list
# 3.2 - We copy the symbols list 
# 4 - defining columns_list, generate column x3 + pick a value for each column and then remove it from the list
# outcome of the 1st iteration : -> ["A", "A"]
def get_slot_machine_spins(ROWS,COLUMNS,symbols):
    all_symbols = [] # our list

    for symbol, symbol_count in symbols.items(): # items gives you the key and the value associated in the dictionnary
        for _ in range(symbol_count):
            all_symbols.append(symbol) # appending adds a single item to the end of a list
    columns = [[], [],[]]

    for col in range(COLUMNS): # for each column
        column = []
        current_symbols = all_symbols[:] # copying the list using the slice operator so that changes don't affect current_symbols

        for _ in range(ROWS):
            value = random.choice(current_symbols)
            current_symbols.remove(value) # remove first instance of value from the list
            column.append(value)
        columns[col] = column
    return columns

# we need to turn columns into rows for easier display // matrix transposition
def print_slot_machine(columns):
    for row in range(len(columns[0])):
        for i, column in enumerate(columns): # enumerate gives us both the index and the item
            if i != len(columns) - 1: # if it's not the last column
                print(column[row], end=" | ") # end is to avoid going to the next line after printing
            else:
                print(column[row])

        print() # print a new line after each row

def deposit():
    while True: # while loop so that we keep asking for a valid amount until we get one
        amount = input("What would you like to deposit?\n")
        if amount.isdigit(): # is.digit is to tell us if something is a valid number or not
            amount = int(amount)
            if amount > 0:
                break
            else:
                print("amount must be greater than 0.")
        else:
            print("Please enter a valid number")
    return amount

def get_bet(max_bet=MAX_BET):
    while True:
        amount = input("What would you like to bet on each line?\n")
        if amount.isdigit():
            amount = int(amount)
            if MIN_BET <= amount <= max_bet:
                break
            else:
                print(f"amount must be between {MIN_BET} and {max_bet}.")
        else:
            print("Please enter a valid number")
    return amount

# next step is to find out the bet and then multiply it by the amount
def get_number_of_lines(max_lines=MAX_LINES):
    while True:
        # string concatenation
        # Using f-string (Python 3.6+)
        lines = input(f"Enter the number of lines to bet on (1-{max_lines})?\n")
        # lines = input("Enter the number of lines to bet on (1-{})?".format(MAX_LINES))
        # lines = input("Enter the number of lines to bet on (1-%d)?" % MAX_LINES)
        if lines.isdigit():
            lines = int(lines)
            if 1 <= lines <= max_lines:
                break
            else:
                print(f"lines must be between 1 and {max_lines}.")
        else:
            print("Please enter a valid number of lines")
    return lines

# comparing each symbol to know whether the user has won * bet
def checking_winnings(columns, lines, bet):
    winnings = 0
    for line in range(lines):
        symbol = columns[0][line]
        for column in columns:
            symbol_to_check = column[line]
            if symbol != symbol_to_check:
                break
        else:
            winnings += symbol_value[symbol] * bet
    return winnings

# calling deposit // start of the program
def main():
    balance = deposit()
    while balance >= MIN_BET:
        print(f"Current balance: ${balance}")
        choice = input("Press Enter to spin or Q to quit.\n").strip().lower()
        if choice == "q":
            break
        if choice:
            print("Press Enter or type Q.")
            continue

        lines = get_number_of_lines(min(MAX_LINES, balance // MIN_BET))
        bet = get_bet(min(MAX_BET, balance // lines))
        total_bet = bet * lines
        print(f"You are betting ${bet} on {lines} lines. Total bet is equal to : ${total_bet}")
        slots = get_slot_machine_spins(ROWS,COLUMNS,symbol_count)
        print_slot_machine(slots)
        winnings = checking_winnings(slots, lines, bet)
        print(f"Payout: ${winnings}")
        balance = balance - total_bet + winnings

    print(f"Final balance: ${balance}")

if __name__ == "__main__":
    main()
