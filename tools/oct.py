#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
# SPDX-License-Identifier: Apache-2.0
"""Keep the old Python command path pointing at the reference implementation."""

import os
import sys
from pathlib import Path


if __name__ == "__main__":
    wrapper = Path(__file__).resolve().parents[1] / "oct"
    os.execv(wrapper, [str(wrapper), *sys.argv[1:]])
