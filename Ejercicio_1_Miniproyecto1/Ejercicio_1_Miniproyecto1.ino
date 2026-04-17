const int NUM_BOTONES = 5; 

const int pinesBotones[NUM_BOTONES] = {13, 12, 9, 8, 7};
const int pinesLeds[NUM_BOTONES] = {10, 2, 3, 4, 5};
const String nombres[NUM_BOTONES] = {"Verde", "Rojo", "Amarillo", "Blanco", "Azul"};
const int buzzer = 6;

//  VARIABLES DE ANTI-REBOTE 
int estadoAnteriorBoton[NUM_BOTONES];
int estadoEstableBoton[NUM_BOTONES];
unsigned long ultimoTiempoRebote[NUM_BOTONES];
const unsigned long retardoRebote = 50; 

//  VARIABLES DEL JUEGO MULTIJUGADOR Y ESTADOS 
enum EstadoJuego { MENU, ESPERANDO_RONDA, EN_RONDA };
EstadoJuego estadoActual = MENU;

int numJugadores = 1;
bool multijugador = false;
bool jugadorVivo[NUM_BOTONES]; 
int puntajes[NUM_BOTONES]; // Sistema de puntaje acumulativo por jugador
int turnoActual = 0;
int jugadoresRestantes = 0;

int bombaIndex;
int racha = 0;
int aciertosRonda = 0;
bool presionadoEnEstaRonda[NUM_BOTONES];
unsigned long tiempoInicioRonda;
const unsigned long TIEMPO_MAXIMO_RONDA = 15000; 

void setup() {
  Serial.begin(9600);
  randomSeed(analogRead(0)); 

  for (int i = 0; i < NUM_BOTONES; i++) {
    pinMode(pinesLeds[i], OUTPUT);
    digitalWrite(pinesLeds[i], LOW); 
    
    pinMode(pinesBotones[i], INPUT_PULLUP); 
    estadoAnteriorBoton[i] = HIGH; 
    estadoEstableBoton[i] = HIGH;
    ultimoTiempoRebote[i] = 0;
  }
  pinMode(buzzer, OUTPUT);
  
  mostrarMenu();
}

void loop() {
  // 1. Revisar el tiempo límite
  if (estadoActual == EN_RONDA && (millis() - tiempoInicioRonda >= TIEMPO_MAXIMO_RONDA)) {
    derrotaPorTiempo();
  }

  // 2. Lectura robusta de todos los botones
  for (int i = 0; i < NUM_BOTONES; i++) {
    int lectura = digitalRead(pinesBotones[i]);

    if (lectura != estadoAnteriorBoton[i]) {
      ultimoTiempoRebote[i] = millis();
    }

    if ((millis() - ultimoTiempoRebote[i]) > retardoRebote) {
      if (lectura != estadoEstableBoton[i]) {
        estadoEstableBoton[i] = lectura;

        // ¡Botón recién presionado!
        if (estadoEstableBoton[i] == LOW) {
          
          if (estadoActual == MENU) {
            // En el menú, el índice del botón determina la cantidad de jugadores (0 = 1 jug, 4 = 5 jug)
            configurarJuego(i + 1);
          } 
          else if (estadoActual == ESPERANDO_RONDA) {
            iniciarRonda();
          } 
          else if (estadoActual == EN_RONDA) {
            Serial.print("-> Detectada pulsacion en: ");
            Serial.println(nombres[i]);
            procesarJugada(i);
          }
        }
      }
    }
    estadoAnteriorBoton[i] = lectura;
  }
}

// --- LÓGICA DEL JUEGO ---

void mostrarMenu() {
  Serial.println("\n--- BOWSER'S BIG BLAST ---");
  Serial.println("Elige el modo de juego presionando un boton:");
  Serial.println("- Verde: 1 Jugador (Solitario)");
  Serial.println("- Rojo: 2 Jugadores");
  Serial.println("- Amarillo: 3 Jugadores");
  Serial.println("- Blanco: 4 Jugadores");
  Serial.println("- Azul: 5 Jugadores");
}

