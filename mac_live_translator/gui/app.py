"""PySide6 application entrypoint."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.main_window import MainWindow


def main() -> None:
    """Run the Focus UI (local-only live translation)."""
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
