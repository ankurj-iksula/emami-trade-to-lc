"""Module: masters / master data tables.
Suppliers, banks, bank LC templates, vessels, commodities and ports. Fields follow the master data
screen of the prototype. Business records in other modules point to these rows; they are never copied.
Scope: SOW step 5 (Supplier Master, Bank Master), step 3 (vessels), step 4 (banks and RFQ email)
"""

from django.db import models


class Supplier(models.Model):
    """Purpose:  One supplier (seller) Emami buys from, with its standard LC clauses.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 5 (supplier-specific standard clauses)
    """

    # Legal name as it appears on contracts.
    name = models.CharField(max_length=200, unique=True)
    # Short name shown in lists, for example ADM; empty means one is made from the name.
    short_name = models.CharField(max_length=30, blank=True)
    # Supplier's address, used as the LC beneficiary address.
    address = models.TextField(blank=True)
    # Supplier's country.
    country = models.CharField(max_length=80, blank=True)
    # Banks Emami usually opens LCs with for this supplier.
    preferred_banks = models.ManyToManyField("Bank", blank=True, related_name="preferred_by")
    # Usual LC type, for example Irrevocable at sight.
    preferred_lc_type = models.CharField(max_length=120, blank=True)
    # Standard clauses and terms in one text; kept for now, no longer read (46A and 47A are below).
    standard_clauses = models.TextField(blank=True)
    # Documents required for field 46A of this supplier's LC drafts, one per line.
    documents_46a = models.TextField(blank=True)
    # Additional conditions for field 47A of this supplier's LC drafts, one per line.
    conditions_47a = models.TextField(blank=True)
    # Supplier-specific hints added to the extraction request for this supplier's documents.
    extraction_hints = models.TextField(blank=True)
    # Switched off suppliers stay in history but are not offered for new trades.
    is_active = models.BooleanField(default=True)

    class Meta:
        """Purpose:  Table options for suppliers.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "masters_supplier"
        # Alphabetical in lists.
        ordering = ["name"]

    def __str__(self) -> str:
        """Purpose:  Show the supplier by name in admin lists and drop-downs.
        Inputs:   none.
        Output:   the supplier name.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Name only.
        return self.name


class Bank(models.Model):
    """Purpose:  One issuing bank branch Emami opens LCs with and sends RFQs to.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: the RFQ email is the only address the system mails RFQs to (no free-text recipients).
    Scope:    SOW step 4 (bank list, RFQ), step 5 (Bank Master, SWIFT code)
    """

    # Bank name, for example Axis Bank.
    name = models.CharField(max_length=120)
    # Short name shown in lists, for example UBI; empty means one is made from the name.
    short_name = models.CharField(max_length=30, blank=True)
    # Branch that handles Emami's trade finance.
    branch = models.CharField(max_length=120, blank=True)
    # SWIFT / BIC code of the branch.
    swift_code = models.CharField(max_length=11, blank=True)
    # Address the RFQ email goes to.
    rfq_email = models.EmailField(blank=True)
    # Name of the bank's application form layout used in the LC pack.
    application_form_layout = models.CharField(max_length=120, blank=True)
    # Id of the email template used for this bank's RFQ; empty means no RFQ can be sent (Q-S4-M01-1).
    rfq_template = models.CharField(max_length=40, blank=True)
    # Emami's LC limit with this bank, in US dollars.
    limit_usd = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    # The bank's own wording for field 48 (period for presentation); empty means not set.
    presentation_48 = models.TextField(blank=True)
    # The bank's own wording for field 71B (charges); empty means not set.
    charges_71b = models.TextField(blank=True)
    # The bank's own wording for field 78 (instructions to the paying bank); empty means not set.
    instructions_78 = models.TextField(blank=True)
    # Switched off banks stay in history but are not offered for new allocations.
    is_active = models.BooleanField(default=True)

    class Meta:
        """Purpose:  Table options for banks.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "masters_bank"
        # Alphabetical in lists.
        ordering = ["name", "branch"]
        # One row per bank branch.
        constraints = [
            models.UniqueConstraint(fields=["name", "branch"], name="masters_bank_name_branch_unique"),
        ]

    def __str__(self) -> str:
        """Purpose:  Show the bank by name and branch.
        Inputs:   none.
        Output:   "Bank - Branch" or the bank name alone.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Add the branch only when there is one.
        return f"{self.name} - {self.branch}" if self.branch else self.name


