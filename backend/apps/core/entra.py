"""Module: core / Microsoft Entra ID sign-in.
The mozilla-django-oidc backend, set for Emami's tenant: the user is found by work email among the
users an administrator created. Nobody is created on first sign-in.
Scope: D19, D25; OWASP A07
"""

from django.conf import settings
from mozilla_django_oidc.auth import OIDCAuthenticationBackend

# Claims that may carry the work email, in order.
ADDRESS_CLAIMS = ("email", "preferred_username", "upn")


def address_of(claims: dict) -> str:
    """Purpose:  The work email in the ID token claims.
    Inputs:   claims - verified ID token claims.
    Output:   the address in lower case, or "" when none looks like an address.
    Errors:   none.
    Security: OWASP A07 - only a value with "@" counts.
    Scope:    D25
    """
    # First claim that holds an address.
    found = next((str(claims[key]) for key in ADDRESS_CLAIMS if "@" in str(claims.get(key, ""))), "")
    # One form.
    return found.strip().lower()


class EntraBackend(OIDCAuthenticationBackend):
    """Entra ID sign-in limited to Emami's tenant and to users that already exist."""

    def get_userinfo(self, access_token, id_token, payload) -> dict:
        """Purpose:  Use the claims of the verified ID token as the user's details.
        Inputs:   access_token, id_token - unused; payload - the verified ID token claims.
        Output:   the claims.
        Errors:   none.
        Security: OWASP A07 - the token's signature and audience were checked by the library first.
        Scope:    D25
        """
        # Holds tid, email and preferred_username, which the user info endpoint does not.
        return payload

    def verify_claims(self, claims) -> bool:
        """Purpose:  Accept only Emami's tenant and a token with a work email.
        Inputs:   claims - verified ID token claims.
        Output:   True when both hold.
        Errors:   none.
        Security: OWASP A07 - accounts of other tenants are refused.
        Scope:    D25
        """
        # Same tenant and an address.
        return claims.get("tid") == settings.OIDC_TENANT_ID and bool(address_of(claims))

    def filter_users_by_claims(self, claims):
        """Purpose:  Find the active user with the token's work email.
        Inputs:   claims - verified ID token claims.
        Output:   a queryset of zero or one user.
        Errors:   none here; the library refuses more than one match.
        Security: OWASP A01 - a switched-off user cannot sign in.
        Scope:    D25
        """
        # Case does not matter in an address.
        return self.UserModel.objects.filter(email__iexact=address_of(claims), is_active=True)
