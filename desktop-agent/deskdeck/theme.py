from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemeColors:
    background: str = "#090B0F"
    sidebar: str = "#10141A"
    panel: str = "#141922"
    card: str = "#1A212C"
    card_alt: str = "#202A38"
    border: str = "#283342"
    border_strong: str = "#405066"
    text: str = "#EDF2F7"
    muted: str = "#98A4B3"
    subdued: str = "#6F7B8C"
    accent: str = "#5B8CFF"
    accent_soft: str = "#243B67"
    success: str = "#37C978"
    danger: str = "#F05252"
    warning: str = "#F59E0B"
    input: str = "#10141B"


class Theme:
    """Central QSS factory for DeskDeck."""

    def __init__(self, accent: str = "#5B8CFF") -> None:
        self.colors = ThemeColors(accent=accent or "#5B8CFF")

    def qss(self) -> str:
        c = self.colors
        return f"""
QWidget {{
    background: {c.background};
    color: {c.text};
    font-family: "Segoe UI";
    font-size: 13px;
}}

QLabel {{
    background: transparent;
}}

QMainWindow {{
    background: {c.background};
}}

QFrame#HeaderBar, QFrame#StatusBar {{
    background: #111720;
    border: 1px solid {c.border};
}}

QFrame#HeaderBar {{
    border-top-left-radius: 0px;
    border-top-right-radius: 0px;
    border-bottom-left-radius: 10px;
    border-bottom-right-radius: 10px;
}}

QFrame#StatusBar {{
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    border-bottom-left-radius: 0px;
    border-bottom-right-radius: 0px;
}}

QLabel#AppTitle {{
    font-size: 24px;
    font-weight: 700;
}}

QLabel#PageTitle {{
    font-size: 22px;
    font-weight: 700;
}}

QLabel#SectionTitle {{
    font-size: 15px;
    font-weight: 700;
}}

QLabel#MutedText, QLabel#StatusText, QLabel#Caption {{
    color: {c.muted};
}}

QFrame#Sidebar {{
    background: {c.sidebar};
    border: 1px solid {c.border};
    border-radius: 14px;
}}

QToolButton#SidebarButton {{
    background: transparent;
    color: {c.muted};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 11px 12px;
    text-align: left;
    font-weight: 600;
}}

QToolButton#SidebarButton:hover {{
    background: {c.card};
    color: {c.text};
    border-color: {c.border};
}}

QToolButton#SidebarButton:checked {{
    background: {c.accent_soft};
    color: {c.text};
    border-color: {c.accent};
}}

QFrame#Panel {{
    background: {c.panel};
    border: 1px solid {c.border};
    border-radius: 14px;
}}

QFrame#Card, QFrame#StatusCard, QFrame#KeymapCard {{
    background: {c.card};
    border: 1px solid {c.border};
    border-radius: 12px;
}}

QFrame#StatusCard[connected="true"] {{
    border-color: {c.success};
}}

QFrame#StatusCard[connected="false"] {{
    border-color: {c.border};
}}

QFrame#Keycap {{
    background: #202A38;
    border: 1px solid {c.border_strong};
    border-radius: 14px;
}}

QFrame#Keycap:hover {{
    border-color: {c.accent};
    background: #263448;
}}

QFrame#Keycap[selected="true"] {{
    border: 2px solid {c.accent};
    background: #26364E;
}}

QFrame#Keycap[pressed="true"] {{
    background: #1F4B39;
    border: 2px solid {c.success};
}}

QLabel#KeycapLabel {{
    font-size: 34px;
    font-weight: 800;
    color: {c.text};
}}

QLabel#KeycapName {{
    font-size: 13px;
    font-weight: 700;
}}

QLabel#KeycapAction {{
    color: {c.muted};
    font-size: 12px;
}}

QPushButton, QToolButton#IconButton {{
    background: {c.card_alt};
    color: {c.text};
    border: 1px solid {c.border};
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
}}

QPushButton:hover, QToolButton#IconButton:hover {{
    border-color: {c.accent};
    background: #263348;
}}

QPushButton:pressed, QToolButton#IconButton:pressed {{
    background: {c.accent_soft};
}}

QPushButton#PrimaryButton {{
    background: {c.accent};
    border-color: {c.accent};
    color: white;
}}

QPushButton#DangerButton {{
    background: #3A2026;
    border-color: {c.danger};
    color: {c.text};
}}

QLineEdit, QComboBox, QSpinBox, QTextEdit, QPlainTextEdit {{
    background: {c.input};
    color: {c.text};
    border: 1px solid {c.border};
    border-radius: 8px;
    padding: 7px 9px;
    selection-background-color: {c.accent};
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {c.accent};
}}

QComboBox::drop-down {{
    width: 28px;
    border: none;
}}

QCheckBox {{
    spacing: 8px;
    color: {c.text};
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {c.border_strong};
    background: {c.input};
}}

QCheckBox::indicator:checked {{
    background: {c.accent};
    border-color: {c.accent};
}}

QListWidget, QTableWidget {{
    background: {c.input};
    border: 1px solid {c.border};
    border-radius: 10px;
    padding: 6px;
}}

QListWidget::item {{
    padding: 9px;
    border-radius: 7px;
}}

QListWidget::item:selected {{
    background: {c.accent_soft};
    color: {c.text};
}}

QSplitter::handle {{
    background: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: {c.border_strong};
    border-radius: 5px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QFrame#Toast {{
    background: #202938;
    border: 1px solid {c.accent};
    border-radius: 10px;
}}
"""
