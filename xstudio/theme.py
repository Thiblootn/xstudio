"""Dark theme, generated from the two accent colours in the config."""

from __future__ import annotations

from PySide6.QtGui import QColor

from .config import DEFAULTS, Config

TEXT, MUTED, FAINT = "#ECEEF6", "#9BA3B8", "#6C748A"
GOOD, WARN, BAD = "#4ADE9A", "#FFC66B", "#FF7B86"


def color(cfg: Config, key: str) -> str:
    return cfg[key] if QColor(cfg[key]).isValid() else DEFAULTS[key]


def stylesheet(cfg: Config) -> str:
    a, b, bg = color(cfg, "accent"), color(cfg, "accent_2"), color(cfg, "bg")
    a_hi, b_hi = QColor(a).lighter(112).name(), QColor(b).lighter(112).name()
    return f"""
    * {{ color: {TEXT}; font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Inter', sans-serif; font-size: 13px; outline: none; }}
    #Root {{ background: {bg}; }}
    #Sidebar {{ background: rgba(8,9,14,0.62); border: none; border-right: 1px solid rgba(255,255,255,0.05); }}
    QLabel, QScrollArea, #Plain {{ background: transparent; border: none; }}

    #Brand {{ font-size: 16px; font-weight: 700; }}
    #H1 {{ font-size: 25px; font-weight: 700; }}
    #H2 {{ font-size: 15px; font-weight: 600; }}
    #Muted {{ color: {MUTED}; }}
    #Faint {{ color: {FAINT}; font-size: 12px; }}
    #Good {{ color: {GOOD}; }} #Bad {{ color: {BAD}; }}

    #Card {{ background: rgba(19,21,31,0.84); border: 1px solid rgba(255,255,255,0.07); border-radius: 14px; }}
    #Hero {{ border: 1px solid rgba(255,255,255,0.10); border-radius: 16px;
             background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(30,33,50,0.93), stop:1 rgba(17,18,28,0.90)); }}
    #Notice {{ background: rgba(255,123,134,0.10); border: 1px solid rgba(255,123,134,0.30); border-radius: 12px; }}
    #Update {{ background: rgba(74,222,154,0.10); border: 1px solid rgba(74,222,154,0.32); border-radius: 12px; }}
    #ProjectCard {{ background: rgba(19,21,31,0.84); border: 1px solid rgba(255,255,255,0.07); border-radius: 14px; }}
    #ProjectCard:hover {{ border: 1px solid {a}; background: rgba(27,30,44,0.92); }}
    #Icon {{ background: rgba(255,255,255,0.05); border: 1px dashed rgba(255,255,255,0.18); border-radius: 16px; color: {FAINT}; }}
    #StepNo {{ background: rgba(255,255,255,0.08); border-radius: 11px; font-weight: 700; font-size: 12px; }}

    QPushButton {{ background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.09); border-radius: 9px;
                   padding: 8px 15px; font-weight: 600; }}
    QPushButton:hover {{ background: rgba(255,255,255,0.12); }}
    QPushButton:pressed {{ background: rgba(255,255,255,0.05); }}
    QPushButton:focus {{ border: 1px solid {a}; }}
    QPushButton:disabled {{ color: {FAINT}; background: rgba(255,255,255,0.03); border-color: rgba(255,255,255,0.05); }}
    #Primary {{ border: none; color: white; padding: 9px 17px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {a}, stop:1 {b}); }}
    #Primary:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {a_hi}, stop:1 {b_hi}); }}
    #Primary:focus {{ border: 1px solid white; }}
    #Primary:disabled {{ background: rgba(255,255,255,0.06); color: {FAINT}; }}
    #Danger {{ color: {BAD}; border-color: rgba(255,123,134,0.35); }}
    #Ghost, #WinBtn, #WinClose {{ background: transparent; border: 1px solid transparent; padding: 6px 10px; color: {MUTED}; }}
    #Ghost:hover, #WinBtn:hover {{ background: rgba(255,255,255,0.08); color: {TEXT}; }}
    #WinClose:hover {{ background: #E23B4E; color: white; }}
    #Nav {{ text-align: left; padding: 10px 12px; border: 1px solid transparent; border-radius: 10px; color: {MUTED}; background: transparent; }}
    #Nav:hover {{ background: rgba(255,255,255,0.05); color: {TEXT}; }}
    #Nav:checked {{ background: rgba(255,255,255,0.09); color: {TEXT}; }}
    #Nav:focus {{ border: 1px solid rgba(255,255,255,0.18); }}

    QLineEdit, QComboBox, QSpinBox {{ background: rgba(5,6,10,0.55); border: 1px solid rgba(255,255,255,0.11); border-radius: 9px;
                                      padding: 7px 11px; selection-background-color: {a}; min-height: 18px; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {a}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{ background: #171923; border: 1px solid rgba(255,255,255,0.12); selection-background-color: {a}; }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 0; }}
    QCheckBox {{ spacing: 9px; background: transparent; }}
    QCheckBox::indicator {{ width: 17px; height: 17px; border-radius: 5px; border: 1px solid rgba(255,255,255,0.25); background: rgba(5,6,10,0.5); }}
    QCheckBox::indicator:hover {{ border-color: {a}; }}
    QCheckBox::indicator:checked {{ background: {a}; border-color: {a}; image: url(ASSETS/check.svg); }}

    #ConsolePanel {{ background: rgba(6,7,11,0.93); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; }}
    #Console {{ background: transparent; border: none; color: #C8D0E2; }}
    QProgressBar {{ background: transparent; border: none; max-height: 3px; min-height: 3px; }}
    QProgressBar::chunk {{ background: {a}; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.16); border-radius: 3px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: rgba(255,255,255,0.30); }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: transparent; }}
    QToolTip {{ background: #171923; color: {TEXT}; border: 1px solid rgba(255,255,255,0.15); padding: 5px; }}
    QDialog, QMessageBox, QInputDialog {{ background: #12141D; }}
    """
