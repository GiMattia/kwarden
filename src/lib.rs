use pyo3::prelude::*;

#[pyfunction]
fn alive() -> &'static str {
    "kwarden: alive"
}

#[pymodule]
fn _kwarden(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(alive, m)?)?;
    Ok(())
}
