"""Interfaz gráfica (Tkinter + Matplotlib) del programa de deflexión de vigas."""

import csv
import math
import os
import re
import sys
import tkinter as tk
import traceback
from tkinter import filedialog, font as tkfont, messagebox, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import (FigureCanvasTkAgg,
                                               NavigationToolbar2Tk)
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

import datos_proyecto as datos
import nucleo as nc

# ---------- Paleta de verdes claros y blanco ----------
FONDO = "#F3F8F4"
BLANCO = "#FFFFFF"
VERDE_PALIDO = "#E3F2E5"
VERDE_CLARO = "#C8E6C9"
VERDE = "#66BB6A"
VERDE_FUERTE = "#2E7D32"
VERDE_OSCURO = "#1B4D20"
TEXTO = "#233326"
NARANJA = "#E07B24"      # solo para la solución numérica y las cargas
GRIS = "#6B7F6F"         # textos secundarios
BORDE = "#DCEADF"

MATERIALES = {"Acero estructural": 200, "Aluminio": 70, "Concreto": 25,
              "Madera (pino)": 11, "Personalizado": None}

PATRON_PARCIAL = re.compile(r"^[+-]?\d*([.,]\d*)?([eE][+-]?\d*)?$")


def recurso(nombre):
    """Ruta de una imagen; funciona con python y dentro del ejecutable."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "recursos", nombre)


def cargar_imagen(nombre):
    try:
        return tk.PhotoImage(file=recurso(nombre))
    except tk.TclError:      # si falta la imagen el programa funciona igual
        return None


def leer_numero(texto, nombre):
    """Convierte texto a número; acepta coma o punto decimal."""
    limpio = texto.strip().replace(",", ".")
    if not limpio:
        raise nc.ErrorDatos(f"Falta el valor de: {nombre}.")
    try:
        valor = float(limpio)
    except ValueError:
        raise nc.ErrorDatos(f"'{texto}' no es un número válido para: {nombre}.")
    if not math.isfinite(valor):
        raise nc.ErrorDatos(f"El valor de {nombre} está fuera de rango.")
    return valor


class Grafica(ttk.Frame):
    """Marco con una figura de Matplotlib y su barra (zoom, mover, guardar)."""

    def __init__(self, master, barra=True):
        super().__init__(master)
        self.figura = Figure(figsize=(7, 4.5), dpi=96, facecolor=BLANCO,
                             layout="constrained")
        self.lienzo = FigureCanvasTkAgg(self.figura, master=self)
        if barra:
            herramientas = NavigationToolbar2Tk(self.lienzo, self, pack_toolbar=False)
            herramientas.config(background=BLANCO)
            for hijo in herramientas.winfo_children():
                hijo.config(background=BLANCO)
            herramientas.update()
            herramientas.pack(side="bottom", fill="x")
        self.lienzo.get_tk_widget().pack(fill="both", expand=True)

    def ejes(self, filas=1, columnas=1, **kw):
        self.figura.clear()
        return self.figura.subplots(filas, columnas, **kw)

    def pintar(self):
        self.lienzo.draw_idle()


def estilo_ejes(ax, titulo, ylabel, xlabel="x [m]"):
    ax.set_title(titulo, color=VERDE_OSCURO, fontsize=11, fontweight="bold")
    ax.set_ylabel(ylabel, color=TEXTO, fontsize=9)
    ax.set_xlabel(xlabel, color=TEXTO, fontsize=9)
    ax.grid(True, color=VERDE_CLARO, linewidth=0.7)
    ax.set_facecolor("#FBFEFB")
    ax.tick_params(labelsize=8, colors=TEXTO)
    for borde in ax.spines.values():
        borde.set_color(VERDE)


def dibujar_viga(ax, p):
    """Esquema de la viga con sus apoyos y cargas."""
    L = p.L
    ax.add_patch(Rectangle((0, -0.12), L, 0.24, fc=VERDE, ec=VERDE_OSCURO))

    def articulado(x):
        ax.add_patch(Polygon([[x, -0.12], [x - 0.025 * L, -0.55], [x + 0.025 * L, -0.55]],
                             fc=VERDE_CLARO, ec=VERDE_OSCURO))

    def empotrado(x, lado):
        ancho = 0.025 * L
        ax.add_patch(Rectangle((x - ancho if lado < 0 else x, -0.7), ancho, 1.4,
                               fc=VERDE_CLARO, ec=VERDE_OSCURO, hatch="////"))

    if p.apoyo == "Simplemente apoyada":
        articulado(0)
        articulado(L)
    else:
        empotrado(0, -1)
        if p.apoyo == "Doblemente empotrada":
            empotrado(L, 1)
        elif p.apoyo == "Empotrada-apoyada":
            articulado(L)

    mayor_w = max([max(abs(c.w1), abs(c.w2)) for c in p.cargas if c.tipo != nc.PUNTUAL],
                  default=1)
    mayor_P = max([abs(c.w1) for c in p.cargas if c.tipo == nc.PUNTUAL], default=1)

    def flecha(x, alto, grosor=1.0):
        if abs(alto) < 0.02:
            return
        # carga positiva: hacia abajo; negativa: hacia arriba
        origen, punta = (0.12 + alto, 0.12) if alto > 0 else (-0.12 + alto, -0.12)
        ax.annotate("", xy=(x, punta), xytext=(x, origen),
                    arrowprops=dict(arrowstyle="-|>", color=NARANJA, lw=grosor))

    for c in p.cargas:
        if c.tipo == nc.PUNTUAL:
            alto = math.copysign(1.15 + 0.35 * abs(c.w1) / mayor_P, c.w1)
            flecha(c.a, alto, 2.5)
            ax.text(c.a, (alto + 0.22) if alto > 0 else (alto - 0.4), f"{c.w1:g} kN",
                    ha="center", fontsize=8, color=TEXTO)
            continue
        if c.tipo == nc.DISTRIBUIDA:
            xs = np.linspace(c.a, c.b, max(3, int(25 * (c.b - c.a) / L)))
            ws = np.linspace(c.w1, c.w2, len(xs))
            etiqueta = f"{c.w1:g}→{c.w2:g} kN/m" if c.w1 != c.w2 else f"{c.w1:g} kN/m"
        else:
            xs = np.linspace(0, L, 31)
            ws = c.w1 * np.sin(np.pi * xs / L)
            etiqueta = f"w0 = {c.w1:g} kN/m (senoidal)"
        altos = 0.9 * ws / mayor_w
        for x, h in zip(xs, altos):
            flecha(x, h)
        ax.plot(xs, np.where(altos >= 0, 0.12 + altos, -0.12 + altos),
                color=NARANJA, lw=1.2)
        medio = len(xs) // 2
        ax.text(xs[medio], 0.22 + max(altos[medio], 0), etiqueta, ha="center",
                fontsize=8, color=TEXTO)

    ax.set_xlim(-0.06 * L, 1.06 * L)
    ax.set_ylim(-1.9, 2.0)
    ax.set_yticks([])
    ax.set_title(f"Viga {p.apoyo.lower()}  (L = {L:g} m)", color=VERDE_OSCURO,
                 fontsize=11, fontweight="bold")
    ax.tick_params(labelsize=8)
    for borde in ax.spines.values():
        borde.set_visible(False)


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Deflexión de Vigas · Ecuaciones Diferenciales")
        ancho = min(1360, self.winfo_screenwidth() - 40)
        alto = min(900, self.winfo_screenheight() - 80)
        self.geometry(f"{ancho}x{alto}")
        self.minsize(900, 560)
        self.configure(bg=FONDO)
        self.logo = cargar_imagen("logo.png")
        self.escudo = cargar_imagen("escudo.png")
        if self.escudo:
            self.iconphoto(True, self.escudo)

        self.cargas = []
        self.resultado = None
        self.seccion = None          # (I, c) de la última sección calculada
        self.animacion = None
        self.vcmd = (self.register(self._tecla_valida), "%P")

        self._estilos()
        self._construir()
        self.cargar_ejemplo(0)

    # Cualquier error no previsto se muestra y el programa sigue abierto
    def report_callback_exception(self, tipo, valor, rastro):
        traceback.print_exception(tipo, valor, rastro)
        messagebox.showerror("Error inesperado",
                             f"Ocurrió un problema:\n{valor}\n\nPuede continuar usando el programa.")

    # ------------------------------------------------------------------
    #  Apariencia y construcción de la ventana
    # ------------------------------------------------------------------
    def _estilos(self):
        # Primera fuente moderna disponible en el equipo
        familias = set(tkfont.families(self))
        self.fuente = next((f for f in ("Segoe UI", "Helvetica Neue", "Ubuntu", "DejaVu Sans")
                            if f in familias), "TkDefaultFont")
        F = self.fuente
        for nombre in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            tkfont.nametofont(nombre).configure(family=F, size=10)

        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=FONDO, foreground=TEXTO, font=(F, 10),
                    bordercolor=BORDE, lightcolor=BLANCO, darkcolor=BORDE,
                    troughcolor=FONDO, focuscolor=VERDE)
        # Tarjetas blancas del panel de datos
        s.configure("TFrame", background=FONDO)
        s.configure("Tarjeta.TFrame", background=BLANCO)
        s.configure("Tarjeta.TLabel", background=BLANCO)

        # Botones planos
        def boton(estilo, fondo, texto, encima, **kw):
            s.configure(estilo, background=fondo, foreground=texto, borderwidth=0,
                        relief="flat", bordercolor=fondo, lightcolor=fondo,
                        darkcolor=fondo, **kw)
            for opcion in ("background", "bordercolor", "lightcolor", "darkcolor"):
                s.map(estilo, **{opcion: [("pressed", encima), ("active", encima)]})

        for clase in ("TButton", "TMenubutton"):
            boton(clase, VERDE_PALIDO, VERDE_OSCURO, VERDE_CLARO, padding=(10, 4))
        s.configure("TMenubutton", arrowcolor=VERDE_OSCURO)
        boton("Principal.TButton", VERDE_FUERTE, BLANCO, VERDE_OSCURO,
              font=(F, 12, "bold"), padding=7)

        # Pestañas planas
        s.configure("TNotebook", background=FONDO, borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook.Tab", background=FONDO, foreground=GRIS, padding=(9, 7),
                    borderwidth=0, bordercolor=FONDO, lightcolor=FONDO)
        s.map("TNotebook.Tab",
              background=[("selected", VERDE_FUERTE), ("active", VERDE_PALIDO)],
              foreground=[("selected", BLANCO), ("active", VERDE_OSCURO)],
              lightcolor=[("selected", VERDE_FUERTE)],
              padding=[("selected", (9, 7))], expand=[("selected", (0, 0, 0, 0))])

        for clase in ("TEntry", "TCombobox"):
            s.configure(clase, fieldbackground=BLANCO, bordercolor=VERDE_CLARO,
                        lightcolor=BLANCO, darkcolor=BLANCO, padding=3)
            s.map(clase, bordercolor=[("focus", VERDE_FUERTE)])
        s.configure("TCombobox", background=BLANCO, arrowcolor=VERDE_FUERTE)
        s.map("TCombobox", fieldbackground=[("readonly", BLANCO)],
              foreground=[("readonly", TEXTO)],
              selectbackground=[("readonly", BLANCO)],
              selectforeground=[("readonly", TEXTO)])
        s.configure("TScrollbar", background=VERDE_CLARO, troughcolor=FONDO,
                    bordercolor=FONDO, lightcolor=VERDE_CLARO, darkcolor=VERDE_CLARO,
                    arrowcolor=VERDE_FUERTE)
        s.configure("Treeview", background=BLANCO, fieldbackground=BLANCO, rowheight=25,
                    borderwidth=0)
        s.configure("Treeview.Heading", background=VERDE_PALIDO, foreground=VERDE_OSCURO,
                    font=(F, 9, "bold"), relief="flat", padding=5)
        s.map("Treeview", background=[("selected", VERDE)])
        self.option_add("*TCombobox*Listbox.selectBackground", VERDE)

    def _construir(self):
        F = self.fuente
        # Cabecera blanca con el escudo de la universidad
        cabecera = tk.Frame(self, bg=BLANCO)
        cabecera.pack(fill="x")
        if self.escudo:
            tk.Label(cabecera, image=self.escudo, bg=BLANCO).pack(side="left",
                                                                  padx=(16, 10), pady=6)
        titulos = tk.Frame(cabecera, bg=BLANCO)
        titulos.pack(side="left", pady=6)
        tk.Label(titulos, text="Deflexión de Vigas", bg=BLANCO, fg=VERDE_OSCURO,
                 font=(F, 18, "bold")).pack(anchor="w")
        tk.Label(titulos, text=f"{datos.UNIVERSIDAD}  ·  {datos.ASIGNATURA}", bg=BLANCO,
                 fg=GRIS, font=(F, 10)).pack(anchor="w")
        tk.Label(cabecera, text="E·I · d⁴v/dx⁴ = w(x)", bg=VERDE_PALIDO, fg=VERDE_OSCURO,
                 font=(F, 13, "bold"), padx=14, pady=8).pack(side="right", padx=16)
        tk.Frame(self, bg=VERDE_FUERTE, height=3).pack(fill="x")

        self.estado = tk.StringVar(value="Ingrese los datos y presione CALCULAR.")
        tk.Label(self, textvariable=self.estado, bg=VERDE_PALIDO, fg=VERDE_OSCURO,
                 anchor="w", padx=14, pady=4).pack(side="bottom", fill="x")

        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="both", expand=True)
        self._construir_panel(cuerpo)
        derecha = ttk.Frame(cuerpo)
        derecha.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        self._construir_indicadores(derecha)
        self._construir_pestanas(derecha)
        self.bind("<Return>", lambda e: self.calcular())

    def _tarjeta(self, master, titulo):
        """Caja blanca con título; devuelve el marco donde van los controles."""
        caja = tk.Frame(master, bg=BLANCO, highlightbackground=BORDE,
                        highlightcolor=BORDE, highlightthickness=1)
        caja.pack(fill="x", padx=(0, 6), pady=(0, 6))
        if titulo:
            tk.Label(caja, text=titulo, bg=BLANCO, fg=VERDE_FUERTE,
                 font=(self.fuente, 11, "bold")).pack(anchor="w", padx=10, pady=(5, 0))
        interior = ttk.Frame(caja, style="Tarjeta.TFrame", padding=(10, 4, 10, 6))
        interior.pack(fill="x")
        return interior

    def _etiqueta(self, master, texto=""):
        return ttk.Label(master, text=texto, style="Tarjeta.TLabel")

    def _construir_indicadores(self, master):
        """Tarjetas con los resultados principales, siempre visibles."""
        fila = ttk.Frame(master)
        fila.pack(fill="x", pady=(0, 8))
        self.indicadores = {}
        titulos = (("vmax", "Deflexión máxima"), ("xmax", "Ubicada en"),
                   ("mmax", "Momento máximo"), ("error", "Error numérico máx."),
                   ("criterio", "Criterio de deflexión"))
        for i, (clave, titulo) in enumerate(titulos):
            caja = tk.Frame(fila, bg=BLANCO, highlightbackground=BORDE, highlightthickness=1)
            caja.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            fila.columnconfigure(i, weight=1, uniform="ind")
            tk.Frame(caja, bg=VERDE, width=4).pack(side="left", fill="y")
            tk.Label(caja, text=titulo, bg=BLANCO, fg=GRIS,
                     font=(self.fuente, 9)).pack(anchor="w", padx=8, pady=(4, 0))
            valor = tk.Label(caja, text="—", bg=BLANCO, fg=VERDE_OSCURO,
                             font=(self.fuente, 13, "bold"))
            valor.pack(anchor="w", padx=8, pady=(0, 5))
            self.indicadores[clave] = valor

    def _actualizar_indicadores(self):
        r = self.resultado
        if r is None:
            for etiqueta in self.indicadores.values():
                etiqueta.config(text="—", fg=VERDE_OSCURO)
            return
        vmax, xmax = self._maximo()
        cumple = abs(vmax) <= self._limite()
        textos = {"vmax": f"{vmax * 1000:.4g} mm", "xmax": f"x = {xmax:.3f} m",
                  "mmax": f"{np.max(np.abs(r.exacta_fina[:, 2])):.4g} kN·m",
                  "error": f"{r.error_max * 1000:.2e} mm",
                  "criterio": "✔ Cumple" if cumple else "✘ No cumple"}
        for clave, texto in textos.items():
            self.indicadores[clave].config(text=texto, fg=VERDE_OSCURO)
        if not cumple:
            self.indicadores["criterio"].config(fg="#B3411D")

    def _limite(self):
        """Deflexión admisible de referencia: L/180 en voladizo, L/360 en otros."""
        p = self.resultado.problema
        return p.L / (180 if p.apoyo.startswith("En voladizo") else 360)

    def _portada(self):
        F = self.fuente
        marco = tk.Frame(self.pestanas, bg=BLANCO)
        centro = tk.Frame(marco, bg=BLANCO)
        centro.place(relx=0.5, rely=0.5, anchor="center")

        def texto(valor, tam=11, color=TEXTO, peso="normal", sep=1):
            tk.Label(centro, text=valor, bg=BLANCO, fg=color,
                     font=(F, tam, peso)).pack(pady=sep)

        if self.logo:
            tk.Label(centro, image=self.logo, bg=BLANCO).pack(pady=(0, 8))
        texto("Deflexión de vigas", 22, VERDE_OSCURO, "bold")
        texto(f"Proyecto final de {datos.ASIGNATURA}", 12, GRIS)
        detalle = "   ·   ".join(t for t in (
            f"Grupo {datos.GRUPO}" if datos.GRUPO else "",
            f"Docente: {datos.DOCENTE}" if datos.DOCENTE else "") if t)
        if detalle:
            texto(detalle, 10, GRIS)
        texto("Integrantes", 11, VERDE_FUERTE, "bold", (10, 2))
        for nombre in datos.INTEGRANTES:
            texto(nombre, 10, sep=0)
        botones = tk.Frame(centro, bg=BLANCO)
        botones.pack(pady=(14, 0))
        ttk.Button(botones, text="Ver la teoría",
                   command=lambda: self.pestanas.select(1)).pack(side="left", padx=4)
        ttk.Button(botones, text="Ver resultados",
                   command=lambda: self.pestanas.select(self.g_curva)).pack(side="left", padx=4)
        return marco

    def _construir_panel(self, master):
        """Panel izquierdo de datos, con barra de desplazamiento."""
        contenedor = ttk.Frame(master)
        contenedor.pack(side="left", fill="y", padx=(10, 0), pady=10)

        botones = ttk.Frame(contenedor)
        botones.pack(side="bottom", fill="x", pady=(6, 0))
        # --- Método (fijo: siempre visible) ---
        marco = self._tarjeta(botones, "3 · Método numérico")
        self.v_metodo = tk.StringVar(value=nc.METODOS[0])
        ttk.Combobox(marco, textvariable=self.v_metodo, values=nc.METODOS, width=15,
                     state="readonly").pack(side="left", fill="x", expand=True)
        self._etiqueta(marco, "n =").pack(side="left", padx=(8, 4))
        self.v_n = tk.StringVar(value="20")
        self._entrada(marco, self.v_n, entero=True).pack(side="left")
        marco.winfo_children()[-1].configure(width=5)

        ttk.Button(botones, text="CALCULAR  (Enter)", style="Principal.TButton",
                   command=self.calcular).pack(fill="x")
        fila = ttk.Frame(botones)
        fila.pack(fill="x", pady=(4, 0))
        ttk.Button(fila, text="Limpiar", command=self.limpiar).pack(
            side="left", expand=True, fill="x", padx=(0, 2))
        menu_ej = ttk.Menubutton(fila, text="Ejemplos")
        menu = tk.Menu(menu_ej, tearoff=False, bg=BLANCO, activebackground=VERDE_CLARO,
                       activeforeground=TEXTO)
        for i, (nombre, *_) in enumerate(self.EJEMPLOS):
            menu.add_command(label=nombre, command=lambda i=i: self.cargar_ejemplo(i))
        menu_ej["menu"] = menu
        menu_ej.pack(side="left", expand=True, fill="x", padx=2)
        menu_ex = ttk.Menubutton(fila, text="Exportar")
        menu2 = tk.Menu(menu_ex, tearoff=False, bg=BLANCO, activebackground=VERDE_CLARO,
                        activeforeground=TEXTO)
        menu2.add_command(label="Tabla de resultados (CSV)", command=self.exportar_csv)
        menu2.add_command(label="Informe (TXT)", command=self.exportar_informe)
        menu_ex["menu"] = menu2
        menu_ex.pack(side="left", expand=True, fill="x", padx=(2, 0))

        lienzo = tk.Canvas(contenedor, width=330, bg=FONDO, highlightthickness=0)
        barra = ttk.Scrollbar(contenedor, orient="vertical", command=lienzo.yview)
        panel = ttk.Frame(lienzo)
        ventana = lienzo.create_window((0, 0), window=panel, anchor="nw")
        panel.bind("<Configure>",
                   lambda e: lienzo.configure(scrollregion=lienzo.bbox("all")))
        lienzo.bind("<Configure>", lambda e: lienzo.itemconfigure(ventana, width=e.width))
        lienzo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)

        def rueda(e):
            if str(e.widget).startswith(str(lienzo)) and panel.winfo_height() > lienzo.winfo_height():
                lienzo.yview_scroll(-1 if (e.num == 4 or e.delta > 0) else 1, "units")
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(evento, rueda, add="+")

        # --- Viga ---
        marco = self._tarjeta(panel, "1 · Viga")
        self.v_L = self._campo(marco, 0, "Longitud L [m]")
        self._etiqueta(marco, "Material").grid(row=1, column=0, sticky="w", pady=2)
        self.v_mat = tk.StringVar(value="Acero estructural")
        combo = ttk.Combobox(marco, textvariable=self.v_mat, values=list(MATERIALES),
                             state="readonly", width=17)
        combo.grid(row=1, column=1, sticky="ew")
        combo.bind("<<ComboboxSelected>>", self._elegir_material)
        self.v_E = self._campo(marco, 2, "Módulo E [GPa]")
        self.v_I = self._campo(marco, 3, "Inercia I [cm⁴]")
        ttk.Button(marco, text="Calcular I según la sección…",
                   command=self.ventana_seccion).grid(row=4, column=0, columnspan=2,
                                                      sticky="ew", pady=3)
        self._etiqueta(marco, "Apoyos").grid(row=5, column=0, sticky="w")
        self.v_apoyo = tk.StringVar(value="Simplemente apoyada")
        ttk.Combobox(marco, textvariable=self.v_apoyo, values=list(nc.APOYOS),
                     state="readonly", width=17).grid(row=5, column=1, sticky="ew")
        marco.columnconfigure(1, weight=1)

        # --- Cargas ---
        marco = self._tarjeta(panel, "2 · Cargas (+ hacia abajo)")
        self.v_tipo = tk.StringVar(value=nc.DISTRIBUIDA)
        combo = ttk.Combobox(marco, textvariable=self.v_tipo, state="readonly",
                             values=[nc.DISTRIBUIDA, nc.PUNTUAL, nc.SENOIDAL])
        combo.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 3))
        combo.bind("<<ComboboxSelected>>", lambda e: self._ajustar_campos_carga())
        self.campos_carga = {}
        # Dos campos por fila
        for clave, fila_n, col in (("w1", 1, 0), ("w2", 1, 2), ("a", 2, 0), ("b", 2, 2)):
            etiqueta = self._etiqueta(marco)
            etiqueta.grid(row=fila_n, column=col, sticky="w", pady=1, padx=(0, 3))
            var = tk.StringVar()
            entrada = self._entrada(marco, var)
            entrada.configure(width=6)
            entrada.grid(row=fila_n, column=col + 1, sticky="ew", pady=1, padx=(0, 4))
            # Enter dentro de una carga la agrega (en vez de calcular)
            entrada.bind("<Return>", lambda e: (self.agregar_carga(), "break")[1])
            self.campos_carga[clave] = (etiqueta, var, entrada)
        self.lista = tk.Listbox(marco, height=3, bg=BLANCO, fg=TEXTO,
                                selectbackground=VERDE, activestyle="none",
                                highlightcolor=VERDE, highlightbackground=BORDE,
                                relief="flat", font=(self.fuente, 9))
        self.lista.grid(row=4, column=0, columnspan=4, sticky="ew")
        botonera = ttk.Frame(marco, style="Tarjeta.TFrame")
        botonera.grid(row=3, column=0, columnspan=4, sticky="ew", pady=4)
        ttk.Button(botonera, text="+ Agregar", command=self.agregar_carga).pack(
            side="left", fill="x", expand=True, padx=(0, 2))
        ttk.Button(botonera, text="Quitar selec.", command=self.quitar_carga).pack(
            side="left", fill="x", expand=True, padx=(2, 0))
        marco.columnconfigure((1, 3), weight=1)
        self._ajustar_campos_carga()

        # Avisar cuando los datos cambian y los resultados quedan desactualizados
        for var in (self.v_L, self.v_E, self.v_I, self.v_n, self.v_apoyo, self.v_metodo):
            var.trace_add("write", lambda *a: self._desactualizado())

    def _entrada(self, master, var, entero=False):
        comando = (self.register(lambda t: t == "" or (t.isdigit() and len(t) <= 4)), "%P") \
            if entero else self.vcmd
        return ttk.Entry(master, textvariable=var, width=12, validate="key",
                         validatecommand=comando, invalidcommand=self._tecla_rechazada)

    def _campo(self, master, fila, texto, entero=False):
        self._etiqueta(master, texto).grid(row=fila, column=0, sticky="w", pady=2, padx=(0, 6))
        var = tk.StringVar()
        self._entrada(master, var, entero).grid(row=fila, column=1, sticky="ew")
        return var

    def _tecla_valida(self, texto):
        return len(texto) <= 15 and bool(PATRON_PARCIAL.match(texto))

    def _tecla_rechazada(self):
        self.bell()
        self.estado.set("⚠ Solo se permiten números en ese campo (punto o coma decimal).")

    def _construir_pestanas(self, master):
        self.pestanas = ttk.Notebook(master)
        self.pestanas.pack(fill="both", expand=True)
        portada = self._portada()
        self.pestanas.add(portada, text="Inicio")

        # Teoría
        marco = ttk.Frame(self.pestanas)
        self.pestanas.add(marco, text="Teoría")
        self._texto(marco, (self.fuente, 11)).insert("1.0", self.TEORIA)

        self.g_curva = Grafica(self.pestanas)
        self.pestanas.add(self.g_curva, text="Curva elástica")
        self.g_diagramas = Grafica(self.pestanas)
        self.pestanas.add(self.g_diagramas, text="Diagramas")

        # Paso a paso
        marco = ttk.Frame(self.pestanas)
        self.pestanas.add(marco, text="Paso a paso")
        controles = ttk.Frame(marco, padding=6)
        controles.pack(fill="x")
        ttk.Button(controles, text="▶ Animar", command=self.animar).pack(side="left")
        ttk.Button(controles, text="⏸ Pausa", command=self.detener).pack(side="left", padx=4)
        self.v_paso = tk.IntVar(value=1)
        self.deslizador = tk.Scale(controles, from_=1, to=1, orient="horizontal",
                                   variable=self.v_paso, bg=FONDO, troughcolor=VERDE_CLARO,
                                   highlightthickness=0, activebackground=VERDE,
                                   command=lambda v: self.dibujar_paso())
        self.deslizador.pack(side="left", fill="x", expand=True, padx=8)
        self.info_paso = ttk.Label(marco, padding=(8, 0), font=("Consolas", 10))
        self.info_paso.pack(fill="x")
        self.g_paso = Grafica(marco, barra=False)
        self.g_paso.pack(fill="both", expand=True)

        # Errores
        marco = ttk.Frame(self.pestanas)
        self.pestanas.add(marco, text="Errores")
        self.resumen_error = tk.Label(marco, bg=VERDE_PALIDO, fg=VERDE_OSCURO, justify="left",
                                      anchor="w", padx=10, pady=6, font=(self.fuente, 10))
        self.resumen_error.pack(fill="x")
        zona = ttk.PanedWindow(marco, orient="vertical")
        zona.pack(fill="both", expand=True)
        tabla = ttk.Frame(zona)
        columnas = ("i", "x [m]", "v numérica [mm]", "v exacta [mm]",
                    "error absoluto [mm]", "error relativo [%]")
        self.tabla = ttk.Treeview(tabla, columns=columnas, show="headings", height=9)
        for col in columnas:
            self.tabla.heading(col, text=col)
            self.tabla.column(col, width=50 if col == "i" else 120, anchor="center")
        self.tabla.tag_configure("par", background=VERDE_PALIDO)
        barra = ttk.Scrollbar(tabla, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        zona.add(tabla, weight=1)
        self.g_error = Grafica(zona, barra=False)
        self.g_error.figura.set_size_inches(7, 2.4)
        zona.add(self.g_error, weight=1)

        # Convergencia
        marco = ttk.Frame(self.pestanas)
        self.pestanas.add(marco, text="Convergencia")
        self.texto_conv = tk.Label(marco, bg=VERDE_PALIDO, fg=VERDE_OSCURO, justify="left",
                                   anchor="w", padx=10, pady=6, font=("Consolas", 10))
        self.texto_conv.pack(fill="x")
        self.g_conv = Grafica(marco)
        self.g_conv.pack(fill="both", expand=True)

        marco = ttk.Frame(self.pestanas)
        self.pestanas.add(marco, text="Procedimiento")
        self.t_proc = self._texto(marco, fuente=("Consolas", 10))
        self.t_proc.insert("1.0", "Presione CALCULAR para ver el desarrollo.")

    def _texto(self, master, fuente):
        barra = ttk.Scrollbar(master, orient="vertical")
        barra.pack(side="right", fill="y")
        t = tk.Text(master, wrap="word", bg=BLANCO, fg=TEXTO, font=fuente, padx=18,
                    pady=14, relief="flat", yscrollcommand=barra.set)
        t.pack(fill="both", expand=True)
        barra.config(command=t.yview)
        # Solo lectura, pero permite seleccionar y copiar
        t.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in "ca") else "break")
        for evento in ("<<Paste>>", "<<Cut>>", "<<PasteSelection>>"):
            t.bind(evento, lambda e: "break")
        return t

    # ------------------------------------------------------------------
    #  Entrada de datos
    # ------------------------------------------------------------------
    def _elegir_material(self, _=None):
        E = MATERIALES[self.v_mat.get()]
        if E is not None:
            self.v_E.set(str(E))

    def _ajustar_campos_carga(self):
        tipo = self.v_tipo.get()
        textos = {
            nc.PUNTUAL: {"w1": "P [kN]", "a": "x [m]"},
            nc.DISTRIBUIDA: {"w1": "w1 [kN/m]", "w2": "w2 [kN/m]",
                             "a": "Desde [m]", "b": "Hasta [m]"},
            nc.SENOIDAL: {"w1": "w0 [kN/m]"},
        }[tipo]
        for clave, (etiqueta, var, entrada) in self.campos_carga.items():
            if clave in textos:
                etiqueta.config(text=textos[clave])
                etiqueta.grid()
                entrada.grid()
            else:
                etiqueta.grid_remove()
                entrada.grid_remove()

    def agregar_carga(self):
        try:
            L = leer_numero(self.v_L.get(), "longitud L")
            if L <= 0:
                raise nc.ErrorDatos("Primero ingrese una longitud L mayor que cero.")
            tipo = self.v_tipo.get()
            v = {k: var.get() for k, (_, var, _) in self.campos_carga.items()}
            if tipo == nc.PUNTUAL:
                c = nc.Carga(tipo, leer_numero(v["w1"], "fuerza P"),
                             a=leer_numero(v["a"], "posición x"))
            elif tipo == nc.DISTRIBUIDA:
                w1 = leer_numero(v["w1"], "w1 (intensidad inicial)")
                # Si se dejan vacíos: carga uniforme en toda la viga
                w2 = leer_numero(v["w2"], "w2 (intensidad final)") if v["w2"].strip() else w1
                a = leer_numero(v["a"], "inicio") if v["a"].strip() else 0.0
                b = leer_numero(v["b"], "fin") if v["b"].strip() else L
                c = nc.Carga(tipo, w1, w2, a, b)
            else:
                c = nc.Carga(tipo, leer_numero(v["w1"], "amplitud w0"))
            nc.validar_carga(c, L)
            if len(self.cargas) >= 10:
                raise nc.ErrorDatos("Se permiten máximo 10 cargas.")
        except nc.ErrorDatos as err:
            messagebox.showwarning("Revise la carga", str(err))
            return
        self.cargas.append(c)
        self._refrescar_cargas()
        for _, var, _ in self.campos_carga.values():
            var.set("")
        self._desactualizado()

    def quitar_carga(self):
        seleccion = self.lista.curselection()
        if not seleccion:
            messagebox.showinfo("Quitar carga", "Seleccione primero una carga de la lista.")
            return
        del self.cargas[seleccion[0]]
        self._refrescar_cargas()
        self._desactualizado()

    def _refrescar_cargas(self):
        self.lista.delete(0, "end")
        for c in self.cargas:
            self.lista.insert("end", c.texto())

    def _desactualizado(self):
        if self.resultado is not None:
            self.estado.set("⚠ Los datos cambiaron: presione CALCULAR para actualizar.")
            self.vigente = False

    def ventana_seccion(self):
        """Calculadora del momento de inercia de secciones comunes."""
        win = tk.Toplevel(self)
        win.title("Momento de inercia de la sección")
        win.configure(bg=FONDO)
        win.resizable(False, False)
        win.transient(self)
        marco = ttk.Frame(win, padding=14, style="Tarjeta.TFrame")
        marco.pack()
        formas = {"Rectangular": ("Base b [cm]", "Altura h [cm]"),
                  "Circular maciza": ("Diámetro d [cm]",),
                  "Perfil en I": ("Altura h [cm]", "Ancho del ala bf [cm]",
                                  "Espesor del ala tf [cm]", "Espesor del alma tw [cm]")}
        forma = tk.StringVar(value="Rectangular")
        combo = ttk.Combobox(marco, textvariable=forma, values=list(formas), state="readonly")
        combo.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        campos = ttk.Frame(marco, style="Tarjeta.TFrame")
        campos.grid(row=1, column=0, columnspan=2)
        variables = []

        def armar(_=None):
            for hijo in campos.winfo_children():
                hijo.destroy()
            variables.clear()
            for i, nombre in enumerate(formas[forma.get()]):
                variables.append((nombre, self._campo(campos, i, nombre)))

        def aplicar():
            try:
                d = [leer_numero(var.get(), nombre) for nombre, var in variables]
                if any(not 0 < x <= 10000 for x in d):
                    raise nc.ErrorDatos("Las dimensiones deben estar entre 0 y 10000 cm.")
                if forma.get() == "Rectangular":
                    I, c = d[0] * d[1]**3 / 12, d[1] / 2
                elif forma.get() == "Circular maciza":
                    I, c = math.pi * d[0]**4 / 64, d[0] / 2
                else:
                    h, bf, tf, tw = d
                    if 2 * tf >= h or tw > bf:
                        raise nc.ErrorDatos("Debe cumplirse 2·tf < h  y  tw ≤ bf.")
                    I, c = (bf * h**3 - (bf - tw) * (h - 2 * tf)**3) / 12, h / 2
            except nc.ErrorDatos as err:
                messagebox.showwarning("Sección", str(err), parent=win)
                return
            self.v_I.set(f"{I:.6g}")
            self.seccion = (float(self.v_I.get()), c)
            win.destroy()

        combo.bind("<<ComboboxSelected>>", armar)
        armar()
        ttk.Button(marco, text="Usar este valor de I", command=aplicar).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        win.bind("<Return>", lambda e: aplicar())
        try:
            win.wait_visibility()
            win.grab_set()      # evita abrir varias ventanas a la vez
        except tk.TclError:
            pass

    # Ejemplos: (nombre, L, material, I, apoyo, cargas)
    EJEMPLOS = [
        ("Puente peatonal: carga uniforme", 6, "Acero estructural", 8000,
         "Simplemente apoyada", [nc.Carga(nc.DISTRIBUIDA, 10, 10, 0, 6)]),
        ("Balcón en voladizo con baranda", 2, "Concreto", 45000,
         "En voladizo (empotrada-libre)",
         [nc.Carga(nc.DISTRIBUIDA, 6, 6, 0, 2), nc.Carga(nc.PUNTUAL, 3, a=2)]),
        ("Viga empotrada con carga triangular", 5, "Acero estructural", 5000,
         "Doblemente empotrada", [nc.Carga(nc.DISTRIBUIDA, 0, 20, 0, 5)]),
        ("Empotrada-apoyada con cargas combinadas", 8, "Acero estructural", 20000,
         "Empotrada-apoyada",
         [nc.Carga(nc.DISTRIBUIDA, 8, 8, 1, 5), nc.Carga(nc.PUNTUAL, 25, a=6)]),
        ("Carga senoidal (ideal para ver errores)", 4, "Madera (pino)", 20000,
         "Simplemente apoyada", [nc.Carga(nc.SENOIDAL, 5)]),
    ]

    def cargar_ejemplo(self, i):
        _, L, material, I, apoyo, cargas = self.EJEMPLOS[i]
        self.v_L.set(str(L))
        self.v_mat.set(material)
        self._elegir_material()
        self.v_I.set(str(I))
        self.v_apoyo.set(apoyo)
        self.v_n.set(self.v_n.get() or "20")
        self.cargas = list(cargas)
        self.seccion = None
        self._refrescar_cargas()
        self.calcular(cambiar_pestana=False)

    def limpiar(self):
        self.detener()
        for var in (self.v_L, self.v_E, self.v_I, self.v_n):
            var.set("")
        for _, var, _ in self.campos_carga.values():
            var.set("")
        self.v_mat.set("Personalizado")
        self.cargas, self.resultado, self.seccion = [], None, None
        self._refrescar_cargas()
        for g in (self.g_curva, self.g_diagramas, self.g_paso, self.g_error, self.g_conv):
            g.figura.clear()
            g.pintar()
        self.tabla.delete(*self.tabla.get_children())
        for etiqueta in (self.resumen_error, self.texto_conv, self.info_paso):
            etiqueta.config(text="")
        self._escribir_proc("Presione CALCULAR para ver el desarrollo.")
        self._actualizar_indicadores()
        self.pestanas.select(0)
        self.estado.set("Datos borrados. Ingrese un nuevo problema.")

    # ------------------------------------------------------------------
    #  Cálculo y presentación
    # ------------------------------------------------------------------
    def leer_problema(self):
        n = leer_numero(self.v_n.get(), "número de pasos n")
        if n != int(n):
            raise nc.ErrorDatos("El número de pasos debe ser entero.")
        # Si el usuario escribió E a mano, el material pasa a ser personalizado
        E = leer_numero(self.v_E.get(), "módulo E")
        if MATERIALES.get(self.v_mat.get()) not in (None, E):
            self.v_mat.set("Personalizado")
        return nc.Problema(
            L=leer_numero(self.v_L.get(), "longitud L"), E=E,
            I=leer_numero(self.v_I.get(), "inercia I"), apoyo=self.v_apoyo.get(),
            cargas=list(self.cargas), n=int(n), metodo=self.v_metodo.get())

    def calcular(self, cambiar_pestana=True):
        self.detener()
        try:
            r = nc.resolver(self.leer_problema())
            convergencia = nc.estudio_convergencia(r.problema)
        except nc.ErrorDatos as err:
            self.estado.set(f"⚠ {err}")
            messagebox.showwarning("Datos no válidos", str(err))
            return
        except (np.linalg.LinAlgError, ArithmeticError, MemoryError) as err:
            messagebox.showerror("Error de cálculo",
                                 f"No fue posible resolver con esos datos.\n{err}")
            return
        self.resultado, self.vigente = r, True
        self.dibujar_curva()
        self.dibujar_diagramas()
        self.deslizador.config(to=len(r.x) - 1)
        self.v_paso.set(len(r.x) - 1)
        self.dibujar_paso()
        self.mostrar_errores()
        self.mostrar_convergencia(convergencia)
        self.mostrar_procedimiento()
        self._actualizar_indicadores()
        if cambiar_pestana and self.pestanas.index("current") < 2:
            self.pestanas.select(self.g_curva)
        vmax, xmax = self._maximo()
        self.estado.set(f"✔ Cálculo correcto. Deflexión máxima = {vmax * 1000:.4g} mm "
                        f"en x = {xmax:.3f} m  |  Error máximo = {r.error_max * 1000:.3g} mm")

    def _maximo(self):
        r = self.resultado
        i = int(np.argmax(np.abs(r.exacta_fina[:, 0])))
        return r.exacta_fina[i, 0], r.x_fina[i]

    def _curva_deflexion(self, ax):
        r = self.resultado
        ax.plot(r.x_fina, r.exacta_fina[:, 0] * 1000, color=VERDE_FUERTE, lw=2.2,
                label="Solución exacta")
        ax.plot(r.x, r.Y[:, 0] * 1000, "o", color=NARANJA, ms=4,
                label=f"{r.problema.metodo} ({len(r.x) - 1} pasos)")
        estilo_ejes(ax, "Curva elástica (deformación exagerada en escala)",
                    "deflexión v [mm]  (+ abajo)")

    def dibujar_curva(self):
        r = self.resultado
        ax1, ax2 = self.g_curva.ejes(2, 1, sharex=True,
                                     gridspec_kw={"height_ratios": [1, 1.5]})
        dibujar_viga(ax1, r.problema)
        self._curva_deflexion(ax2)
        ax2.fill_between(r.x_fina, 0, r.exacta_fina[:, 0] * 1000, color=VERDE_CLARO, alpha=0.5)
        ax2.axhline(0, color=VERDE_OSCURO, lw=0.8, ls="--")
        vmax, xmax = self._maximo()
        ax2.plot(xmax, vmax * 1000, "*", color=VERDE_OSCURO, ms=13,
                 label=f"máx: {vmax * 1000:.4g} mm")
        ax2.margins(y=0.15)
        ax2.invert_yaxis()
        ax2.legend(fontsize=8)
        self.g_curva.pintar()

    def dibujar_diagramas(self):
        r = self.resultado
        ejes = self.g_diagramas.ejes(2, 2, sharex=True).ravel()
        datos = ((3, 1, "Fuerza cortante V(x)", "V [kN]"),
                 (2, 1, "Momento flector M(x)", "M [kN·m]"),
                 (1, 1000, "Pendiente v'(x)", "v' [mrad]"),
                 (0, 1000, "Deflexión v(x)", "v [mm]"))
        for ax, (j, factor, titulo, unidad) in zip(ejes, datos):
            y = r.exacta_fina[:, j] * factor
            ax.plot(r.x_fina, y, color=VERDE_FUERTE, lw=1.8, label="exacta")
            ax.fill_between(r.x_fina, 0, y, color=VERDE_CLARO, alpha=0.6)
            ax.plot(r.x, r.Y[:, j] * factor, ".", color=NARANJA, label="numérica")
            ax.axhline(0, color=VERDE_OSCURO, lw=0.7)
            estilo_ejes(ax, titulo, unidad)
        ejes[3].invert_yaxis()
        ejes[0].legend(fontsize=8)
        self.g_diagramas.pintar()

    # ----- Construcción de la curva fragmento a fragmento -----
    def dibujar_paso(self):
        r = self.resultado
        if r is None:
            return
        k = max(1, min(self.v_paso.get(), len(r.x) - 1))
        ax = self.g_paso.ejes()
        ax.plot(r.x_fina, r.exacta_fina[:, 0] * 1000, color=VERDE_CLARO, lw=5,
                label="Solución exacta")
        y = r.Y[:, 0] * 1000
        ax.plot(r.x[:k + 1], y[:k + 1], "-o", color=VERDE_FUERTE, ms=4,
                label="Fragmentos calculados")
        ax.plot(r.x[k - 1:k + 1], y[k - 1:k + 1], "-o", color=NARANJA, lw=3,
                label="Fragmento actual")
        estilo_ejes(ax, "Construcción de la curva solución tramo por tramo",
                    "deflexión v [mm]")
        ax.invert_yaxis()
        ax.legend(fontsize=8)
        self.g_paso.pintar()
        Y = r.Y[k]
        self.info_paso.config(text=(
            f"Paso {k} de {len(r.x) - 1}:  x = {r.x[k]:.4f} m   h = {r.x[k] - r.x[k - 1]:.4f} m\n"
            f"v = {Y[0] * 1000:.6g} mm   v' = {Y[1]:.6g} rad   "
            f"M = {Y[2]:.6g} kN·m   V = {Y[3]:.6g} kN"))

    def animar(self):
        if self.resultado is None:
            messagebox.showinfo("Animación", "Primero presione CALCULAR.")
            return
        self.detener()
        total = len(self.resultado.x) - 1
        salto = max(1, total // 60)
        if self.v_paso.get() >= total:
            self.v_paso.set(1)

        def avanzar():
            self.dibujar_paso()
            if self.v_paso.get() < total:
                self.v_paso.set(min(total, self.v_paso.get() + salto))
                self.animacion = self.after(120, avanzar)
            else:
                self.animacion = None
        avanzar()

    def detener(self):
        if self.animacion is not None:
            self.after_cancel(self.animacion)
            self.animacion = None

    # ----- Errores -----
    def mostrar_errores(self):
        r = self.resultado
        nota = ""
        if r.error_global < 1e-7:
            nota = ("\nError del orden del redondeo: con estas cargas el método es "
                    "prácticamente exacto. Pruebe Euler, Heun o la carga senoidal.")
        self.resumen_error.config(text=(
            f"Método: {r.problema.metodo}   ·   Error máximo: {r.error_max * 1000:.4e} mm   ·   "
            f"Error RMS: {r.error_rms * 1000:.4e} mm\n"
            f"Error máximo respecto a la deflexión máxima: {r.error_global:.4e} %" + nota))
        self.tabla.delete(*self.tabla.get_children())
        for i in range(len(r.x)):
            rel = "—" if np.isnan(r.error_rel[i]) else f"{r.error_rel[i]:.3e}"
            self.tabla.insert("", "end", tags=("par",) if i % 2 else (), values=(
                i, f"{r.x[i]:.4f}", f"{r.Y[i, 0] * 1000:.8f}",
                f"{r.exacta[i, 0] * 1000:.8f}", f"{r.error_abs[i] * 1000:.3e}", rel))
        ax = self.g_error.ejes()
        ax.plot(r.x, r.error_abs * 1000, "-o", color=VERDE_FUERTE, ms=3)
        ax.fill_between(r.x, 0, r.error_abs * 1000, color=VERDE_CLARO)
        estilo_ejes(ax, "Error absoluto a lo largo de la viga", "error [mm]")
        self.g_error.pintar()

    def mostrar_convergencia(self, datos):
        r = self.resultado
        escala = np.max(np.abs(r.exacta_fina[:, 0]))
        ax = self.g_conv.ejes()
        colores = (VERDE_FUERTE, VERDE, NARANJA)
        lineas = ["Método          Orden teórico   Orden observado   Error con 256 pasos"]
        for (metodo, (h, e)), color, marca in zip(datos.items(), colores, "os^"):
            ax.loglog(h, np.maximum(e * 1000, 1e-16), marker=marca, color=color,
                      label=metodo)
            orden = nc.orden_observado(h, e, escala)
            texto = "redondeo (*)" if orden is None else f"{orden:.2f}"
            lineas.append(f"{metodo:<16}{nc.ORDEN_TEORICO[metodo]:^13}   {texto:^15}   "
                          f"{e[-1] * 1000:.3e} mm")
        lineas.append("(*) el método ya es exacto salvo redondeo; no se puede medir el orden.")
        self.texto_conv.config(text="\n".join(lineas))
        estilo_ejes(ax, "Convergencia: error máximo vs. tamaño de paso",
                    "error máximo [mm]", "h [m]")
        ax.legend(fontsize=9)
        self.g_conv.pintar()

    # ----- Procedimiento e interpretación -----
    def texto_informe(self):
        r = self.resultado
        p = r.problema
        en_0, en_L = nc.APOYOS[p.apoyo]
        condiciones = [f"{nc.NOMBRES_ESTADO[j]}(0) = 0" for j in en_0]
        condiciones += [f"{nc.NOMBRES_ESTADO[j]}(L) = 0" for j in en_L]
        _, _, iniciales = nc.resolver_numerico(p)
        vmax, xmax = self._maximo()
        limite = self._limite()

        t = ["DEFLEXIÓN DE VIGAS — DESARROLLO DEL PROBLEMA", "=" * 52, "",
             "1) DATOS",
             f"   L = {p.L:g} m    E = {p.E:g} GPa    I = {p.I:g} cm⁴",
             f"   Rigidez a flexión  E·I = {p.EI:.6g} kN·m²",
             f"   Apoyos: {p.apoyo}"]
        t += [f"   Carga: {c.texto()}" for c in p.cargas]
        t += ["", "2) ECUACIÓN DIFERENCIAL",
              "   E·I · d⁴v/dx⁴ = w(x)      (lineal, 4.º orden, no homogénea)",
              "   Condiciones de frontera: " + ",  ".join(condiciones),
              "", "3) SOLUCIÓN ANALÍTICA:  v = v_h + v_p",
              "   Ecuación característica: r⁴ = 0  →  r = 0 (multiplicidad 4)",
              "   E·I·v(x) = C0 + C1·x + C2·x²/2 + C3·x³/6 + E·I·v_p(x)",
              "   v_p se obtiene integrando 4 veces (funciones de singularidad <x-a>^n).",
              "   Constantes halladas con las condiciones de frontera:"]
        t += [f"      C{i} = {0.0 if abs(c) < 1e-9 else c:.8g}" for i, c in enumerate(r.C)]
        t += ["", f"4) SOLUCIÓN NUMÉRICA: {p.metodo} + disparo lineal",
              "   Sistema:  v' = θ,  θ' = -M/(EI),  M' = V,  V' = -w(x)",
              "   Estado inicial en x = 0 que satisface las condiciones en x = L:",
              "      v = {:.6g}   v' = {:.6g}   M = {:.6g}   V = {:.6g}".format(
                  *[0.0 if abs(s) < 1e-12 else s for s in iniciales]),
              "", "5) REACCIONES (fuerza + hacia arriba; momento = M interno)"]
        t += [f"   {n}: {v:.5g} {u}" for n, v, u in r.reacciones]
        t += ["", "6) RESULTADOS",
              f"   Deflexión máxima: {vmax * 1000:.6g} mm en x = {xmax:.4f} m",
              f"   Momento máximo |M|: {np.max(np.abs(r.exacta_fina[:, 2])):.6g} kN·m",
              f"   Cortante máximo |V|: {np.max(np.abs(r.exacta_fina[:, 3])):.6g} kN",
              f"   Error numérico máximo: {r.error_max * 1000:.4e} mm "
              f"({r.error_global:.3e} %)"]
        if self.seccion and math.isclose(self.seccion[0], p.I, rel_tol=1e-9):
            # σ = M·c/I   (kN·m, cm, cm⁴  ->  MPa)
            sigma = np.max(np.abs(r.exacta_fina[:, 2])) * self.seccion[1] / p.I * 1000
            t.append(f"   Esfuerzo normal máximo σ = M·c/I: {sigma:.5g} MPa")
        t += ["", "7) INTERPRETACIÓN",
              f"   Límite de servicio de referencia: {limite * 1000:.3g} mm (" +
              ("L/180" if p.apoyo.startswith("En voladizo") else "L/360") + ")",
              "   " + ("✔ La viga CUMPLE el criterio de deflexión."
                       if abs(vmax) <= limite else
                       "✘ La viga NO CUMPLE: aumente I, use un material más rígido "
                       "o reduzca la carga o la luz.")]
        if abs(vmax) > p.L / 10:
            t.append("   ⚠ ATENCIÓN: la deflexión supera L/10. La teoría de pequeñas "
                     "deflexiones ya no es válida y el resultado no es físico.")
        return "\n".join(t)

    def mostrar_procedimiento(self):
        self._escribir_proc(self.texto_informe())

    def _escribir_proc(self, texto):
        self.t_proc.delete("1.0", "end")
        self.t_proc.insert("1.0", texto)

    # ----- Exportación -----
    def _pedir_archivo(self, extension, nombre):
        if self.resultado is None or not getattr(self, "vigente", False):
            messagebox.showinfo("Exportar", "Primero presione CALCULAR.")
            return None
        return filedialog.asksaveasfilename(
            defaultextension=extension, initialfile=nombre,
            filetypes=[(extension.upper(), "*" + extension)])

    def exportar_csv(self):
        ruta = self._pedir_archivo(".csv", "resultados_viga.csv")
        if not ruta:
            return
        r = self.resultado
        try:
            # separador ';' y coma decimal: abre bien en Excel en español
            with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["x [m]", "v numerica [mm]", "v exacta [mm]", "error abs [mm]",
                            "pendiente [rad]", "M [kN m]", "V [kN]"])
                for i in range(len(r.x)):
                    fila = (r.x[i], r.Y[i, 0] * 1000, r.exacta[i, 0] * 1000,
                            r.error_abs[i] * 1000, r.Y[i, 1], r.Y[i, 2], r.Y[i, 3])
                    w.writerow([f"{v:.10g}".replace(".", ",") for v in fila])
            self.estado.set(f"✔ Tabla guardada en {ruta}")
        except OSError as err:
            messagebox.showerror("No se pudo guardar",
                                 f"Cierre el archivo si está abierto.\n{err}")

    def exportar_informe(self):
        ruta = self._pedir_archivo(".txt", "informe_viga.txt")
        if not ruta:
            return
        try:
            with open(ruta, "w", encoding="utf-8-sig") as f:
                f.write(self.texto_informe())
            self.estado.set(f"✔ Informe guardado en {ruta}")
        except OSError as err:
            messagebox.showerror("No se pudo guardar", str(err))

    TEORIA = """DEFLEXIÓN DE VIGAS Y ECUACIONES DIFERENCIALES

