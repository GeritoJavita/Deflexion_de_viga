"""
Núcleo matemático: deflexión de vigas de Euler-Bernoulli.

Ecuación diferencial (lineal, de cuarto orden, no homogénea):

        E·I · v''''(x) = w(x)

v : deflexión (positiva hacia ABAJO)      w : carga (positiva hacia abajo)

Se reescribe como un sistema de cuatro EDO de primer orden:

        v' = θ        θ' = -M/(E·I)        M' = V        V' = -w(x)

Unidades internas: kN y m.
"""

from dataclasses import dataclass

import numpy as np

# Condiciones de frontera: índices del estado [v, θ, M, V] que valen cero
APOYOS = {
    "Simplemente apoyada": ((0, 2), (0, 2)),
    "En voladizo (empotrada-libre)": ((0, 1), (2, 3)),
    "Doblemente empotrada": ((0, 1), (0, 1)),
    "Empotrada-apoyada": ((0, 1), (0, 2)),
}
NOMBRES_ESTADO = ("v", "v'", "M", "V")

METODOS = ("Runge-Kutta 4", "Heun (RK2)", "Euler")
ORDEN_TEORICO = {"Runge-Kutta 4": 4, "Heun (RK2)": 2, "Euler": 1}

PUNTUAL = "Puntual"
DISTRIBUIDA = "Distribuida (uniforme/trapezoidal)"
SENOIDAL = "Senoidal"


class ErrorDatos(ValueError):
    """Error causado por datos de entrada no válidos."""


@dataclass
class Carga:
    tipo: str
    w1: float          # P [kN], o intensidad inicial [kN/m], o amplitud [kN/m]
    w2: float = 0.0    # intensidad final (solo distribuida)
    a: float = 0.0     # posición inicial [m]
    b: float = 0.0     # posición final [m] (solo distribuida)

    def texto(self):
        if self.tipo == PUNTUAL:
            return f"Puntual P = {self.w1:g} kN en x = {self.a:g} m"
        if self.tipo == DISTRIBUIDA:
            return (f"Distribuida {self.w1:g} → {self.w2:g} kN/m, "
                    f"de x = {self.a:g} a {self.b:g} m")
        return f"Senoidal w0·sin(πx/L), w0 = {self.w1:g} kN/m"


@dataclass
class Problema:
    L: float                 # longitud [m]
    E: float                 # módulo de elasticidad [GPa]
    I: float                 # momento de inercia [cm⁴]
    apoyo: str
    cargas: list
    n: int = 40              # número de pasos
    metodo: str = "Runge-Kutta 4"

    @property
    def EI(self):
        # GPa·cm⁴  ->  kN·m^2
        return self.E * self.I * 0.01

    def validar(self):
        for nombre, valor in (("La longitud L", self.L),
                              ("El módulo E", self.E),
                              ("La inercia I", self.I)):
            if not np.isfinite(valor) or valor <= 0:
                raise ErrorDatos(f"{nombre} debe ser un número mayor que cero.")
        if not 0.1 <= self.L <= 1000:
            raise ErrorDatos("La longitud L debe estar entre 0.1 y 1000 m.")
        if not 0.01 <= self.E <= 2000:
            raise ErrorDatos("El módulo E debe estar entre 0.01 y 2000 GPa.")
        if not 0.01 <= self.I <= 1e10:
            raise ErrorDatos("La inercia I debe estar entre 0.01 y 1e10 cm⁴.")
        if self.apoyo not in APOYOS:
            raise ErrorDatos("Seleccione un tipo de apoyo.")
        if self.metodo not in METODOS:
            raise ErrorDatos("Seleccione un método numérico.")
        if not 2 <= self.n <= 5000:
            raise ErrorDatos("El número de pasos n debe estar entre 2 y 5000.")
        if not self.cargas:
            raise ErrorDatos("Agregue al menos una carga a la viga.")
        for c in self.cargas:
            validar_carga(c, self.L)


