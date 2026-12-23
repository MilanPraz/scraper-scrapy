from sqlalchemy import and_

from app.database.models import Product


def product_identity_filter(data: dict):
    """WHERE clause that finds the stored row for one scraped offer.

    A store can list several models or variants on one URL (GadgetByte
    rowspan rows, or rows without their own link), so the URL alone does
    not identify a product. This must match the unique index
    ``unique_product_offer`` on the model.
    """
    return and_(
        Product.store == data["store"],
        Product.product_url == data["product_url"],
        Product.model_name == data["model_name"],
        Product.variant.is_not_distinct_from(data.get("variant")),
    )
