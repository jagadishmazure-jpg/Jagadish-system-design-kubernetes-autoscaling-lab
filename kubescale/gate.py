"""Confirmation gate for destructive or costly actions.

Scaling checkout to zero, deleting the deployment, or raising the
maximum far beyond budget must not happen from a stray command or a
prompt-injected instruction. A named human approver with the right
role must approve the exact action; anything else is refused.
"""

APPROVER_ROLES = {"platform_lead", "release_manager"}
GATED_ACTIONS = {"scale_to_zero", "delete_deployment", "raise_max_replicas"}


def check_gate(action, approver=None, role=None, approved_action=None):
    """Return (allowed, reason). Approval must name the exact action."""
    if action not in GATED_ACTIONS:
        return True, "routine action; no gate required"
    if not approver:
        return False, "approval_missing: a named human must approve"
    if role not in APPROVER_ROLES:
        return False, f"role_not_allowed: {role} cannot approve {action}"
    if approved_action != action:
        return False, "approval_mismatch: approval was for a different action"
    return True, f"approved by {approver} ({role})"
