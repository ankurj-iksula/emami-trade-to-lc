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
        from apps.extraction.routing import register, register_detacher  # noqa: PLC0415 - Django app start-up
        from apps.mailbox.models import DocumentKind  # noqa: PLC0415 - Django app start-up
        from apps.trades import confirmation, contract, draft_terms, fields, lifecycle, revision, trade_files  # noqa: PLC0415 - Django app start-up
        from apps.trades.supplier_link import register_supplier_link  # noqa: PLC0415 - Django app start-up

        # Shared step commands, field commands and revision decisions.
        lifecycle.register_lifecycle()
        # Field commands for every reviewed document.
        fields.register_field_commands()
        # Revised TC or contract.
        revision.register_revision()
        # Stored documents and intake facts on the trade screen.
        trade_files.register_trade_files()
        # TC values in the list until Step 1 is approved.
        draft_terms.register_draft_terms()
        # The seller's record in the supplier master, at any step.
        register_supplier_link()
        # Step 1 before Step 2: Step 2 adds a hook to Step 1.
        confirmation.register_step()
        # Step 2.
        contract.register_step()
        # Step 1 documents.
        register(DocumentKind.TRADE_CONFIRMATION, confirmation.on_trade_confirmation)
        # How a TC leaves its trade.
        register_detacher(DocumentKind.TRADE_CONFIRMATION, confirmation.detach)
        # Step 2 documents.
        register(DocumentKind.SALES_CONTRACT, contract.on_sales_contract)
        # How a contract leaves its trade.
        register_detacher(DocumentKind.SALES_CONTRACT, contract.detach)
