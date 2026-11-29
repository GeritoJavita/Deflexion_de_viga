"""
Proyecto final - Ecuaciones Diferenciales: Deflexión de vigas.
Ejecutar con:   python main.py
"""
import sys


def avisar(mensaje):
    """Muestra un error de arranque en ventana (o en consola si no hay Tkinter)."""
    print(mensaje)
    try:
        import tkinter
        from tkinter import messagebox
        raiz = tkinter.Tk()
        raiz.withdraw()
        messagebox.showerror("No se puede iniciar", mensaje)
        raiz.destroy()
    except Exception:
        input("Presione Enter para salir...")


def main():
    if sys.version_info < (3, 8):
        avisar("Se necesita Python 3.8 o superior.")
        return
    try:
        from interfaz import Aplicacion
    except ImportError as error:
        avisar(f"Falta una librería: {error}\n\nInstale con:\n"
               "python -m pip install -r requirements.txt")
        return

    # Texto nítido en pantallas de Windows con escalado
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    Aplicacion().mainloop()


if __name__ == "__main__":
    main()
