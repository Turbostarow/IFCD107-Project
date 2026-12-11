"""Genera un CSV sintetico reproducible de 2000 viviendas y su diccionario."""

import csv
import json
import random
from pathlib import Path

SEED = 42
NUM_ROWS = 2000

ZONES = ["centro", "norte", "sur", "este", "oeste"]
ENERGY_RATINGS = ["A", "B", "C", "D", "E"]


def generate_dataset(output_dir: Path) -> tuple[Path, Path]:
    """Genera housing_2000.csv y housing_dictionary.json con semilla fija."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    csv_path = output_dir / "housing_2000.csv"
    dict_path = output_dir / "housing_dictionary.json"

    fieldnames = [
        "property_id",
        "superficie_m2",
        "habitaciones",
        "antiguedad_anios",
        "distancia_centro_km",
        "zona",
        "eficiencia_energetica",
        "precio_eur",
    ]

    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()

        for idx in range(1, NUM_ROWS + 1):
            superficie = round(rng.uniform(35.0, 220.0), 1)
            habitaciones = rng.randint(1, 6)
            antiguedad = rng.randint(0, 60)
            distancia = round(rng.uniform(0.3, 18.0), 2)
            zona = rng.choice(ZONES)
            eficiencia = rng.choice(ENERGY_RATINGS)

            zone_bonus = {"centro": 65000, "norte": 35000, "oeste": 25000, "este": 15000, "sur": 5000}[zona]
            eff_bonus = {"A": 20000, "B": 12000, "C": 5000, "D": 0, "E": -8000}[eficiencia]
            noise = rng.gauss(0, 12000)

            precio = round(
                max(
                    45000.0,
                    30000.0
                    + superficie * 2100.0
                    + habitaciones * 9500.0
                    - antiguedad * 650.0
                    - distancia * 2400.0
                    + zone_bonus
                    + eff_bonus
                    + noise,
                ),
                2,
            )

            # Introducir algunos ausentes realistas en variables predictoras (~3%)
            antiguedad_val: str | int = "" if rng.random() < 0.03 else antiguedad
            eficiencia_val: str = "" if rng.random() < 0.03 else eficiencia

            writer.writerow(
                {
                    "property_id": f"VIV-{idx:05d}",
                    "superficie_m2": superficie,
                    "habitaciones": habitaciones,
                    "antiguedad_anios": antiguedad_val,
                    "distancia_centro_km": distancia,
                    "zona": zona,
                    "eficiencia_energetica": eficiencia_val,
                    "precio_eur": precio,
                }
            )

    dictionary = {
        "dataset_name": "housing_2000",
        "seed": SEED,
        "row_count": NUM_ROWS,
        "target_column": "precio_eur",
        "identifier_columns": ["property_id"],
        "columns": [
            {
                "name": "property_id",
                "role": "identifier",
                "type": "string",
                "unit": None,
                "nullable": False,
                "available_at_prediction": True,
                "description": "Identificador interno de vivienda; excluido de features por defecto.",
            },
            {
                "name": "superficie_m2",
                "role": "feature",
                "type": "float",
                "unit": "m2",
                "nullable": False,
                "available_at_prediction": True,
                "description": "Superficie util de la vivienda (> 0).",
            },
            {
                "name": "habitaciones",
                "role": "feature",
                "type": "integer",
                "unit": "count",
                "nullable": False,
                "available_at_prediction": True,
                "description": "Numero de habitaciones.",
            },
            {
                "name": "antiguedad_anios",
                "role": "feature",
                "type": "integer",
                "unit": "years",
                "nullable": True,
                "available_at_prediction": True,
                "description": "Antiguedad del inmueble en anios (puede faltar).",
            },
            {
                "name": "distancia_centro_km",
                "role": "feature",
                "type": "float",
                "unit": "km",
                "nullable": False,
                "available_at_prediction": True,
                "description": "Distancia al centro urbano en kilometros.",
            },
            {
                "name": "zona",
                "role": "feature",
                "type": "category",
                "unit": None,
                "nullable": False,
                "available_at_prediction": True,
                "description": "Zona geografica (centro, norte, sur, este, oeste).",
            },
            {
                "name": "eficiencia_energetica",
                "role": "feature",
                "type": "category",
                "unit": None,
                "nullable": True,
                "available_at_prediction": True,
                "description": "Certificado energetico A-E (puede faltar).",
            },
            {
                "name": "precio_eur",
                "role": "target",
                "type": "float",
                "unit": "EUR",
                "nullable": False,
                "available_at_prediction": False,
                "description": "Precio de venta objetivo en euros; desconocido al predecir.",
            },
        ],
        "limitations": (
            "Datos sinteticos docentes generados con ruido gaussiano; "
            "no representan transacciones reales ni demuestran causalidad."
        ),
    }

    dict_path.write_text(json.dumps(dictionary, indent=2, ensure_ascii=False), encoding="utf-8")
    return csv_path, dict_path


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent / "data" / "examples"
    csv_file, dict_file = generate_dataset(base)
    print(f"Generado: {csv_file} y {dict_file}")
