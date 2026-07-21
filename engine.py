from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any
import math


DENSITY_AREA_CURVES: dict[str, dict[str, float]] = {
    "Ligero": {"area_min": 1500.0, "density_min": 0.10, "area_max": 3000.0, "density_max": 0.07},
    "Ordinario 1": {"area_min": 1500.0, "density_min": 0.15, "area_max": 3000.0, "density_max": 0.12},
    "Ordinario 2": {"area_min": 1500.0, "density_min": 0.20, "area_max": 3000.0, "density_max": 0.17},
    "Extra 1": {"area_min": 2500.0, "density_min": 0.30, "area_max": 5000.0, "density_max": 0.22},
    "Extra 2": {"area_min": 2500.0, "density_min": 0.40, "area_max": 5000.0, "density_max": 0.30},
}


STANDARD_PUMP_FLOWS_GPM = [
    25, 50, 100, 150, 200, 250, 300, 400, 450, 500, 750, 1000,
    1250, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000,
]


@dataclass(frozen=True)
class SprinklerResult:
    risk: str
    base_area_ft2: float
    density_gpm_ft2: float
    adjusted_area_ft2: float
    length_parallel_ft: float
    sprinklers_per_branch: int
    branches: int
    operating_sprinklers: int
    included_area_ft2: float
    flow_gpm: float
    sprinkler_flow_gpm: float
    sprinkler_pressure_psi: float
    coverage_ft2: float
    status: str


@dataclass(frozen=True)
class StandpipeResult:
    standpipe_class: str
    standpipes: int
    fully_sprinklered: bool
    floor_area_ft2: float
    horizontal_three_or_more: bool
    demand_gpm: float
    residual_pressure_psi: float
    base_pressure_psi: float
    status: str


@dataclass(frozen=True)
class DemandResult:
    sprinkler_with_hose_gpm: float
    standpipe_gpm: float
    design_flow_gpm: float
    design_pressure_psi: float
    status: str


@dataclass(frozen=True)
class PumpResult:
    selected_nominal_flow_gpm: float
    demand_ratio: float
    pressure_at_design_psi: float
    total_pressure_at_design_psi: float
    max_system_pressure_psi: float
    hydraulic_power_hp: float
    estimated_driver_hp: float
    status: str
    observations: list[str]


def interpolate_density(risk: str, area_ft2: float) -> float:
    if risk not in DENSITY_AREA_CURVES:
        raise ValueError(f"Clasificación no soportada: {risk}")
    curve = DENSITY_AREA_CURVES[risk]
    a0, d0 = curve["area_min"], curve["density_min"]
    a1, d1 = curve["area_max"], curve["density_max"]
    if area_ft2 <= a0:
        return d0
    if area_ft2 >= a1:
        return d1
    return d0 + (d1 - d0) * ((area_ft2 - a0) / (a1 - a0))


def calculate_sprinklers(
    risk: str,
    selection_method: str,
    custom_area_ft2: float,
    manual_density: float,
    system_type: str,
    response_type: str,
    ceiling_height_ft: float,
    spacing_branch_ft: float,
    spacing_between_branches_ft: float,
    k_factor: float,
    minimum_pressure_psi: float,
    max_listed_coverage_ft2: float,
    shape_factor: float,
    other_factor: float,
    dry_increment_pct: float = 30.0,
    qr_reduction_limit_pct: float = 40.0,
) -> SprinklerResult:
    curve = DENSITY_AREA_CURVES[risk]

    if selection_method == "Punto mínimo de área":
        base_area = curve["area_min"]
        density = curve["density_min"]
    elif selection_method == "Punto máximo de área":
        base_area = curve["area_max"]
        density = curve["density_max"]
    elif selection_method == "Área personalizada":
        base_area = custom_area_ft2
        density = interpolate_density(risk, custom_area_ft2)
    elif selection_method == "Densidad y área manual":
        base_area = custom_area_ft2
        density = manual_density
    else:
        raise ValueError("Método de selección inválido.")

    system_factor = 1.0 + dry_increment_pct / 100.0 if system_type in {"Seco", "Preacción"} else 1.0

    qr_reduction = 0.0
    if response_type == "Respuesta rápida" and risk in {"Ligero", "Ordinario 1", "Ordinario 2"}:
        qr_reduction = max(
            0.0,
            min(qr_reduction_limit_pct / 100.0, 0.40 - 0.04 * max(ceiling_height_ft - 10.0, 0.0)),
        )

    adjusted_area = base_area * system_factor * (1.0 - qr_reduction) * other_factor
    length_parallel = shape_factor * math.sqrt(adjusted_area)
    sprinklers_per_branch = max(1, math.ceil(length_parallel / spacing_branch_ft))
    branches = max(
        1,
        math.ceil(adjusted_area / (sprinklers_per_branch * spacing_branch_ft * spacing_between_branches_ft)),
    )
    operating_sprinklers = sprinklers_per_branch * branches
    coverage = spacing_branch_ft * spacing_between_branches_ft
    included_area = operating_sprinklers * coverage
    sprinkler_flow = density * coverage
    calculated_pressure = (sprinkler_flow / k_factor) ** 2
    sprinkler_pressure = max(calculated_pressure, minimum_pressure_psi)
    flow = operating_sprinklers * k_factor * math.sqrt(sprinkler_pressure)

    issues: list[str] = []
    if coverage > max_listed_coverage_ft2:
        issues.append("La cobertura geométrica supera la cobertura máxima indicada.")
    if included_area + 1e-9 < adjusted_area:
        issues.append("El área incluida es inferior al área hidráulica ajustada.")
    if density <= 0 or k_factor <= 0:
        issues.append("La densidad y el factor K deben ser positivos.")

    return SprinklerResult(
        risk=risk,
        base_area_ft2=base_area,
        density_gpm_ft2=density,
        adjusted_area_ft2=adjusted_area,
        length_parallel_ft=length_parallel,
        sprinklers_per_branch=sprinklers_per_branch,
        branches=branches,
        operating_sprinklers=operating_sprinklers,
        included_area_ft2=included_area,
        flow_gpm=flow,
        sprinkler_flow_gpm=sprinkler_flow,
        sprinkler_pressure_psi=sprinkler_pressure,
        coverage_ft2=coverage,
        status="CUMPLE" if not issues else "REVISAR",
    )


