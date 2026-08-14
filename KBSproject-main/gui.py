# gui_pyside6.py - النسخة المعدلة بالكامل مع إصلاح زر الأمثلة

import sys
import json
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QIcon, QColor, QPalette, QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QListWidget,
    QListWidgetItem, QSplitter, QFrame, QScrollArea, QStackedWidget,
    QMessageBox, QFileDialog, QMenuBar, QStatusBar, QToolBar,
    QCheckBox, QComboBox, QGroupBox, QDialog, QDialogButtonBox
)

from nlp_processor import process_sentence_for_i3rab

# =====================================================================
#  موضوع الألوان الداكن
# =====================================================================

DARK_THEME = {
    'bg_primary': '#0d1117',
    'bg_secondary': '#161b22',
    'bg_tertiary': '#1c2333',
    'bg_hover': '#30363d',
    'text_primary': '#f0f6fc',
    'text_secondary': '#8b949e',
    'accent': '#58a6ff',
    'accent_hover': '#1f6feb',
    'success': '#2ea043',
    'warning': '#d29922',
    'danger': '#f85149',
    'border': '#30363d',
    'shadow': 'rgba(0,0,0,0.4)'
}


# =====================================================================
#  محرك التحليل في خيط منفصل
# =====================================================================

class AnalysisWorker(QThread):
    """خيط منفصل لتحليل الجملة دون تجميد الواجهة"""
    finished = Signal(dict)
    error = Signal(str)

    def __init__(self, sentence):
        super().__init__()
        self.sentence = sentence

    def run(self):
        try:
            results = process_sentence_for_i3rab(self.sentence)
            self.finished.emit({
                'sentence': self.sentence,
                'results': results,
                'time': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
        except Exception as e:
            self.error.emit(str(e))


# =====================================================================
#  عنصر عرض الكلمة مع الإعراب والجذر والوزن
# =====================================================================

class WordIrabWidget(QFrame):
    """عرض كلمة مع إعرابها وجذرها ووزنها الصرفي بشكل جميل"""

    def __init__(self, word_data, index):
        super().__init__()
        self.setObjectName("word_widget")
        self.setFrameStyle(QFrame.StyledPanel)
        self.setStyleSheet(f"""
            #word_widget {{
                background-color: {DARK_THEME['bg_tertiary']};
                border-radius: 12px;
                border: 1px solid {DARK_THEME['border']};
                padding: 10px;
                margin: 4px 0px;
            }}
            #word_widget:hover {{
                border-color: {DARK_THEME['accent']};
                background-color: {DARK_THEME['bg_hover']};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        # الصف العلوي: الرقم + الكلمة + التشكيل
        top_row = QHBoxLayout()

        # الرقم
        num_label = QLabel(f"{index}.")
        num_label.setStyleSheet(f"color: {DARK_THEME['text_secondary']}; font-size: 13px; font-weight: bold;")
        top_row.addWidget(num_label)

        # الكلمة
        word_label = QLabel(word_data['word'])
        word_label.setStyleSheet(f"color: #f0883e; font-size: 20px; font-weight: bold;")
        top_row.addWidget(word_label)

        # التشكيل
        if word_data.get('diac') and word_data['diac'] != 'na':
            diac_label = QLabel(f"[{word_data['diac']}]")
            diac_label.setStyleSheet(f"color: {DARK_THEME['text_secondary']}; font-size: 16px;")
            top_row.addWidget(diac_label)

        top_row.addStretch()

        # معلومات صرفية إضافية: الجذر والوزن
        root = word_data.get('root', 'na')
        pattern = word_data.get('pattern', 'na')

        if root != 'na' or pattern != 'na':
            morph_info = []
            if root != 'na':
                morph_info.append(f"جذر: {root}")
            if pattern != 'na':
                morph_info.append(f"وزن: {pattern}")
            morph_label = QLabel(" | ".join(morph_info))
            morph_label.setStyleSheet(f"""
                color: {DARK_THEME['text_secondary']}; 
                font-size: 12px; 
                background-color: rgba(255,255,255,0.05);
                border-radius: 4px;
                padding: 2px 8px;
            """)
            top_row.addWidget(morph_label)

        layout.addLayout(top_row)

        # الصف السفلي: الإعراب
        irab_text = word_data['irab']
        irab_label = QLabel(irab_text)
        irab_label.setWordWrap(True)
        irab_label.setStyleSheet(f"color: {DARK_THEME['text_primary']}; font-size: 14px; padding-right: 10px;")

        # لون الإعراب حسب النوع
        if 'فعل' in irab_text:
            color = DARK_THEME['danger']
        elif 'فاعل' in irab_text or 'مبتدأ' in irab_text:
            color = DARK_THEME['success']
        elif 'مفعول' in irab_text:
            color = DARK_THEME['accent']
        elif 'مجرور' in irab_text or 'جر' in irab_text:
            color = DARK_THEME['warning']
        elif 'نعت' in irab_text or 'معطوف' in irab_text or 'مضاف' in irab_text:
            color = '#bc8cff'
        else:
            color = DARK_THEME['text_secondary']

        irab_label.setStyleSheet(f"""
            color: {color}; 
            font-size: 14px; 
            padding-right: 10px;
            background-color: rgba(255,255,255,0.03);
            border-radius: 6px;
            padding: 6px 10px;
        """)
        layout.addWidget(irab_label)


# =====================================================================
#  نافذة الأمثلة المخصصة
# =====================================================================

class ExamplesDialog(QDialog):
    """نافذة منفصلة لعرض الأمثلة مع أزرار تفاعلية"""

    example_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📚 الأمثلة الجاهزة - اختر جملة للتحليل")
        self.setMinimumSize(700, 500)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {DARK_THEME['bg_primary']};
                color: {DARK_THEME['text_primary']};
            }}
            QPushButton {{
                background-color: {DARK_THEME['bg_tertiary']};
                color: {DARK_THEME['text_primary']};
                border: 1px solid {DARK_THEME['border']};
                border-radius: 8px;
                padding: 10px 16px;
                text-align: left;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: {DARK_THEME['bg_hover']};
                border-color: {DARK_THEME['accent']};
            }}
            QPushButton:pressed {{
                background-color: {DARK_THEME['accent']};
                color: white;
            }}
            QLabel {{
                color: {DARK_THEME['text_secondary']};
                font-size: 14px;
            }}
            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
        """)

        self.parent = parent
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # العنوان
        title_label = QLabel("📚 اختر جملة من الأمثلة التالية لتحليلها فوراً:")
        title_label.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {DARK_THEME['text_primary']};")
        layout.addWidget(title_label)

        subtitle_label = QLabel("اضغط على أي مثال لتحليله وعرض إعرابه في النافذة الرئيسية")
        subtitle_label.setStyleSheet(f"color: {DARK_THEME['text_secondary']}; font-size: 13px;")
        layout.addWidget(subtitle_label)

        # منطقة السكرول للأمثلة
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none; background-color: transparent;")

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setSpacing(8)

        # تعريف جميع الأمثلة مع تصنيفاتها
        example_categories = [
            ("🏷️ جمل اسمية وفعلية", [
                "الاستاذ اسماعيل اسطوري",
                "الجو جميل",
                "الطالب يدرس"
            ]),
            ("🔤 الأفعال الخمسة", [
                "الطالبان يكتبان الدرس",
                "المعلمون يشرحون الدرس",
                "أنت تكتبين الدرس",
                "لن يكتبا الدرس",
                "لم يكتبوا الدرس"
            ]),
            ("📝 كان وأخواتها", [
                "كان الطالب مجتهداً",
                "أصبح الجو جميلاً",
                "مازال الطالب متفوقاً"
            ]),
            ("📝 إن وأخواتها", [
                "إن الله غفور رحيم",
                "كأن القمر منير",
                "ليت الشباب يعود"
            ]),
            ("🔗 حروف الجر", [
                "الكتاب على الطاولة",
                "في البيت رجل",
                "ذهبت إلى المدرسة"
            ]),
            ("🔗 التوابع (النعت والعطف)", [
                "قرأت كتاباً مفيداً",
                "البيت الكبير جميل",
                "جاء محمد وسليم",
                "أكلت التفاحة والبرتقالة"
            ]),
            ("🎯 المفعول به الثاني", [
                "أعطى المعلم الطالب كتاباً",
                "ظننت المادة سهلةً",
                "جعلت الكتاب مرجعاً"
            ]),
            ("👤 الضمائر المنفصلة", [
                "نحن نحب الوطن",
                "إياك نعبد",
                "أنت الاستاذ الرائع"
            ]),
            ("🔢 المثنى", [
                "الطفلان مجتهدان",
                "رأيت الطالبين في المدرسة",
                "مررت بالفتاتين"
            ]),
            ("⚡ حروف الجزم والنصب", [
                "لم يأكل الولد",
                "لن يذهب الطالب",
                "لما يشرب الطفل"
            ]),


            ("📚 جمل مركبة", [
                "أكل الولد الخبز والتفاحة",
                "جاء الطالب والاستاذ الى المدرسة بسرعة",
                "الصف جميل وكبير",
                "أكل أنس التفاحة والبرتقالة",
                "لم يلعب الولد الكرة في الملعب ",
                "قرأ الطالب الدرس والكتاب"
            ]),
            ("✍️ أفعال متعدية", [
                "ظن الطالب الدرس سهلا",
                "لم يجد الطفل اللعبة جميلة",
            ]),
        ]

        for category, examples in example_categories:
            # عنوان الفئة
            cat_label = QLabel(category)
            cat_label.setStyleSheet(f"""
                color: {DARK_THEME['accent']}; 
                font-size: 15px; 
                font-weight: bold; 
                margin-top: 12px;
                padding: 4px 8px;
                background-color: rgba(88, 166, 255, 0.08);
                border-radius: 6px;
            """)
            container_layout.addWidget(cat_label)

            # أزرار الأمثلة في صفوف
            row_layout = QHBoxLayout()
            row_layout.setSpacing(8)
            row_layout.setContentsMargins(0, 4, 0, 4)

            for example in examples:
                btn = QPushButton(f"📝 {example}")
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {DARK_THEME['bg_tertiary']};
                        color: {DARK_THEME['text_primary']};
                        border: 1px solid {DARK_THEME['border']};
                        border-radius: 8px;
                        padding: 8px 14px;
                        font-size: 13px;
                        min-width: 150px;
                    }}
                    QPushButton:hover {{
                        background-color: {DARK_THEME['bg_hover']};
                        border-color: {DARK_THEME['accent']};
                    }}
                    QPushButton:pressed {{
                        background-color: {DARK_THEME['accent']};
                        color: white;
                    }}
                """)
                btn.clicked.connect(lambda checked, e=example: self.select_example(e))
                row_layout.addWidget(btn)

            container_layout.addLayout(row_layout)

        # زر الإغلاق
        container_layout.addStretch()
        close_btn = QPushButton("❌ إغلاق")
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DARK_THEME['bg_tertiary']};
                color: {DARK_THEME['text_secondary']};
                border: 1px solid {DARK_THEME['border']};
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                margin-top: 12px;
            }}
            QPushButton:hover {{
                background-color: {DARK_THEME['bg_hover']};
            }}
        """)
        close_btn.clicked.connect(self.accept)
        container_layout.addWidget(close_btn)

        scroll.setWidget(container)
        layout.addWidget(scroll)

    def select_example(self, example):
        """عند اختيار مثال، إرساله إلى النافذة الرئيسية وإغلاق النافذة"""
        self.example_selected.emit(example)
        self.accept()


