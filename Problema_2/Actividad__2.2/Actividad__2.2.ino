// --- PINES DE CONEXIÓN ---
const int pinVerde = 5;    // Pin PWM para Plantas (Pata 'S' del KY-011)
const int pinRojo = 10;    // Pin PWM para Zombies (Pata central del KY-011)
const int pinBoton1 = 2;   // Pin digital para Bomba Solar
const int pinBoton2 = 3;   // Pin digital para Venganza
const int pinBuzzer = 6;   // Pin PWM/Digital para el Buzzer

String mensajePython = "";

void setup() {
  Serial.begin(9600);
  
  pinMode(pinVerde, OUTPUT);
  pinMode(pinRojo, OUTPUT);
  pinMode(pinBoton1, INPUT_PULLUP);
  pinMode(pinBoton2, INPUT_PULLUP);
  pinMode(pinBuzzer, OUTPUT);

  analogWrite(pinVerde, 0);
  analogWrite(pinRojo, 0);
  noTone(pinBuzzer);
}

void loop() {
  // ---------------------------------------------------------
  // 1. ESCUCHAR A PYTHON (Control de LEDs y Buzzer)
  // ---------------------------------------------------------
  if (Serial.available() > 0) {
    mensajePython = Serial.readStringUntil('\n'); 
    mensajePython.trim(); 

    // A- : Actualizar LEDs
    if (mensajePython.startsWith("A-")) {
      int posP = mensajePython.indexOf('P');
      int posZ = mensajePython.indexOf('Z');
      
      if (posP != -1 && posZ != -1) {
        int cantPlantas = mensajePython.substring(posP + 1, posP + 4).toInt();
        int cantZombies = mensajePython.substring(posZ + 1, posZ + 4).toInt();
  
        int brilloVerde = map(cantPlantas, 0, 200, 0, 255);
        int brilloRojo = map(cantZombies, 0, 200, 0, 255);
  
        brilloVerde = constrain(brilloVerde, 0, 255);
        brilloRojo = constrain(brilloRojo, 0, 255);
  
        analogWrite(pinVerde, brilloVerde);
        analogWrite(pinRojo, brilloRojo);
      }
    }
    // E- : Evento de Fin de Juego (Buzzer)
    else if (mensajePython.startsWith("E-")) {
      char ganador = mensajePython.charAt(2);
      
      if (ganador == 'Z') {
        melodiaSiniestra();
      } else if (ganador == 'P') {
        melodiaAlegre();
      }
    }
  }

  // ---------------------------------------------------------
  // 2. ESCUCHAR LOS BOTONES (Avisar a Python)
  // ---------------------------------------------------------
  if (digitalRead(pinBoton1) == LOW) {
    Serial.println("B-1"); 
    delay(250); 
  }
  
  if (digitalRead(pinBoton2) == LOW) {
    Serial.println("B-2"); 
    delay(250); 
  }
}

// ---------------------------------------------------------
// FUNCIONES DE MELODÍAS
// ---------------------------------------------------------
void melodiaSiniestra() {
  // Tonos bajos, pesados y descendentes (Re4, Do#4, Do4, Si3)
  tone(pinBuzzer, 294, 500); delay(550);
  tone(pinBuzzer, 277, 500); delay(550);
  tone(pinBuzzer, 262, 500); delay(550);
  tone(pinBuzzer, 247, 1000); delay(1050);
}

void melodiaAlegre() {
  // Tonos rápidos en escala mayor (Do5, Mi5, Sol5, Do6)
  tone(pinBuzzer, 523, 150); delay(200);
  tone(pinBuzzer, 659, 150); delay(200);
  tone(pinBuzzer, 784, 150); delay(200);
  tone(pinBuzzer, 1047, 400); delay(450);
}