# Kinds of bank template document (frontend TemplateKind), value and label.
TEMPLATE_KIND_CHOICES = [
    ("form", "Application form"),
    ("annexure", "Annexure"),
    ("fema", "FEMA declaration"),
    ("ogl", "OGL declaration"),
    ("insurance", "Insurance"),
    ("undertaking", "Undertaking"),
    ("covering", "Covering letter"),
    ("stamp", "Stamp paper"),
    ("other", "Other"),
]


class BankTemplate(models.Model):
    """Purpose:  One Word template in a bank's LC document set.
              Examples: application form, FEMA, OGL, undertaking, covering letter.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: only .docx uploads are accepted by the admin form (OWASP A04 unrestricted upload).
    Scope:    SOW step 5 (bank-specific document templates, up to 12 per bank)
    """

    # Bank this template belongs to.
    bank = models.ForeignKey(Bank, on_delete=models.CASCADE, related_name="templates")
    # Document name, for example FEMA Declaration.
    document_name = models.CharField(max_length=120)
    # Order of the document inside the LC pack.
    sequence = models.PositiveSmallIntegerField(default=1)
    # Kind of document (frontend TemplateKind); Step 5 lists enclosures on the covering letter.
    kind = models.CharField(max_length=16, choices=TEMPLATE_KIND_CHOICES, default="other")
    # The Word file with template tags (Django admin uploads); empty when stored through the file store.
    template_file = models.FileField(upload_to="bank_templates/", blank=True)
    # File name as uploaded, shown to the user only.
    file_name = models.CharField(max_length=255, blank=True)
    # Path in the file store of a template uploaded through the API; never sent to the browser.
    blob_path = models.CharField(max_length=500, blank=True)
    # Switched off templates are left out of new LC packs.
    is_active = models.BooleanField(default=True)

    class Meta:
        """Purpose:  Table options for bank templates.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "masters_bank_template"
        # Pack order.
        ordering = ["bank", "sequence"]

    def __str__(self) -> str:
        """Purpose:  Show the template by bank and document name.
        Inputs:   none.
        Output:   "Bank: Document".
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Bank and document together.
        return f"{self.bank.name}: {self.document_name}"


class Vessel(models.Model):
    """Purpose:  One vessel known to Emami, with the particulars used in compliance checks.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW step 3 (vessel particulars; vessel name is the key that links follow-up emails)
    """

    # IMO number, unique for every ship.
    imo_number = models.CharField(max_length=10, unique=True)
    # Vessel name as written in emails.
    name = models.CharField(max_length=120, db_index=True)
    # Flag state.
    flag = models.CharField(max_length=60, blank=True)
    # Year built.
    built_year = models.PositiveSmallIntegerField(null=True, blank=True)
    # Deadweight tonnage.
    dwt = models.PositiveIntegerField(null=True, blank=True)
    # Cargo capacity in cubic metres.
    capacity_m3 = models.PositiveIntegerField(null=True, blank=True)
    # Classification society.
    classification_society = models.CharField(max_length=120, blank=True)
    # P&I club cover.
    pi_cover = models.CharField(max_length=120, blank=True)
    # Date of the last drydock.
    last_drydock = models.DateField(null=True, blank=True)
    # War risk cover note.
    war_risk = models.CharField(max_length=120, blank=True)
    # Date of the last SIRE inspection.
    sire_last = models.DateField(null=True, blank=True)

    class Meta:
        """Purpose:  Table options for vessels.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "masters_vessel"
        # Alphabetical in lists.
        ordering = ["name"]

    def __str__(self) -> str:
        """Purpose:  Show the vessel by name and IMO number.
        Inputs:   none.
        Output:   "NAME (IMO 1234567)".
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Name with IMO, since names can repeat.
        return f"{self.name} (IMO {self.imo_number})"


