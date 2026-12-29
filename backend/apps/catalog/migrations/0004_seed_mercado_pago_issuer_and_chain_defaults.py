from django.db import migrations

SUPERMERCADO_CATEGORIES = [
    "carnes",
    "frutas_verduras",
    "almacen",
    "lacteos_fiambres",
    "panaderia",
    "dietetica",
    "limpieza_higiene",
]

FARMACIA_CATEGORIES = ["farmacia"]

CHAIN_DEFAULTS = [
    ("carrefour", "supermercado", SUPERMERCADO_CATEGORIES),
    ("coto", "supermercado", SUPERMERCADO_CATEGORIES),
    ("dia", "supermercado", SUPERMERCADO_CATEGORIES),
    ("jumbo", "supermercado", SUPERMERCADO_CATEGORIES),
    ("disco", "supermercado", SUPERMERCADO_CATEGORIES),
    ("vea", "supermercado", SUPERMERCADO_CATEGORIES),
    ("changomas", "supermercado", SUPERMERCADO_CATEGORIES),
    ("makro", "supermercado", SUPERMERCADO_CATEGORIES),
    ("farmacity", "farmacia", FARMACIA_CATEGORIES),
]


def seed_mercado_pago_and_chain_defaults(apps, schema_editor) -> None:
    PaymentMethod = apps.get_model("catalog", "PaymentMethod")
    BankIssuer = apps.get_model("catalog", "BankIssuer")
    Chain = apps.get_model("catalog", "Chain")

    PaymentMethod.objects.filter(id="mercado_pago").update(display_name="MP (dinero en cuenta)")
    BankIssuer.objects.update_or_create(
        id="mercado_pago",
        defaults={
            "display_name": "Mercado Pago",
            "short_name": "Mercado Pago",
            "bcra_code": None,
            "modo_hub_id": None,
        },
    )

    for chain_id, store_type, default_categories in CHAIN_DEFAULTS:
        Chain.objects.filter(id=chain_id).update(
            store_type=store_type,
            default_categories=list(default_categories),
        )


def unseed_mercado_pago_and_chain_defaults(apps, schema_editor) -> None:
    PaymentMethod = apps.get_model("catalog", "PaymentMethod")
    BankIssuer = apps.get_model("catalog", "BankIssuer")
    Chain = apps.get_model("catalog", "Chain")

    PaymentMethod.objects.filter(id="mercado_pago").update(display_name="Mercado Pago")
    BankIssuer.objects.filter(id="mercado_pago").delete()
    Chain.objects.filter(id__in=[row[0] for row in CHAIN_DEFAULTS]).update(
        store_type="supermercado",
        default_categories=[],
    )


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0003_chain_level_discounts_and_scraperun"),
    ]

    operations = [
        migrations.RunPython(
            seed_mercado_pago_and_chain_defaults,
            unseed_mercado_pago_and_chain_defaults,
        ),
    ]