void configurarJuego(int n) {
  numJugadores = n;
  multijugador = (numJugadores > 1);
  jugadoresRestantes = numJugadores;
  racha = 0;

  for (int i = 0; i < NUM_BOTONES; i++) {
    jugadorVivo[i] = (i < numJugadores);
    puntajes[i] = 0;
    digitalWrite(pinesLeds[i], LOW);
  }

  turnoActual = 0;
  estadoActual = ESPERANDO_RONDA;

  Serial.println("\n==================================");
  Serial.print("¡Modo seleccionado: ");
  Serial.print(numJugadores);
  Serial.println(" Jugador(es)!");
  Serial.println("Presiona CUALQUIER BOTON para iniciar la primera ronda.");
  Serial.println("==================================");
}

void iniciarRonda() {
  for (int i = 0; i < NUM_BOTONES; i++) {
    digitalWrite(pinesLeds[i], LOW);
    presionadoEnEstaRonda[i] = false;
  }
  
  aciertosRonda = 0;
  bombaIndex = random(NUM_BOTONES); 
  estadoActual = EN_RONDA;
  tiempoInicioRonda = millis();
  
  Serial.println("\n¡Nueva ronda iniciada! Tienen 15 segundos por turno.");
  if (multijugador) {
    Serial.print("Le toca al Jugador ");
    Serial.println(turnoActual + 1);
  }
  
  // Trampa para depuración
  Serial.print("[INFO SECRETA: La bomba es el led ");
  Serial.print(nombres[bombaIndex]);
  Serial.println("]");
}

void procesarJugada(int indexBoton) {
  if (presionadoEnEstaRonda[indexBoton]) {
    Serial.println("Ya presionaste este, elige otro.");
    return; 
  }

  if (indexBoton == bombaIndex) {
    derrota();
  } else {
    presionadoEnEstaRonda[indexBoton] = true;
    digitalWrite(pinesLeds[indexBoton], HIGH);
    aciertosRonda++;
    
    // Sumar 10 puntos al jugador que acertó
    puntajes[turnoActual] += 10; 
    
    Serial.print("¡Eleccion segura! (+10 pts Jugador ");
    Serial.print(turnoActual + 1);
    Serial.println(")");
    
    tone(buzzer, 1000, 100); delay(100); tone(buzzer, 1500, 100);
    
    if (aciertosRonda == NUM_BOTONES - 1) {
      victoria();
    } else {
      if (multijugador) siguienteTurno();
      tiempoInicioRonda = millis(); // Reiniciar el reloj para el siguiente jugador
    }
  }
}

void siguienteTurno() {
  do {
    turnoActual = (turnoActual + 1) % numJugadores;
  } while (!jugadorVivo[turnoActual]); // Buscar al siguiente jugador que siga vivo

  Serial.println("-------------------------");
  Serial.print("Le toca al Jugador ");
  Serial.println(turnoActual + 1);
}

void victoria() {
  estadoActual = ESPERANDO_RONDA;
  racha++;
  
  // Bono de 50 puntos a todos los que sobrevivieron la ronda
  for(int i=0; i<numJugadores; i++) {
    if(jugadorVivo[i]) puntajes[i] += 50;
  }

  if (multijugador) {
    Serial.print("¡Todos pasaron la ronda! Racha global: ");
  } else {
    Serial.print("¡Sobreviviste! Racha actual: ");
  }
  Serial.println(racha);
  
  // Lógica de melodía especial cada 3 rondas seguidas
  if (racha % 3 == 0) {
    melodiaEspecialRacha();
  } else {
    // Melodia normal
    for(int j=0; j<3; j++){
      for (int i = 0; i < NUM_BOTONES; i++) {
        if(i != bombaIndex) digitalWrite(pinesLeds[i], LOW);
      }
      tone(buzzer, 523, 100); delay(100);
      for (int i = 0; i < NUM_BOTONES; i++) {
        if(i != bombaIndex) digitalWrite(pinesLeds[i], HIGH);
      }
      tone(buzzer, 659, 100); delay(100);
    }
  }
  
  Serial.println("\nPresiona un boton para la siguiente ronda.");
  if (multijugador) siguienteTurno();
}

