"""Initialize the library database and add starter data when appropriate."""

from .authentication import ensure_default_admin
from .database import initialize, seed_demo_data


def main():
    initialize()
    seed_demo_data()
    ensure_default_admin()
    print("Library database and starter data are ready.")


if __name__ == "__main__":
    main()
