import math
from typing import List, Sequence, Tuple

import flet as ft
import flet_charts as fch

import config

ANCHO_GRAFICO = 334
ALTO_GRAFICO = 190


def sin_datos() -> ft.Control:
    return ft.Container(
        height=140,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            "Sin datos para mostrar",
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
    )


def _texto_eje(valor: str) -> ft.Text:
    return ft.Text(
        valor,
        size=9,
        color=ft.Colors.ON_SURFACE_VARIANT,
        no_wrap=True,
    )


def max_y_con_margen(valor_maximo: int) -> int:
    base = max(1, int(valor_maximo))
    maximo = max(base + 1, int(math.ceil(base * 1.1)))
    if maximo % 2 != 0:
        maximo += 1
    return maximo


def _eje_y(maximo: int) -> fch.ChartAxis:
    mitad = maximo // 2
    valores = [0, mitad, maximo]
    return fch.ChartAxis(
        labels=[
            fch.ChartAxisLabel(value=valor, label=_texto_eje(str(valor)))
            for valor in valores
        ],
        label_size=36,
        show_min=True,
        show_max=True,
        label_spacing=maximo / 2,
    )


def _lineas_horizontales(maximo: int) -> fch.ChartGridLines:
    return fch.ChartGridLines(
        interval=max(1, maximo / 2),
        color=ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE),
        width=1,
    )


def _eje_x(etiquetas: Sequence[Tuple[int, str]]) -> fch.ChartAxis:
    return fch.ChartAxis(
        labels=[
            fch.ChartAxisLabel(value=valor, label=_texto_eje(etiqueta))
            for valor, etiqueta in etiquetas
        ],
        label_size=34,
        show_min=True,
        show_max=True,
        label_spacing=1,
    )


def grafico_barras(
    valores: Sequence[int],
    etiquetas: Sequence[str],
    ancho: float = ANCHO_GRAFICO,
    alto: float = ALTO_GRAFICO,
) -> ft.Control:
    if not valores or max(valores) <= 0:
        return sin_datos()
    maximo = max_y_con_margen(max(valores))
    grupos = []
    etiquetas_eje: List[Tuple[int, str]] = []
    for indice, valor in enumerate(valores):
        etiqueta = etiquetas[indice] if indice < len(etiquetas) else ""
        grupos.append(
            fch.BarChartGroup(
                x=indice,
                rods=[
                    fch.BarChartRod(
                        from_y=0,
                        to_y=valor,
                        width=18,
                        color=config.SEED_COLOR,
                        border_radius=4,
                        tooltip=fch.BarChartRodTooltip(
                            text=f"{valor} min",
                            text_style=ft.TextStyle(
                                color=ft.Colors.ON_SURFACE
                            ),
                        ),
                        show_tooltip=True,
                    )
                ],
            )
        )
        etiquetas_eje.append((indice, etiqueta))

    return fch.BarChart(
        groups=grupos,
        group_spacing=4,
        min_y=0,
        max_y=maximo,
        width=ancho,
        height=alto,
        interactive=True,
        tooltip=fch.BarChartTooltip(
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            fit_inside_horizontally=True,
            fit_inside_vertically=True,
        ),
        horizontal_grid_lines=_lineas_horizontales(maximo),
        left_axis=_eje_y(maximo),
        bottom_axis=_eje_x(etiquetas_eje),
    )


