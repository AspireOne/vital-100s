import logging

from .app import PurifierApp


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("pyvesync").setLevel(logging.CRITICAL)
    PurifierApp().mainloop()


if __name__ == "__main__":
    main()
