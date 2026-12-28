from django.db import migrations

PAYMENT_METHODS = [
    ("modo", "MODO", "#00B87C", "modo", 1),
    ("mercado_pago", "Mercado Pago", "#009EE3", "mercado-pago", 2),
    ("cuenta_dni", "Cuenta DNI", "#16A34A", "cuenta-dni", 3),
    ("debito", "Débito", "#3B82F6", "debit-card", 4),
    ("credito", "Crédito", "#E11D48", "credit-card", 5),
    ("nfc", "NFC", "#F97316", "nfc", 6),
    ("transferencia", "Transferencia", "#6366F1", "bank-transfer", 7),
    ("efectivo", "Efectivo", "#F59E0B", "cash", 8),
]

# BCRA entity codes verified against public BCRA registry (00007 -> "0007", etc.).
# `modo_hub_id` is populated dynamically by the Phase 1 MODO scraper (PER-162).
BANK_ISSUERS = [
    ("galicia", "Banco Galicia", "Galicia", "0007", None),
    ("bna", "Banco de la Nación Argentina", "BNA", "0011", None),
    ("provincia", "Banco Provincia", "Provincia", "0014", None),
    ("icbc", "ICBC Argentina", "ICBC", "0015", None),
    ("bbva", "BBVA Argentina", "BBVA", "0017", None),
    ("supervielle", "Banco Supervielle", "Supervielle", "0027", None),
    ("ciudad", "Banco Ciudad", "Ciudad", "0029", None),
    ("patagonia", "Banco Patagonia", "Patagonia", "0034", None),
    ("hipotecario", "Banco Hipotecario", "Hipotecario", "0044", None),
    ("santander", "Banco Santander", "Santander", "0072", None),
    ("brubank", "Brubank", "Brubank", "0143", None),
    ("credicoop", "Banco Credicoop", "Credicoop", "0191", None),
    ("macro", "Banco Macro", "Macro", "0285", None),
    ("comafi", "Banco Comafi", "Comafi", "0299", None),
    ("naranja_x", "Naranja X", "Naranja X", None, None),
    ("uala", "Ualá", "Ualá", None, None),
]

CHAINS = [
    ("carrefour", "Carrefour", "carrefour", True),
    ("coto", "Coto", "coto", True),
    ("dia", "Día", "dia", True),
    ("jumbo", "Jumbo", "jumbo", True),
    ("disco", "Disco", "disco", True),
    ("vea", "Vea", "vea", True),
    ("changomas", "ChangoMás", "changomas", True),
    ("makro", "Makro", "makro", True),
    ("farmacity", "Farmacity", "farmacity", False),
]


def seed_reference_data(apps, schema_editor) -> None:
    PaymentMethod = apps.get_model("catalog", "PaymentMethod")
    BankIssuer = apps.get_model("catalog", "BankIssuer")
    Chain = apps.get_model("catalog", "Chain")

    for pm_id, display_name, accent_hex, icon_key, sort_order in PAYMENT_METHODS:
        PaymentMethod.objects.update_or_create(
            id=pm_id,
            defaults={
                "display_name": display_name,
                "accent_hex": accent_hex,
                "icon_key": icon_key,
                "sort_order": sort_order,
            },
        )

    for bank_id, display_name, short_name, bcra_code, modo_hub_id in BANK_ISSUERS:
        BankIssuer.objects.update_or_create(
            id=bank_id,
            defaults={
                "display_name": display_name,
                "short_name": short_name,
                "bcra_code": bcra_code,
                "modo_hub_id": modo_hub_id,
            },
        )

    for chain_id, display_name, logo_key, is_full_basket_chain in CHAINS:
        Chain.objects.update_or_create(
            id=chain_id,
            defaults={
                "display_name": display_name,
                "logo_key": logo_key,
                "is_full_basket_chain": is_full_basket_chain,
            },
        )


def unseed_reference_data(apps, schema_editor) -> None:
    PaymentMethod = apps.get_model("catalog", "PaymentMethod")
    BankIssuer = apps.get_model("catalog", "BankIssuer")
    Chain = apps.get_model("catalog", "Chain")

    PaymentMethod.objects.filter(id__in=[row[0] for row in PAYMENT_METHODS]).delete()
    BankIssuer.objects.filter(id__in=[row[0] for row in BANK_ISSUERS]).delete()
    Chain.objects.filter(id__in=[row[0] for row in CHAINS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_reference_data, unseed_reference_data),
    ]
