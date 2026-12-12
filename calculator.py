import sys

def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b

def power(a, b):
    return a ** b

def calculate(expression):
    parts = expression.split()
    if len(parts) != 3:
        raise ValueError("Invalid expression")
    operator = parts[1]
    num1 = float(parts[0])
    num2 = float(parts[2])
    if operator == '+':
        return add(num1, num2)
    elif operator == '-':
        return subtract(num1, num2)
    elif operator == '*':
        return multiply(num1, num2)
    elif operator == '/':
        return divide(num1, num2)
    elif operator == '**':
        return power(num1, num2)
    else:
        raise ValueError("Invalid operator")

def main():
    while True:
        text = input("calc> ").strip()
        if text in ("q", "quit"):
            break
        try:
            print(calculate(text))
        except ValueError as e:
            print("Error:", e)

if __name__ == "__main__":
    main()
