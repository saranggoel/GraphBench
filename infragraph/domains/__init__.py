"""Reference architecture domains."""

from infragraph.domains.analytics import analytics_blueprint
from infragraph.domains.ecommerce import ecommerce_blueprint
from infragraph.domains.payments import payments_blueprint

BLUEPRINTS = {
    "ecommerce": ecommerce_blueprint,
    "payments": payments_blueprint,
    "analytics": analytics_blueprint,
}


def get_blueprint(domain: str):
    fn = BLUEPRINTS.get(domain)
    if not fn:
        raise KeyError(f"unknown domain {domain}")
    return fn()
