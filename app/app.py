# La primera línea del archivo debe ser esta
from __future__ import annotations
from dataclasses import dataclass

import reflex as rx
import time
from sqlmodel import Session, select
from typing import Optional, List, Any, Tuple, Dict
from datetime import datetime, timedelta
from app.database import engine
from app.db_models import movlista, usuario, contacto, mantto, manttoservicio, manttoregistrotiempo, manttorazonparo
from sqlalchemy.orm import aliased
from sqlalchemy import func

@dataclass
class OrdenConEstado:
    mantto_obj: mantto
    contacto_contacto: str
    contacto_nombre: str
    subcliente_contacto: Optional[str]
    subcliente_nombre: Optional[str]
    manttoservicio_obj: manttoservicio

# --- 2. SUB-ESTADO PARA CADA ORDEN ---
# --- VERSIÓN DE DIAGNÓSTICO PARA ORDENSTATE ---
# class OrdenState(rx.State):
#     """Un sub-estado temporal que NO hereda de AppState."""
#     orden: Optional[mantto] = None

# --- FUNCIONES DE AYUDA ---
def crear_tablas_nuevas():
    manttorazonparo.metadata.create_all(engine)
    manttoregistrotiempo.metadata.create_all(engine)
    agregar_razones_de_paro()

def agregar_razones_de_paro():
    razones_paro: List[str] = [
        manttorazonparo(Razon_Paro="FALTA DE PARTES"),
        manttorazonparo(Razon_Paro="AUTORIZACION CLIENTE"),
        manttorazonparo(Razon_Paro="DIAGNÓSTICO COMPLICADO (CASO IKNOW)"),
        manttorazonparo(Razon_Paro="USO DE TOT"),
        manttorazonparo(Razon_Paro="CLIENTE TARDA SURTIR PARTES O ELEMENTOS DE UNIDAD (DIESEL, OPERADOR)"),
        manttorazonparo(Razon_Paro="ASISTENCIA TECNICA NAVISTAR/FABRICANTE"),
        manttorazonparo(Razon_Paro="FALTA DE TRABAJO"),
        manttorazonparo(Razon_Paro="FALTA DE HERRAMIENTA"),
        manttorazonparo(Razon_Paro="FALTA DE CAPACITACION"),
        manttorazonparo(Razon_Paro="TRABAJO EN EQUIPO ALIADO"),
        manttorazonparo(Razon_Paro="FALTA DE CREDITO"),
        manttorazonparo(Razon_Paro="CAPACITACION FABRICANTE"),
        manttorazonparo(Razon_Paro="JUNTAS/REUNIONES PERSONAL TECNICO"),
        manttorazonparo(Razon_Paro="TECNICO ATENDIENDO RESCATE/SITIO EN CAMPO"),
        manttorazonparo(Razon_Paro="CAPACITACION INTERNA DISTRIBUIDOR"),
        manttorazonparo(Razon_Paro="CAIDA RED ELECTRICA"),
        manttorazonparo(Razon_Paro="CAIDA SISTEMA FABRICANTE"),
    ]
    with Session(engine) as session:
        session.add_all(razones_paro)
        session.commit()

        for razon in razones_paro:
            session.refresh(razon)