def validar_carga(c, L):
    valores = (c.w1, c.w2, c.a, c.b)
    if not all(np.isfinite(valores)):
        raise ErrorDatos("La carga contiene valores no numéricos.")
    if abs(c.w1) > 1e6 or abs(c.w2) > 1e6:
        raise ErrorDatos("La magnitud de la carga es demasiado grande (máx. 1e6).")
    if c.w1 == 0 and (c.tipo != DISTRIBUIDA or c.w2 == 0):
        raise ErrorDatos("La carga no puede ser cero.")
    if c.tipo == PUNTUAL and not 0 <= c.a <= L:
        raise ErrorDatos(f"La posición de la carga puntual debe estar entre 0 y {L:g} m.")
    if c.tipo == DISTRIBUIDA:
        if not (0 <= c.a < c.b <= L):
            raise ErrorDatos(f"Debe cumplirse 0 ≤ inicio < fin ≤ {L:g} m.")
        if c.b - c.a < 1e-6 * L:
            raise ErrorDatos("El tramo de la carga distribuida es demasiado corto.")


# ----------------------------------------------------------------------
#  Solución numérica
# ----------------------------------------------------------------------
def construir_malla(p):
    """Malla que coloca un nodo en cada discontinuidad de la carga."""
    puntos = {0.0, float(p.L)}
    for c in p.cargas:
        if c.tipo == PUNTUAL:
            puntos.add(float(c.a))
        elif c.tipo == DISTRIBUIDA:
            puntos.update((float(c.a), float(c.b)))
    ordenados = []
    for x in sorted(puntos):
        if not ordenados or x - ordenados[-1] > 1e-9 * p.L:
            ordenados.append(x)
    ordenados[-1] = float(p.L)

    h = p.L / p.n
    malla = [np.array([0.0])]
    for ini, fin in zip(ordenados[:-1], ordenados[1:]):
        pasos = max(1, int(np.ceil((fin - ini) / h - 1e-9)))
        malla.append(np.linspace(ini, fin, pasos + 1)[1:])
    return np.concatenate(malla)


def carga_en_tramo(p, x, medio):
    """w(x) dentro del tramo cuyo punto medio es 'medio' (evita ambigüedad en saltos)."""
    total = 0.0
    for c in p.cargas:
        if c.tipo == DISTRIBUIDA and c.a < medio < c.b:
            total += c.w1 + (c.w2 - c.w1) * (x - c.a) / (c.b - c.a)
        elif c.tipo == SENOIDAL:
            total += c.w1 * np.sin(np.pi * x / p.L)
    return total


def _integrar(p, x, y0, con_carga):
    """Integra el sistema de EDO desde x = 0. Devuelve estados en cada nodo."""
    EI = p.EI
    puntuales = [c for c in p.cargas if c.tipo == PUNTUAL] if con_carga else []

    def saltos(y, xi):
        # Una carga puntual produce un salto en el cortante
        for c in puntuales:
            if abs(c.a - xi) <= 1e-9 * p.L:
                y[3] -= c.w1
        return y

    Y = np.zeros((len(x), 4))
    y = saltos(np.array(y0, dtype=float), x[0])
    Y[0] = y
    for i in range(len(x) - 1):
        xi, h = x[i], x[i + 1] - x[i]
        medio = xi + h / 2

        def f(s, u):
            w = carga_en_tramo(p, s, medio) if con_carga else 0.0
            return np.array([u[1], -u[2] / EI, u[3], -w])

        k1 = f(xi, y)
        if p.metodo == "Euler":
            y = y + h * k1
        elif p.metodo == "Heun (RK2)":
            k2 = f(xi + h, y + h * k1)
            y = y + h / 2 * (k1 + k2)
        else:  # Runge-Kutta de cuarto orden
            k2 = f(medio, y + h / 2 * k1)
            k3 = f(medio, y + h / 2 * k2)
            k4 = f(xi + h, y + h * k3)
            y = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        y = saltos(y.copy(), x[i + 1])
        Y[i + 1] = y
    return Y


