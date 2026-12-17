# Emami Trade to LC

Web application that takes a trade from the supplier's Trade Confirmation email to the bank-ready
Letter of Credit pack, for Emami's Trade, Treasury, Import/Export, Finance and Audit teams.

Scope: the six steps of the proposal of 9 June 2026 (Option 1).

1. Trade Confirmation receipt
2. Sales Contract extraction and reconciliation
3. Vessel nomination and compliance
4. Financing quotation
5. LC application pack
6. MIS and reports

Stack: Django + Django REST Framework, django-q2 jobs on PostgreSQL, React + TypeScript + Tailwind CSS + Base UI,
Microsoft Graph for the shared trade mailbox, Entra ID sign-in, Azure OpenAI and Azure AI Document
Intelligence. Hosted in Emami's Azure subscription.

See `docs/PROJECT_GUIDE.md` for how to run it locally.
