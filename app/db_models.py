# La primera línea del archivo debe ser esta
from __future__ import annotations

import reflex as rx

from sqlmodel import Field, Relationship
from typing import Optional, List
from sqlalchemy import Column, String, DateTime
from datetime import date, datetime, time
from sqlalchemy.orm import Mapped, mapped_column, relationship

class movlista(rx.Model, table=True):
    """Tabla de movimientos de lista"""
    Modulo: str = Field(primary_key=True)
    Mov: str = Field(primary_key=True)
    Clase: str

class usuario(rx.Model, table=True):
    """Tabla de usuarios"""
    Usuario: str = Field(primary_key=True)
    Nombre: str
    GrupoTrabajo: str
    Departamento: str
    Contrasena: str
    Tecnico: str = Field(sa_column=Column("AgenteOmision", String))

class contacto(rx.Model, table=True):
    """Tabla de contactos"""
    Contacto: int = Field(primary_key=True)
    Nombre: str
    ApellidoPaterno: str
    ApellidoMaterno: str
    #RazonSocial: str = (Field(Nombre)+ " "+ ApellidoPaterno+ " "+ ApellidoMaterno)
    RFC: str
    CodigoPostal: str
    Email: str

class mantto(rx.Model, table=True):
    """Tabla ordenes de servicio"""
    ID: int = Field(primary_key=True)
    Sucursal: int
    Folio: str
    Mov: str = Field(foreign_key="movlista.Mov")
    FechaEmision: datetime
    Estatus: str
    Referencia: str
    WFEstado: str
    MantenimientoTipo: str
    Servicio: str
    Concepto: str
    Asesor: str = Field(sa_column=Column("Operador", String))
    Tecnico: str = Field(sa_column=Column("AgenteE", String))
    Bahia: str

class manttoservicio(rx.Model, table=True):
    """Tabla adicional con datos del servicio"""
    ID: int = Field(primary_key=True)
    Contacto: str = Field(foreign_key="contacto.Contacto")
    SubCliente: str = Field(foreign_key="contacto.Contacto")
    VIN: str = Field(sa_column=Column("Serie", String))
    Articulo: str
    RecepUnidad: str
    AnioModeloVIN: str = Field(sa_column=Column("Ano", String))
    Marca: str
    Modelo: str
    Tipo: str
    Capacidad: str
    NoMotor: str
    Placas: str
    KM: str
    Observaciones: str
    FechaRecepcion: date = Field(sa_column=Column("FechaVenta", DateTime))
    FechaEntrega: datetime = Field(sa_column=Column("FechaSalida", DateTime))
    FechaRecibo: datetime
    FechaCotizacion: datetime
    FechaAutorizacion: datetime
    FechaProxServicio: datetime
    FechaInicioGarantia: datetime
    FechaFinGarantia: datetime
    FechaPromesa: datetime
    FechaActualizada: datetime
    FechaRecepPed: datetime
    Color: str
    NivelGasolina: str
    NivelAceite: str
    NivelUrea: str
    NivelThermo: str
    Licencia: str
    Operario: str
    Carroceria: str
    TelefonoOperador: str
    HoraActualizada: str
    HoraPromesa: str
    HoraRecibo: str
    HoraCierre: str
    ClienteCredito: int
    KMMesUnidad: int
    Interno: int
    NoEconomico: str
    HrsExtrasCot: int
    HoraAutorizacion: str
    PreviaCita: int
    Almacen: str
    ContactoEntrega: int
    ClaveCtoEntrega: str
    HoraCotizacion: str
    HrsTotalesRep: str
    NoOrdenCompra: str
    ServRelacionado: str
    NoSolicitud: str
    FolioFleet: str
    HoraRecepPed: str
    HrMotor: str
    TipoCombustible: str
    Bahia: str
    FechaEnvioCorreo: datetime
    Cita: int
    Proactiva: int
    HrsUnidadMed: str
    TiempoEntrMaxP1: int
    TiempoEntrMaxP2: int

    Contacto_principal: Optional[contacto] = Relationship(
        sa_relationship_kwargs={
            "foreign_keys": "[manttoservicio.Contacto]",
            "primaryjoin": "manttoservicio.Contacto==contacto.Contacto"
        }
    )
    Contacto_secundario: Optional[contacto] = Relationship(
        sa_relationship_kwargs={
            "foreign_keys": "[manttoservicio.SubCliente]",
            "primaryjoin": "manttoservicio.SubCliente==contacto.Contacto"
        }
    )

class manttorazonparo(rx.Model, table=True):
    """Nueva tabla de catalogo de razones de paro, tendran un ID, una descripcion de la razon de paro y una columna activo que indicara tipo boleano para indicar el estarus activo"""
    Id: int = Field(primary_key=True)
    Razon_Paro: str
    Activa: bool = Field(default=False)


class manttoregistrotiempo(rx.Model, table=True):
    """Nueva tabla para almacenar los registros de tiempo de las órdenes."""
    ID: int = Field(primary_key=True)
    IdOrdenTrabajo: int = Field(foreign_key="mantto.ID") # Clave foránea que relaciona este registro con una orden de la tabla `mantto`
    IdRazonParo: int = Field(foreign_key="manttorazonparo.Id") # Clave foranea de razon de paro de la tabla `manttorazonparo`
    DuracionSegundos: int # Tiempo en segundos para este registro específico (de un Play a un Stop)
    CreatedAt: datetime = Field(default_factory=datetime.utcnow) # Fecha y hora de creacion del registro (automatico)

    