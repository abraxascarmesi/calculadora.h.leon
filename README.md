# CalcSci — Calculadora Científica (FastAPI + Uvicorn + Docker)

Web app simple con interfaz de calculadora científica y una API REST en Python.

```
calc-cientifica/
├── app/
│   ├── main.py          # FastAPI: endpoints API + sirve la UI
│   ├── evaluator.py     # Evaluador matemático seguro (AST, sin eval)
│   └── static/          # UI: index.html, styles.css, app.js
├── tests/test_api.py    # 47 tests (pytest)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── requirements-dev.txt
```

## Ejecutar con Docker

```bash
docker build -t calculadora-cientifica .
docker run -p 8000:8000 calculadora-cientifica
# o bien
docker compose up --build
```

Abrir http://localhost:8000 (UI) y http://localhost:8000/docs (Swagger).

## Ejecutar en local (sin Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
pytest -q
```

## API

| Método | Ruta                   | Descripción                                   |
|--------|------------------------|-----------------------------------------------|
| GET    | `/api/health`          | Estado del servicio                           |
| POST   | `/api/calculate`       | Evalúa una expresión                          |
| POST   | `/api/calculate/batch` | Evalúa hasta 50 expresiones                   |
| GET    | `/api/functions`       | Lista funciones, constantes y operadores      |

Ejemplo:

```bash
curl -X POST http://localhost:8000/api/calculate \
  -H "Content-Type: application/json" \
  -d '{"expression": "sin(30) + sqrt(16) * 2^3", "angle_mode": "deg"}'
```

```json
{"expression":"sin(30) + sqrt(16) * 2^3","result":32.5,"formatted":"32.5","angle_mode":"deg","timestamp":"..."}
```

Errores matemáticos (división por cero, dominio, etc.) devuelven **400** con un mensaje en español.

## Qué soporta

- Operadores: `+ - * / × ÷ ^ % !` y paréntesis
- Trigonométricas (DEG/RAD): `sin cos tan asin acos atan`
- Hiperbólicas: `sinh cosh tanh`
- Logaritmos/exponencial: `log` (base 10 o `log(x, b)`), `ln`, `log2`, `exp`
- Raíces y potencias: `sqrt √ cbrt root(x,n) pow(x,y)`
- Otras: `abs fact floor ceil round mod min max`
- Constantes: `pi π e tau phi` · variable `ans` (último resultado)
- Multiplicación implícita: `2pi`, `3(4+1)`, `(1+1)(2+2)`

## UI

- Vista previa del resultado mientras escribes
- Tecla **2nd** para funciones inversas (sin⁻¹, eˣ, 10ˣ, ∛, ⁿ√…)
- Historial persistente (clic = reutilizar expresión, doble clic = usar resultado)
- Soporte de teclado: números/operadores, `Enter` = igual, `Esc` = borrar todo
- Diseño responsive (en móvil el historial se abre con ⟲)

## Seguridad

El evaluador **no usa `eval()`**: parsea con `ast` y sólo admite números, operadores
y funciones de una lista blanca. Limita longitud de la expresión, tamaño del exponente
y del factorial para evitar abusos. El contenedor corre con usuario sin privilegios.
