"""Entrypoint used by MCPB 0.4 hosts and raw stdio clients."""

from mathcase.connect.fraction_server import create_server


if __name__ == "__main__":
    create_server(include_local=True, compact=True).run("stdio")
