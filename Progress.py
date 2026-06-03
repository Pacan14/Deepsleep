"""
Ejecuta este script UNA VEZ antes de la presentación.
Genera un historial de sueño de ejemplo en sleep_data.json
con variedad de rangos para que se vea todo el sistema.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "sleep_data.json"

hoy = datetime.now()

# Historial de 3 semanas con variedad de rangos
sesiones = [
    # Semana de hace 2 semanas — mal (Zombie / Señor de la noche)
    {"dias_atras": 20, "inicio": "01:30 AM", "horas": 2.3},
    {"dias_atras": 19, "inicio": "02:00 AM", "horas": 1.8},
    {"dias_atras": 18, "inicio": "11:45 PM", "horas": 4.1},
    {"dias_atras": 17, "inicio": "12:30 AM", "horas": 3.5},
    {"dias_atras": 16, "inicio": "01:00 AM", "horas": 2.9},

    # Semana pasada — mejorando (Somnífero / Dormilón)
    {"dias_atras": 13, "inicio": "11:00 PM", "horas": 5.5},
    {"dias_atras": 12, "inicio": "10:45 PM", "horas": 6.2},
    {"dias_atras": 11, "inicio": "10:30 PM", "horas": 6.8},
    {"dias_atras": 10, "inicio": "10:00 PM", "horas": 7.1},
    {"dias_atras": 9,  "inicio": "10:15 PM", "horas": 7.4},

    # Esta semana — excelente (God Sleeper)
    {"dias_atras": 6, "inicio": "10:00 PM", "horas": 8.2},
    {"dias_atras": 5, "inicio": "09:45 PM", "horas": 8.5},
    {"dias_atras": 4, "inicio": "10:00 PM", "horas": 7.9},
    {"dias_atras": 3, "inicio": "10:30 PM", "horas": 8.1},
    {"dias_atras": 2, "inicio": "09:30 PM", "horas": 8.8},
    {"dias_atras": 1, "inicio": "10:00 PM", "horas": 8.3},

    #esta noche — demo (Día de la presentación)
     # Hace 6 días — mal
    {"dias_atras": 6, "inicio": "01:30 AM", "horas": 2.3},
    # Hace 5 días
    {"dias_atras": 5, "inicio": "02:00 AM", "horas": 3.8},
    # Hace 4 días
    {"dias_atras": 4, "inicio": "12:30 AM", "horas": 5.2},
    # Hace 3 días
    {"dias_atras": 3, "inicio": "11:30 PM", "horas": 6.4},
    # Hace 2 días
    {"dias_atras": 2, "inicio": "10:45 PM", "horas": 7.3},
    # Ayer
    {"dias_atras": 1, "inicio": "10:00 PM", "horas": 8.1},
    # Hoy
    {"dias_atras": 0, "inicio": "09:45 PM", "horas": 8.7},
]


historial = []
for s in sesiones:
    fecha_dt = hoy - timedelta(days=s["dias_atras"])
    hora_inicio_str = s["inicio"]

    # Calcular hora fin
    fmt = "%I:%M %p"
    h_inicio = datetime.strptime(hora_inicio_str, fmt)
    h_fin = h_inicio + timedelta(hours=s["horas"])

    historial.append({
        "fecha": fecha_dt.date().isoformat(),
        "horas": s["horas"],
        "hora_inicio": hora_inicio_str,
        "hora_fin": h_fin.strftime("%I:%M %p"),
    })

with open(DATA_FILE, "w") as f:
    json.dump(historial, f, indent=2)

print(f"✅ Historial de demo generado: {len(historial)} sesiones en {DATA_FILE}")
print()
print("Resumen de sesiones:")
for s in historial:
    print(f"  {s['fecha']}  |  {s['hora_inicio']} → {s['hora_fin']}  |  {s['horas']} h")