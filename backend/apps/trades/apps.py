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
        """Purpose:  Claim the Trade Confirmation and Sales Contract document kinds.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when another module already claimed a kind.
        Security: none.
        Scope:    SOW steps 1-2
        """
        # Imported here: models are ready only now.
        from apps.extraction.routing import register  # noqa: PLC0415 - Django app start-up
        from apps.mailbox.models import DocumentKind  # noqa: PLC0415 - Django app start-up
        from apps.trades.confirmation import on_trade_confirmation  # noqa: PLC0415 - Django app start-up
        from apps.trades.contract import on_sales_contract  # noqa: PLC0415 - Django app start-up

        # Step 1 documents.
        register(DocumentKind.TRADE_CONFIRMATION, on_trade_confirmation)
        # Step 2 documents.
        register(DocumentKind.SALES_CONTRACT, on_sales_contract)
