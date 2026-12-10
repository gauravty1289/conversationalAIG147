"Deterministic safety, compliance, and validation guidelines for the assignment assistant."

Rules cover common phrases, not unrestricted natural-language understanding.
No model, external API, diagnosis, or prescription is involved.
"""

import re

from services.report_service import (
    ReferenceRangeNotFoundError, TestNotFoundError,
)