def resolver_numerico(p):
    """
    Problema de valores en la frontera resuelto con DISPARO LINEAL:
    como la EDO es lineal,  y = y_particular + s1·y_h1 + s2·y_h2,
    y las constantes s1, s2 se eligen para cumplir las condiciones en x = L.
    """
    x = construir_malla(p)
    en_0, en_L = APOYOS[p.apoyo]
    libres = [k for k in range(4) if k not in en_0]

    particular = _integrar(p, x, [0, 0, 0, 0], con_carga=True)
    homogeneas = []
    for k in libres:
        y0 = np.zeros(4)
        y0[k] = 1.0
        homogeneas.append(_integrar(p, x, y0, con_carga=False))

    A = np.array([[H[-1, j] for H in homogeneas] for j in en_L])
    b = -np.array([particular[-1, j] for j in en_L])
    s = np.linalg.solve(A, b)

    Y = particular + s[0] * homogeneas[0] + s[1] * homogeneas[1]
    iniciales = np.zeros(4)
    iniciales[libres] = s
    return x, Y, iniciales


# ----------------------------------------------------------------------
#  Solución analítica (exacta) con funciones de singularidad de Macaulay
# ----------------------------------------------------------------------
def _macaulay(x, a, n, tol):
    """<x - a>^n / n!   (vale cero si x < a)."""
    d = x - a
    activo = d >= -tol
    factorial = float(np.prod(np.arange(1, n + 1))) if n else 1.0
    return np.where(activo, np.maximum(d, 0.0) ** n, 0.0) / factorial


def _particular_exacta(p, x):
    """Derivadas 0 a 3 de la parte particular de E·I·v."""
    d = np.zeros((4, len(x)))
    tol = 1e-9 * p.L
    for c in p.cargas:
        if c.tipo == PUNTUAL:
            for k in range(4):
                d[k] += c.w1 * _macaulay(x, c.a, 3 - k, tol)
        elif c.tipo == DISTRIBUIDA:
            m = (c.w2 - c.w1) / (c.b - c.a)
            for k in range(4):
                d[k] += (c.w1 * _macaulay(x, c.a, 4 - k, tol)
                         + m * _macaulay(x, c.a, 5 - k, tol)
                         - c.w2 * _macaulay(x, c.b, 4 - k, tol)
                         - m * _macaulay(x, c.b, 5 - k, tol))
        else:
            q = np.pi / p.L
            d[0] += c.w1 * np.sin(q * x) / q**4
            d[1] += c.w1 * np.cos(q * x) / q**3
            d[2] -= c.w1 * np.sin(q * x) / q**2
            d[3] -= c.w1 * np.cos(q * x) / q
    return d


def _base_homogenea(x):
    """Derivadas de la solución homogénea C0 + C1·x + C2·x²/2 + C3·x³/6."""
    u, z = np.ones_like(x), np.zeros_like(x)
    return np.array([[u, x, x**2 / 2, x**3 / 6],
                     [z, u, x, x**2 / 2],
                     [z, z, u, x],
                     [z, z, z, u]])


def resolver_exacto(p, x):
    """Devuelve (estados [v, θ, M, V] en x, constantes C0..C3 de E·I·v)."""
    x = np.asarray(x, dtype=float)
    extremos = np.array([0.0, p.L])
    base = _base_homogenea(extremos)
    part = _particular_exacta(p, extremos)

    # estado [v, θ, M, V]  ->  (orden de la derivada de E·I·v, signo)
    mapa = ((0, 1), (1, 1), (2, -1), (3, -1))
    A, b = [], []
    for lado, condiciones in enumerate(APOYOS[p.apoyo]):
        for j in condiciones:
            orden = mapa[j][0]
            A.append(base[orden, :, lado])
            b.append(-part[orden, lado])
    C = np.linalg.solve(np.array(A), np.array(b))

    derivadas = np.einsum("kjn,j->kn", _base_homogenea(x), C) + _particular_exacta(p, x)
    Y = np.column_stack((derivadas[0] / p.EI, derivadas[1] / p.EI,
                         -derivadas[2], -derivadas[3]))
    return Y, C


# ----------------------------------------------------------------------
#  Resultados y errores
# ----------------------------------------------------------------------
@dataclass
class Resultado:
    problema: Problema
    x: np.ndarray
    Y: np.ndarray            # numérico [v, θ, M, V]
    exacta: np.ndarray       # exacto en los mismos nodos
    x_fina: np.ndarray
    exacta_fina: np.ndarray
    C: np.ndarray
    reacciones: list
    error_abs: np.ndarray    # |v exacta - v numérica| [m]
    error_rel: np.ndarray    # [%], NaN donde la exacta es cero
    error_max: float
    error_rms: float
    error_global: float      # error máximo / deflexión máxima [%]


