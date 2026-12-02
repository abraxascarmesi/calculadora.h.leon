import math

import pytest
from fastapi.testclient import TestClient

from app.evaluator import CalculationError, evaluate
from app.main import app

client = TestClient(app)


# ----------------------------------------------------------- Evaluador
@pytest.mark.parametrize(
    "expr, mode, expected",
    [
        ("2+3*4", "deg", 14),
        ("2^10", "deg", 1024),
        ("(1+2)*3", "deg", 9),
        ("10÷4", "deg", 2.5),
        ("3×3", "deg", 9),
        ("sin(30)", "deg", 0.5),
        ("cos(pi)", "rad", -1),
        ("asin(1)", "deg", 90),
        ("sqrt(16)", "deg", 4),
        ("√(81)", "deg", 9),
        ("cbrt(-27)", "deg", -3),
        ("root(32, 5)", "deg", 2),
        ("log(1000)", "deg", 3),
        ("log2(8)", "deg", 3),
        ("ln(e)", "deg", 1),
        ("5!", "deg", 120),
        ("(2+1)!", "deg", 6),
        ("fact(4)", "deg", 24),
        ("50%", "deg", 0.5),
        ("2pi", "rad", 2 * math.pi),
        ("2(3+4)", "deg", 14),
        ("(1+1)(2+2)", "deg", 8),
        ("1e3+1", "deg", 1001),
        ("sin(180)", "deg", 0),
        ("-3^2", "deg", -9),
        ("abs(-7.5)", "deg", 7.5),
    ],
)
def test_evaluate(expr, mode, expected):
    assert evaluate(expr, mode) == pytest.approx(expected)


def test_ans_variable():
    assert evaluate("ans*2", ans=21) == 42


@pytest.mark.parametrize(
    "expr",
    [
        "1/0",
        "sqrt(-1)",
        "log(0)",
        "__import__('os')",
        "open('x')",
        "().__class__",
        "2**99999",
        "tan(90)",
        "fact(1000)",
        "2+",
        "foo(2)",
        "x+1",
        "'a'*3",
    ],
)
def test_evaluate_errors(expr):
    with pytest.raises(CalculationError):
        evaluate(expr, "deg")


# ----------------------------------------------------------------- API
def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_calculate_ok():
    r = client.post("/api/calculate", json={"expression": "sin(30) + 2^3", "angle_mode": "deg"})
    assert r.status_code == 200
    body = r.json()
    assert body["result"] == pytest.approx(8.5)
    assert body["formatted"] == "8.5"


def test_calculate_error():
    r = client.post("/api/calculate", json={"expression": "1/0"})
    assert r.status_code == 400
    assert "cero" in r.json()["detail"]


def test_calculate_bad_mode():
    r = client.post("/api/calculate", json={"expression": "1", "angle_mode": "grad"})
    assert r.status_code == 422


def test_batch():
    r = client.post("/api/calculate/batch", json={"expressions": ["1+1", "1/0"]})
    assert r.status_code == 200
    a, b = r.json()
    assert a["result"] == 2 and b["error"]


def test_functions():
    r = client.get("/api/functions")
    names = {f["name"] for f in r.json()["functions"]}
    assert {"sin", "log", "sqrt", "fact"} <= names


def test_ui_served():
    r = client.get("/")
    assert r.status_code == 200 and "Calculadora" in r.text
    assert client.get("/static/app.js").status_code == 200
