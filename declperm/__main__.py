# SPDX-License-Identifier: Apache-2.0
"""Allow ``python -m declperm``."""

import sys

from .cli import main

sys.exit(main())