class Commodity(models.Model):
    """Purpose:  One commodity Emami imports, with its HS code and quality specification.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 1-2 (commodity on the trade and contract)
    """

    # Customs HS code.
    hs_code = models.CharField(max_length=12, unique=True)
    # Commodity description, for example Crude Degummed Soybean Oil.
    description = models.CharField(max_length=200)
    # Usual origin countries.
    common_origins = models.CharField(max_length=200, blank=True)
    # Quality specification reference, for example FOSFA 51.
    quality_spec = models.CharField(max_length=200, blank=True)

    class Meta:
        """Purpose:  Table options for commodities.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "masters_commodity"
        # Plural shown on the admin pages.
        verbose_name_plural = "commodities"
        # Alphabetical in lists.
        ordering = ["description"]

    def __str__(self) -> str:
        """Purpose:  Show the commodity by description and HS code.
        Inputs:   none.
        Output:   "Description (HS code)".
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Description with code.
        return f"{self.description} ({self.hs_code})"


class Port(models.Model):
    """Purpose:  One load or discharge port.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 2-3, 5 (load port, discharge port)
    """

    # Port kinds shown in the prototype.
    class Kind(models.TextChoices):
        """Purpose:  Whether a port is used for loading, discharge or both.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    SOW steps 2-3
        """

        # Load port.
        LOAD = "load", "Load"
        # Discharge port.
        DISCHARGE = "discharge", "Discharge"
        # Used both ways.
        BOTH = "both", "Load and discharge"

    # Port name, for example Kandla.
    name = models.CharField(max_length=120, unique=True)
    # Port code the administrator gives (Q-S3-F06-1); no outside code list is loaded.
    code = models.CharField(max_length=10, blank=True)
    # Load, discharge or both.
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.DISCHARGE)
    # Maximum draft in metres.
    max_draft_m = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    # Whether the port is ISPS compliant; empty when nobody has said.
    is_isps = models.BooleanField(null=True, blank=True)

    class Meta:
        """Purpose:  Table options for ports.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Table name carries the module name.
        db_table = "masters_port"
        # Alphabetical in lists.
        ordering = ["name"]

    def __str__(self) -> str:
        """Purpose:  Show the port by name.
        Inputs:   none.
        Output:   the port name.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Name only.
        return self.name


class AppSetting(models.Model):
    """One business setting Emami maintains: compliance limits and the RFQ email template."""

    # Stable key the code reads, for example vessel_max_age_years.
    key = models.CharField(max_length=64, unique=True)
    # Value as text; empty means "not set", and the rule using it asks for a manual check.
    value = models.TextField(blank=True)
    # What the setting does, shown on the admin page.
    description = models.CharField(max_length=300)

    class Meta:
        """Table options."""

        # Table name carries the module name.
        db_table = "masters_app_setting"
        # Alphabetical in lists.
        ordering = ["key"]

    def __str__(self) -> str:
        """Purpose:  Show the setting by its key.
        Inputs:   none.
        Output:   the key.
        Errors:   none.
        Security: none.
        Scope:    infra
        """
        # Key only.
        return self.key


def setting(key: str) -> str:
    """Purpose:  Read one business setting.
    Inputs:   key - setting key.
    Output:   the value, or "" when the setting is missing or empty.
    Errors:   none.
    Security: none.
    Scope:    SOW steps 3-4 (compliance limits, RFQ template)
    """
    # Missing rows read as empty.
    return AppSetting.objects.filter(key=key).values_list("value", flat=True).first() or ""
