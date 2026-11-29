"""Verifica el programa contra fórmulas clásicas de Resistencia de Materiales."""
import numpy as np
import nucleo as nc

L, E, I, w, P = 6.0, 200.0, 8000.0, 10.0, 15.0
EI = E * I * 0.01
U = nc.Carga(nc.DISTRIBUIDA, w, w, 0, L)
casos = [
    ("Apoyada, uniforme", "Simplemente apoyada", [U], 5*w*L**4/(384*EI)),
    ("Apoyada, puntual al centro", "Simplemente apoyada",
     [nc.Carga(nc.PUNTUAL, P, a=L/2)], P*L**3/(48*EI)),
    ("Voladizo, uniforme", "En voladizo (empotrada-libre)", [U], w*L**4/(8*EI)),
    ("Voladizo, puntual en la punta", "En voladizo (empotrada-libre)",
     [nc.Carga(nc.PUNTUAL, P, a=L)], P*L**3/(3*EI)),
    ("Biempotrada, uniforme", "Doblemente empotrada", [U], w*L**4/(384*EI)),
    ("Biempotrada, puntual al centro", "Doblemente empotrada",
     [nc.Carga(nc.PUNTUAL, P, a=L/2)], P*L**3/(192*EI)),
    ("Empotrada-apoyada, uniforme", "Empotrada-apoyada", [U], w*L**4/(184.6*EI)),
    ("Apoyada, senoidal", "Simplemente apoyada",
     [nc.Carga(nc.SENOIDAL, w)], w*L**4/(np.pi**4*EI)),
]
for nombre, apoyo, cargas, teorico in casos:
    r = nc.resolver(nc.Problema(L, E, I, apoyo, cargas, 40))
    exacto, numerico = np.abs(r.exacta_fina[:, 0]).max(), np.abs(r.Y[:, 0]).max()
    assert abs(exacto / teorico - 1) < 2e-4, (nombre, exacto, teorico)
    assert r.error_global < 1e-3, (nombre, r.error_global)
    print(f"OK  {nombre:<34} teoría={teorico*1000:9.5f} mm  RK4={numerico*1000:9.5f} mm")

# Pruebas aleatorias: cargas combinadas, todos los apoyos
rng = np.random.default_rng(1)
peor = 0
for _ in range(400):
    largo = rng.uniform(0.5, 30)
    cargas = []
    for _ in range(rng.integers(1, 5)):
        a, b = sorted(rng.uniform(0, largo, 2))
        tipo = rng.choice([nc.PUNTUAL, nc.DISTRIBUIDA, nc.SENOIDAL])
        pos = rng.choice([0, largo, a]) if tipo == nc.PUNTUAL else a
        if tipo == nc.DISTRIBUIDA and b - a < 0.01 * largo:
            a, b = 0, largo
            pos = a
        cargas.append(nc.Carga(str(tipo), rng.uniform(1, 50), rng.uniform(-20, 50), float(pos), b))
    apoyo = str(rng.choice(list(nc.APOYOS)))
    p = nc.Problema(largo, E, I, apoyo, cargas, 200)
    try:
        r = nc.resolver(p)
    except nc.ErrorDatos:      # cargas solo sobre apoyos
        continue
    peor = max(peor, r.error_global)
    # equilibrio vertical: suma de reacciones = carga total
    total = 0
    for c in cargas:
        total += (c.w1 if c.tipo == nc.PUNTUAL else (c.w1 + c.w2) / 2 * (c.b - c.a)
                  if c.tipo == nc.DISTRIBUIDA else 2 * c.w1 * largo / np.pi)
    reacciones = sum(v for n, v, u in r.reacciones if u == "kN")
    assert abs(reacciones - total) < 1e-4 * (abs(total) + 100), (reacciones, total, p)
print(f"OK  400 casos aleatorios; peor error RK4 = {peor:.2e} %")

p = nc.Problema(L, E, I, "Simplemente apoyada", [nc.Carga(nc.SENOIDAL, w)])
for m, (h, e) in nc.estudio_convergencia(p).items():
    print(f"    orden observado {m:<14}", nc.orden_observado(h, e, w*L**4/(np.pi**4*EI)))