def calculate_standpipes(
    standpipe_class: str,
    standpipes: int,
    fully_sprinklered: bool,
    floor_area_ft2: float,
    horizontal_three_or_more: bool,
    elevation_m: float,
    friction_losses_psi: float,
    device_losses_psi: float,
) -> StandpipeResult:
    standpipes = max(1, int(standpipes))

    if standpipe_class == "Clase II":
        remote = 100.0
        additions = 0.0
        limit = 100.0
        residual = 65.0
    else:
        remote = 750.0 if horizontal_three_or_more else 500.0
        if standpipes <= 1:
            additions = 0.0
        elif floor_area_ft2 > 80000 and not fully_sprinklered:
            additions = 500.0 + max(standpipes - 2, 0) * 250.0
        else:
            additions = (standpipes - 1) * 250.0
        limit = 1000.0 if fully_sprinklered else 1250.0
        residual = 100.0

    demand = min(remote + additions, limit)
    elevation_psi = elevation_m * 1.42233
    base_pressure = residual + elevation_psi + friction_losses_psi + device_losses_psi

    return StandpipeResult(
        standpipe_class=standpipe_class,
        standpipes=standpipes,
        fully_sprinklered=fully_sprinklered,
        floor_area_ft2=floor_area_ft2,
        horizontal_three_or_more=horizontal_three_or_more,
        demand_gpm=demand,
        residual_pressure_psi=residual,
        base_pressure_psi=base_pressure,
        status="CUMPLE" if demand > 0 and base_pressure > 0 else "REVISAR",
    )


def combine_demands(
    configuration: str,
    sprinkler_flow_gpm: float,
    sprinkler_pressure_psi: float,
    sprinkler_hose_allowance_gpm: float,
    hose_already_included_gpm: float,
    standpipe_flow_gpm: float,
    standpipe_pressure_psi: float,
    additional_common_losses_psi: float,
    manual_flow_gpm: float = 0.0,
    manual_pressure_psi: float = 0.0,
) -> DemandResult:
    sprinkler_with_hose = sprinkler_flow_gpm + max(
        sprinkler_hose_allowance_gpm - hose_already_included_gpm,
        0.0,
    )

    if configuration == "Solo rociadores":
        flow = sprinkler_with_hose
        pressure = sprinkler_pressure_psi + additional_common_losses_psi
    elif configuration == "Solo montantes":
        flow = standpipe_flow_gpm
        pressure = standpipe_pressure_psi + additional_common_losses_psi
    elif configuration == "Combinado totalmente rociado":
        flow = max(sprinkler_with_hose, standpipe_flow_gpm)
        pressure = max(sprinkler_pressure_psi, standpipe_pressure_psi) + additional_common_losses_psi
    elif configuration == "Combinado parcialmente/no rociado":
        flow = sprinkler_with_hose + standpipe_flow_gpm
        pressure = max(sprinkler_pressure_psi, standpipe_pressure_psi) + additional_common_losses_psi
    elif configuration == "Criterio manual":
        flow = manual_flow_gpm
        pressure = manual_pressure_psi
    else:
        raise ValueError("Configuración de demanda inválida.")

    return DemandResult(
        sprinkler_with_hose_gpm=sprinkler_with_hose,
        standpipe_gpm=standpipe_flow_gpm,
        design_flow_gpm=flow,
        design_pressure_psi=pressure,
        status="CUMPLE" if flow > 0 and pressure > 0 else "REVISAR",
    )


def required_storage_m3(
    design_flow_gpm: float,
    duration_min: float,
    refill_gpm: float,
    unusable_pct: float,
    margin_pct: float,
) -> float:
    net_flow = max(design_flow_gpm - refill_gpm, 0.0)
    useful_m3 = net_flow * duration_min * 0.003785411784
    denominator = max(1.0 - unusable_pct / 100.0, 0.01)
    return useful_m3 / denominator * (1.0 + margin_pct / 100.0)