# =====================================================================
#  النافذة الرئيسية
# =====================================================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("📖 نظام الإعراب العربي - Arabic Irab System")
        self.setMinimumSize(1200, 750)
        self.setStyleSheet(self.get_style())

        # البيانات
        self.history_items = []
        self.current_results = []
        self.is_analyzing = False

        # إعداد الواجهة
        self.setup_menu()
        self.setup_central_widget()
        self.setup_status_bar()

        # تحميل السجل
        self.load_history()

        # تحديث الوقت
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_status_time)
        self.timer.start(1000)

    def get_style(self):
        """نمط الواجهة الرئيسي"""
        return f"""
            QMainWindow, QWidget {{
                background-color: {DARK_THEME['bg_primary']};
                color: {DARK_THEME['text_primary']};
                font-family: 'Segoe UI', 'Arial', 'Tahoma', sans-serif;
            }}

            QMenuBar {{
                background-color: {DARK_THEME['bg_secondary']};
                color: {DARK_THEME['text_primary']};
                border-bottom: 1px solid {DARK_THEME['border']};
                padding: 4px;
            }}
            QMenuBar::item:selected {{
                background-color: {DARK_THEME['bg_hover']};
            }}
            QMenu {{
                background-color: {DARK_THEME['bg_secondary']};
                border: 1px solid {DARK_THEME['border']};
            }}
            QMenu::item:selected {{
                background-color: {DARK_THEME['accent']};
                color: white;
            }}

            QLineEdit {{
                background-color: {DARK_THEME['bg_tertiary']};
                color: {DARK_THEME['text_primary']};
                border: 2px solid {DARK_THEME['border']};
                border-radius: 10px;
                padding: 12px 16px;
                font-size: 16px;
            }}
            QLineEdit:focus {{
                border-color: {DARK_THEME['accent']};
            }}

            QPushButton {{
                background-color: {DARK_THEME['accent']};
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 24px;
                font-size: 15px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {DARK_THEME['accent_hover']};
            }}
            QPushButton:pressed {{
                background-color: {DARK_THEME['accent_hover']};
                padding-left: 28px;
                padding-right: 20px;
            }}
            QPushButton:disabled {{
                background-color: {DARK_THEME['bg_hover']};
                color: {DARK_THEME['text_secondary']};
            }}

            QListWidget {{
                background-color: {DARK_THEME['bg_secondary']};
                border: 1px solid {DARK_THEME['border']};
                border-radius: 8px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 10px 14px;
                border-radius: 6px;
                margin: 2px 0px;
            }}
            QListWidget::item:selected {{
                background-color: {DARK_THEME['accent']};
                color: white;
            }}
            QListWidget::item:hover {{
                background-color: {DARK_THEME['bg_hover']};
            }}

            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background-color: {DARK_THEME['bg_secondary']};
                width: 10px;
                border-radius: 5px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {DARK_THEME['bg_hover']};
                border-radius: 5px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {DARK_THEME['border']};
            }}

            QSplitter::handle {{
                background-color: {DARK_THEME['border']};
                width: 2px;
            }}

            QStatusBar {{
                background-color: {DARK_THEME['bg_secondary']};
                color: {DARK_THEME['text_secondary']};
                border-top: 1px solid {DARK_THEME['border']};
                padding: 4px 10px;
            }}

            QGroupBox {{
                border: 1px solid {DARK_THEME['border']};
                border-radius: 10px;
                padding-top: 20px;
                margin-top: 10px;
                font-weight: bold;
                color: {DARK_THEME['text_secondary']};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 8px;
            }}

            QCheckBox {{
                color: {DARK_THEME['text_primary']};
            }}
            QComboBox {{
                background-color: {DARK_THEME['bg_tertiary']};
                color: {DARK_THEME['text_primary']};
                border: 1px solid {DARK_THEME['border']};
                border-radius: 6px;
                padding: 6px 12px;
            }}
        """

    def setup_menu(self):
        """إعداد القائمة العلوية"""
        menubar = self.menuBar()

        # ملف
        file_menu = menubar.addMenu("📁 ملف")

        save_action = QAction("💾 حفظ النتائج", self)
        save_action.triggered.connect(self.save_results)
        save_action.setShortcut(QKeySequence.Save)
        file_menu.addAction(save_action)

        export_action = QAction("📤 تصدير السجل", self)
        export_action.triggered.connect(self.export_history)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        clear_action = QAction("🗑️ مسح الكل", self)
        clear_action.triggered.connect(self.clear_all)
        file_menu.addAction(clear_action)

        # تحرير
        edit_menu = menubar.addMenu("✏️ تحرير")

        copy_action = QAction("📋 نسخ النتائج", self)
        copy_action.triggered.connect(self.copy_results)
        copy_action.setShortcut(QKeySequence.Copy)
        edit_menu.addAction(copy_action)

        # عرض
        view_menu = menubar.addMenu("👁️ عرض")

        dark_mode_action = QAction("🌙 الوضع الداكن", self)
        dark_mode_action.setCheckable(True)
        dark_mode_action.setChecked(True)
        dark_mode_action.triggered.connect(lambda: self.toggle_theme(not dark_mode_action.isChecked()))
        view_menu.addAction(dark_mode_action)

        # مساعدة
        help_menu = menubar.addMenu("❓ مساعدة")

        about_action = QAction("📖 عن البرنامج", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

        examples_action = QAction("📚 أمثلة", self)
        examples_action.triggered.connect(self.show_examples)
        help_menu.addAction(examples_action)

    def setup_central_widget(self):
        """إعداد المحتوى الرئيسي"""
        central_widget = QWidget()
        central_widget.setObjectName("central_widget")
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # سبليتر بين السجل والمحتوى
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        # ===== الجانب الأيسر: السجل =====
        left_widget = self.create_history_panel()
        splitter.addWidget(left_widget)

        # ===== الجانب الأيمن: المحتوى =====
        right_widget = self.create_content_panel()
        splitter.addWidget(right_widget)

        # تحديد النسب
        splitter.setSizes([280, 720])

    def create_history_panel(self):
        """إنشاء لوحة السجل"""
        panel = QWidget()
        panel.setObjectName("history_panel")
        panel.setStyleSheet(f"""
            #history_panel {{
                background-color: {DARK_THEME['bg_secondary']};
                border-radius: 12px;
                padding: 6px;
            }}
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # عنوان
        title_layout = QHBoxLayout()
        title_label = QLabel("📜 سجل التحليل")
        title_label.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {DARK_THEME['text_primary']};")
        title_layout.addWidget(title_label)

        count_label = QLabel(f"({len(self.history_items)})")
        count_label.setStyleSheet(f"color: {DARK_THEME['text_secondary']}; font-size: 13px;")
        self.history_count_label = count_label
        title_layout.addWidget(count_label)
        title_layout.addStretch()

        # زر مسح السجل
        clear_history_btn = QPushButton("🗑️")
        clear_history_btn.setFixedSize(32, 32)
        clear_history_btn.setToolTip("مسح السجل")
        clear_history_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {DARK_THEME['text_secondary']};
                border-radius: 6px;
                padding: 0px;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: {DARK_THEME['bg_hover']};
            }}
        """)
        clear_history_btn.clicked.connect(self.clear_history)
        title_layout.addWidget(clear_history_btn)

        layout.addLayout(title_layout)

        # قائمة السجل
        self.history_list = QListWidget()
        self.history_list.setFont(QFont("Arial", 13))
        self.history_list.itemClicked.connect(self.on_history_selected)
        self.history_list.setMinimumHeight(200)
        layout.addWidget(self.history_list)

        # حقل البحث في السجل
        search_input = QLineEdit()
        search_input.setPlaceholderText("🔍 بحث في السجل...")
        search_input.textChanged.connect(self.filter_history)
        search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {DARK_THEME['bg_tertiary']};
                color: {DARK_THEME['text_primary']};
                border: 1px solid {DARK_THEME['border']};
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {DARK_THEME['accent']};
            }}
        """)
        layout.addWidget(search_input)

        return panel

    def create_content_panel(self):
        """إنشاء لوحة المحتوى الرئيسي"""
        panel = QWidget()
        panel.setObjectName("content_panel")
        panel.setStyleSheet(f"""
            #content_panel {{
                background-color: {DARK_THEME['bg_primary']};
                border-radius: 12px;
            }}
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # ===== قسم الإدخال =====
        input_group = QGroupBox("✍️ أدخل الجملة")
        input_layout = QVBoxLayout(input_group)
        input_layout.setSpacing(8)

        input_row = QHBoxLayout()

        self.input_entry = QLineEdit()
        self.input_entry.setPlaceholderText("اكتب الجملة العربية هنا...")
        self.input_entry.returnPressed.connect(self.analyze_sentence)
        input_row.addWidget(self.input_entry)

        self.analyze_btn = QPushButton("🔍 تحليل")
        self.analyze_btn.clicked.connect(self.analyze_sentence)
        self.analyze_btn.setFixedWidth(120)
        input_row.addWidget(self.analyze_btn)

        input_layout.addLayout(input_row)
        layout.addWidget(input_group)

        # ===== قسم النتائج =====
        results_group = QGroupBox("📊 النتائج")
        results_layout = QVBoxLayout(results_group)
        results_layout.setSpacing(6)

        # معلومات الجملة
        info_row = QHBoxLayout()

        self.sentence_label = QLabel("")
        self.sentence_label.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {DARK_THEME['accent']};")
        info_row.addWidget(self.sentence_label)

        info_row.addStretch()

        self.word_count_label = QLabel("عدد الكلمات: 0")
        self.word_count_label.setStyleSheet(f"color: {DARK_THEME['text_secondary']}; font-size: 14px;")
        info_row.addWidget(self.word_count_label)

        results_layout.addLayout(info_row)

        # منطقة عرض النتائج (مع سكرول)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none; background-color: transparent;")

        self.results_container = QWidget()
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(4, 4, 4, 4)
        self.results_layout.setSpacing(4)
        self.results_layout.addStretch()

        scroll.setWidget(self.results_container)
        results_layout.addWidget(scroll)

        layout.addWidget(results_group)

        return panel

    def setup_status_bar(self):
        """إعداد شريط الحالة"""
        status_bar = QStatusBar()
        self.setStatusBar(status_bar)

        # الحالة
        self.status_label = QLabel("✅ جاهز للتحليل")
        status_bar.addWidget(self.status_label)

        status_bar.addPermanentWidget(QLabel(" | "))

        # الوقت
        self.time_label = QLabel(datetime.now().strftime("%H:%M:%S"))
        status_bar.addPermanentWidget(self.time_label)

    def analyze_sentence(self):
        """تحليل الجملة"""
        sentence = self.input_entry.text().strip()

        if not sentence:
            QMessageBox.warning(self, "تنبيه", "الرجاء إدخال جملة للتحليل")
            return

        if self.is_analyzing:
            return

        self.is_analyzing = True
        self.analyze_btn.setEnabled(False)
        self.analyze_btn.setText("⏳ جاري التحليل...")
        self.status_label.setText("⏳ جاري التحليل...")
        self.status_label.setStyleSheet(f"color: {DARK_THEME['warning']};")

        # تشغيل خيط التحليل
        self.worker = AnalysisWorker(sentence)
        self.worker.finished.connect(self.on_analysis_finished)
        self.worker.error.connect(self.on_analysis_error)
        self.worker.start()

    def on_analysis_finished(self, data):
        """عند انتهاء التحليل"""
        self.is_analyzing = False
        self.analyze_btn.setEnabled(True)
        self.analyze_btn.setText("🔍 تحليل")
        self.status_label.setText("✅ تم التحليل")
        self.status_label.setStyleSheet(f"color: {DARK_THEME['success']};")

        # عرض النتائج
        self.display_results(data)

        # إضافة إلى السجل
        self.add_to_history(data)

    def on_analysis_error(self, error_msg):
        """عند حدوث خطأ في التحليل"""
        self.is_analyzing = False
        self.analyze_btn.setEnabled(True)
        self.analyze_btn.setText("🔍 تحليل")
        self.status_label.setText(f"❌ خطأ: {error_msg[:50]}...")
        self.status_label.setStyleSheet(f"color: {DARK_THEME['danger']};")

        QMessageBox.critical(self, "خطأ", f"حدث خطأ أثناء التحليل:\n{error_msg}")

    def display_results(self, data):
        """عرض نتائج التحليل"""
        # مسح النتائج السابقة
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        sentence = data['sentence']
        results = data['results']

        # عرض الجملة
        self.sentence_label.setText(f"📝 {sentence}")
        self.word_count_label.setText(f"عدد الكلمات: {len(results)}")

        # إضافة كل كلمة
        for i, word_data in enumerate(results, 1):
            word_widget = WordIrabWidget(word_data, i)
            self.results_layout.insertWidget(i - 1, word_widget)

        # تحديث الوقت
        self.time_label.setText(datetime.now().strftime("%H:%M:%S"))

    def add_to_history(self, data):
        """إضافة نتيجة إلى السجل"""
        sentence = data['sentence']
        time = data['time']

        # حفظ البيانات
        self.history_items.append(data)

        # إضافة إلى القائمة
        display_text = f"{time} - {sentence}"
        item = QListWidgetItem(display_text)
        item.setData(Qt.UserRole, len(self.history_items) - 1)
        self.history_list.addItem(item)
        self.history_list.setCurrentItem(item)

        # تحديث العداد
        self.history_count_label.setText(f"({len(self.history_items)})")

        # حفظ السجل
        self.save_history()

    def on_history_selected(self, item):
        """عند اختيار عنصر من السجل"""
        index = item.data(Qt.UserRole)
        if index is not None and 0 <= index < len(self.history_items):
            data = self.history_items[index]
            self.display_results(data)
            self.input_entry.setText(data['sentence'])

    def filter_history(self, text):
        """فلترة السجل حسب النص"""
        text = text.strip().lower()
        for i in range(self.history_list.count()):
            item = self.history_list.item(i)
            if text in item.text().lower():
                item.setHidden(False)
            else:
                item.setHidden(True)

    def clear_history(self):
        """مسح السجل بالكامل"""
        if not self.history_items:
            return

        reply = QMessageBox.question(
            self, "تأكيد",
            "هل أنت متأكد من مسح السجل بالكامل؟",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.history_items.clear()
            self.history_list.clear()
            self.history_count_label.setText("(0)")
            self.save_history()

    def clear_all(self):
        """مسح كل شيء"""
        self.clear_history()
        self.input_entry.clear()
        self.sentence_label.setText("")
        self.word_count_label.setText("عدد الكلمات: 0")

        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def save_results(self):
        """حفظ النتائج الحالية إلى ملف"""
        if not self.sentence_label.text():
            QMessageBox.information(self, "تنبيه", "لا توجد نتائج للحفظ")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "حفظ النتائج", "",
            "ملف نصي (*.txt);;ملف JSON (*.json);;جميع الملفات (*)"
        )

        if file_path:
            try:
                content = self.get_results_text()
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                self.status_label.setText(f"✅ تم الحفظ في {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل الحفظ:\n{e}")

    def get_results_text(self):
        """الحصول على النص الكامل للنتائج"""
        lines = []
        lines.append("=" * 60)
        lines.append(f"📖 نظام الإعراب العربي")
        lines.append(f"📝 الجملة: {self.sentence_label.text()}")
        lines.append(f"🕐 الوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)
        lines.append("")

        for i in range(self.results_layout.count() - 1):
            widget = self.results_layout.itemAt(i).widget()
            if isinstance(widget, WordIrabWidget):
                # استخراج النص من الـ widget
                children = widget.findChildren(QLabel)
                if len(children) >= 3:
                    word = children[1].text()
                    irab = children[2].text() if len(children) > 2 else ""
                    # التحقق من وجود معلومات صرفية (قد تكون في child[0] أو child[1])
                    morph = ""
                    for child in children:
                        if 'جذر' in child.text() or 'وزن' in child.text():
                            morph = child.text()
                            break
                    lines.append(f"الكلمة: {word}")
                    if morph:
                        lines.append(f"  الصرف: {morph}")
                    lines.append(f"  الإعراب: {irab}")
                    lines.append("")

        return "\n".join(lines)

    def export_history(self):
        """تصدير السجل إلى ملف JSON"""
        if not self.history_items:
            QMessageBox.information(self, "تنبيه", "السجل فارغ")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "تصدير السجل", "",
            "ملف JSON (*.json)"
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(self.history_items, f, ensure_ascii=False, indent=2)
                self.status_label.setText(f"✅ تم تصدير السجل إلى {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "خطأ", f"فشل التصدير:\n{e}")

    def copy_results(self):
        """نسخ النتائج إلى الحافظة"""
        text = self.get_results_text()
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        self.status_label.setText("✅ تم نسخ النتائج إلى الحافظة")

    def save_history(self):
        """حفظ السجل في ملف"""
        try:
            # تخزين فقط الجمل والنتائج الأساسية للحفظ
            history_data = []
            for item in self.history_items:
                history_data.append({
                    'sentence': item['sentence'],
                    'time': item['time'],
                    'results': item['results']
                })

            history_file = Path.home() / ".arabic_irab_history.json"
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def load_history(self):
        """تحميل السجل من الملف"""
        try:
            history_file = Path.home() / ".arabic_irab_history.json"
            if history_file.exists():
                with open(history_file, 'r', encoding='utf-8') as f:
                    history_data = json.load(f)

                for data in history_data:
                    self.history_items.append(data)
                    display_text = f"{data['time']} - {data['sentence']}"
                    item = QListWidgetItem(display_text)
                    item.setData(Qt.UserRole, len(self.history_items) - 1)
                    self.history_list.addItem(item)

                self.history_count_label.setText(f"({len(self.history_items)})")
        except Exception:
            pass

    def show_examples(self):
        """عرض نافذة الأمثلة الجاهزة"""
        dialog = ExamplesDialog(self)
        dialog.example_selected.connect(self.on_example_selected)
        dialog.exec()

    def on_example_selected(self, example):
        """عند اختيار مثال من نافذة الأمثلة"""
        self.input_entry.setText(example)
        self.analyze_sentence()

    def show_about(self):
        """عرض معلومات عن البرنامج"""
        QMessageBox.about(
            self,
            "📖 عن نظام الإعراب العربي",
            """
            <h2>نظام الإعراب العربي</h2>
            <p>نظام خبير نحوي يعتمد على قواعد السياق والذكاء الاصطناعي.</p>
            <br>
            <p><b>المميزات:</b></p>
            <ul>
                <li>إعراب الأفعال (ماضٍ، مضارع، أمر)</li>
                <li>إعراب الأسماء (فاعل، مفعول به، مبتدأ، خبر)</li>
                <li>الأفعال الخمسة (ثبوت النون / حذف النون)</li>
                <li>المفعول به الأول والثاني</li>
                <li>النواسخ (كان وأخواتها، إن وأخواتها)</li>
                <li>دعم صيغ "ما زال" و "مازال"</li>
                <li>الضمائر المنفصلة والمتصلة</li>
                <li>حروف الجر المنفصلة والمتصلة</li>
                <li>النعت يتبع المنعوت</li>
                <li>المعطوف والمضاف إليه</li>
                <li>المثنى مع علامات إعراب خاصة</li>
                <li>عرض الجذر والوزن الصرفي</li>
                <li>سجل تحليلات سابقة</li>
                <li>أمثلة جاهزة تغطي جميع الحالات</li>
            </ul>
            <br>
            <p><b>المكتبات المستخدمة:</b></p>
            <ul>
                <li>PySide6 - واجهة المستخدم</li>
                <li>CAMeL Tools - التحليل الصرفي</li>
            </ul>
            <br>
            <p>📅 2026</p>
            """
        )

    def toggle_theme(self, dark_mode):
        """تبديل الوضع الداكن/الفاتح"""
        if dark_mode:
            self.setStyleSheet(self.get_style())
        else:
            # الوضع الفاتح (بسيط)
            self.setStyleSheet("""
                QMainWindow, QWidget { background-color: #ffffff; color: #000000; }
                QLineEdit { background-color: #f0f0f0; border: 1px solid #ccc; border-radius: 6px; padding: 8px; }
                QPushButton { background-color: #0078d4; color: white; border: none; border-radius: 6px; padding: 8px 16px; }
                QPushButton:hover { background-color: #106ebe; }
                QListWidget { background-color: #f8f8f8; border: 1px solid #ddd; }
                QListWidget::item:selected { background-color: #0078d4; color: white; }
            """)

    def update_status_time(self):
        """تحديث الوقت في شريط الحالة"""
        self.time_label.setText(datetime.now().strftime("%H:%M:%S"))


# =====================================================================
#  تشغيل التطبيق
# =====================================================================

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()