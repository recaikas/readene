from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from ..util import resource

ACCENT = "#7A3E6B"
ACCENT_DARK = "#5F2F53"
ACCENT_SOFT = "#F4E8F0"
DANGER = "#C2452D"
DANGER_SOFT = "#FBE9E4"
TEXT = "#2B2430"
MUTED = "#6C6273"
BORDER = "#E4DEE7"
SURFACE = "#FFFFFF"
BACKGROUND = "#F7F5F8"

STYLE = f"""
* {{ font-family: "Segoe UI", "Noto Sans", "DejaVu Sans"; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog, #page {{ background: {BACKGROUND}; }}
#sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
#title {{ font-size: 15pt; font-weight: 600; }}
#section {{ font-weight: 600; }}
#muted {{ color: {MUTED}; font-size: 9pt; }}
#tile {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; }}
#tileValue {{ font-size: 14pt; font-weight: 600; }}
#tileLabel {{ color: {MUTED}; font-size: 8.5pt; }}
#tile[strong="true"] {{ background: {ACCENT_SOFT}; border-color: #DDBFD3; }}
#footer {{ background: {SURFACE}; border-top: 1px solid {BORDER}; }}
#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
#card[marked="true"] {{ background: {DANGER_SOFT}; border: 1px solid {DANGER}; }}
#badge {{ background: {ACCENT_SOFT}; color: {ACCENT_DARK}; border-radius: 8px; padding: 2px 8px; font-size: 8.5pt; font-weight: 600; }}
#badge[marked="true"] {{ background: {DANGER}; color: white; }}
#thumb {{ background: #F0ECF2; border-radius: 6px; color: {MUTED}; }}
QPushButton {{ background: {SURFACE}; border: 1px solid #D3CAD7; border-radius: 6px; padding: 5px 11px; }}
QPushButton:hover {{ background: {ACCENT_SOFT}; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: #E8D3E1; }}
QPushButton:focus {{ border: 1px solid {ACCENT}; }}
QPushButton:disabled {{ color: #ADA5B2; background: #F4F1F5; border-color: {BORDER}; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; font-weight: 600; padding: 8px 12px; }}
QPushButton#primary:hover {{ background: {ACCENT_DARK}; }}
QPushButton#danger {{ background: {DANGER}; color: white; border: 1px solid {DANGER}; font-weight: 600; padding: 7px 14px; }}
QPushButton#danger:hover {{ background: #A23822; }}
QPushButton#primary:disabled, QPushButton#danger:disabled {{ background: #E3DCE6; color: #978E9C; border-color: #E3DCE6; }}
QPushButton::menu-indicator {{ width: 10px; subcontrol-position: right center; right: 6px; }}
QPushButton#menu {{ padding-right: 22px; }}
QListWidget, QListView, QTableWidget, QPlainTextEdit {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; outline: 0; }}
QListWidget::item {{ padding: 3px 4px; }}
QListWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QListView::item {{ border-radius: 6px; padding: 4px; }}
QListView::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QLineEdit, QComboBox {{ background: {SURFACE}; border: 1px solid #D3CAD7; border-radius: 6px; padding: 4px 8px; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QHeaderView::section {{ background: #F1ECF3; border: 0; border-bottom: 1px solid {BORDER}; padding: 6px; font-weight: 600; }}
QTabWidget::pane {{ border: 0; }}
QTabBar::tab {{ background: transparent; padding: 8px 18px; border-bottom: 3px solid transparent; color: {MUTED}; font-weight: 600; }}
QTabBar::tab:selected {{ color: {ACCENT_DARK}; border-bottom-color: {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QProgressBar {{ background: #EAE4EC; border: 0; border-radius: 6px; height: 14px; text-align: center; font-size: 8.5pt; }}
QProgressBar::chunk {{ background: #D3A3C4; border-radius: 6px; }}
QScrollArea, #detail {{ background: transparent; border: 0; }}
QSplitter::handle {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 11px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 11px; margin: 0; }}
QScrollBar::handle {{ background: #CFC5D3; border-radius: 4px; margin: 1px; }}
QScrollBar::handle:hover {{ background: #B3A3B9; }}
QScrollBar::handle:vertical {{ min-height: 32px; }}
QScrollBar::handle:horizontal {{ min-width: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {TEXT}; color: white; border: 0; padding: 4px; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 4px; }}
QMenu::item:selected {{ background: {ACCENT_SOFT}; }}
"""


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    roles = QPalette.ColorRole
    for role, color in (
        (roles.Window, BACKGROUND), (roles.Base, SURFACE), (roles.AlternateBase, BACKGROUND),
        (roles.Text, TEXT), (roles.WindowText, TEXT), (roles.ButtonText, TEXT), (roles.Button, SURFACE),
        (roles.Highlight, ACCENT), (roles.HighlightedText, "#FFFFFF"), (roles.Accent, ACCENT),
        (roles.PlaceholderText, MUTED),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(resource("assets", "icon.ico")))