def network_pressure_psi(
    flow_gpm: float,
    static_psi: float,
    residual_psi: float,
    test_flow_gpm: float,
) -> float:
    if test_flow_gpm <= 0 or static_psi <= residual_psi:
        raise ValueError("La prueba de flujo no es válida.")
    return static_psi - (static_psi - residual_psi) * (flow_gpm / test_flow_gpm) ** 1.85


def pump_pressure_psi(
    flow_gpm: float,
    nominal_flow_gpm: float,
    churn_pressure_psi: float,
    nominal_pressure_psi: float,
    pressure_150_psi: float,
) -> float:
    if nominal_flow_gpm <= 0:
        return 0.0
    if flow_gpm <= nominal_flow_gpm:
        return churn_pressure_psi - (churn_pressure_psi - nominal_pressure_psi) * (
            flow_gpm / nominal_flow_gpm
        )
    if flow_gpm <= 1.5 * nominal_flow_gpm:
        return nominal_pressure_psi - (nominal_pressure_psi - pressure_150_psi) * (
            (flow_gpm - nominal_flow_gpm) / (0.5 * nominal_flow_gpm)
        )
    return 0.0


def select_standard_pump_flow(design_flow_gpm: float, policy: str) -> float:
    if policy == "Nominal ≥ demanda":
        target = design_flow_gpm
    elif policy == "Demanda ≤ 140 % nominal":
        target = design_flow_gpm / 1.4
    elif policy == "Demanda ≤ 150 % nominal":
        target = design_flow_gpm / 1.5
    else:
        target = design_flow_gpm

    for flow in STANDARD_PUMP_FLOWS_GPM:
        if flow >= target:
            return float(flow)
    return float(STANDARD_PUMP_FLOWS_GPM[-1])


def next_standard_motor_hp(required_hp: float) -> float:
    standards = [5, 7.5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 350, 400, 500]
    for hp in standards:
        if hp >= required_hp:
            return float(hp)
    return math.ceil(required_hp / 50.0) * 50.0


def evaluate_pump(
    design_flow_gpm: float,
    design_pressure_psi: float,
    suction_pressure_psi: float,
    nominal_flow_gpm: float,
    nominal_pressure_psi: float,
    churn_pressure_psi: float,
    pressure_150_psi: float,
    pump_efficiency_pct: float,
    component_rating_psi: float,
) -> PumpResult:
    pressure_at_design = pump_pressure_psi(
        design_flow_gpm,
        nominal_flow_gpm,
        churn_pressure_psi,
        nominal_pressure_psi,
        pressure_150_psi,
    )
    total_pressure = pressure_at_design + suction_pressure_psi
    max_system = churn_pressure_psi + max(suction_pressure_psi, 0.0)
    ratio = design_flow_gpm / nominal_flow_gpm if nominal_flow_gpm > 0 else math.inf
    hydraulic_hp = design_flow_gpm * max(design_pressure_psi - suction_pressure_psi, 0.0) / 1714.0
    efficiency = max(pump_efficiency_pct / 100.0, 0.01)
    driver_hp = next_standard_motor_hp(hydraulic_hp / efficiency)

    observations: list[str] = []
    if ratio > 1.5:
        observations.append("La demanda supera el 150 % del caudal nominal.")
    elif ratio > 1.4:
        observations.append("La demanda está entre 140 % y 150 % del caudal nominal.")
    elif ratio < 0.9:
        observations.append("La bomba puede estar sobredimensionada para la demanda.")
    if churn_pressure_psi > 1.40 * nominal_pressure_psi:
        observations.append("La presión de cierre supera el 140 % de la presión nominal.")
    if pressure_150_psi < 0.65 * nominal_pressure_psi:
        observations.append("La presión al 150 % es inferior al 65 % de la presión nominal.")
    if total_pressure + 1e-9 < design_pressure_psi:
        observations.append("La presión disponible no cubre la presión de diseño.")
    if max_system > component_rating_psi:
        observations.append("La presión máxima supera la presión nominal de los componentes.")

    critical = any(
        key in obs
        for obs in observations
        for key in (
            "supera el 150 %",
            "cierre supera",
            "inferior al 65 %",
            "no cubre",
            "supera la presión nominal",
        )
    )
    status = "NO CUMPLE" if critical else ("REVISAR" if observations else "CUMPLE")

    return PumpResult(
        selected_nominal_flow_gpm=nominal_flow_gpm,
        demand_ratio=ratio,
        pressure_at_design_psi=pressure_at_design,
        total_pressure_at_design_psi=total_pressure,
        max_system_pressure_psi=max_system,
        hydraulic_power_hp=hydraulic_hp,
        estimated_driver_hp=driver_hp,
        status=status,
        observations=observations,
    )


def to_dict(value: Any) -> dict[str, Any]:
    return asdict(value)
