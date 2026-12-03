from django.db.models import Sum


def cart_summary(request):
    """Makes `cart_count` available in every template (navbar badge)."""
    count = 0
    user = request.user
    if user.is_authenticated and user.role == "customer":
        count = user.cart.items.aggregate(n=Sum("quantity"))["n"] if hasattr(user, "cart") else 0
    return {"cart_count": count or 0}
