"""Roles that approve changes to standard work.

The four approver roles are fixed by the change-control policy. The people who hold them, by area,
come from the roster (a later milestone); the model never chooses a role or a person.
"""

from __future__ import annotations

from typing import Literal

AREA_LEAD = "area_lead"
PROCESS_ENGINEER = "process_engineer"
QUALITY_ENGINEER = "quality_engineer"
EHS = "ehs"

APPROVER_ROLES: tuple[str, ...] = (AREA_LEAD, PROCESS_ENGINEER, QUALITY_ENGINEER, EHS)

Role = Literal["area_lead", "process_engineer", "quality_engineer", "ehs"]