def resolver(p):
    p.validar()
    x, Y, _ = resolver_numerico(p)

    # Malla fina para dibujar la curva exacta y localizar los máximos
    especiales = [c.a for c in p.cargas] + [c.b for c in p.cargas if c.tipo == DISTRIBUIDA]
    antes = [e - 1e-7 * p.L for e in especiales if e > 0]
    x_fina = np.unique(np.clip(np.concatenate(
        (np.linspace(0, p.L, 2001), especiales, antes)), 0, p.L))
    exacta_fina, C = resolver_exacto(p, x_fina)
    exacta, _ = resolver_exacto(p, x)

    if not (np.all(np.isfinite(Y)) and np.all(np.isfinite(exacta))):
        raise ErrorDatos("El cálculo produjo valores no finitos. Revise los datos.")

    error_abs = np.abs(exacta[:, 0] - Y[:, 0])
    vmax = np.max(np.abs(exacta_fina[:, 0]))
    # Cargas puestas justo sobre los apoyos: no hay deflexión que calcular
    carga_ref = sum(max(abs(c.w1), abs(c.w2)) * (1 if c.tipo == PUNTUAL else p.L)
                    for c in p.cargas)
    if vmax <= 1e-9 * carga_ref * p.L**3 / p.EI:
        raise ErrorDatos("La viga no se deforma: las cargas actúan directamente sobre "
                         "los apoyos o se anulan entre sí. Cambie las cargas.")
    significativo = np.abs(exacta[:, 0]) > 1e-8 * vmax
    error_rel = np.full(len(x), np.nan)
    error_rel[significativo] = (error_abs[significativo]
                                / np.abs(exacta[significativo, 0]) * 100)

    return Resultado(
        problema=p, x=x, Y=Y, exacta=exacta, x_fina=x_fina,
        exacta_fina=exacta_fina, C=C, reacciones=calcular_reacciones(p, Y),
        error_abs=error_abs, error_rel=error_rel,
        error_max=float(error_abs.max()),
        error_rms=float(np.sqrt(np.mean(error_abs**2))),
        error_global=float(error_abs.max() / vmax * 100))


def calcular_reacciones(p, Y):
    """Fuerzas (+ hacia arriba) y momentos en los apoyos."""
    en_0, en_L = APOYOS[p.apoyo]
    tol = 1e-9 * p.L
    salida = []
    carga_en_0 = sum(c.w1 for c in p.cargas if c.tipo == PUNTUAL and c.a <= tol)
    salida.append(("Fuerza en x = 0", Y[0, 3] + carga_en_0, "kN"))
    if 1 in en_0:
        salida.append(("Momento en x = 0", Y[0, 2], "kN·m"))
    if 0 in en_L:
        salida.append(("Fuerza en x = L", -Y[-1, 3], "kN"))
    if 1 in en_L:
        salida.append(("Momento en x = L", Y[-1, 2], "kN·m"))
    return [(n, 0.0 if abs(v) < 1e-9 else float(v), u) for n, v, u in salida]


def estudio_convergencia(p, pasos=(4, 8, 16, 32, 64, 128, 256)):
    """Error máximo de cada método al refinar la malla."""
    datos = {}
    for metodo in METODOS:
        hs, errores = [], []
        for n in pasos:
            q = Problema(p.L, p.E, p.I, p.apoyo, p.cargas, n, metodo)
            r = resolver(q)
            hs.append(float(np.max(np.diff(r.x))))
            errores.append(r.error_max)
        datos[metodo] = (np.array(hs), np.array(errores))
    return datos


def orden_observado(hs, errores, escala):
    """Pendiente en escala log-log. None si el error es solo de redondeo."""
    util = errores > 1e-9 * escala
    if util.sum() < 3 or len(np.unique(hs[util])) < 3:
        return None
    return float(np.polyfit(np.log(hs[util]), np.log(errores[util]), 1)[0])
