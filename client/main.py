# client/main.py

import os
import sys
import subprocess
import webview

class API:
    def copiar_al_portapapeles(self, texto: str):
        """Copia texto al portapapeles compatible con Windows y Linux."""
        try:
            from PyQt5.QtWidgets import QApplication
            app = QApplication.instance()
            if app:
                clipboard = app.clipboard()
                clipboard.setText(texto)
                return True
        except Exception:
            pass

        try:
            process = subprocess.Popen('clip', stdin=subprocess.PIPE, close_fds=True, shell=True)
            process.communicate(input=texto.encode('utf-16le'))
            return True
        except Exception as e:
            print(f"Error al copiar en Windows: {e}")
            return False

def get_resource_path(relative_path):
    """Obtiene la ruta absoluta a los recursos, compatible con PyInstaller."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)

START_PAGE = get_resource_path(os.path.join("ui", "index.html"))

if __name__ == "__main__":
    api = API()
    window = webview.create_window(
        title="TaskHUD",
        url=START_PAGE,
        width=1280,
        height=800,
        min_size=(900, 600),
        resizable=True,
        js_api=api,
    )

    # FORZAR MOTOR QT (PyQt5) PARA EVITAR CHOQUES EN WINDOWS
    webview.start(gui='qt', debug=False)