from restaurant.models import Customer


def get_or_create_customer(name, phone):
    customer = Customer.objects.filter(phone=phone).first()
    if customer is None:
        return Customer.objects.create(name=name, phone=phone)
    if name and customer.name != name:
        customer.name = name
        customer.save(update_fields=["name"])
    return customer
