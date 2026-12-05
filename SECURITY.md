# Security policy

MathCase defaults to provider-free local, browser, and hosted checking. Do
not include credentials, private claims, or personal data in issues, receipts,
or test fixtures. An outside provider is a separate opt-in path with an
explicit purpose, fields, scopes, network permission, and cost ceiling; the
default path stores no provider credentials or provider responses.

## Reporting

Use GitHub's private vulnerability reporting for this repository when
available. Otherwise open a minimal issue with a safe reproduction and mark
the title **security**. Do not publish secrets or exploit details. Include the
affected revision, endpoint or command, runtime, and smallest reproducible
input.

Receipt hashes provide integrity metadata, not authentication. A result is
accepted only when its declared checker and schema replay successfully; old
receipt bytes remain readable under their historical schema.
