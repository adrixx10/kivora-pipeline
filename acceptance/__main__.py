"""Todos los escenarios, ticket a ticket (python tasks.py acceptance).

Sale con 0 solo si pasan todos, y con 1 si falla alguno.
"""

import sys

from acceptance import kiv_101, kiv_102


def main():
    codes = [ticket.main() for ticket in (kiv_101, kiv_102)]  # todos, aunque falle el primero
    return 1 if any(codes) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
