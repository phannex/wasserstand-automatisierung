from picozero import DistanceSensor
from time import sleep_ms

def getDistance(samples=7):
    distances = []

    try:
        ds = DistanceSensor(echo=17, trigger=16, max_distance=4)

        for _ in range(samples):
            try:
                distance = ds.distance

                # ungültige Werte ignorieren
                if distance is None or distance <= 0:
                    continue

                print(f"Distance: {distance * 100:.2f} cm")
                distances.append(distance)

            except Exception:
                # Fehler bei einzelner Messung ignorieren
                pass

            sleep_ms(100)

        # Zu wenige gültige Werte
        if len(distances) < samples // 2:
            return 0

        # Kleinsten und größten Wert entfernen
        distances.remove(min(distances))
        distances.remove(max(distances))

        return sum(distances) / len(distances) * 100

    except Exception:
        # Sensor konnte nicht initialisiert werden
        return 0