# --- 1. ESTADO CENTRAL DE LA APLICACIÓN ---
class AppState(rx.State):
    """El estado principal de la app."""
    user_login: str = ""
    password_login: str = ""
    error_login: str = ""
    tecnico_actual: Optional[usuario] = None
    
    # Tuplas de ordenes de servicio con datos de (mantto, contacto.Contacto, contacto.Nombre, manttoservicio)
    ordenes_con_estado: List[OrdenConEstado] = []
    
    # mensajes toast para avisos de acciones en la app
    toast_msg: str = ""
    toast_status: str = "success"

    # Diccionarios para manejar los tiempos y estados de cronómetro por ID de orden
    tiempo_inicio: Dict[int, datetime] = {}  # Guarda el tiempo de inicio por orden
    tiempo_transcurrido: Dict[int, int] = {}  # Tiempo acumulado por orden (segundos)
    tiempo_formateado: Dict[int, str] = {}  # Tiempo formateado por orden (HH:MM:SS)
    tiempo_acumulado: Dict[int, str] = {} # tiempo acumulado formateado por orden
    cronometro_activo: Dict[int, bool] = {}  # Estado del cronómetro por orden

    # orden activa Global
    orden_activa_global: Optional[int] = None
    
    # Control para modal de razones de paro
    razones_paro: List[manttorazonparo] = [] # Tuplas de razones de paro
    orden_paro_activa: Optional[int] = None  # ID de la orden para la que se está seleccionando razón de paro
    mostrar_modal_razones: bool = False  # Controla si se muestra el modal
    
    @rx.var
    def esta_logueado(self) -> bool:
        return self.tecnico_actual is not None

    def intentar_login(self):
        with Session(engine) as session:
            tecnico = session.get(usuario, self.user_login)
            if tecnico and tecnico.Contrasena == self.password_login:
                self.tecnico_actual = tecnico
                self.error_login = ""
                self.cargar_ordenes_y_tiempos()
                self.get_razones_paro()
            else:
                self.error_login = "Usuario o contraseña incorrectos."
                self.tecnico_actual = None

    def logout(self):
        self.tecnico_actual = None
        self.user_login = ""
        self.password_login = ""
        self.ordenes_con_estado = []
        self.tiempo_acumulado = {}
        self.cronometro_activo = {}

    def handle_key_press(self, key: str):
        """ Maneja el evento de tecla presionada para identificar el enter en la contraseña """
        if key == "Enter":
            return self.intentar_login()

    def cargar_ordenes_y_tiempos(self):
        if not self.tecnico_actual:
            return
        with Session(engine) as session:
            # Crea alias para la tabla contacto
            contacto_secundario = aliased(contacto)
            stmt = (
                select(mantto,
                    contacto.Contacto,
                    contacto.Nombre.label("ContactoNombre"),
                    contacto_secundario.Contacto.label("SubClienteContacto"),
                    contacto_secundario.Nombre.label("SubClienteNombre"),
                    manttoservicio,
                )
                .join(movlista, mantto.Mov == movlista.Mov)
                .join(manttoservicio, mantto.ID == manttoservicio.ID)
                .join(contacto, manttoservicio.Contacto == contacto.Contacto)
                .join(contacto_secundario, manttoservicio.SubCliente == contacto_secundario.Contacto, isouter=True)
                .where(
                    mantto.Tecnico == self.tecnico_actual.Tecnico,
                    mantto.Estatus == "PENDIENTE",
                    movlista.Clase == "MANTTO.OSI",
                    movlista.Modulo == "MANTTO"
                )
            )
            ordenes_db = session.exec(stmt).all()
            
            self.ordenes_con_estado = [
                OrdenConEstado(
                    mantto_obj=orden[0], # mantto
                    contacto_contacto=str(orden[1]), # Contacto.Contacto convertir a str
                    contacto_nombre=str(orden[2]),
                    subcliente_contacto=str(orden[3]) if orden[3] is not None else None, # subcliente contacto
                    subcliente_nombre=str(orden[4]) if orden[4] is not None else None, # subcliente nombre
                    manttoservicio_obj=orden[5] # manttoservicio
                )
                for orden in ordenes_db
            ]
            
            # Cargar tiempos acumulados desde la Base de Datos
            for orden in self.ordenes_con_estado:
                total = session.exec(
                    select(func.sum(manttoregistrotiempo.DuracionSegundos))
                    .where(manttoregistrotiempo.IdOrdenTrabajo == orden.mantto_obj.ID)
                ).one()
                self.tiempo_acumulado[orden.mantto_obj.ID] = self.formatear_tiempo(total)

    def toggle_cronometro(self, id_orden: int):
        if self.orden_activa_global is not None and self.orden_activa_global != id_orden:
            # Mostrar mensaje de que ya hay una orden activa
            self.toast_msg = f"Ya hay una orden activa (#{self.orden_activa_global}). Debe detenerla primero"
            self.toast_status = "warnings",
            return

        activo = self.cronometro_activo.get(id_orden, False)
        if activo:
            # al parar, abrir modal para seleccionar razón de paro
            self.cronometro_activo[id_orden] = False
            self.orden_activa_global = None
            self.orden_paro_activa = id_orden # Establecemos la orden activa para el paro
            self.mostrar_modal_razones = True  # Mostrar el modal
            self.toast_msg = f"Paro cronémetro para orden{id_orden}. Seleccione razón de paro."
            self.toast_status = "error"
        else:
            # al iniciar, guardamos el tiempo de inicio
            self.cronometro_activo[id_orden] = True
            self.orden_activa_global = id_orden
            self.tiempo_inicio[id_orden] = datetime.now()
            self.tiempo_transcurrido[id_orden] = 0
            self.tiempo_formateado[id_orden] = "00:00:00"
            self.orden_paro_activa = None # Limpiamos la orden activa para el paro
            self.mostrar_modal_razones = False
            self.toast_msg = f"Inicio cronómetro para orden {id_orden}"
            self.toast_status = "success"
            # Iniciamos la actualización del tiempo
            # return self.actualizar_tiempo_orden(id_orden)

    def get_razones_paro(self):
        """Carga las razones de paro activas desde la base de datos"""
        if not self.tecnico_actual:
            return
        with Session(engine) as session:
            stmt = (select(manttorazonparo)
                    .where(manttorazonparo.Activa == True)
            )
            self.razones_paro = session.exec(stmt).all()
            
    def seleccionar_razon_paro(self, id_razon: int):
        """Guarda la razón de paro seleccionada y el registro de tiempo."""
        if self.orden_paro_activa is not None:
            with Session(engine) as session:
                segundos = self.tiempo_transcurrido.get(self.orden_paro_activa, 0)
                nuevo_registro = manttoregistrotiempo(
                    IdOrdenTrabajo=self.orden_paro_activa,
                    IdRazonParo=id_razon,
                    DuracionSegundos=segundos
                )
                session.add(nuevo_registro)
                session.commit()

                # Recalcular el acumulado
                total = session.exec(
                    select(func.sum(manttoregistrotiempo.DuracionSegundos))
                    .where(manttoregistrotiempo.IdOrdenTrabajo == self.orden_paro_activa)
                ).one()
                self.tiempo_acumulado[self.orden_paro_activa] = self.formatear_tiempo(total)
            
            # Obtener texto para razon de paro
            razon_txt = next((r.Razon_Paro for r in self.razones_paro if r.Id == id_razon), "Desconocida")
            self.toast_msg = f"Razón de paro seleccionada: {razon_txt} para orden {self.orden_paro_activa}"
            self.toast_status = "success"
            # limpiamos el estado del cronómetro para esta orden
            self.tiempo_transcurrido.pop(self.orden_paro_activa, None)
            self.tiempo_inicio.pop(self.orden_paro_activa, None)
            self.cronometro_activo.pop(self.orden_paro_activa, None)
            
        self.mostrar_modal_razones = False  # Cerramos el modal
        self.orden_paro_activa = None

    def cancelar_seleccion_paro(self):
        """Cancela la selección de razón de paro y reanuda el cronómetro."""
        if self.orden_paro_activa is not None:
            # Reanudar el cronómetro para la orden activa
            self.cronometro_activo[self.orden_paro_activa] = True
            self.orden_activa_global = self.orden_paro_activa
            # Recalculamos el tiempo de inicio para que el cronómetro continúe desde donde se dejó
            tiempo_transcurrido = self.tiempo_transcurrido.get(self.orden_paro_activa, 0)
            self.tiempo_inicio[self.orden_paro_activa] = datetime.now() - timedelta(seconds=tiempo_transcurrido)
            self.mostrar_modal_razones = False
            # Reiniciamos la actualización del tiempo
            return self.tick(self.orden_paro_activa)
        
        self.mostrar_modal_razones = False
        self.orden_paro_activa = None 
        self.toast_msg = "Selección de razón de paro cancelada."
        self.toast_status = "error"
    
    def tick(self, id_orden: int):
        if self.cronometro_activo.get(id_orden, False):
            self.tiempo_transcurrido[id_orden] += 1
            segundos = self.tiempo_transcurrido[id_orden]
            self.tiempo_formateado[id_orden] = self.formatear_tiempo(segundos)

    def formatear_tiempo(self, segundos: int | None) -> str:
        if not segundos:
            segundos = 0
        segundos = int(segundos)
        horas = segundos // 3600
        minutos = (segundos % 3600) // 60
        segs = segundos % 60
        return f"{horas:02d}:{minutos:02d}:{segs:02d}"
    
