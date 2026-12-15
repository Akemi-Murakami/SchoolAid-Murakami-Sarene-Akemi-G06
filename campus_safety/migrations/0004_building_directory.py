                                               

from django.db import migrations, models


def seed_directory(apps, schema_editor):
    locations = apps.get_model("campus_safety", "Building").objects.using(schema_editor.connection.alias)

    def rooms(first, last):
        return [str(n) for n in range(first, last + 1)]

    catalogue = {
        "NGE": {"1": rooms(101, 105), "2": rooms(201, 207), "3": rooms(301, 307)},
        "Allied": {"1": rooms(101, 107), "2": ["201"], "": ["Junior Library"]},
        "SAL": {str(level): rooms(level * 100 + 1, level * 100 + 16) for level in range(1, 5)},
        "RTL": {"2": rooms(201, 224), "3": rooms(301, 329), "4": rooms(401, 428)},
        "GLE": {"2": rooms(201, 207), **{str(level): [] for level in range(3, 9)}},
        "ACAD": {"2": rooms(201, 209), "3": [], "4": []},
        "Learning Pad": {"1": rooms(101, 107), "2": [], "3": [], "4": []},
    }
    for name, floors in catalogue.items():
        label = name if name == "Learning Pad" else f"{name} Building"
        match = locations.filter(models.Q(name__iexact=label) | models.Q(name__iexact=name)).first()
        if match is None:
            locations.create(name=label, floors=floors)
        elif not match.floors:
            locations.filter(pk=match.pk).update(floors=floors)

    for name in ("Link Area", "Gym", "P.E. Area", "Accounting Office", "CCS Office",
                 "G-Lecroom", "G-Smart Classroom", "G-Physics Laboratory", "RTL Smart Classroom"):
        match = locations.filter(name__iexact=name).first()
        if match is None:
            locations.create(name=name, is_area=True)
        elif not match.floors:
            locations.filter(pk=match.pk).update(is_area=True)


class Migration(migrations.Migration):

    dependencies = [
        ('campus_safety', '0003_alter_building_options'),
    ]

    operations = [
        migrations.AddField(
            model_name='building',
            name='floors',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name='building',
            name='is_area',
            field=models.BooleanField(default=False, verbose_name='Campus area or standalone location'),
        ),
        migrations.AddField(
            model_name='building',
            name='is_listed',
            field=models.BooleanField(default=True, verbose_name='Available in the locator'),
        ),
        migrations.RunPython(seed_directory, migrations.RunPython.noop),
    ]