Cuando una viga soporta cargas, su eje se curva. La forma que toma se llama CURVA ELÁSTICA y la distancia que baja cada punto es la deflexión v(x).

1. Modelo de Euler-Bernoulli
   • El momento flector es proporcional a la curvatura:   M(x) = -E·I·v''(x)
   • El cortante es la derivada del momento:              V(x) = M'(x)
   • El equilibrio de un trozo de viga da:                V'(x) = -w(x)
Al unirlas se obtiene la ecuación diferencial de la viga:

        E·I · d⁴v/dx⁴ = w(x)

Es una EDO lineal, de cuarto orden y no homogénea. (v positiva hacia abajo.)
E: módulo de elasticidad del material.  I: momento de inercia de la sección.

2. Condiciones de frontera
   • Apoyo simple:   v = 0  y  M = 0
   • Empotramiento:  v = 0  y  v' = 0
   • Extremo libre:  M = 0  y  V = 0
Es un PROBLEMA DE VALORES EN LA FRONTERA: las condiciones se dan en los dos extremos.

3. Solución analítica
v = v_h + v_p. La homogénea es un polinomio cúbico (r⁴ = 0) y la particular depende de la carga. Con funciones de singularidad de Macaulay se manejan cargas puntuales y por tramos. Esta solución exacta se usa para medir el error.

