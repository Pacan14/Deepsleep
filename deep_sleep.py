import customtkinter as ctk
import tkinter as tk
from datetime import datetime, timedelta
import winsound
import threading
import cv2
from PIL import Image, ImageTk
import time
from pathlib import Path
import json
from tkinter import filedialog


ctk.set_appearance_mode("dark")

DATA_FILE = Path(__file__).resolve().parent / "sleep_data.json"

def cargar_historial():
    if DATA_FILE.exists():
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def guardar_historial(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def calcular_rango(promedio_horas):
    if promedio_horas >= 8:
        return "God Sleeper", "#22c55e", "🏆"
    if promedio_horas >= 7:
        return "Dormilón", "#3b82f6", "😴"
    if promedio_horas >= 5:
        return "Somnífero andante", "#f59e0b", "💊"
    if promedio_horas >= 3:
        return "El señor de la noche", "#8b5cf6", "🌙"
    return "Zombie", "#ef4444", "🧟"


def promedio_semana(historial):
    hoy = datetime.now().date()
    inicio_semana = hoy - timedelta(days=hoy.weekday())

    sesiones_semana = [
        s for s in historial
        if datetime.fromisoformat(s["fecha"]).date() >= inicio_semana
    ]

    if not sesiones_semana:
        return 0

    return sum(s["horas"] for s in sesiones_semana) / len(sesiones_semana)


class DeepSleep(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Deep Sleep")
        self.geometry("480x720")
        self.minsize(420, 640)
        self.configure(fg_color="#000000")

        self.h, self.m, self.p = 6, 30, "AM"
        self.activa = False
        self.sonando = False
        self.video_job = None
        self.cap = None
        self.video_window = None
        self.video_label = None
        self.video_status_label = None
        self.video_toggle_btn = None
        self.video_load_btn = None
        self.video_habilitado = True
        self.TEST_MODE = False

        self.ruta_video = self.obtener_video()
        self.hora_inicio_alarma = None
        self.hora_alarma_programada = None

        self.historial = cargar_historial()
        self.tab_actual = "alarma"

        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.pack(fill="both", expand=True)

        self.tab_bar = ctk.CTkFrame(self, fg_color="#0a0a0a", height=52, corner_radius=0)
        self.tab_bar.pack(side="bottom", fill="x")
        self.tab_bar.pack_propagate(False)

        self.frame_alarma = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.frame_alarma.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.frame_progreso = ctk.CTkFrame(self.main_area, fg_color="transparent")

        self.ui_container = ctk.CTkFrame(self.frame_alarma, fg_color="transparent")
        self.ui_container.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)
        

        self.cine_overlay = ctk.CTkFrame(self.frame_alarma, fg_color="black")
        self.video_label = tk.Label(self.cine_overlay, bg="black", bd=0, highlightthickness=0)
        self.cine_top = tk.Frame(self.cine_overlay, bg="black", bd=0, highlightthickness=0)
        self.cine_bottom = tk.Frame(self.cine_overlay, bg="black", bd=0, highlightthickness=0)
      
        self.setup_ui()
        self.setup_progreso()
        self.setup_tabs()

        self.actualizar_recomendacion()
        self.verificar_alarma()
        

    def obtener_video(self):
        base = Path(__file__).resolve().parent
        candidatos = [
            base / "minecraft.mp4",
            base / "assets" / "minecraft.mp4",
            base / "video.mp4",
        ]
        candidatos.extend(sorted(base.glob("*.mp4")))
        assets = base / "assets"
        if assets.exists():
            candidatos.extend(sorted(assets.glob("*.mp4")))

        vistos = set()
        for ruta in candidatos:
            ruta = ruta.resolve()
            if ruta in vistos:
                continue
            vistos.add(ruta)
            if ruta.exists():
                print(f"[Deep Sleep] Video detectado con éxito en: {ruta}")
                return str(ruta)
        print(f"[Deep Sleep] Alerta: no se encontró ningún .mp4 en {base} ni en assets.")
        return None

    def abrir_ventana_video(self):
        if self.video_window and self.video_window.winfo_exists():
            self.video_window.deiconify()
            self.video_window.lift()
            return

        self.video_window = ctk.CTkToplevel(self)
        self.video_window.title("Deep Sleep - Video")
        self.video_window.geometry("960x540")
        self.video_window.minsize(480, 300)
        self.video_window.protocol("WM_DELETE_WINDOW", self._on_video_window_close)

        top_bar = ctk.CTkFrame(self.video_window, fg_color="#0b0b0b", corner_radius=0)
        top_bar.pack(side="top", fill="x")

        self.video_toggle_btn = ctk.CTkButton(
            top_bar,
            text="VIDEO: ON" if self.video_habilitado else "VIDEO: OFF",
            width=120,
            height=32,
            corner_radius=8,
            fg_color="#238636" if self.video_habilitado else "#ef4444",
            command=self._top_toggle_video,
        )
        self.video_toggle_btn.pack(side="left", padx=(12, 8), pady=8)

        self.video_load_btn = ctk.CTkButton(
            top_bar,
            text=Path(self.ruta_video).name if self.ruta_video else "CARGAR VIDEO",
            width=160,
            height=32,
            corner_radius=8,
            fg_color="#1f2937",
            command=self.seleccionar_video,
        )
        self.video_load_btn.pack(side="right", padx=(8, 12), pady=8)

        video_area = tk.Frame(self.video_window, bg="black")
        video_area.pack(fill="both", expand=True)

        self.video_label = tk.Label(video_area, bg="black", bd=0)
        self.video_label.pack(fill="both", expand=True)

        self.video_status_label = ctk.CTkLabel(
            video_area,
            text="Esperando a la hora de la alarma...",
            fg_color="#000000",
            text_color="#cccccc",
            font=("Inter", 12),
        )
        self.video_status_label.place(relx=0.5, rely=0.03, anchor="n")

        self.video_stop_btn = ctk.CTkButton(
            self.video_window,
            text="DETENER ALARMA",
            width=180,
            height=40,
            corner_radius=12,
            fg_color="#ef4444",
            hover_color="#dc2626",
            command=self.detener_alarma_total,
        )
        self.video_stop_btn.pack(side="bottom", pady=12)

        self.video_window.attributes("-topmost", True)
        self.video_window.after(100, lambda: self.video_window.attributes("-topmost", False))

    def cerrar_ventana_video(self):
        if self.video_window and self.video_window.winfo_exists():
            try:
                self.video_window.destroy()
            except Exception:
                pass
        self.video_window = None
        self.video_label = None
        self.video_status_label = None
        self.video_toggle_btn = None
        self.video_load_btn = None

    def _on_video_window_close(self):
        self.video_habilitado = False
        self.detener_video()
        self.cerrar_ventana_video()

    def detener_video(self):
        if self.video_job:
            try:
                self.after_cancel(self.video_job)
            except Exception:
                pass
            self.video_job = None

        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

        if self.video_label:
            try:
                self.video_label.place_forget()
                self.video_label.configure(image="")
                self.video_label.image = None
            except Exception:
                pass

        for barra in (getattr(self, "cine_top", None), getattr(self, "cine_bottom", None)):
            if barra:
                try:
                    barra.place_forget()
                except Exception:
                    pass

    def iniciar_reproduccion_video(self):
        if not self.video_habilitado or not self.ruta_video:
            return

        self.detener_video()

        try:
            self.cap = cv2.VideoCapture(self.ruta_video)
            if self.cap.isOpened():
                if self.video_status_label:
                    self.video_status_label.place(relx=0.5, rely=0.16, anchor="center")
                    self.video_status_label.configure(text="Descansa y disfruta del video bro.")
                self.reproducir_video()
            else:
                print(f"[Deep Sleep] No se pudo abrir el video: {self.ruta_video}")
                if self.video_status_label:
                    self.video_status_label.configure(text="No se pudo abrir el video.")
        except Exception as e:
            print(f"[Deep Sleep] Error al iniciar video: {e}")
            if self.video_status_label:
                self.video_status_label.configure(text="Error al iniciar el video.")

    def _top_toggle_video(self):
        self.video_habilitado = not self.video_habilitado

        if self.video_toggle_btn:
            self.video_toggle_btn.configure(
                text="VIDEO: ON" if self.video_habilitado else "VIDEO: OFF",
                fg_color="#238636" if self.video_habilitado else "#ef4444",
            )

        if self.video_habilitado:
            if self.activa:
                self.iniciar_reproduccion_video()
        else:
            self.detener_video()
            if self.video_status_label:
                self.video_status_label.place(relx=0.5, rely=0.16, anchor="center")
                self.video_status_label.configure(text="Solo.. Descansa.")

    def seleccionar_video(self):
        ruta = filedialog.askopenfilename(
            title="Selecciona un video",
            filetypes=[("Videos", "*.mp4 *.avi *.mkv *.mov *.m4v *.wmv")],
        )
        if ruta:
            self.ruta_video = ruta
            print(f"[Deep Sleep] Video seleccionado: {Path(ruta).name}")
            if self.video_load_btn:
                self.video_load_btn.configure(text=Path(ruta).name)
            if self.activa and self.video_habilitado:
                self.iniciar_reproduccion_video()
        return ruta

    def reproducir_video(self):
        if not self.activa or not self.video_habilitado or self.cap is None or not self.cap.isOpened():
            return

        if not self.video_label or not self.video_label.winfo_exists():
            return

        ret, frame = self.cap.read()
        if not ret:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self.cap.read()
            if not ret:
                print("[Deep Sleep] No hay fotogramas disponibles en el video.")
                return

        self.cine_overlay.update_idletasks()
        w = max(1, self.cine_overlay.winfo_width())
        h = max(1, self.cine_overlay.winfo_height())

        cine_h = int(w / 1.85)
        if cine_h > h:
            cine_h = h
            cine_w = int(h * 1.85)
        else:
            cine_w = w

        x_pos = (w - cine_w) // 2
        y_pos = (h - cine_h) // 2

        try:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_img = Image.fromarray(frame).resize((cine_w, cine_h), Image.Resampling.LANCZOS)
            imgtk = ImageTk.PhotoImage(image=frame_img)
            self.video_label.image = imgtk
            self.video_label.configure(image=imgtk)
            self.video_label.place(x=x_pos, y=y_pos, width=cine_w, height=cine_h)

            self.cine_top.place(x=0, y=0, width=w, height=max(0, y_pos))
            self.cine_bottom.place(x=0, y=y_pos + cine_h, width=w, height=max(0, h - (y_pos + cine_h)))

            for widget in (
                getattr(self, "video_status_label", None),
                getattr(self, "video_toggle_btn", None),
                getattr(self, "video_load_btn", None),
                getattr(self, "video_stop_btn", None),
            ):
                if widget:
                    widget.lift()
        except Exception as e:
            print(f"[Deep Sleep] Error procesando frame: {e}")

        self.video_job = self.after(30, self.reproducir_video)

    def setup_tabs(self):
        self.tab_bar.columnconfigure(0, weight=1)
        self.tab_bar.columnconfigure(1, weight=1)

        self.btn_tab_alarma = ctk.CTkButton(
            self.tab_bar,
            text="⏰  Alarma",
            font=("Inter", 13, "bold"),
            fg_color="transparent",
            text_color="#ffffff",
            hover_color="#161616",
            height=52,
            corner_radius=0,
            command=lambda: self.cambiar_tab("alarma"),
        )
        self.btn_tab_alarma.grid(row=0, column=0, sticky="nsew")

        self.btn_tab_progreso = ctk.CTkButton(
            self.tab_bar,
            text="📊  Progreso",
            font=("Inter", 13, "bold"),
            fg_color="transparent",
            text_color="#555555",
            hover_color="#161616",
            height=52,
            corner_radius=0,
            command=lambda: self.cambiar_tab("progreso"),
        )
        self.btn_tab_progreso.grid(row=0, column=1, sticky="nsew")

        self.tab_indicator = tk.Frame(self.tab_bar, bg="#2563eb", height=2)
        self.tab_indicator.place(relx=0, rely=0, relwidth=0.5, height=2)

    def cambiar_tab(self, tab):
        if self.activa:
            return

        self.tab_actual = tab
        if tab == "alarma":
            self.frame_progreso.place_forget()
            self.frame_alarma.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.btn_tab_alarma.configure(text_color="#ffffff")
            self.btn_tab_progreso.configure(text_color="#555555")
            self.tab_indicator.place(relx=0, rely=0, relwidth=0.5, height=2)
        else:
            self.frame_alarma.place_forget()
            self.frame_progreso.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.btn_tab_alarma.configure(text_color="#555555")
            self.btn_tab_progreso.configure(text_color="#ffffff")
            self.tab_indicator.place(relx=0.5, rely=0, relwidth=0.5, height=2)
            self.refrescar_progreso()

    def setup_ui(self):
        self.card = ctk.CTkFrame(
            self.ui_container,
            fg_color="#0c0c0c",
            corner_radius=24,
            border_width=1,
            border_color="#1d1d1d",
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.92, relheight=0.86)

        self.lbl_hora = ctk.CTkLabel(
            self.card,
            text=f"{self.h:02d}:{self.m:02d}",
            font=("Inter", 98, "bold"),
        )
        self.lbl_hora.place(relx=0.5, rely=0.26, anchor="center")

        self.lbl_p = ctk.CTkLabel(
            self.card,
            text=self.p,
            font=("Inter", 24, "bold"),
            text_color="#e2e8f0",
            cursor="hand2",
        )
        self.lbl_p.place(relx=0.5, rely=0.35, anchor="center")
        self.lbl_p.bind("<Button-1>", self.toggle_am_pm)

        self.controles = ctk.CTkFrame(self.card, fg_color="transparent")
        self.controles.place(relx=0.5, rely=0.56, anchor="center")

        btn_s = {
            "width": 82,
            "height": 82,
            "corner_radius": 20,
            "fg_color": "#111111",
            "font": ("Inter", 32),
        }
        ctk.CTkButton(self.controles, text="+", command=lambda: self.ajustar("H", 1), **btn_s).grid(row=0, column=0, padx=15, pady=15)
        ctk.CTkButton(self.controles, text="+", command=lambda: self.ajustar("M", 1), **btn_s).grid(row=0, column=1, padx=15, pady=15)
        ctk.CTkButton(self.controles, text="-", command=lambda: self.ajustar("H", -1), **btn_s).grid(row=1, column=0, padx=15, pady=15)
        ctk.CTkButton(self.controles, text="-", command=lambda: self.ajustar("M", -1), **btn_s).grid(row=1, column=1, padx=15, pady=15)

        self.btn_establecer = ctk.CTkButton(
            self.card,
            text="ESTABLECER ALARMA",
            font=("Inter", 17, "bold"),
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            height=60,
            width=300,
            corner_radius=16,
            command=self.toggle_alarma,
        )
        self.btn_establecer.place(relx=0.5, rely=0.83, anchor="center")

        self.pildora = ctk.CTkFrame(
            self.ui_container,
            fg_color="#141414",
            corner_radius=14,
            border_width=1,
            border_color="#222",
        )
        self.pildora.place(relx=0.5, rely=0.96, anchor="center")

        self.lbl_sug = ctk.CTkLabel(
            self.pildora,
            text="",
            font=("Inter", 12, "bold"),
            text_color="#a1a1aa",
        )
        self.lbl_sug.pack(padx=20, pady=8)

        self.video_status_label = ctk.CTkLabel(
            self.cine_overlay,
            text="Descansa.",
            font=("Inter", 16, "bold"),
            text_color="#b5b5b5",
            fg_color="black",
        )
        self.video_status_label.place(relx=0.5, rely=0.12, anchor="center")

        self.video_toggle_btn = ctk.CTkButton(
            self.cine_overlay,
            text="VIDEO: ON",
            width=120,
            height=34,
            corner_radius=100,
            fg_color="#238636",
            command=self._top_toggle_video,
        )
        self.video_toggle_btn.place(relx=0.22, rely=0.08, anchor="center")

        self.video_load_btn = ctk.CTkButton(
            self.cine_overlay,
            text=Path(self.ruta_video).name if self.ruta_video else "CARGAR VIDEO",
            width=150,
            height=34,
            corner_radius=10,
            fg_color="#1f2937",
            command=self.seleccionar_video,
        )
        self.video_load_btn.place(relx=0.78, rely=0.08, anchor="center")

        self.video_stop_btn = ctk.CTkButton(
            self.cine_overlay,
            text="CANCELAR",
            width=160,
            height=42,
            corner_radius=12,
            fg_color="#1a1a1a",
            hover_color="#ef4444",
            text_color="#ef4444",
            command=self.detener_alarma_total,
        )
        self.video_stop_btn.place(relx=0.5, rely=0.91, anchor="center")

    def setup_progreso(self):
        self.card_rango = ctk.CTkFrame(self.frame_progreso, fg_color="#0c0c0c", corner_radius=20, border_width=1, border_color="#1d1d1d")
        self.card_rango.place(relx=0.5, rely=0.16, anchor="center", relwidth=0.88, relheight=0.27)

        self.lbl_emoji_rango = ctk.CTkLabel(self.card_rango, text="😴", font=("Inter", 44))
        self.lbl_emoji_rango.place(relx=0.5, rely=0.28, anchor="center")

        self.lbl_titulo_rango = ctk.CTkLabel(self.card_rango, text="—", font=("Inter", 22, "bold"), text_color="#ffffff")
        self.lbl_titulo_rango.place(relx=0.5, rely=0.57, anchor="center")

        self.lbl_sub_rango = ctk.CTkLabel(self.card_rango, text="Promedio semanal: — h", font=("Inter", 12), text_color="#555555")
        self.lbl_sub_rango.place(relx=0.5, rely=0.78, anchor="center")

        self.card_historial = ctk.CTkFrame(self.frame_progreso, fg_color="#0c0c0c", corner_radius=20, border_width=1, border_color="#1d1d1d")
        self.card_historial.place(relx=0.5, rely=0.65, anchor="center", relwidth=0.88, relheight=0.60)

        self.lbl_hist_titulo = ctk.CTkLabel(self.card_historial, text="Historial y estadísticas", font=("Inter", 14, "bold"), text_color="#777777")
        self.lbl_hist_titulo.place(relx=0.07, rely=0.05, anchor="w")

        self.grafica_frame = ctk.CTkFrame(self.card_historial, fg_color="#0c0c0c")
        self.grafica_frame.place(relx=0.5, rely=0.23, anchor="center", relwidth=0.92, relheight=0.28)

        self.scroll_hist = ctk.CTkScrollableFrame(
            self.card_historial,
            fg_color="transparent",
            scrollbar_button_color="#1d1d1d",
            scrollbar_button_hover_color="#2d2d2d",
        )
        self.scroll_hist.place(relx=0.5, rely=0.70, anchor="center", relwidth=0.92, relheight=0.52)

    def crear_grafica_sueno(self):
        for widget in self.grafica_frame.winfo_children():
            widget.destroy()

        canvas = tk.Canvas(self.grafica_frame, bg="#0c0c0c", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        self.grafica_frame.update_idletasks()
        w, h = self.grafica_frame.winfo_width(), self.grafica_frame.winfo_height()
        if w < 50:
            w, h = 360, 160

        hoy = datetime.now().date()
        dias = []

        for i in range(6, -1, -1):
            fecha = hoy - timedelta(days=i)
            sesiones = [s for s in self.historial if datetime.fromisoformat(s["fecha"]).date() == fecha]
            horas = sesiones[0]["horas"] if sesiones else 0
            dias.append({"dia": fecha.strftime("%a")[0], "horas": horas})

        meta_y = h - (8 / 9) * (h - 60) - 25
        canvas.create_line(20, meta_y, w - 20, meta_y, fill="#2563eb", dash=(4, 4), width=2)
        canvas.create_text(w - 35, meta_y - 10, text="8h", fill="#2563eb", font=("Inter", 9, "bold"))

        espacio = (w - 60) / 7
        x = 30

        for d in dias:
            horas = d["horas"]
            barra_h = (horas / 9) * (h - 70)
            y1, y2 = h - barra_h - 30, h - 30
            color = "#22c55e" if horas >= 8 else ("#f59e0b" if horas >= 5 else "#ef4444")

            canvas.create_rectangle(x, y1, x + 28, y2, fill=color, outline="")
            canvas.create_text(x + 14, y2 + 14, text=d["dia"], fill="#777777", font=("Inter", 10))
            canvas.create_text(x + 14, y1 - 10, text=f"{horas:.0f}", fill="#cccccc", font=("Inter", 9, "bold"))
            x += espacio

    def refrescar_progreso(self):
        prom = promedio_semana(self.historial)
        nombre, color, emoji = calcular_rango(prom) if prom > 0 else ("Sin datos", "#333333", "💤")

        self.lbl_emoji_rango.configure(text=emoji)
        self.lbl_titulo_rango.configure(text=nombre, text_color=color)
        self.lbl_sub_rango.configure(text=f"Promedio semanal: {prom:.1f} h" if prom > 0 else "Aún no hay sesiones esta semana")

        self.crear_grafica_sueno()

        for widget in self.scroll_hist.winfo_children():
            widget.destroy()

        if not self.historial:
            ctk.CTkLabel(
                self.scroll_hist,
                text="Todavía no hay sesiones registradas.",
                font=("Inter", 13),
                text_color="#444444",
            ).pack(pady=40)
            return

        for sesion in reversed(self.historial):
            horas = sesion["horas"]
            fecha_str = datetime.fromisoformat(sesion["fecha"]).strftime("%d %b %Y")
            _, color, emoji = calcular_rango(horas)

            fila = ctk.CTkFrame(self.scroll_hist, fg_color="#111111", corner_radius=12, border_width=1, border_color="#1d1d1d")
            fila.pack(fill="x", pady=4, padx=2)

            tk.Frame(fila, bg=color, width=4).pack(side="left", fill="y", padx=(0, 10))
            contenido = ctk.CTkFrame(fila, fg_color="transparent")
            contenido.pack(side="left", fill="both", expand=True, pady=10)

            fila_top = ctk.CTkFrame(contenido, fg_color="transparent")
            fila_top.pack(fill="x")

            ctk.CTkLabel(fila_top, text=f"{emoji}  {fecha_str}", font=("Inter", 13, "bold"), text_color="#dddddd").pack(side="left")
            ctk.CTkLabel(fila_top, text=f"{horas:.1f} h", font=("Inter", 13, "bold"), text_color=color).pack(side="right", padx=12)
            ctk.CTkLabel(contenido, text=f"{sesion.get('hora_inicio', '—')}  →  {sesion.get('hora_fin', '—')}", font=("Inter", 11), text_color="#444444").pack(anchor="w", pady=(2, 0))

    def registrar_sesion(self):
        if self.hora_inicio_alarma is None:
            return

        hora_fin = datetime.now()
        delta = hora_fin - self.hora_inicio_alarma
        horas = delta.total_seconds() / 3600

        if delta.total_seconds() < 3:
            self.hora_inicio_alarma = None
            return

        sesion = {
            "fecha": hora_fin.date().isoformat(),
            "horas": round(horas, 2),
            "hora_inicio": self.hora_inicio_alarma.strftime("%I:%M %p"),
            "hora_fin": hora_fin.strftime("%I:%M %p"),
        }

        self.historial.append(sesion)
        guardar_historial(self.historial)
        self.hora_inicio_alarma = None

    def toggle_alarma(self):
        self.activa = not self.activa
        if self.activa:
            self.hora_inicio_alarma = datetime.now()
            self.hora_alarma_programada = self._calcular_hora_alarma()
            self.btn_establecer.configure(text="CANCELAR ALARMA", fg_color="#ef4444", hover_color="#dc2626")
            self.ui_container.place_forget()
            self.frame_alarma.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.cine_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.cine_overlay.lift()
            self.update_idletasks()

            if self.video_toggle_btn:
                self.video_toggle_btn.configure(
                    text="VIDEO: ON" if self.video_habilitado else "VIDEO: OFF",
                    fg_color="#238636" if self.video_habilitado else "#ef4444",
                )
            if self.video_status_label:
                self.video_status_label.configure(text=f"Alarma programada para {self.hora_alarma_programada.strftime('%I:%M %p')}.")
            if self.video_habilitado and self.ruta_video:
                self.iniciar_reproduccion_video()
            elif self.video_status_label:
                self.video_status_label.configure(text="Sin video. Usa CARGAR VIDEO.")
        else:
            if self.sonando:
                self.detener_alarma_total()
            else:
                self.detener_alarma_total()
            self.hora_alarma_programada = None
            self.btn_establecer.configure(text="ESTABLECER ALARMA", fg_color="#2563eb", hover_color="#1d4ed8")

    def _calcular_hora_alarma(self):
        ahora = datetime.now()
        hora_24 = self.h % 12
        if self.p == "PM":
            hora_24 += 12
        alarma = ahora.replace(hour=hora_24, minute=self.m, second=0, microsecond=0)
        if alarma <= ahora:
            alarma += timedelta(days=1)
        print(f"[Deep Sleep] Alarma programada para: {alarma}")
        return alarma

    def detener_alarma_total(self):
        self.sonando = False
        self.activa = False
        self.detener_video()
        self.registrar_sesion()

        self.cine_overlay.place_forget()
        self.ui_container.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)
        self.tab_bar.pack(side="bottom", fill="x")
        self.hora_alarma_programada = None
        if self.video_stop_btn:
            self.video_stop_btn.configure(text="CANCELAR", fg_color="#1a1a1a", text_color="#ef4444")
        if self.video_load_btn:
            self.video_load_btn.configure(text=Path(self.ruta_video).name if self.ruta_video else "CARGAR VIDEO", fg_color="#1f2937")
        self.btn_establecer.configure(text="ESTABLECER ALARMA", fg_color="#2563eb", hover_color="#1d4ed8")

    def ajustar(self, t, v):
        if t == "H":
            self.h = (self.h + v - 1) % 12 + 1
        else:
            self.m = (self.m + v) % 60
        self.lbl_hora.configure(text=f"{self.h:02d}:{self.m:02d}")

    def toggle_am_pm(self, _):
        self.p = "PM" if self.p == "AM" else "AM"
        self.lbl_p.configure(text=self.p)

    def actualizar_recomendacion(self):
        ahora = datetime.now()
        s = [(ahora + timedelta(minutes=15 + c * 90)).strftime("%I:%M %p") for c in (4, 5, 6)]
        self.lbl_sug.configure(text=f"💤 Ciclos: {s[0]} • {s[1]} • {s[2]}")
        self.after(60000, self.actualizar_recomendacion)

    def verificar_alarma(self):
        if self.activa and not self.sonando and self.hora_alarma_programada:
            ahora = datetime.now()
            if ahora >= self.hora_alarma_programada:
                self.disparar_modo_cine()

        self.after(1000, self.verificar_alarma)

    def disparar_modo_cine(self):
        self.sonando = True
        self.ui_container.place_forget()
        self.tab_bar.pack_forget()
        self.cine_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.cine_overlay.lift()

        if self.video_status_label:
            self.video_status_label.configure(text="La alarma sonó. Reproduciendo video...")
        if self.video_stop_btn:
            self.video_stop_btn.configure(text="DETENER ALARMA", fg_color="#ef4444", text_color="#ffffff")

        if not self.ruta_video:
            self.ruta_video = self.obtener_video()

        if self.video_habilitado and self.ruta_video:
            if self.cap is None or not self.cap.isOpened():
                self.iniciar_reproduccion_video()
        elif self.video_status_label:
            self.video_status_label.configure(text="Video no disponible o desactivado.")

        threading.Thread(target=self.loop_sonido, daemon=True).start()

    def loop_sonido(self):
        while self.sonando:
            winsound.Beep(1000, 500)
            time.sleep(0.5)


if __name__ == "__main__":
    app = DeepSleep()
    app.mainloop()