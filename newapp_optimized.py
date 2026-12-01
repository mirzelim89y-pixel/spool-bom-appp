from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.uix.progressbar import ProgressBar

import os
import threading
import traceback

# Bu iki funksiya eyni qovluqdaki spool_bom.py faylindan gelir.
from spool_bom_optimized import parse_pdf, build_excel


class SpoolApp(App):

    def build(self):
        Window.clearcolor = (0.04, 0.08, 0.14, 1)
        self.pdf_path = ""

        layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=15
        )

        title = Label(
            text="[b]SPOOL BOM[/b]",
            markup=True,
            font_size=30,
            color=(0.85, 0.68, 0.30, 1),
            size_hint_y=0.2
        )

        subtitle = Label(
            text="ENGINEERING MATERIAL ANALYZER",
            font_size=13,
            size_hint_y=0.1
        )

        self.status = Label(
            text="PDF secilmeyib",
            font_size=14,
            size_hint_y=0.2,
            halign="center",
            valign="middle"
        )
        self.status.bind(size=self._fit_status_text)

        self.progress = ProgressBar(max=100, value=0, size_hint_y=0.08)
        self.progress_label = Label(
            text="Hazirliq: 0%",
            font_size=12,
            size_hint_y=0.08
        )

        self.pdf_button = Button(
            text="PDF CHERTYOJINI SEC",
            font_size=18,
            size_hint_y=0.2
        )
        self.pdf_button.bind(on_release=self.open_picker)

        self.analyze_button = Button(
            text="CHERTYOJU ANALIZ ET",
            font_size=18,
            size_hint_y=0.2
        )
        self.analyze_button.bind(on_release=self.analyze)

        layout.add_widget(title)
        layout.add_widget(subtitle)
        layout.add_widget(self.pdf_button)
        layout.add_widget(self.status)
        layout.add_widget(self.progress)
        layout.add_widget(self.progress_label)
        layout.add_widget(self.analyze_button)

        return layout

    def _fit_status_text(self, instance, size):
        instance.text_size = (size[0] - 20, None)

    def open_picker(self, instance):
       download_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        if not os.path.isdir(download_dir):
            download_dir = os.path.expanduser("~")
        chooser = FileChooserListView(
            path=download_dir,
            filters=["*.pdf", "*.PDF"],
            dirselect=False
        )

        content = BoxLayout(
            orientation="vertical",
            spacing=10
        )
        content.add_widget(chooser)

        select_button = Button(
            text="SEC",
            size_hint_y=0.15
        )
        content.add_widget(select_button)

        popup = Popup(
            title="PDF faylini sec",
            content=content,
            size_hint=(0.95, 0.9)
        )

        select_button.bind(
            on_release=lambda x: self.select_pdf(chooser, popup)
        )
        popup.open()

    def select_pdf(self, chooser, popup):
        if chooser.selection:
            selected = chooser.selection[0]
            if not selected.lower().endswith(".pdf"):
                self.status.text = "Zehmet olmasa PDF fayli sec"
                return

            self.pdf_path = selected
            self.status.text = "Secildi: " + os.path.basename(self.pdf_path)
            popup.dismiss()
        else:
            self.status.text = "Evvel PDF sec"

    def analyze(self, instance):
        if not self.pdf_path:
            self.status.text = "Evvel PDF secmelisen"
            return

        if not os.path.isfile(self.pdf_path):
            self.status.text = "PDF fayli tapilmadi. Yeniden sec."
            self.pdf_path = ""
            return

        pdf_path = self.pdf_path
        self.status.text = "PDF analiz edilir..."
        self.progress.value = 0
        self.progress_label.text = "Hazirliq: 0%"
        self.pdf_button.disabled = True
        self.analyze_button.disabled = True

        worker = threading.Thread(
            target=self._analyze_in_background,
            args=(pdf_path,),
            daemon=True
        )
        worker.start()

    def _analyze_in_background(self, pdf_path):
        try:
            warnings = []

            def report_progress(phase, current, total):
                if phase == 'PDF sehifeleri oxunur' and total:
                    percent = int((current / total) * 90)
                else:
                    percent = 0
                Clock.schedule_once(
                    lambda dt, p=percent, label=phase, c=current, t=total:
                        self._set_progress(p, label, c, t), 0
                )

            rows, spools = parse_pdf(pdf_path, warnings, progress_callback=report_progress)

            if not rows:
                raise ValueError(
                    "Part List tapilmadi. PDF-in formatini yoxla."
                )

            # Excel fayli secilmis PDF-in oldugu qovluqda yaranacaq.
            folder = os.path.dirname(pdf_path)
            filename = os.path.splitext(os.path.basename(pdf_path))[0]
            output_path = os.path.join(folder, filename + "_BOM_mm.xlsx")

            Clock.schedule_once(
                lambda dt: self._set_progress(90, 'Excel fayli yaradilir', 0, 0), 0
            )
            build_excel(
                rows,
                spools,
                warnings,
                output_path,
                "SHIP",
                [os.path.basename(pdf_path)]
            )

            if not os.path.isfile(output_path):
                raise IOError("Excel fayli yaradilmayib.")

            pipe_total = sum(
                (row.get("length") or 0)
                for row in rows
                if row.get("type") == "PIPE"
            )

            result = (
                "ANALIZ BITDI\n"
                "Spool: {} | Setir: {}\n"
                "Boru cemi: {:,} mm\n"
                "Xeberdarliq: {}\n"
                "Excel: {}"
            ).format(
                len(spools),
                len(rows),
                pipe_total,
                len(warnings),
                os.path.basename(output_path)
            )

            Clock.schedule_once(
                lambda dt: self._finish_analysis(result), 0
            )

        except Exception as error:
            error_text = "{}: {}".format(
                type(error).__name__, str(error)
            )
            Clock.schedule_once(
                lambda dt: self._analysis_failed(error_text), 0
            )

    def _set_progress(self, percent, phase, current, total):
        self.progress.value = percent
        if total:
            self.progress_label.text = "{}: {}% (sehife {}/{})".format(
                phase, percent, current, total
            )
        else:
            self.progress_label.text = "{}: {}%".format(phase, percent)

    def _finish_analysis(self, message):
        self.progress.value = 100
        self.progress_label.text = "Hazirliq: 100%"
        self.status.text = message
        self.pdf_button.disabled = False
        self.analyze_button.disabled = False

    def _analysis_failed(self, message):
        self.progress_label.text = "Analiz tamamlanmadi"
        self.status.text = "XETA: " + message
        self.pdf_button.disabled = False
        self.analyze_button.disabled = False


if __name__ == "__main__":
    SpoolApp().run()
