def validate_inputs(discount_available, suspension_available):
    """Fixture contract: both current input reports are mandatory.
    If one is missing, stop before eligibility or activation. Never substitute old/empty data.
    """
    if not discount_available:
        raise FileNotFoundError("Current discount input missing")
    if not suspension_available:
        raise FileNotFoundError("Current Net suspension report missing")
    return "INPUTS_READY"