# --- 3. INTERFAZ DE USUARIO ---
# --- VERSIÓN DE DIAGNÓSTICO PARA RENDER_ORDEN_ITEM ---

CAMSOL_COLORS = {
    "dark_blue": "#003366",
    "medium_blue": "#0066a6",
    "orange": "#f47b20",
    "light_gray": "#f5f5f5",
    "medium_gray": "#e0e0e0",
    "white": "#ffffff",
    "text_dark": "#22292f",
    "success": "#4caf50",
    "warning": "#ff9800",
    "error": "#f44336",
    "background": "#272623"
}
    
def render_orden_item(orden_con_estado: OrdenConEstado) -> rx.Component:
    """Renderiza el item sin la lógica del cronómetro."""
    mantto_obj = orden_con_estado.mantto_obj
    contacto_nombre = orden_con_estado.contacto_nombre
    contacto_secundario_contacto = orden_con_estado.subcliente_contacto
    contacto_secundario_nombre = orden_con_estado.subcliente_nombre
    manttoservicio_obj = orden_con_estado.manttoservicio_obj

    # Paleta de colores profesional y moderna
    bg_main = "#f7f8fa"  # fondo principal
    bg_card = "#ffffff"  # fondo de tarjeta
    text_main = "#22292f"  # texto principal
    accent = "#009688"  # acento (teal)
    border = "#e0e3e7"  # borde suave

    # Obtener el tiempo transcurrido formateado
    tiempo_formateado = AppState.tiempo_formateado.get(mantto_obj.ID, "00:00:00")

    #Obtener los tiempos acumulados
    acumulado_formateado = AppState.tiempo_acumulado

    return rx.accordion.item(
        value=str(mantto_obj.ID),
        # style={
        #     "background": CAMSOL_COLORS["light_gray"],
        #     "borderRadius": "8px",
        #     "boxShadow": "0 2px 5px rgba(0,0,0,0.1)",
        #     "border": f"1px solid {CAMSOL_COLORS['medium_gray']}",
        #     "marginBottom": "0.5em",
        # },
        header=rx.accordion.header(
            rx.vstack(
                rx.hstack(
                    rx.icon("wrench", color=CAMSOL_COLORS["orange"], size=16),
                    rx.text(mantto_obj.Folio, color=CAMSOL_COLORS["dark_blue"], font_weight="bold", font_size="1em"),
                    spacing="2",
                ),
                rx.hstack(
                    rx.icon("calendar", color=CAMSOL_COLORS["orange"], size=16),
                    rx.text(manttoservicio_obj.FechaRecepcion, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    spacing="2",
                ),
                rx.hstack(
                    rx.icon("user", color=CAMSOL_COLORS["orange"], size=16), # "contact"
                    rx.cond(
                        contacto_secundario_contacto,
                        rx.text(f'{contacto_nombre[:5]} / {contacto_secundario_nombre}', color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                        rx.text(contacto_nombre, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    ),
                    spacing="2",
                ),
                rx.flex(
                    rx.icon("truck", color=CAMSOL_COLORS["orange"], size=16),
                    rx.text(manttoservicio_obj.VIN, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    rx.cond(
                        manttoservicio_obj.NoEconomico,
                        rx.text(f'Eco: {manttoservicio_obj.NoEconomico}', color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                        rx.text("", font_size="0.9em")
                    ),
                    rx.text(manttoservicio_obj.Tipo, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    rx.text(manttoservicio_obj.AnioModeloVIN, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    rx.text(manttoservicio_obj.Modelo, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    spacing="2",
                ),
                rx.hstack(
                    rx.icon("map-pin", color=CAMSOL_COLORS["orange"], size=16), # "square-parking"
                    rx.text(mantto_obj.Bahia, color=CAMSOL_COLORS["text_dark"], font_size="0.9em"),
                    spacing="2",
                ),
                rx.hstack(
                    rx.icon("circle-dot", color=CAMSOL_COLORS["orange"], size=16), # "circle-gauge"
                    rx.text(mantto_obj.WFEstado, color=CAMSOL_COLORS["dark_blue"], font_size="0.9em"),
                    spacing="2",
                ),
                spacing="2",
                width="100%",
                align_items="left",
            ),
            border="none",
            background=CAMSOL_COLORS["white"],
            style={"borderRadius": "8px"}
        ),
        content=rx.accordion.content(
            rx.vstack(
                rx.text(mantto_obj.Concepto, color=CAMSOL_COLORS["text_dark"], font_size="0.9em", margin_bottom="0.5em"),
                rx.hstack(
                    rx.vstack(
                        rx.text("Tipo:", color=CAMSOL_COLORS["dark_blue"], 
                               font_weight="bold", font_size="0.8em"),
                        rx.text(getattr(manttoservicio_obj, "Tipo", ""), 
                               color=CAMSOL_COLORS["text_dark"], font_size="0.8em"),
                        align_items="left",
                    ),
                    rx.vstack(
                        rx.text("Fecha Entrega:", color=CAMSOL_COLORS["dark_blue"], 
                               font_weight="bold", font_size="0.8em"),
                        rx.text(getattr(manttoservicio_obj, "FechaEntrega", ""), 
                               color=CAMSOL_COLORS["text_dark"], font_size="0.8em"),
                        align_items="left",
                    ),
                    rx.vstack(
                        rx.text("Modelo:", color=CAMSOL_COLORS["dark_blue"], 
                               font_weight="bold", font_size="0.8em"),
                        rx.text(getattr(manttoservicio_obj, "Modelo", ""), 
                               color=CAMSOL_COLORS["text_dark"], font_size="0.8em"),
                        align_items="left",
                    ),
                    spacing="4",
                    width="100%",
                ),
                rx.divider(color=CAMSOL_COLORS["medium_gray"]),
                rx.button(
                    rx.cond(
                        AppState.cronometro_activo.get(mantto_obj.ID, False),
                        rx.hstack(
                            rx.icon("square", size=16),
                            rx.text("Parar")
                        ),
                        rx.hstack(
                            rx.icon("play", size=16),
                            rx.text("Iniciar")
                        )
                    ),
                    color_scheme=rx.cond(
                        AppState.cronometro_activo.get(mantto_obj.ID, False),
                        "orange",
                        "blue"
                    ),
                    variant=rx.cond(
                        AppState.cronometro_activo.get(mantto_obj.ID, False),
                        "solid",
                        "solid"
                    ),
                    size="2",
                    on_click=AppState.toggle_cronometro(mantto_obj.ID),
                    width="100%",
                ),
                rx.hstack(
                    rx.vstack(
                        # rx.icon("clock", color=CAMSOL_COLORS["orange"], size=16),
                        rx.text("Tiempo actual:", color=CAMSOL_COLORS["dark_blue"], font_weigth="bold", font_size="0.8em"),
                        rx.cond(
                            AppState.cronometro_activo.get(mantto_obj.ID, False),
                            rx.text(tiempo_formateado, font_weight="bold", color=CAMSOL_COLORS["success"]),
                            rx.text(tiempo_formateado, color=CAMSOL_COLORS["text_dark"]),
                        ),
                        align_items="left",
                    ),
                    rx.spacer(),
                    rx.vstack(
                        rx.text("Tiempo Total:", color=CAMSOL_COLORS["dark_blue"], font_weigth="bold", font_size="0.8em"),
                        rx.text(acumulado_formateado.get(mantto_obj.ID, "00:00:00"), font_weight="bold", color=CAMSOL_COLORS["medium_blue"]),
                        lign_items="left",
                    ),
                    spacing="4",
                    width="100%",
                ),
                spacing="3",
                align="start",
                background=CAMSOL_COLORS["white"],
                padding="1em",
                style={"borderRadius": "0 0 8px 8px"}
            ),
            rx.moment(
                "now",
                interval=1000,
                on_change=lambda _: AppState.tick(mantto_obj.ID),
                format="HH:mm:ss",
            ),
            border="none",
        ),

    )

def modal_razones_paro() -> rx.Component:
    return rx.cond(
        AppState.mostrar_modal_razones,
        rx.box(
            # Fondo oscuro semitransparente
            rx.box(
                style={
                    "position": "fixed",
                    "top": 0,
                    "left": 0,
                    "width": "100%",
                    "height": "100%",
                    "background": "rgba(0, 0, 0, 0.8)",
                    "z_index": 1000,
                },
                on_click=AppState.cancelar_seleccion_paro
            ),
            # Contenido del modal
            rx.box(
                rx.vstack(
                    rx.heading("Seleccione la razón de paro", size="4"),
                    rx.divider(),
                    rx.vstack(
                        rx.foreach(
                            AppState.razones_paro,
                            lambda razon: rx.button(
                                razon.Razon_Paro,
                                on_click=lambda: AppState.seleccionar_razon_paro(razon.Id),
                                width="100%",
                                variant="ghost",
                                size="2",
                                margin_y="0.5em"
                            )
                        ),
                        spacing="2",
                        width="100%",
                        max_height="50vh",
                        overflow_y="auto"
                    ),
                    rx.button(
                        "Cancelar",
                        on_click=AppState.cancelar_seleccion_paro,
                        margin_top="1em"
                    ),
                    padding="1.5em",
                    background="white",
                    border_radius="8px",
                    box_shadow="lg",
                    min_width="400px",
                    max_width="80%",
                    max_height="80%",
                ),
                style={
                    "position": "fixed",
                    "top": "50%",
                    "left": "50%",
                    "transform": "translate(-50%, -50%)",
                    "z_index": 1001,
                }
            )
        )
    )

def dashboard_view() -> rx.Component:
    return rx.container(
        rx.vstack(
            rx.hstack(
                # rx.heading(f"Bienvenido, {AppState.tecnico_actual.Nombre}. Usuario: {AppState.tecnico_actual.Usuario}. Tecnico: {AppState.tecnico_actual.Tecnico}", size="5"),
                rx.heading(f"Bienvenido, {AppState.tecnico_actual.Nombre}", size="5"),
                rx.spacer(),
                rx.button("Salir", on_click=AppState.logout, color_scheme="crimson"), # 'amber', 'blue', 'bronze', 'brown', 'crimson', 'cyan', 'gold', 'grass', 'gray', 'green', 'indigo', 'iris', 'jade', 'lime', 'mint', 'orange', 'pink', 'plum', 'purple', 'red', 'ruby', 'sky', 'teal', 'tomato', 'violet', 'yellow'
                width="100%", padding_bottom="1em"
            ),
            rx.cond(
                AppState.ordenes_con_estado,
                rx.accordion.root(
                    rx.foreach(
                        AppState.ordenes_con_estado,
                        lambda orden: render_orden_item(orden)
                    ),
                    # type="single", # Solo un acordeon abierto a la vez
                    collapsible=True, # Permite colapsar el acordeon
                    width="100%",
                    style={
                        "background": {CAMSOL_COLORS["background"]},
                    },
                    border="none"
                ),
                rx.center(rx.text("No tienes órdenes de trabajo asignadas."))
            ),
            modal_razones_paro(),
            width="100%",
            padding="1em",
            border="none",
        ),
        border="none"
    )

def login_view() -> rx.Component:
    return rx.center(
        rx.card(rx.vstack(
                rx.image(src="/Logo_Camsol.png", alt="Logo CAMSOL", width="10em"),
                rx.heading("Tiempo Efectivo", size="7", color=CAMSOL_COLORS["dark_blue"]),
                rx.text("Inicia sesión para continuar", color=CAMSOL_COLORS["text_dark"]),
                rx.input(
                    rx.input.slot(rx.icon("user")),
                    placeholder="Usuario",
                    on_blur=AppState.set_user_login,
                    size="3"
                ),
                rx.input(
                    rx.input.slot(rx.icon("lock-keyhole")),
                    placeholder="Contraseña",
                    type="password",
                    on_blur=AppState.set_password_login,
                    on_key_down=AppState.handle_key_press,
                    size="3"
                ),
                rx.button(
                    "Entrar",
                    on_click=AppState.intentar_login,
                    size="3",
                    class_name="btn-primary",
                    width="100%"
                ),
                rx.cond(
                    AppState.error_login,
                    rx.text(AppState.error_login, color=CAMSOL_COLORS["error"], margin_top="0.5em")),
                spacing="4",
                align="stretch"
            ),
            size="4",
            variant="classic",
            style={"minWidth": "350px"}
        ),
        height="100vh",
        background=CAMSOL_COLORS["light_gray"]
    )

def index() -> rx.Component:
    return rx.cond(
        AppState.esta_logueado,
        dashboard_view(),
        login_view()
    )

# --- INICIALIZACIÓN DE LA APP ---
app = rx.App(
    stylesheets=[
        "/styles.css"
    ]
)
app.add_page(index)
# Descomenta la siguiente línea la primera vez para crear la tabla
# crear_tablas_nuevas()

