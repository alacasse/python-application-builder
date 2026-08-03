# Engineering exceptions

Status: **Normative register**

This file is the repository authority for approved deviations from
[the engineering standard](engineering.md). An exception is not active merely
because a suppression exists in code or tool configuration.

## Active exceptions

None.

## Required record

Add one section per approved exception with all of these fields:

- **Identifier:** stable short identifier.
- **Status:** active or expired.
- **Exact rule:** tool and diagnostic, warning, coverage, security, or scope
  rule being changed.
- **Path and symbol:** narrowest applicable file and symbol; use `N/A` only when
  the rule cannot target a symbol and explain why.
- **Rationale:** why the compliant design is currently impractical and why the
  exception is safe.
- **Owner:** person responsible for removal.
- **Approval:** approver and dated approval evidence.
- **Removal condition:** observable condition that ends the exception.
- **Expiry:** ISO date or named milestone; open-ended exceptions are invalid.

The exception must match the implemented suppression exactly. Broad directory,
test-suite, or tool-wide exceptions require proof that a narrower scope is not
possible. Expired exceptions must be removed rather than silently renewed.
