from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Categoria:
    id: Optional[int] = None
    name: str = ""
    color: Optional[str] = None
    tasks_count: Optional[int] = None

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Categoria":
        if not data:
            return cls()
        return cls(
            id=data.get("id"),
            name=data.get("name") or "",
            color=data.get("color"),
            tasks_count=data.get("tasks_count"),
        )


@dataclass
class Tarea:
    id: Optional[int] = None
    title: str = ""
    notes: Optional[str] = None
    status: str = ""
    estimated_cycles: int = 0
    completed_cycles: int = 0
    category: Optional[Categoria] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Tarea":
        if not data:
            return cls()
        categoria = data.get("category")
        if isinstance(categoria, dict):
            categoria = Categoria.from_dict(categoria)
        elif not isinstance(categoria, Categoria):
            categoria = None
        return cls(
            id=data.get("id"),
            title=data.get("title") or "",
            notes=data.get("notes"),
            status=data.get("status") or "",
            estimated_cycles=data.get("estimated_cycles") or 0,
            completed_cycles=data.get("completed_cycles") or 0,
            category=categoria,
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )


@dataclass
class TareaResumen:
    id: Optional[int] = None
    title: str = ""

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "TareaResumen":
        if not data:
            return cls()
        return cls(
            id=data.get("id"),
            title=data.get("title") or "",
        )


@dataclass
class Resumen:
    sesiones_completadas_hoy: int = 0
    minutos_enfoque_semana: int = 0
    tareas_por_estado: Dict[str, int] = field(
        default_factory=lambda: {
            "pendiente": 0,
            "en_progreso": 0,
            "hecha": 0,
        }
    )
    minutos_ultimos_7_dias: List[Dict[str, Any]] = field(default_factory=list)
    minutos_por_categoria: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Resumen":
        if not data:
            return cls()
        estados = data.get("tareas_por_estado")
        tareas_por_estado = {
            "pendiente": 0,
            "en_progreso": 0,
            "hecha": 0,
        }
        if isinstance(estados, dict):
            for clave in tareas_por_estado:
                tareas_por_estado[clave] = int(estados.get(clave) or 0)
        dias = data.get("minutos_ultimos_7_dias")
        minutos_ultimos_7_dias = [
            {
                "fecha": str(item.get("fecha") or ""),
                "minutos": int(item.get("minutos") or 0),
            }
            for item in dias
            if isinstance(item, dict)
        ] if isinstance(dias, list) else []
        categorias = data.get("minutos_por_categoria")
        minutos_por_categoria = [
            {
                "nombre": str(item.get("nombre") or ""),
                "color": item.get("color"),
                "minutos": int(item.get("minutos") or 0),
            }
            for item in categorias
            if isinstance(item, dict)
        ] if isinstance(categorias, list) else []
        return cls(
            sesiones_completadas_hoy=int(data.get("sesiones_completadas_hoy") or 0),
            minutos_enfoque_semana=int(data.get("minutos_enfoque_semana") or 0),
            tareas_por_estado=tareas_por_estado,
            minutos_ultimos_7_dias=minutos_ultimos_7_dias,
            minutos_por_categoria=minutos_por_categoria,
        )


@dataclass
class SesionEnfoque:
    id: Optional[int] = None
    minutes: int = 0
    completed: bool = False
    started_at: Optional[str] = None
    task: Optional[TareaResumen] = None

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "SesionEnfoque":
        if not data:
            return cls()
        tarea = data.get("task")
        if isinstance(tarea, dict):
            tarea = TareaResumen.from_dict(tarea)
        elif not isinstance(tarea, TareaResumen):
            tarea = None
        return cls(
            id=data.get("id"),
            minutes=data.get("minutes") or 0,
            completed=bool(data.get("completed", False)),
            started_at=data.get("started_at"),
            task=tarea,
        )


@dataclass
class Departamento:
    id: Optional[int] = None
    name: str = ""
    description: Optional[str] = None
    population: Optional[int] = None
    surface: Optional[float] = None
    phone_prefix: Optional[str] = None
    capital_city_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Departamento":
        if not data:
            return cls()
        return cls(
            id=data.get("id"),
            name=data.get("name") or "",
            description=data.get("description"),
            population=data.get("population"),
            surface=data.get("surface"),
            phone_prefix=data.get("phone_prefix"),
            capital_city_id=data.get("capital_city_id"),
        )


@dataclass
class Ciudad:
    id: Optional[int] = None
    name: str = ""
    description: Optional[str] = None
    population: Optional[int] = None
    surface: Optional[float] = None
    postal_code: Optional[str] = None
    department_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Ciudad":
        if not data:
            return cls()
        return cls(
            id=data.get("id"),
            name=data.get("name") or "",
            description=data.get("description"),
            population=data.get("population"),
            surface=data.get("surface"),
            postal_code=data.get("postal_code"),
            department_id=data.get("department_id"),
        )


@dataclass
class Usuario:
    id: Optional[int] = None
    name: str = ""
    email: str = ""
    role: Optional[str] = None
    plan: Optional[str] = None
    created_at: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Usuario":
        if not data:
            return cls()
        return cls(
            id=data.get("id"),
            name=data.get("name") or "",
            email=data.get("email") or "",
            role=data.get("role"),
            plan=data.get("plan"),
            created_at=data.get("created_at"),
        )