def grafico_linea(
    puntos: Sequence[Tuple[str, int]],
    ancho: float = ANCHO_GRAFICO,
    alto: float = ALTO_GRAFICO,
) -> ft.Control:
    if not puntos or max(valor for _, valor in puntos) <= 0:
        return sin_datos()
    maximo = max_y_con_margen(max(valor for _, valor in puntos))
    datos = fch.LineChartData(
        points=[
            fch.LineChartDataPoint(
                x=indice,
                y=valor,
                tooltip=fch.LineChartDataPointTooltip(
                    text=f"{valor} min",
                    text_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
                ),
                show_tooltip=True,
            )
            for indice, (_, valor) in enumerate(puntos)
        ],
        color=config.SEED_COLOR,
        curved=False,
        stroke_width=2,
        point=True,
    )
    etiquetas_eje = [
        (indice, etiqueta) for indice, (etiqueta, _) in enumerate(puntos)
    ]

    return fch.LineChart(
        data_series=[datos],
        min_x=0,
        max_x=max(1, len(puntos) - 1),
        min_y=0,
        max_y=maximo,
        width=ancho,
        height=alto,
        interactive=True,
        tooltip=fch.LineChartTooltip(
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            fit_inside_horizontally=True,
            fit_inside_vertically=True,
        ),
        horizontal_grid_lines=_lineas_horizontales(maximo),
        left_axis=_eje_y(maximo),
        bottom_axis=_eje_x(etiquetas_eje),
    )


def _normalizar_color(color: object) -> str:
    if isinstance(color, str):
        return color.strip().upper()
    return ""


def _variante(color: str, paso: int) -> str:
    base = color if _normalizar_color(color) else config.PALETA_GRAFICOS[0]
    if len(base) != 7 or not base.startswith("#"):
        base = config.PALETA_GRAFICOS[0]
    rojo = int(base[1:3], 16)
    verde = int(base[3:5], 16)
    azul = int(base[5:7], 16)
    factor = (paso % 5 + 1) / 10
    if (paso // 5) % 2 == 0:
        rojo = int(rojo + (255 - rojo) * factor)
        verde = int(verde + (255 - verde) * factor)
        azul = int(azul + (255 - azul) * factor)
    else:
        rojo = int(rojo * (1 - factor))
        verde = int(verde * (1 - factor))
        azul = int(azul * (1 - factor))
    return f"#{rojo:02X}{verde:02X}{azul:02X}"


def _colores_unicos(
    porciones: Sequence[Tuple[str, int, object]]
) -> List[str]:
    usados = set()
    paleta = list(config.PALETA_GRAFICOS)
    paso = 0
    colores: List[str] = []
    for _, _, color in porciones:
        clave = _normalizar_color(color)
        if clave and clave not in usados:
            usados.add(clave)
            colores.append(str(color))
            continue
        elegido = next(
            (item for item in paleta if item.upper() not in usados),
            None,
        )
        while elegido is None:
            paso += 1
            candidato = _variante(paleta[paso % len(paleta)], paso)
            if candidato.upper() not in usados:
                elegido = candidato
        usados.add(elegido.upper())
        colores.append(elegido)
    return colores


def grafico_torta(
    porciones: Sequence[Tuple[str, int, object]],
    ancho: float = ANCHO_GRAFICO,
    alto: float = 150,
) -> ft.Control:
    total = sum(valor for _, valor, _ in porciones)
    if not porciones or total <= 0:
        return sin_datos()
    colores = _colores_unicos(porciones)
    radio = min(min(ancho, 140), alto) / 2 - 8
    secciones = [
        fch.PieChartSection(
            value=valor,
            color=colores[indice],
            radius=radio,
        )
        for indice, (_, valor, _) in enumerate(porciones)
    ]
    leyenda = []
    for indice, (nombre, valor, _) in enumerate(porciones):
        leyenda.append(
            ft.Row(
                controls=[
                    ft.Container(
                        width=10,
                        height=10,
                        border_radius=5,
                        bgcolor=colores[indice],
                    ),
                    ft.Text(
                        f"{nombre}: {valor}",
                        size=11,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        expand=True,
                    ),
                ],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    return ft.Row(
        controls=[
            ft.Container(
                width=140,
                height=alto,
                alignment=ft.Alignment.CENTER,
                content=fch.PieChart(
                    sections=secciones,
                    sections_space=2,
                    center_space_radius=0,
                    width=140,
                    height=alto,
                ),
            ),
            ft.Column(controls=leyenda, spacing=4, expand=True),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
