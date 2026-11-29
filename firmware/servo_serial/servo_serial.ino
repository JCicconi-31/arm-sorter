// Test di un singolo servo: scrivi un angolo nel Serial Monitor e il servo ci va.
// È il protocollo minimo che userà anche il laptop: una riga di testo per comando, terminata da '\n'.
//
// Collegamenti: segnale (arancione) -> D18, + (rosso) -> 5 V, GND (marrone) -> GND in comune con l'ESP32.
// Libreria richiesta: ESP32Servo (Library Manager).

#include <ESP32Servo.h>

const int SERVO_PIN = 18;

// Limiti dell'impulso in microsecondi. Variano da servo a servo:
// se a 0° o 180° il servo ronza fermo, sta spingendo sul fine corsa e conviene stringerli.
const int PULSE_MIN_US = 500;
const int PULSE_MAX_US = 2400;

Servo servo;

// toInt() restituisce 0 anche per testo non numerico ("ciao" -> 0),
// quindi senza questo controllo un errore di battitura manderebbe il servo a 0°.
bool isNumber(const String& text) {
  if (text.length() == 0) return false;
  for (unsigned int i = 0; i < text.length(); i++) {
    if (!isDigit(text[i])) return false;
  }
  return true;
}

void setup() {
  Serial.begin(115200);
  servo.setPeriodHertz(50);                         // i servo hobby si aspettano un impulso ogni 20 ms
  servo.attach(SERVO_PIN, PULSE_MIN_US, PULSE_MAX_US);
  servo.write(90);                                  // partire dal centro evita scatti verso i fine corsa
  Serial.println("Pronto. Scrivi un angolo tra 0 e 180 e premi Invio.");
}

void loop() {
  if (Serial.available() == 0) return;

  // Leggiamo una riga intera invece di usare parseInt(): parseInt lascia nel buffer
  // il carattere di fine riga e al giro dopo restituisce 0, facendo scattare il servo a 0°.
  String line = Serial.readStringUntil('\n');
  line.trim();                                      // toglie '\r' e spazi se il monitor manda "CR+LF"
  if (line.length() == 0) return;

  if (!isNumber(line)) {
    Serial.print("Non è un numero: ");
    Serial.println(line);
    return;
  }

  int requested = line.toInt();
  int angle = constrain(requested, 0, 180);
  if (angle != requested) {
    Serial.print("Fuori intervallo, uso ");
    Serial.println(angle);
  }

  servo.write(angle);
  Serial.print("Vado a ");
  Serial.print(angle);
  Serial.println(" gradi");
}
