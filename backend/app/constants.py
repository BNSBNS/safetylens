"""Shared constants — single source of truth on the backend side.

The frontend has its own copy in lib/compliance.js (different language,
can't import Python). The workflow block reference copy in workflow_blocks/
also duplicates this — it runs on Roboflow's infrastructure. If the class
names change, update all three: this file, lib/compliance.js, and the
workflow block code in the Roboflow Workflow Editor.
"""

VIOLATION_CLASS = "no-hat"
