import pytest
from calculator import add, subtract, multiply, divide, power, calculate

def test_add():
    assert add(2, 3) == 5

def test_subtract():
    assert subtract(5, 2) == 3

def test_multiply():
    assert multiply(4, 3) == 12

def test_divide():
    assert divide(10, 2) == 5

def test_power():
    assert power(2, 3) == 8

def test_divide_by_zero():
    with pytest.raises(ValueError):
        divide(1, 0)

def test_calculate():
    assert calculate("2 + 3") == 5.0
    assert calculate("2 ** 3") == 8.0

def test_calculate_unknown_operator():
    with pytest.raises(ValueError):
        calculate("2 % 3")

def test_calculate_invalid_input():
    with pytest.raises(ValueError):
        calculate("abc")
