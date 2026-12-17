"""Module: masters / admin pages.
Standard Django admin pages to load and update master data. No custom master data screens are built.
Scope: SOW step 5 (Supplier Master, Bank Master), step 3 (vessels)
"""

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from apps.masters.models import AppSetting, Bank, BankTemplate, Commodity, Port, Supplier, Vessel

# Only Word files are accepted as LC templates.
TEMPLATE_EXTENSION = ".docx"
# Largest template file accepted, in bytes (5 MB).
TEMPLATE_MAX_BYTES = 5 * 1024 * 1024


class BankTemplateForm(forms.ModelForm):
    """Purpose:  Check an uploaded bank template before it is saved.
    Inputs:   none.
    Output:   none.
    Errors:   ValidationError for a file that is not .docx or is too large.
    Security: OWASP A04 - restricts uploads by type and size.
    Scope:    SOW step 5
    """

    class Meta:
        """Purpose:  Bind the form to the template table.
        Inputs:   none.
        Output:   none.
        Errors:   none.
        Security: none.
        Scope:    infra
        """

        # Model behind the form.
        model = BankTemplate
        # Every editable field.
        fields = ["bank", "document_name", "sequence", "template_file", "is_active"]

    def clean_template_file(self):
        """Purpose:  Accept only Word files up to the size limit.
        Inputs:   none; reads the uploaded file from the form.
        Output:   the uploaded file.
        Errors:   ValidationError when the type or size is wrong.
        Security: OWASP A04 - upload restrictions.
        Scope:    SOW step 5
        """
        # The file the admin picked.
        upload = self.cleaned_data["template_file"]
        # Refuse anything that is not a Word document.
        if not upload.name.lower().endswith(TEMPLATE_EXTENSION):
            # Tell the admin which type is allowed.
            raise ValidationError("Upload the template as a Word (.docx) file.")
        # Refuse very large files.
        if upload.size > TEMPLATE_MAX_BYTES:
            # Tell the admin the limit.
            raise ValidationError("The template file must be 5 MB or smaller.")
        # The file passed both checks.
        return upload


class BankTemplateInline(admin.TabularInline):
    """Purpose:  Show a bank's templates on the bank's admin page.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: uses the checked upload form.
    Scope:    SOW step 5
    """

    # Template rows.
    model = BankTemplate
    # Upload checks.
    form = BankTemplateForm
    # No empty rows by default.
    extra = 0


@admin.register(Bank)
class BankAdmin(admin.ModelAdmin):
    """Purpose:  Admin page for banks and their LC templates.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: admin pages need a staff account.
    Scope:    SOW steps 4-5
    """

    # Columns in the list.
    list_display = ["name", "branch", "swift_code", "rfq_email", "limit_usd", "is_active"]
    # Search box fields.
    search_fields = ["name", "branch", "swift_code"]
    # Templates edited on the same page.
    inlines = [BankTemplateInline]


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    """Purpose:  Admin page for suppliers and their standard clauses.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: admin pages need a staff account.
    Scope:    SOW step 5
    """

    # Columns in the list.
    list_display = ["name", "country", "preferred_lc_type", "is_active"]
    # Search box fields.
    search_fields = ["name", "country"]
    # Two-pane picker for preferred banks.
    filter_horizontal = ["preferred_banks"]


@admin.register(Vessel)
class VesselAdmin(admin.ModelAdmin):
    """Purpose:  Admin page for vessels.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: admin pages need a staff account.
    Scope:    SOW step 3
    """

    # Columns in the list.
    list_display = ["name", "imo_number", "flag", "built_year", "dwt", "pi_cover", "sire_last"]
    # Search box fields.
    search_fields = ["name", "imo_number"]


@admin.register(Commodity)
class CommodityAdmin(admin.ModelAdmin):
    """Purpose:  Admin page for commodities.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: admin pages need a staff account.
    Scope:    SOW steps 1-2
    """

    # Columns in the list.
    list_display = ["description", "hs_code", "common_origins", "quality_spec"]
    # Search box fields.
    search_fields = ["description", "hs_code"]


@admin.register(Port)
class PortAdmin(admin.ModelAdmin):
    """Purpose:  Admin page for ports.
    Inputs:   none.
    Output:   none.
    Errors:   none.
    Security: admin pages need a staff account.
    Scope:    SOW steps 2-3
    """

    # Columns in the list.
    list_display = ["name", "kind", "max_draft_m", "is_isps"]
    # Search box fields.
    search_fields = ["name"]


@admin.register(AppSetting)
class AppSettingAdmin(admin.ModelAdmin):
    """Admin page for business settings."""

    # Columns in the list.
    list_display = ["key", "value", "description"]
    # Keys are created by the migration; admins change values only.
    readonly_fields = ["key", "description"]
