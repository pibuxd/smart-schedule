"""What "Załóż firmę" sends besides the name: the owner's name and the accepted data processing agreement."""

from apps.tenancy.data_agreement import CURRENT_VERSION

# Made up, with a right check digit.
NIP = "1234563218"
OTHER_NIP = "1111111111"

AGREEMENT = {"agreement_version": CURRENT_VERSION, "nip": NIP}
REGISTRATION = {"first_name": "Marta", "last_name": "Zając", **AGREEMENT}
