from django.db import migrations


def seed_buildings(apps, schema_editor):
    building = apps.get_model("campus_safety", "Building")
    for name in ("RTL Building", "GLE Building"):
        building.objects.using(schema_editor.connection.alias).get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("campus_safety", "0001_initial")]
    operations = [migrations.RunPython(seed_buildings, migrations.RunPython.noop)]
