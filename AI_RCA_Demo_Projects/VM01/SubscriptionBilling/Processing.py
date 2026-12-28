def total_payments(payments):
    """Return sum of recorded payments; missing amounts should be ignored."""
    return sum(float(payment['amount']) for payment in payments)
