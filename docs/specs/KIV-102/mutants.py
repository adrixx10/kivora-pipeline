"""¿Detectan los tests el código roto? (KIV-102, tarea T7)

    uv run python docs/specs/KIV-102/mutants.py

Las roturas de la tabla de plan.md, con la mecánica de docs/specs/KIV-101/mutants.py: copia el
proyecto a carpetas temporales, aplica una rotura en cada una y ejecuta allí el test que tiene
que detectarla. El repositorio no se modifica.

Termina con 0 solo si la suite pasa sin roturas y se detectan todas.
"""

import importlib.util
import sys
from pathlib import Path


def load_mechanics():
    path = Path(__file__).resolve().parents[1] / "KIV-101" / "mutants.py"
    spec = importlib.util.spec_from_file_location("kiv_101_mutants", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mechanics = load_mechanics()
Mutant = mechanics.Mutant
INGEST, REFUNDS, QUALITY = "kivora/ingest.py", "kivora/refunds.py", "kivora/quality.py"
CHOICE = "refund_amount or amount, currency"  # el importe que se usa
VALUES = "[[_as_text(item.get(c)) for c in columns] for item in items]"

MUTANTS = [
    # Elegir el importe (R25, Q5).
    Mutant("Leer solo amount: el código anterior",
           [(REFUNDS, CHOICE, "amount, currency")],
           "test_refunds.py::test_new_format_is_accepted_whatever_the_reason"),
    Mutant("Leer solo refund_amount",
           [(REFUNDS, CHOICE, "refund_amount, currency")],
           "test_refunds.py::test_accepted_refund_has_customer_madrid_day_and_cents"),
    Mutant("Decidir el formato por el primer registro del fichero",
           [(INGEST, VALUES, "[[_as_text(item.get(c)) if c in items[0] else None "
                             "for c in columns] for item in items]")],
           "test_refunds.py::test_one_file_can_mix_both_formats"),
    Mutant("Un null cuenta como valor",
           [(INGEST, VALUES, "[['null' if c in item and item[c] is None else "
                             "_as_text(item.get(c)) for c in columns] for item in items]")],
           "test_refunds.py::test_a_field_without_a_value_does_not_count"),
    Mutant("Un importe vacío cuenta como valor",
           [(REFUNDS, CHOICE, "amount if refund_amount is None else refund_amount, currency")],
           "test_refunds.py::test_a_field_without_a_value_does_not_count"),

    # Dos importes en la misma devolución (R26).
    Mutant("Sin amount_conflict",
           [(REFUNDS, '    if conflict:\n        return "amount_conflict"\n', "")],
           "test_refunds.py::test_different_amounts_are_a_conflict_and_the_new_one_is_shown"),
    Mutant("Comparar los dos importes como texto",
           [(REFUNDS, "not same_amount(amount, refund_amount)", "amount != refund_amount")],
           "test_refunds.py::test_equal_amounts_count_once"),
    Mutant("Mostrar amount en el conflicto",
           [(REFUNDS, CHOICE, "amount if conflict else refund_amount or amount, currency")],
           "test_refunds.py::test_different_amounts_are_a_conflict_and_the_new_one_is_shown"),

    # Copias de la misma devolución (R6, D5).
    Mutant("Entre copias, gana siempre el formato nuevo",
           [(REFUNDS, "ORDER BY _day, _row", "ORDER BY refund_amount IS NOT NULL, _day, _row")],
           "test_refunds.py::test_last_copy_is_used_whatever_its_format"),

    # El control de campos obligatorios (R28).
    Mutant("El control cuenta también los null",
           [(INGEST, "names.isdisjoint(item)", "all(item.get(name) is None for name in names)")],
           "test_quality.py::test_a_field_without_a_value_is_not_missing"),
    Mutant("El control de campos nunca falla",
           [(QUALITY, "SELECT COUNT(*) FROM incomplete_refunds", "SELECT 0")],
           "test_quality.py::test_a_missing_field_is_detected"),
]


if __name__ == "__main__":
    mechanics.MUTANTS = MUTANTS
    sys.exit(mechanics.main())
