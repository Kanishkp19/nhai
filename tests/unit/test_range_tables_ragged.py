from dpr.extract.range_tables import _length_col_by_values
from dpr.models import TableRecord


def test_ragged_table_does_not_crash():
    """Header shorter than rows (PDF table split into extra columns) must not raise."""
    t = TableRecord(table_id="t", doc_id="d", page_no=1, header=["From", "To"],
                    rows=[["10+000", "10+500", "500", "x"], ["10+500"], ["10+500", "11+000", "500", "y"]])
    assert _length_col_by_values(t, [0, 1]) == (None, 1.0)
