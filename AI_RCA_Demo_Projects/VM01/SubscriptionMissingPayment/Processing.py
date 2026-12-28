def evaluate_payment(row):
    """Synthetic acceptance contract (not approved production payment logic).
    Missing or blank payment is DATA_PENDING: do not upload, do not remove customer.
    Explicit zero remains a valid amount. Invalid negative amounts must be rejected.
    For this fixture only, confirmed_payment >= required_payment means eligible.
    """
    paid = float(row['confirmed_payment'])
    required = float(row['required_payment'])
    if paid < 0 or required < 0:
        raise ValueError("Negative payment amount")
    return "ELIGIBLE" if paid >= required else "INELIGIBLE"
