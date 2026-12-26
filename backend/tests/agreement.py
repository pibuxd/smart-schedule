"""What "Załóż firmę" sends besides the name: the owner's name and the accepted data processing agreement."""

from apps.tenancy.data_agreement import CURRENT_VERSION

AGREEMENT = {"agreement_version": CURRENT_VERSION}
REGISTRATION = {"first_name": "Marta", "last_name": "Zając", **AGREEMENT}