4. Método numérico: Runge-Kutta de cuarto orden (RK4)
La EDO se convierte en un sistema de primer orden y' = f(x, y). En cada paso:
   k1 = f(x, y)
   k2 = f(x + h/2, y + h·k1/2)
   k3 = f(x + h/2, y + h·k2/2)
   k4 = f(x + h, y + h·k3)
   y(x+h) = y + h·(k1 + 2k2 + 2k3 + k4)/6
Como faltan datos en x = 0, se usa el DISPARO LINEAL: se integra una solución particular y dos homogéneas, y se combinan para cumplir las condiciones en x = L.
Euler (orden 1) y Heun (orden 2) se incluyen para comparar.
La malla siempre pone un nodo donde cambia la carga, por eso los pasos usados pueden ser algunos más que n.
Nota: con cargas puntuales o uniformes la solución es un polinomio de grado 4 o menor y RK4 la reproduce exactamente (error de redondeo).

5. Hipótesis
Material elástico y lineal, deflexiones pequeñas, sección constante y sin deformación por cortante. No se incluye el peso propio (puede agregarlo como carga uniforme).

CÓMO USAR EL PROGRAMA
 1. Escriba los datos de la viga o elija un ejemplo.
 2. Agregue una o varias cargas (quite las que no quiera).
 3. Escoja el método y el número de pasos.
 4. Presione CALCULAR y recorra las pestañas.
En la carga distribuida, w1 es la intensidad inicial y w2 la final; si deja vacíos "w2", "Desde" y "Hasta", se toma una carga uniforme en toda la viga.
"""
