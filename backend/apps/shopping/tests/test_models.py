import pytest

from apps.accounts.models import User
from apps.catalog.choices import CategorySlug
from apps.shopping.models import ShoppingListItem


@pytest.mark.django_db
def test_shopping_list_supports_eight_categories_and_ordering() -> None:
    assert len(CategorySlug.choices) == 8
    user = User.objects.create_user(
        username="listauser",
        email="lista@example.com",
        password="test-password-123!",
    )
    for idx, (slug, _label) in enumerate(CategorySlug.choices):
        ShoppingListItem.objects.create(
            user=user,
            text=f"Item {slug}",
            category=slug,
            is_checked=(idx == 0),
            position=idx,
        )
    ShoppingListItem.objects.create(
        user=user,
        text="Sin categoría",
        category=None,
        is_checked=False,
        position=99,
    )

    items = list(user.shopping_list_items.all())
    assert len(items) == 9
    assert items[-1].is_checked is True
    assert items[0].category == CategorySlug.FRUTAS_VERDURAS
