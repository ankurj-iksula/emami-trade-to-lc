"""Module: vessels / Django app registration.
Registers the vessel nomination app with Django and, once models are ready, tells the engines about
Step 3: its document kinds, commands, rules and screen parts.
Scope: SOW step 3; ADR-001
"""

from django.apps import AppConfig


class VesselsConfig(AppConfig):
    """Where the vessel nomination app lives."""

    # Package path of the app.
    name = "apps.vessels"
    # Short label used in table names.
    label = "vessels"
    # Title on the admin pages.
    verbose_name = "Vessel nomination"

    def ready(self) -> None:
        """Purpose:  Register Step 3 with the engines: document kinds, commands, rules, sections.
        Inputs:   none.
        Output:   none.
        Errors:   ValueError when a kind or command is registered twice.
        Security: none.
        Scope:    SOW step 3; ADR-001
        """
        # Imported here: models are ready only now.
        from apps.extraction.routing import register, register_detacher  # noqa: PLC0415 - Django app start-up
        from apps.mailbox.models import DocumentKind  # noqa: PLC0415 - Django app start-up
        from apps.vessels import intake, step, timeline  # noqa: PLC0415 - Django app start-up

        # Commands, rules, hooks and screen parts.
        step.register_step()
        # Nomination emails and their Q88.
        register(DocumentKind.VESSEL_NOMINATION, intake.on_vessel_nomination)
        # Follow-up emails.
        register(DocumentKind.VESSEL_UPDATE, timeline.on_vessel_update)
        # How each leaves its trade when a user corrects the link.
        register_detacher(DocumentKind.VESSEL_NOMINATION, intake.detach)
        # Follow-up emails.
        register_detacher(DocumentKind.VESSEL_UPDATE, timeline.detach)
