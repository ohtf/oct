// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! The host keeps control of exits, signals and I/O.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

#[pymodule]
mod _native {
    use super::*;

    #[pyfunction]
    fn execute(py: Python<'_>, args: Vec<String>) -> PyResult<String> {
        py.detach(|| oct::cli::run_json(args))
            .map_err(|error| PyValueError::new_err(format!("{error:#}")))
    }

    /// Return the research profile's lookup key. Never use it as display text or an identifier.
    #[pyfunction]
    fn description_key(text: &str) -> String {
        oct::namespace::folded(text)
    }
}
