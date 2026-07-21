from engine import (
    calculate_sprinklers,
    calculate_standpipes,
    combine_demands,
    evaluate_pump,
    required_storage_m3,
)


def test_reference_case() -> None:
    sprinkler = calculate_sprinklers(
        risk="Ordinario 1",
        selection_method="Punto mínimo de área",
        custom_area_ft2=1500,
        manual_density=0.15,
        system_type="Húmedo",
        response_type="Respuesta rápida",
        ceiling_height_ft=12,
        spacing_branch_ft=10,
        spacing_between_branches_ft=13,
        k_factor=5.6,
        minimum_pressure_psi=7,
        max_listed_coverage_ft2=130,
        shape_factor=1.2,
        other_factor=1.0,
    )
    assert sprinkler.operating_sprinklers == 8
    assert round(sprinkler.adjusted_area_ft2, 1) == 1020.0

    standpipe = calculate_standpipes(
        "Clase I", 2, True, 50000, False, 18, 20, 5
    )
    assert standpipe.demand_gpm == 750

    demand = combine_demands(
        "Combinado totalmente rociado",
        sprinkler.flow_gpm,
        59.142249,
        250,
        0,
        standpipe.demand_gpm,
        standpipe.base_pressure_psi,
        5,
    )
    assert demand.design_flow_gpm == 750
    assert round(demand.design_pressure_psi, 3) == 155.602

    storage = required_storage_m3(750, 60, 0, 5, 10)
    assert 197 < storage < 198

    pump = evaluate_pump(
        demand.design_flow_gpm,
        demand.design_pressure_psi,
        2.0,
        750,
        170,
        190,
        115,
        70,
        250,
    )
    assert pump.status in {"CUMPLE", "REVISAR"}
