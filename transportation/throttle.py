from rest_framework.throttling import AnonRateThrottle


class RedeemRateThrottle(AnonRateThrottle):
    rate = "50/hour"