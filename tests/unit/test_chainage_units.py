from dpr.normalize.chainage import (find_chainages, format_chainage, infer_system, km_decimal_to_metres,
                                    parse_chainage, parse_chainage_metres_cell, parse_range)
from dpr.normalize.units import eval_span_expr, parse_quantity, to_base


def test_basic_forms():
    assert parse_chainage("116+670").metres == 116670
    assert parse_chainage("116/670").metres == 116670
    assert parse_chainage("km 118/745").metres == 118745
    assert parse_chainage("119+247.15 KM").metres == 119247.15


def test_km_decimal_and_garbage():
    assert km_decimal_to_metres("Km 202.815") == 202815
    assert km_decimal_to_metres("202.815") is None
    assert parse_chainage("IRC:SP:84-2019") is None
    assert parse_chainage("dated 1+2 today") is None
    assert parse_chainage("on 12/2025") is None


def test_cells_ranges_and_adjacent():
    c = parse_chainage_metres_cell("100 A", "Design Chainage")
    assert (c.metres, c.branch) == (100, "A")
    assert parse_chainage_metres_cell("320D", "x").branch == "D"
    assert parse_chainage_metres_cell(24580, "x").metres == 24580
    a, b = parse_range("116+670 to 172+900")
    assert (a.metres, b.metres) == (116670, 172900)
    assert len(find_chainages("172+800    172+900")) == 2


def test_system_and_format():
    assert infer_system("existing km") == "existing"
    assert infer_system("existing ... design chainage") == "design"
    assert format_chainage(116670) == "116+670"
    assert format_chainage(119247.15) == "119+247.15"


def test_units():
    assert eval_span_expr("4x30 + 4x35 + 4x30") == 380
    assert eval_span_expr("__import__('os')") is None
    assert parse_quantity("1,23,456") == (123456, None)
    assert parse_quantity("5.50m") == (5.5, "m")
    assert parse_quantity("100 kmph") == (100, "km/h")
    assert to_base(56.355, "km") == (56355.0, "m")
