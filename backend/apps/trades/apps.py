"""Module: trades / Django app registration.
Registers the trades and contracts app with Django.
Scope: infra
"""

from django.apps import AppConfig


class TradesConfig(AppConfig):
    """Where the trades and contracts app lives."""

    # Package path of the app.
    name = "apps.trades"
    # Short label used in table names.
    label = "trades"
    # Title on the admin pages.
    verbose_name = "Trades and contracts"

    def ready(self) -> None:
        """Purpose:  Register Steps 1 and 2 with the engines: document kinds, commands, rules, sections.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when a kind or command is registered twice.
        Security: none.
        Scope:    SOW steps 1-2; ADR-001
        """
        # Imported here: models are ready only now.
        from apps.extraction.routing import register  # noqa: PLC0415 - Django app start-up
        from apps.mailbox.models import DocumentKind  # noqa: PLC0415 - Django app start-up
        from apps.trades import confirmation, contract, lifecycle  # noqa: PLC0415 - Django app start-up

        # Shared step commands.
        lifecycle.register_lifecycle()
        # Step 1 before Step 2: Step 2 adds a hook to Step 1.
        confirmation.register_step()
        # Step 2.
        contract.register_step()
        # Step 1 documents.
        register(DocumentKind.TRADE_CONFIRMATION, confirmation.on_trade_confirmation)
        # Step 2 documents.
        register(DocumentKind.SALES_CONTRACT, contract.on_sales_contract)
