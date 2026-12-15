                                               

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('campus_safety', '0002_seed_buildings'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='building',
            options={'ordering': ('pk',), 'permissions': [('update_safety_status', 'Can update campus safety status')]},
        ),
    ]
