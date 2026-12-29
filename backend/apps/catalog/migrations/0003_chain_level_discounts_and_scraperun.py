import uuid

import django.contrib.postgres.fields
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


def backfill_standalone_store_chains(apps, schema_editor) -> None:
    Chain = apps.get_model("catalog", "Chain")
    Store = apps.get_model("catalog", "Store")

    for store in Store.objects.filter(chain__isnull=True):
        chain, _ = Chain.objects.get_or_create(
            id=store.slug,
            defaults={
                "display_name": store.name,
                "store_type": store.store_type,
                "is_full_basket_chain": store.is_full_basket,
                "default_categories": list(store.default_categories or []),
                "is_single_store": True,
            },
        )
        store.chain_id = chain.id
        store.save(update_fields=["chain"])


def backfill_discount_chain(apps, schema_editor) -> None:
    Discount = apps.get_model("catalog", "Discount")
    for discount in Discount.objects.filter(chain__isnull=True).select_related("store"):
        if discount.store_id and discount.store.chain_id:
            discount.chain_id = discount.store.chain_id
            discount.save(update_fields=["chain"])


def backfill_discount_store(apps, schema_editor) -> None:
    Discount = apps.get_model("catalog", "Discount")
    Store = apps.get_model("catalog", "Store")
    chain_to_store: dict[str, object] = {}
    for store in Store.objects.order_by("created_at"):
        chain_to_store.setdefault(store.chain_id, store.id)
    for discount in Discount.objects.filter(store__isnull=True):
        store_id = chain_to_store.get(discount.chain_id)
        if store_id is not None:
            discount.store_id = store_id
            discount.save(update_fields=["store"])


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_seed_catalog_reference_data"),
    ]

    operations = [
        migrations.CreateModel(
            name="ScrapeRun",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("source_key", models.CharField(db_index=True, max_length=64)),
                (
                    "run_type",
                    models.CharField(
                        choices=[("promos", "Promociones"), ("stores", "Sucursales")],
                        default="promos",
                        max_length=16,
                    ),
                ),
                (
                    "started_at",
                    models.DateTimeField(db_index=True, default=django.utils.timezone.now),
                ),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "En ejecución"),
                            ("success", "Exitoso"),
                            ("partial", "Parcial"),
                            ("failed", "Fallido"),
                        ],
                        db_index=True,
                        default="running",
                        max_length=16,
                    ),
                ),
                ("fetched_count", models.PositiveIntegerField(default=0)),
                ("created_count", models.PositiveIntegerField(default=0)),
                ("updated_count", models.PositiveIntegerField(default=0)),
                ("expired_count", models.PositiveIntegerField(default=0)),
                ("skipped_count", models.PositiveIntegerField(default=0)),
                ("error_summary", models.TextField(blank=True, default="")),
            ],
            options={
                "ordering": ("-started_at",),
            },
        ),
        migrations.AddIndex(
            model_name="scraperun",
            index=models.Index(
                fields=["source_key", "-started_at"],
                name="idx_scraperun_source_started",
            ),
        ),
        migrations.AlterField(
            model_name="chain",
            name="id",
            field=models.SlugField(max_length=180, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name="chain",
            name="display_name",
            field=models.CharField(max_length=160),
        ),
        migrations.AlterField(
            model_name="chain",
            name="is_full_basket_chain",
            field=models.BooleanField(db_index=True, default=True),
        ),
        migrations.AddField(
            model_name="chain",
            name="store_type",
            field=models.CharField(
                choices=[
                    ("supermercado", "Supermercado"),
                    ("chino", "Chino / Autoservicio"),
                    ("almacen", "Almacén"),
                    ("verduleria", "Verdulería"),
                    ("carniceria", "Carnicería"),
                    ("panaderia", "Panadería"),
                    ("dietetica", "Dietética"),
                    ("farmacia", "Farmacia"),
                ],
                db_index=True,
                default="supermercado",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="chain",
            name="is_single_store",
            field=models.BooleanField(
                db_index=True,
                default=False,
                help_text="True when auto-created as a 1:1 wrapper for an independent store.",
            ),
        ),
        migrations.AddField(
            model_name="chain",
            name="default_categories",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(
                    choices=[
                        ("carnes", "Carnes"),
                        ("frutas_verduras", "Frutas y verduras"),
                        ("almacen", "Almacén y despensa"),
                        ("lacteos_fiambres", "Lácteos y fiambres"),
                        ("panaderia", "Panadería"),
                        ("dietetica", "Dietética y saludables"),
                        ("limpieza_higiene", "Limpieza e higiene"),
                        ("farmacia", "Farmacia"),
                    ],
                    max_length=24,
                ),
                blank=True,
                default=list,
                size=None,
            ),
        ),
        migrations.RunPython(backfill_standalone_store_chains, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="store",
            name="chain",
            field=models.ForeignKey(
                blank=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="stores",
                to="catalog.chain",
            ),
        ),
        migrations.RemoveIndex(
            model_name="discount",
            name="idx_discount_active_ranking",
        ),
        migrations.RemoveConstraint(
            model_name="discount",
            name="uniq_discount_store_external_ref",
        ),
        migrations.AddField(
            model_name="discount",
            name="source_key",
            field=models.CharField(blank=True, db_index=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="discount",
            name="missed_runs_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="discount",
            name="min_purchase_ars",
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="discount",
            name="applicable_categories",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(
                    choices=[
                        ("carnes", "Carnes"),
                        ("frutas_verduras", "Frutas y verduras"),
                        ("almacen", "Almacén y despensa"),
                        ("lacteos_fiambres", "Lácteos y fiambres"),
                        ("panaderia", "Panadería"),
                        ("dietetica", "Dietética y saludables"),
                        ("limpieza_higiene", "Limpieza e higiene"),
                        ("farmacia", "Farmacia"),
                    ],
                    max_length=24,
                ),
                blank=True,
                help_text="Null inherits the chain's default_categories.",
                null=True,
                size=None,
            ),
        ),
        migrations.AddField(
            model_name="discount",
            name="chain",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="discounts",
                to="catalog.chain",
            ),
        ),
        migrations.AlterField(
            model_name="discount",
            name="store",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="discounts",
                to="catalog.store",
            ),
        ),
        migrations.RunPython(backfill_discount_chain, backfill_discount_store),
        migrations.AlterField(
            model_name="discount",
            name="chain",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="discounts",
                to="catalog.chain",
            ),
        ),
        migrations.RemoveField(
            model_name="discount",
            name="store",
        ),
        migrations.AddIndex(
            model_name="discount",
            index=models.Index(
                condition=models.Q(("status", "active")),
                fields=["chain", "payment_method", "bank_issuer", "-percent_off"],
                name="idx_discount_active_ranking",
            ),
        ),
        migrations.AddIndex(
            model_name="discount",
            index=models.Index(
                fields=["source_key", "status"],
                name="idx_discount_source_key_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="discount",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("min_purchase_ars__isnull", True),
                    ("min_purchase_ars__gte", 1),
                    _connector="OR",
                ),
                name="chk_discount_min_purchase_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="discount",
            constraint=models.UniqueConstraint(
                condition=models.Q(
                    ("external_ref__isnull", False),
                    models.Q(("external_ref", ""), _negated=True),
                ),
                fields=("chain", "external_ref"),
                name="uniq_discount_chain_external_ref",
            ),
        ),
    ]