void melodiaEspecialRacha() {
  Serial.println("¡INCREIBLE! ¡3 RONDAS SEGUIDAS COMPLETADAS!");
  
  int notas[] = {523, 659, 784, 1047}; // Arpegio triunfal
  for(int i=0; i<4; i++) {
    tone(buzzer, notas[i], 150);
    for(int led=0; led<NUM_BOTONES; led++) digitalWrite(pinesLeds[led], HIGH);
    delay(150);
    for(int led=0; led<NUM_BOTONES; led++) digitalWrite(pinesLeds[led], LOW);
    delay(50);
  }
  tone(buzzer, 1047, 400); // Sostener la nota alta
  for(int led=0; led<NUM_BOTONES; led++) digitalWrite(pinesLeds[led], HIGH);
  delay(400);
  for(int led=0; led<NUM_BOTONES; led++) digitalWrite(pinesLeds[led], LOW);
}

void derrota() {
  Serial.println("¡BOOM! Presionaste la bomba.");
  
  digitalWrite(pinesLeds[bombaIndex], HIGH);
  tone(buzzer, 200, 400); delay(400);
  digitalWrite(pinesLeds[bombaIndex], LOW);
  tone(buzzer, 150, 400); delay(400);
  digitalWrite(pinesLeds[bombaIndex], HIGH);
  tone(buzzer, 100, 800); delay(800);
  digitalWrite(pinesLeds[bombaIndex], LOW);
  
  eliminarJugadorActual();
}

void derrotaPorTiempo() {
  Serial.println("¡Se acabo el tiempo! BOOM.");
  tone(buzzer, 100, 1500);
  
  for(int j=0; j<5; j++){
    for (int i = 0; i < NUM_BOTONES; i++) digitalWrite(pinesLeds[i], HIGH);
    delay(100);
    for (int i = 0; i < NUM_BOTONES; i++) digitalWrite(pinesLeds[i], LOW);
    delay(100);
  }
  
  eliminarJugadorActual();
}

void eliminarJugadorActual() {
  if (multijugador) {
    jugadorVivo[turnoActual] = false;
    jugadoresRestantes--;
    
    Serial.print("!!! JUGADOR ");
    Serial.print(turnoActual + 1);
    Serial.println(" ELIMINADO !!!");

    if (jugadoresRestantes <= 1) {
      declararGanador();
    } else {
      siguienteTurno();
      estadoActual = ESPERANDO_RONDA;
      Serial.println("\nPresiona un boton para continuar la partida con los sobrevivientes.");
    }
  } else {
    Serial.println("\n--- FIN DEL JUEGO ---");
    Serial.print("Puntaje Final Acumulado: ");
    Serial.println(puntajes[0]);
    estadoActual = MENU;
    delay(2000); // Pequeña pausa antes de mostrar el menú de nuevo
    mostrarMenu();
  }
}

void declararGanador() {
  int ganador = 0;
  for(int i=0; i<numJugadores; i++) {
    if(jugadorVivo[i]) ganador = i;
  }
  
  Serial.println("\n==================================");
  Serial.print("¡TENEMOS UN SOBREVIVIENTE! El ganador es el Jugador ");
  Serial.println(ganador + 1);
  Serial.print("Puntaje final: ");
  Serial.println(puntajes[ganador]);
  Serial.println("==================================");

  // Melodia final
  tone(buzzer, 1047, 200); delay(200);
  tone(buzzer, 1319, 200); delay(200);
  tone(buzzer, 1568, 600); delay(600);

  estadoActual = MENU;
  delay(2000);
  mostrarMenu();
}
