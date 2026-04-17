import sys
import os  
import numpy as np
import serial
import time

from scipy.signal import convolve2d
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.colors import ListedColormap
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QFrame, QProgressBar)
from PyQt6.QtCore import QTimer, Qt, QUrl
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput

class PvZGameOfLifeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # --- CONFIGURACIÓN ARDUINO ---
        try:
            self.arduino = serial.Serial('COM4', 9600, timeout=0.1)
            time.sleep(2)
            print(">>> Conexión exitosa con Arduino en COM4 <<<")
        except:
            self.arduino = None
            print(">>> ERROR: Arduino no detectado. Revisa el puerto o el cable <<<")

        self.setWindowTitle("Plantas vs Zombies - Hardware Edition")
        self.setGeometry(100, 100, 1100, 700)
        self.N = 100
        self.iteracion = 0
        self.juego_terminado = False
        
        self._init_arrays()
        self.initUI()
        self._init_audio()

        # Timer principal del juego
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_grid)
        
        # Timer de lectura del Arduino
        self.timer_arduino = QTimer()
        self.timer_arduino.timeout.connect(self.leer_botones_arduino)
        self.timer_arduino.start(30) 

    # ─────────────────────────────────────────────────────────────
    # LÓGICA DE INICIO Y VISTAS
    # ─────────────────────────────────────────────────────────────
    def _init_audio(self):
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.3) 
        
        # --- SOLUCIÓN RUTA ABSOLUTA MÚSICA ---
        base_dir = os.path.dirname(os.path.abspath(__file__))
        musica_path = os.path.join(base_dir, "musica.mp3")
        
        self.player.setSource(QUrl.fromLocalFile(musica_path))
        self.player.setLoops(-1)
        self.player.play()

    def _init_arrays(self):
        prob = [0.10, 0.20, 0.50, 0.20] 
        self.grid = np.random.choice([0, 1, 2, 3], self.N*self.N, p=prob).reshape(self.N, self.N)
        
        self.hp = np.zeros((self.N, self.N))
        self.hp[(self.grid == 2) | (self.grid == 3)] = 100
        self.energy = np.zeros((self.N, self.N)) 
        self.sun_age = np.zeros((self.N, self.N))
        self.is_evolved = np.zeros((self.N, self.N), dtype=bool)
        self.kernel = np.array([[1,1,1],[1,0,1],[1,1,1]])
        self.juego_terminado = False
        self.iteracion = 0

    def initUI(self):
        main = QWidget()
        main.setObjectName("MainWidget")
        self.setCentralWidget(main)
        
        # --- Contenedor para el panel izquierdo ---
        left_panel = QWidget()
        left_panel.setObjectName("LeftPanel")
        left_panel.setFixedWidth(280) # Fijamos el ancho para que se vea como una barra lateral
        
        # --- SOLUCIÓN RUTA ABSOLUTA Y ESTILOS DEL PANEL ---
        base_dir = os.path.dirname(os.path.abspath(__file__))
        fondo_path = os.path.join(base_dir, "imagen4.jpeg").replace('\\', '/')

        self.setStyleSheet(f"""
            #MainWidget {{
                border-image: url('{fondo_path}') 0 0 0 0 stretch stretch;
            }}
            #LeftPanel {{
                background-color: rgba(255, 255, 255, 230); /* Fondo blanco unificado semi-transparente */
                border-radius: 15px; /* Bordes redondeados suaves */
            }}
            #LeftPanel QLabel {{
                background-color: transparent; /* Quitamos los "parches" blancos de los textos */
                padding: 0px;
            }}
        """)

        lay = QHBoxLayout(main)
        lay.addWidget(left_panel) # Añadimos el panel al layout principal
        
        # Layout interno del panel izquierdo
        p = QVBoxLayout(left_panel)
        p.setContentsMargins(15, 15, 15, 15) # Margen interno para que no quede pegado a los bordes
        
        self.btn_play = QPushButton("Play / Pausa")
        self.btn_play.setStyleSheet("background-color: #f0f0f0; padding: 7px; border-radius: 5px; border: 1px solid gray;")
        self.btn_play.clicked.connect(self.toggle_play)
        p.addWidget(self.btn_play)
        
        self.btn_reiniciar = QPushButton("Reiniciar Partida")
        self.btn_reiniciar.setStyleSheet("background-color: #f0f0f0; padding: 7px; border-radius: 5px; border: 1px solid gray;")
        self.btn_reiniciar.clicked.connect(self.reiniciar_juego)
        p.addWidget(self.btn_reiniciar)
        
        self.lbl_estado = QLabel("") 
        self.lbl_estado.setStyleSheet("font-size:15px; font-weight:bold; color:red;")
        self.lbl_estado.setAlignment(Qt.AlignmentFlag.AlignCenter)
        p.addWidget(self.lbl_estado)
        
        # --- BARRAS DE PROGRESO MODIFICADAS ---
        p.addSpacing(10)
        lbl_dominio = QLabel("Dominio del Tablero:")
        lbl_dominio.setStyleSheet("font-weight:bold; font-size:14px;")
        p.addWidget(lbl_dominio)
        
        # Barra Plantas
        self.bar_plantas = QProgressBar()
        self.bar_plantas.setTextVisible(False) # Oculta el texto interno
        self.bar_plantas.setFixedHeight(12) # Hace la barra más fina
        self.bar_plantas.setStyleSheet("QProgressBar {border: 1px solid gray; border-radius: 4px; background: white;} QProgressBar::chunk {background-color: limegreen; border-radius: 3px;}")
        p.addWidget(self.bar_plantas)
        
        self.lbl_pct_plantas = QLabel("Plantas: 0%")
        self.lbl_pct_plantas.setStyleSheet("font-size: 11px; font-weight: bold; color: darkgreen;")
        self.lbl_pct_plantas.setAlignment(Qt.AlignmentFlag.AlignRight) # Lo alinea a la derecha bajo la barra
        p.addWidget(self.lbl_pct_plantas)
        
        # Barra Zombies
        self.bar_zombies = QProgressBar()
        self.bar_zombies.setTextVisible(False) # Oculta el texto interno
        self.bar_zombies.setFixedHeight(12)
        self.bar_zombies.setStyleSheet("QProgressBar {border: 1px solid gray; border-radius: 4px; background: white;} QProgressBar::chunk {background-color: purple; border-radius: 3px;}")
        p.addWidget(self.bar_zombies)
        
        self.lbl_pct_zombies = QLabel("Zombies: 0%")
        self.lbl_pct_zombies.setStyleSheet("font-size: 11px; font-weight: bold; color: indigo;")
        self.lbl_pct_zombies.setAlignment(Qt.AlignmentFlag.AlignRight)
        p.addWidget(self.lbl_pct_zombies)
        
        p.addSpacing(10)

        # Contadores
        self.lbl_plantas = QLabel("Plantas Vivas: 0")
        self.lbl_plantas.setStyleSheet("font-size:14px; font-weight:bold; color:darkgreen;")
        p.addWidget(self.lbl_plantas)
        
        self.lbl_zombies = QLabel("Zombies Vivos: 0")
        self.lbl_zombies.setStyleSheet("font-size:14px; font-weight:bold; color:indigo;")
        p.addWidget(self.lbl_zombies)
        
        self.lbl_soles = QLabel("Soles: 0")
        self.lbl_soles.setStyleSheet("font-size:14px; font-weight:bold; color:#b8860b;")
        p.addWidget(self.lbl_soles)
        
        self.lbl_iteracion = QLabel("Iteración: 0")
        self.lbl_iteracion.setStyleSheet("font-size:12px; color:black; margin-top: 10px;")
        p.addWidget(self.lbl_iteracion)
        
        # Leyenda de Colores
        p.addSpacing(10)
        lbl_titulo_leyenda = QLabel("Leyenda:")
        lbl_titulo_leyenda.setStyleSheet("font-weight:bold; font-size:13px;")
        p.addWidget(lbl_titulo_leyenda)
        
        self._agregar_item_leyenda(p, "#f0f0f0", "Vacío")
        self._agregar_item_leyenda(p, "gold", "Sol")
        self._agregar_item_leyenda(p, "limegreen", "Planta Base")
        self._agregar_item_leyenda(p, "darkgreen", "Planta Evolucionada")
        self._agregar_item_leyenda(p, "purple", "Zombie Base")
        self._agregar_item_leyenda(p, "indigo", "Zombie Evolucionado")
        
        p.addStretch(1)
        
        # --- Configuración Gráfica del Tablero ---
        self.fig = Figure()
        self.fig.patch.set_alpha(0.0) 
        self.ax = self.fig.add_subplot(111)
        self.ax.axis('off')
        
        self.canvas = FigureCanvas(self.fig)
        self.canvas.setStyleSheet("background-color: transparent;")
        lay.addWidget(self.canvas, 4)
        
        self.cmap = ListedColormap(['#f0f0f0', 'gold', 'limegreen', 'darkgreen', 'purple', 'indigo'])
        self.img = self.ax.imshow(self._visual_grid(), cmap=self.cmap, vmin=0, vmax=5)
        self.actualizar_contadores()

    def _agregar_item_leyenda(self, layout, color, texto):
        h_lay = QHBoxLayout()
        cuadro = QFrame()
        cuadro.setFixedSize(15, 15)
        cuadro.setStyleSheet(f"background-color: {color}; border: 1px solid gray;")
        lbl = QLabel(texto)
        lbl.setStyleSheet("font-size: 12px; background-color: transparent;")
        h_lay.addWidget(cuadro)
        h_lay.addWidget(lbl)
        h_lay.addStretch()
        layout.addLayout(h_lay)

    def _visual_grid(self):
        vis = np.zeros_like(self.grid)
        vis[self.grid == 1] = 1 
        vis[(self.grid == 2) & (~self.is_evolved)] = 2
        vis[(self.grid == 2) & self.is_evolved] = 3
        vis[(self.grid == 3) & (~self.is_evolved)] = 4
        vis[(self.grid == 3) & self.is_evolved] = 5
        return vis

    def actualizar_contadores(self):
        n_p = int(np.sum(self.grid==2))
        n_z = int(np.sum(self.grid==3))
        
        self.lbl_plantas.setText(f"Plantas Vivas: {n_p}")
        self.lbl_zombies.setText(f"Zombies Vivos: {n_z}")
        self.lbl_soles.setText(f"Soles: {int(np.sum(self.grid==1))}")
        
        # --- ACTUALIZAR BARRAS Y TEXTOS DE DOMINIO ---
        total = n_p + n_z
        if total > 0:
            pct_p = int((n_p / total) * 100)
            pct_z = int((n_z / total) * 100)
            self.bar_plantas.setValue(pct_p)
            self.lbl_pct_plantas.setText(f"Plantas: {pct_p}%") # Actualiza el texto inferior
            self.bar_zombies.setValue(pct_z)
            self.lbl_pct_zombies.setText(f"Zombies: {pct_z}%") # Actualiza el texto inferior
        else:
            self.bar_plantas.setValue(0)
            self.lbl_pct_plantas.setText("Plantas: 0%")
            self.bar_zombies.setValue(0)
            self.lbl_pct_zombies.setText("Zombies: 0%")

    def toggle_play(self):
        if self.juego_terminado:
            return
        if self.timer.isActive(): 
            self.timer.stop()
        else: 
            self.timer.start(500)

    def reiniciar_juego(self):
        self.timer.stop()
        self._init_arrays()
        self.lbl_estado.setText("")
        self.lbl_iteracion.setText("Iteración: 0")
        
        # Restaurar la hoja de estilo del MainWidget y el Panel original
        import os
        base_dir = os.path.dirname(os.path.abspath(__file__))
        fondo_path = os.path.join(base_dir, "fondo.jpg").replace('\\', '/')
        
        self.setStyleSheet(f"""
            #MainWidget {{ border-image: url('{fondo_path}') 0 0 0 0 stretch stretch; }}
            #LeftPanel {{ background-color: rgba(255, 255, 255, 230); border-radius: 15px; }}
            #LeftPanel QLabel {{ background-color: transparent; padding: 0px; }}
        """)
        
        self.img.set_data(self._visual_grid())
        self.canvas.draw()
        self.actualizar_contadores()
        self.player.play()

    def leer_botones_arduino(self):
        if self.arduino and self.arduino.in_waiting > 0:
            try:
                linea = self.arduino.readline().decode().strip()
                if linea == "B-1" and not self.juego_terminado: 
                    self.bomba_solar()
                if linea == "B-2" and not self.juego_terminado: 
                    self.venganza_zombie()
            except: 
                pass

    def bomba_solar(self):
        for _ in range(3):
            x = np.random.randint(0, max(1, self.N - 21))
            y = np.random.randint(0, max(1, self.N - 21))
            zona_plantas = (self.grid[x:x+21, y:y+21] == 2)
            self.energy[x:x+21, y:y+21][zona_plantas] += 3
        print(">>> BOTÓN 1: ¡BOMBA SOLAR! <<<")
        self.canvas.draw()
        self.actualizar_contadores()

    def venganza_zombie(self):
        x = np.random.randint(0, max(1, self.N - 21))
        y = np.random.randint(0, max(1, self.N - 21))
        self.grid[x:x+21, y:y+21] = 0
        self.hp[x:x+21, y:y+21] = 0
        self.energy[x:x+21, y:y+21] = 0
        self.is_evolved[x:x+21, y:y+21] = False
        self.sun_age[x:x+21, y:y+21] = 0
        print(">>> BOTÓN 2: ¡VENGANZA DR ZOMBIE! <<<")
        self.canvas.draw()
        self.actualizar_contadores()

    def end_game(self, mensaje, ganador=""):
        self.juego_terminado = True
        self.timer.stop()
        self.player.stop() # Detenemos la música de fondo
        
        self.lbl_estado.setText(mensaje)
        print(f"\a\n>>> FIN DEL JUEGO: {mensaje} <<<")
        
        # Color rojo de fin de juego (sobreescribe la imagen de fondo)
        self.setStyleSheet("""
            #MainWidget { background-color: #ffcccc; }
            QLabel { background-color: rgba(255, 255, 255, 200); padding: 2px; border-radius: 5px; }
        """)
        
        if self.arduino:
            n_p = int(np.sum(self.grid==2))
            n_z = int(np.sum(self.grid==3))
            msg_leds = f"A-P{n_p:03d}-Z{n_z:03d}\n"
            try:
                self.arduino.write(msg_leds.encode())
                time.sleep(0.1)
                if ganador:
                    msg_buzzer = f"E-{ganador}\n"
                    self.arduino.write(msg_buzzer.encode())
            except:
                pass
                
        self.actualizar_contadores()

    # ─────────────────────────────────────────────────────────────
    # MOTOR DEL JUEGO (SIMULACIÓN AUTOMÁTICA)
    # ─────────────────────────────────────────────────────────────
    def update_grid(self):
        self.iteracion += 1
        self.lbl_iteracion.setText(f"Iteración: {self.iteracion}")
        
        p = self.grid == 2
        z = self.grid == 3
        s = self.grid == 1
        
        v_z = convolve2d(z.astype(int), self.kernel, mode='same')
        v_p = convolve2d(p.astype(int), self.kernel, mode='same')
        v_s = convolve2d(s.astype(int), self.kernel, mode='same')
        
        # --- COMBATE ---
        z_evo = z & self.is_evolved
        v_z_evo = convolve2d(z_evo.astype(int), self.kernel, mode='same')
        self.hp[p] -= (v_z[p] - v_z_evo[p]) * 50 + v_z_evo[p] * 80
        
        p_evo = p & self.is_evolved
        v_p_evo = convolve2d(p_evo.astype(int), self.kernel, mode='same')
        daño_base_z = np.where(v_p >= 3, 10, 5)
        self.hp[z] -= (v_p[z] - v_p_evo[z]) * daño_base_z[z] + v_p_evo[z] * 20
        
        # --- ENERGÍA Y CONSUMO ---
        suns_eaten = (convolve2d(p.astype(int), self.kernel, mode='same') > 0) & s
        self.grid[suns_eaten] = 0
        self.sun_age[suns_eaten] = 0
        self.energy[p] += v_s[p] 
        
        plants_dying = p & (self.hp <= 0)
        zombies_getting_energy = convolve2d(plants_dying.astype(int), self.kernel, mode='same') > 0
        self.energy[z & zombies_getting_energy] += 1

        # --- LIMPIAR MUERTOS ---
        muertos = (self.hp <= 0) & (p | z)
        self.grid[muertos] = 0
        self.hp[muertos] = 0
        self.energy[muertos] = 0
        self.is_evolved[muertos] = False
        
        # --- REVISIÓN DE FIN DE JUEGO ---
        total_plantas = np.sum(self.grid == 2)
        total_zombies = np.sum(self.grid == 3)
        
        if self.iteracion > 1:
            if total_plantas == 0 and total_zombies > 0:
                self.end_game("¡VICTORIA ZOMBIE!\nEl tablero ha sido dominado.", "Z")
                self.img.set_data(self._visual_grid())
                self.canvas.draw()
                return 
            elif total_zombies == 0 and total_plantas > 0:
                self.end_game("¡VICTORIA PLANTA!\nEl tablero ha sido purificado.", "P")
                self.img.set_data(self._visual_grid())
                self.canvas.draw()
                return

        # --- EVOLUCIONES ---
        evolve_p = (self.grid == 2) & (self.energy >= 5) & (~self.is_evolved)
        self.is_evolved[evolve_p] = True
        self.hp[evolve_p] = 250
        
        evolve_z = (self.grid == 3) & (self.energy >= 10) & (~self.is_evolved)
        self.is_evolved[evolve_z] = True
        self.hp[evolve_z] = 300
        self.energy[evolve_z] = 0
        
        # --- ENVEJECIMIENTO DE SOLES ---
        s_actual = self.grid == 1
        self.sun_age[s_actual] += 1
        expired_suns = s_actual & (self.sun_age >= 5)
        self.grid[expired_suns] = 0
        self.sun_age[expired_suns] = 0
        
        # --- GENERACIÓN ---
        vacio = self.grid == 0
        new_suns = vacio & (np.random.rand(self.N, self.N) < 0.3)
        self.grid[new_suns] = 1
        self.sun_age[new_suns] = 0
        
        vacio_restante = self.grid == 0
        v_s_updated = convolve2d((self.grid == 1).astype(int), self.kernel, mode='same')
        
        day_cond = vacio_restante & (v_s_updated >= 3)
        self.grid[day_cond] = 2
        self.hp[day_cond] = 100
        self.energy[day_cond] = 0
        self.is_evolved[day_cond] = False
        
        night_cond = vacio_restante & ((v_s_updated == 1) | (v_s_updated == 2))
        rand_vals = np.random.rand(self.N, self.N)
        spawn_seta = night_cond & (rand_vals < 0.2)
        spawn_zombie = night_cond & (rand_vals >= 0.2) & (rand_vals < 0.4)
        
        self.grid[spawn_seta] = 2
        self.hp[spawn_seta] = 100
        self.energy[spawn_seta] = 0
        self.is_evolved[spawn_seta] = False
        
        self.grid[spawn_zombie] = 3
        self.hp[spawn_zombie] = 100
        self.energy[spawn_zombie] = 0
        self.is_evolved[spawn_zombie] = False

        # --- ENVIAR DATOS ---
        if self.arduino:
            n_p = int(np.sum(self.grid==2))
            n_z = int(np.sum(self.grid==3))
            msg = f"A-P{n_p:03d}-Z{n_z:03d}\n"
            try:
                self.arduino.write(msg.encode())
            except:
                pass

        self.img.set_data(self._visual_grid())
        self.canvas.draw()
        self.actualizar_contadores()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ventana = PvZGameOfLifeApp()
    ventana.show()
    sys.exit(app.exec())