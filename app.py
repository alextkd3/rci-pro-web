from __future__ import annotations

import io
import json
from datetime import datetime

import pandas as pd
import streamlit as st

from engine import (
    DENSITY_AREA_CURVES,
    calculate_sprinklers,
    calculate_standpipes,
    combine_demands,
    evaluate_pump,
    network_pressure_psi,
    required_storage_m3,
    select_standard_pump_flow,
    to_dict,
)


st.set_page_config(
    page_title="RCI PRO Web",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.3rem; padding-bottom: 3rem;}
    div[data-testid="stMetric"] {
        background: #f4f8fb;
        border: 1px solid #d7e3ee;
        padding: 0.7rem;
        border-radius: 0.6rem;
    }
    .rci-title {
        background: linear-gradient(90deg, #17365D, #0F6B78);
        padding: 1rem 1.2rem;
        border-radius: 0.7rem;
        color: white;
        margin-bottom: 1rem;
    }
    .small-note {font-size: 0.88rem; color: #566573;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="rci-title">
      <h1 style="margin:0">RCI PRO Web — prototipo público</h1>
      <p style="margin:0.35rem 0 0 0">
        Memoria preliminar para rociadores, montantes, reserva y selección de bomba.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.warning(
    "Herramienta de apoyo para ingeniería. No sustituye la revisión del diseñador responsable, "
    "los listados de productos, las ediciones contractuales ni la aprobación de la autoridad competente."
)

if "results" not in st.session_state:
    st.session_state.results = {}
if "project" not in st.session_state:
    st.session_state.project = {
        "name": "Proyecto RCI demostrativo",
        "location": "Colombia",
        "designer": "Alex Garzon",
    }

with st.sidebar:
    st.header("Proyecto")
    project_name = st.text_input("Nombre", st.session_state.project["name"])
    location = st.text_input("Ubicación", st.session_state.project["location"])
    designer = st.text_input("Diseñador", st.session_state.project["designer"])
    st.session_state.project.update(
        {"name": project_name, "location": location, "designer": designer}
    )
    st.divider()
    st.caption(
        "Unidades de cálculo: gpm, psi, ft y m. La memoria final puede presentar equivalencias SI."
    )
    if st.button("Restablecer demostración", use_container_width=True):
        st.session_state.clear()
        st.rerun()

tabs = st.tabs(
    [
        "1. Rociadores",
        "2. Montantes",
        "3. Demanda y reserva",
        "4. Bomba NFPA 20",
        "5. Validación",
        "6. Proyecto y descargas",
    ]
)

with tabs[0]:
    st.subheader("Sistema de rociadores")
    left, right = st.columns(2)

    with left:
        risk = st.selectbox("Clasificación de riesgo", list(DENSITY_AREA_CURVES))
        selection_method = st.selectbox(
            "Punto de la curva",
            [
                "Punto mínimo de área",
                "Punto máximo de área",
                "Área personalizada",
                "Densidad y área manual",
            ],
        )
        custom_area = st.number_input("Área personalizada [ft²]", 100.0, 10000.0, 1500.0, 50.0)
        manual_density = st.number_input(
            "Densidad manual [gpm/ft²]", 0.01, 1.00, 0.15, 0.01, format="%.3f"
        )
        system_type = st.selectbox("Tipo de sistema", ["Húmedo", "Seco", "Preacción"])
        response_type = st.selectbox("Respuesta", ["Estándar", "Respuesta rápida"])
        ceiling_height = st.number_input("Altura de techo [ft]", 5.0, 60.0, 12.0, 0.5)
        other_factor = st.number_input("Otros factores multiplicativos", 0.10, 5.00, 1.00, 0.05)

    with right:
        k_factor = st.number_input("Factor K [gpm/√psi]", 1.0, 40.0, 5.6, 0.1)
        min_pressure = st.number_input("Presión mínima del rociador [psi]", 1.0, 100.0, 7.0, 0.5)
        spacing_branch = st.number_input("Separación sobre ramal [ft]", 2.0, 30.0, 10.0, 0.5)
        spacing_between = st.number_input("Separación entre ramales [ft]", 2.0, 30.0, 13.0, 0.5)
        max_coverage = st.number_input("Cobertura máxima listada [ft²]", 10.0, 1000.0, 130.0, 5.0)
        shape_factor = st.selectbox("Factor de forma", [1.2, 1.4])
        dry_increment = st.number_input("Incremento seco/preacción [%]", 0.0, 100.0, 30.0, 5.0)
        qr_limit = st.number_input("Reducción QR máxima [%]", 0.0, 40.0, 40.0, 5.0)

    sprinkler = calculate_sprinklers(
        risk=risk,
        selection_method=selection_method,
        custom_area_ft2=custom_area,
        manual_density=manual_density,
        system_type=system_type,
        response_type=response_type,
        ceiling_height_ft=ceiling_height,
        spacing_branch_ft=spacing_branch,
        spacing_between_branches_ft=spacing_between,
        k_factor=k_factor,
        minimum_pressure_psi=min_pressure,
        max_listed_coverage_ft2=max_coverage,
        shape_factor=shape_factor,
        other_factor=other_factor,
        dry_increment_pct=dry_increment,
        qr_reduction_limit_pct=qr_limit,
    )
    st.session_state.results["sprinkler"] = to_dict(sprinkler)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Área ajustada", f"{sprinkler.adjusted_area_ft2:,.1f} ft²")
    m2.metric("Rociadores operativos", sprinkler.operating_sprinklers)
    m3.metric("Caudal de rociadores", f"{sprinkler.flow_gpm:,.1f} gpm")
    m4.metric("Estado", sprinkler.status)

    st.markdown("#### Geometría calculada")
    geom = pd.DataFrame(
        {
            "Variable": [
                "Longitud mínima paralela",
                "Rociadores por ramal",
                "Número de ramales",
                "Área incluida",
                "Cobertura por rociador",
                "Caudal por rociador",
                "Presión por rociador",
            ],
            "Resultado": [
                f"{sprinkler.length_parallel_ft:.2f} ft",
                f"{sprinkler.sprinklers_per_branch}",
                f"{sprinkler.branches}",
                f"{sprinkler.included_area_ft2:.1f} ft²",
                f"{sprinkler.coverage_ft2:.1f} ft²",
                f"{sprinkler.sprinkler_flow_gpm:.2f} gpm",
                f"{sprinkler.sprinkler_pressure_psi:.2f} psi",
            ],
        }
    )
    st.dataframe(geom, use_container_width=True, hide_index=True)

    st.latex(r"Q=K\sqrt{P}")
    st.latex(r"L_r=F_{\mathrm{forma}}\sqrt{A_{\mathrm{ajustada}}}")

with tabs[1]:
    st.subheader("Gabinetes, conexiones de manguera y montantes")
    c1, c2 = st.columns(2)

    with c1:
        standpipe_class = st.selectbox("Clase", ["Clase I", "Clase II", "Clase III"])
        standpipes = st.number_input("Número de montantes simultáneos", 1, 20, 2)
        fully_sprinklered = st.checkbox("Edificio totalmente rociado", True)
        floor_area = st.number_input("Área máxima por piso [ft²]", 1000.0, 1000000.0, 50000.0, 1000.0)
        horizontal = st.checkbox("Montante horizontal con 3 o más conexiones", False)

    with c2:
        elevation = st.number_input("Elevación hasta conexión remota [m]", 0.0, 300.0, 18.0, 1.0)
        friction = st.number_input("Pérdidas de fricción [psi]", 0.0, 300.0, 20.0, 1.0)
        devices = st.number_input("Pérdidas en dispositivos [psi]", 0.0, 100.0, 5.0, 1.0)
        duration_standpipe = st.number_input("Duración considerada [min]", 10.0, 240.0, 30.0, 5.0)

    standpipe = calculate_standpipes(
        standpipe_class,
        int(standpipes),
        fully_sprinklered,
        floor_area,
        horizontal,
        elevation,
        friction,
        devices,
    )
    st.session_state.results["standpipe"] = to_dict(standpipe)
    st.session_state.results["standpipe_duration_min"] = duration_standpipe

    a, b, c = st.columns(3)
    a.metric("Demanda de montantes", f"{standpipe.demand_gpm:,.0f} gpm")
    b.metric("Presión en base", f"{standpipe.base_pressure_psi:,.1f} psi")
    c.metric("Estado", standpipe.status)

with tabs[2]:
    st.subheader("Demanda combinada y reserva")
    sprinkler_data = st.session_state.results.get("sprinkler")
    standpipe_data = st.session_state.results.get("standpipe")

    if not sprinkler_data or not standpipe_data:
        st.info("Complete primero las pestañas de rociadores y montantes.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            configuration = st.selectbox(
                "Configuración del abastecimiento",
                [
                    "Solo rociadores",
                    "Solo montantes",
                    "Combinado totalmente rociado",
                    "Combinado parcialmente/no rociado",
                    "Criterio manual",
                ],
                index=2,
            )
            hose_allowance = st.number_input("Demanda de mangueras del sistema de rociadores [gpm]", 0.0, 1000.0, 250.0, 50.0)
            hose_included = st.number_input("Mangueras ya incluidas en cálculo externo [gpm]", 0.0, 1000.0, 0.0, 50.0)
            common_losses = st.number_input("Pérdidas comunes adicionales [psi]", 0.0, 200.0, 5.0, 1.0)
            manual_flow = st.number_input("Caudal manual [gpm]", 0.0, 10000.0, 0.0, 50.0)
            manual_pressure = st.number_input("Presión manual [psi]", 0.0, 1000.0, 0.0, 5.0)

        with col2:
            duration = st.number_input("Duración de reserva [min]", 10.0, 360.0, 60.0, 5.0)
            refill = st.number_input("Reposición confiable [gpm]", 0.0, 10000.0, 0.0, 10.0)
            unusable = st.number_input("Volumen no utilizable [%]", 0.0, 50.0, 5.0, 1.0)
            margin = st.number_input("Margen de volumen [%]", 0.0, 50.0, 10.0, 1.0)

        demand = combine_demands(
            configuration,
            sprinkler_data["flow_gpm"],
            sprinkler_data["sprinkler_pressure_psi"],
            hose_allowance,
            hose_included,
            standpipe_data["demand_gpm"],
            standpipe_data["base_pressure_psi"],
            common_losses,
            manual_flow,
            manual_pressure,
        )
        storage = required_storage_m3(
            demand.design_flow_gpm,
            duration,
            refill,
            unusable,
            margin,
        )
        st.session_state.results["demand"] = to_dict(demand)
        st.session_state.results["storage_m3"] = storage
        st.session_state.results["duration_min"] = duration

        d1, d2, d3 = st.columns(3)
        d1.metric("Caudal de diseño", f"{demand.design_flow_gpm:,.1f} gpm")
        d2.metric("Presión de diseño", f"{demand.design_pressure_psi:,.1f} psi")
        d3.metric("Reserva geométrica", f"{storage:,.1f} m³")

        chart_data = pd.DataFrame(
            {
                "Componente": ["Rociadores con mangueras", "Montantes", "Demanda adoptada"],
                "Caudal [gpm]": [
                    demand.sprinkler_with_hose_gpm,
                    demand.standpipe_gpm,
                    demand.design_flow_gpm,
                ],
            }
        ).set_index("Componente")
        st.bar_chart(chart_data)

with tabs[3]:
    st.subheader("Preselección y evaluación de bomba")
    demand_data = st.session_state.results.get("demand")

    if not demand_data:
        st.info("Complete primero la demanda combinada.")
    else:
        source_type = st.radio("Fuente de agua", ["Tanque", "Red pública"], horizontal=True)
        c1, c2 = st.columns(2)

        with c1:
            if source_type == "Tanque":
                min_level_m = st.number_input("Nivel mínimo sobre el eje de bomba [m]", -10.0, 50.0, 1.5, 0.1)
                suction_losses = st.number_input("Pérdidas hasta brida de succión [psi]", 0.0, 50.0, 0.25, 0.05)
                suction_pressure = min_level_m * 1.42233 - suction_losses
            else:
                static_psi = st.number_input("Presión estática [psi]", 1.0, 300.0, 60.0, 1.0)
                residual_psi = st.number_input("Presión residual [psi]", 0.0, 299.0, 45.0, 1.0)
                test_flow = st.number_input("Caudal de prueba [gpm]", 1.0, 10000.0, 1500.0, 50.0)
                suction_pressure = network_pressure_psi(
                    demand_data["design_flow_gpm"],
                    static_psi,
                    residual_psi,
                    test_flow,
                )

            policy = st.selectbox(
                "Política de preselección",
                ["Nominal ≥ demanda", "Demanda ≤ 140 % nominal", "Demanda ≤ 150 % nominal"],
            )
            suggested_flow = select_standard_pump_flow(demand_data["design_flow_gpm"], policy)
            nominal_flow = st.number_input("Caudal nominal [gpm]", 25.0, 5000.0, suggested_flow, 25.0)

        with c2:
            nominal_pressure = st.number_input("Presión nominal neta [psi]", 1.0, 1000.0, 170.0, 5.0)
            churn_pressure = st.number_input("Presión neta a cierre [psi]", 1.0, 1200.0, 190.0, 5.0)
            pressure_150 = st.number_input("Presión neta al 150 % [psi]", 0.0, 1000.0, 115.0, 5.0)
            efficiency = st.number_input("Eficiencia estimada [%]", 20.0, 95.0, 70.0, 1.0)
            component_rating = st.number_input("Presión nominal de componentes [psi]", 50.0, 1000.0, 250.0, 10.0)

        pump = evaluate_pump(
            demand_data["design_flow_gpm"],
            demand_data["design_pressure_psi"],
            suction_pressure,
            nominal_flow,
            nominal_pressure,
            churn_pressure,
            pressure_150,
            efficiency,
            component_rating,
        )
        st.session_state.results["pump"] = to_dict(pump)
        st.session_state.results["suction_pressure_psi"] = suction_pressure

        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Presión de succión", f"{suction_pressure:,.2f} psi")
        p2.metric("Presión total disponible", f"{pump.total_pressure_at_design_psi:,.1f} psi")
        p3.metric("Driver estimado", f"{pump.estimated_driver_hp:,.0f} hp")
        p4.metric("Estado", pump.status)

        curve = pd.DataFrame(
            {
                "Caudal [gpm]": [0.0, nominal_flow, 1.5 * nominal_flow],
                "Presión neta [psi]": [churn_pressure, nominal_pressure, pressure_150],
            }
        ).set_index("Caudal [gpm]")
        st.line_chart(curve)

        if pump.observations:
            for observation in pump.observations:
                st.warning(observation)
        else:
            st.success("La candidata supera los controles preliminares configurados.")

with tabs[4]:
    st.subheader("Validación integral")
    results = st.session_state.results
    checks: list[dict[str, str]] = []

    def add_check(module: str, state: str, detail: str) -> None:
        checks.append({"Módulo": module, "Estado": state, "Detalle": detail})

    sprinkler_data = results.get("sprinkler")
    standpipe_data = results.get("standpipe")
    demand_data = results.get("demand")
    pump_data = results.get("pump")

    if sprinkler_data:
        add_check("Rociadores", sprinkler_data["status"], "Área remota y cobertura geométrica.")
    else:
        add_check("Rociadores", "PENDIENTE", "No se ha calculado el módulo.")

    if standpipe_data:
        add_check("Montantes", standpipe_data["status"], "Demanda y presión en base.")
    else:
        add_check("Montantes", "PENDIENTE", "No se ha calculado el módulo.")

    if demand_data:
        add_check("Demanda", demand_data["status"], "Simultaneidad y presión adoptada.")
    else:
        add_check("Demanda", "PENDIENTE", "No se ha calculado el módulo.")

    if results.get("storage_m3", 0) > 0:
        add_check("Reserva", "CUMPLE", f'{results["storage_m3"]:.1f} m³ calculados.')
    else:
        add_check("Reserva", "PENDIENTE", "No se ha calculado la reserva.")

    if pump_data:
        add_check("Bomba", pump_data["status"], "; ".join(pump_data["observations"]) or "Sin observaciones preliminares.")
    else:
        add_check("Bomba", "PENDIENTE", "No se ha evaluado una bomba.")

    validation_df = pd.DataFrame(checks)
    st.dataframe(validation_df, use_container_width=True, hide_index=True)

    if (validation_df["Estado"] == "NO CUMPLE").any():
        st.error("El proyecto presenta incumplimientos críticos.")
    elif (validation_df["Estado"].isin(["REVISAR", "PENDIENTE"])).any():
        st.warning("El proyecto requiere completar o revisar información.")
    else:
        st.success("Todos los módulos del prototipo aparecen conformes.")

with tabs[5]:
    st.subheader("Proyecto y descargas")
    project_package = {
        "metadata": {
            **st.session_state.project,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "application": "RCI PRO Web prototype 0.1.1",
        },
        "results": st.session_state.results,
    }

    st.json(project_package, expanded=False)

    json_bytes = json.dumps(project_package, ensure_ascii=False, indent=2).encode("utf-8")
    st.download_button(
        "Descargar proyecto JSON",
        data=json_bytes,
        file_name="proyecto_rci_pro.json",
        mime="application/json",
        use_container_width=True,
    )

    if st.session_state.results:
        flat_rows = []
        for module, value in st.session_state.results.items():
            if isinstance(value, dict):
                for key, item in value.items():
                    flat_rows.append({"Módulo": module, "Variable": key, "Valor": item})
            else:
                flat_rows.append({"Módulo": "general", "Variable": module, "Valor": value})
        csv_bytes = pd.DataFrame(flat_rows).to_csv(index=False).encode("utf-8")
        st.download_button(
            "Descargar resultados CSV",
            data=csv_bytes,
            file_name="resultados_rci_pro.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown(
        """
        #### Alcance de este prototipo
        - Ejecuta un cálculo preliminar y transparente.
        - No guarda información en una base de datos.
        - No incluye todavía un solucionador completo de redes malladas.
        - No reproduce textos integrales de normas protegidas.
        - Debe validarse contra el archivo Excel y casos de referencia antes de uso profesional.
        """
    )
