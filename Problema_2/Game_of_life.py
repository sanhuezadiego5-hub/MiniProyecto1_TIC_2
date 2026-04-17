import sys
import numpy as np
import matplotlib.pyplot as plt
from scipy.signal import convolve2d
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas

from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QSlider)
from PyQt6.QtCore import Qt, QTimer

class GameOfLifeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("The Game of Life - TIC II")
        self.setGeometry(100, 100, 800, 600)

        # --- PARÁMETROS INICIALES ---
        self.N = 100               # Tamaño de la cuadrícula
        self.densidad = 0.2        # Densidad inicial (20% vivas)
        self.velocidad = 100       # ms por actualización
        self.poblacion_anterior = 0

        # Inicializar la grilla
        self.grid = np.random.choice([0, 1], self.N * self.N, p=[1 - self.densidad, self.densidad]).reshape(self.N, self.N)

        # Kernel para la convolución (reglas de Conway)
        self.kernel = np.array([[1, 1, 1],
                                [1, 0, 1],
                                [1, 1, 1]])

        self.initUI()

        # --- QTIMER: El motor del juego ---
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_grid)
        self.is_playing = False

    def initUI(self):
        # Widget principal y Layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout_principal = QHBoxLayout(main_widget) # Horizontal: Izquierda controles, Derecha juego

        # --- PANEL DE CONTROLES (Izquierda) ---
        panel_controles = QVBoxLayout()
        
        # Botones
        self.btn_play = QPushButton("Iniciar / Pausar")
        self.btn_play.clicked.connect(self.toggle_play)
        panel_controles.addWidget(self.btn_play)

        self.btn_reset = QPushButton("Reiniciar Tablero")
        self.btn_reset.clicked.connect(self.reset_grid)
        panel_controles.addWidget(self.btn_reset)

        # Contador de Células
        self.lbl_contador = QLabel("Células vivas: 0")
        self.lbl_contador.setStyleSheet("font-size: 16px; font-weight: bold; color: black;")
        panel_controles.addWidget(self.lbl_contador)

        # Slider de Densidad
        panel_controles.addWidget(QLabel("Densidad Inicial:"))
        self.slider_densidad = QSlider(Qt.Orientation.Horizontal)
        self.slider_densidad.setRange(1, 9) # 10% a 90%
        self.slider_densidad.setValue(2)    # 20% inicial
        panel_controles.addWidget(self.slider_densidad)

        panel_controles.addStretch() # Empuja todo hacia arriba
        layout_principal.addLayout(panel_controles, 1)

        # --- CANVAS DE MATPLOTLIB (Derecha) ---
        self.fig, self.ax = plt.subplots()
        self.ax.axis('off') # Ocultar ejes
        self.canvas = FigureCanvas(self.fig)
        self.img = self.ax.imshow(self.grid, interpolation='nearest', cmap='viridis')
        
        layout_principal.addWidget(self.canvas, 4)

    # --- LÓGICA DEL JUEGO Y ACTUALIZACIÓN ---
    def update_grid(self):
        # 1. Aplicamos las reglas con convolve2d (tu código original)
        convolved = convolve2d(self.grid, self.kernel, mode='same', boundary='fill')
        
        birth = (convolved == 3) & (self.grid == 0)
        survive = ((convolved == 2) | (convolved == 3)) & (self.grid == 1)

        self.grid[:, :] = 0
        self.grid[birth | survive] = 1

        # 2. Actualizamos la imagen en el canvas
        self.img.set_data(self.grid)
        self.canvas.draw()

        # 3. Actualizamos el contador y el indicador visual
        vivas_actuales = np.sum(self.grid)
        self.lbl_contador.setText(f"Células vivas: {vivas_actuales}")

        # Indicador visual que cambia de color según el comportamiento global
        if vivas_actuales > self.poblacion_anterior:
            self.lbl_contador.setStyleSheet("font-size: 16px; font-weight: bold; color: green;") # Creciendo
        elif vivas_actuales < self.poblacion_anterior:
            self.lbl_contador.setStyleSheet("font-size: 16px; font-weight: bold; color: red;")   # Muriendo
        else:
            self.lbl_contador.setStyleSheet("font-size: 16px; font-weight: bold; color: blue;")  # Estable

        self.poblacion_anterior = vivas_actuales

    # --- FUNCIONES DE LOS BOTONES ---
    def toggle_play(self):
        if self.is_playing:
            self.timer.stop()
            self.is_playing = False
        else:
            self.timer.start(self.velocidad)
            self.is_playing = True

    def reset_grid(self):
        # Reinicia la grilla usando el valor actual del slider de densidad
        self.densidad = self.slider_densidad.value() / 10.0
        self.grid = np.random.choice([0, 1], self.N * self.N, p=[1 - self.densidad, self.densidad]).reshape(self.N, self.N)
        self.img.set_data(self.grid)
        self.canvas.draw()
        self.poblacion_anterior = np.sum(self.grid)

# Ejecutar la aplicación
if __name__ == '__main__':
    app = QApplication(sys.argv)
    ventana = GameOfLifeApp()
    ventana.show()
    sys.exit(app.exec())