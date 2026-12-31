from django.db import migrations, models
from django.db.models import Q


def cleanup_legacy_data(apps, schema_editor):
    Store = apps.get_model("catalog", "Store")
    Discount = apps.get_model("catalog", "Discount")

    # Remove third-party pickup drop-offs and sister-brand stores previously ingested
    # under vtex_farmacity (e.g., PICKIT kiosks, Simplicity, Andreani, lockers).
    Store.objects.filter(external_source="vtex_farmacity").filter(
        Q(name__icontains="pickit")
        | Q(name__icontains="simplicity")
        | Q(name__icontains="andreani")
        | Q(name__icontains="correo argentino")
        | Q(name__icontains="locker")
        | Q(name__icontains="punto hop")
    ).delete()

    # Expire previously scraped bogus Oficial percentage discounts > 85% (e.g., Jumbo "100 mil $").
    Discount.objects.filter(source="oficial", percent_off__gt=85).update(status="expired")


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0004_seed_mercado_pago_issuer_and_chain_defaults"),
    ]

    operations = [
        migrations.AlterField(
            model_name="discount",
            name="conditions",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.RunPython(cleanup_legacy_data, migrations.RunPython.noop),
    ]
