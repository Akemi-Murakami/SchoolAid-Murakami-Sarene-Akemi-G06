                                               

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("campus_safety", "0004_building_directory"),
        ('incident_reports', '0003_history_notifications_constraints'),
    ]

    operations = [
        migrations.AddField(
            model_name='report',
            name='location_details',
            field=models.CharField(blank=True, max_length=250, verbose_name='Additional location details'),
        ),
        migrations.AlterField(
            model_name='report',
            name='floor',
            field=models.CharField(blank=True, max_length=30),
        ),
        migrations.AlterField(
            model_name='report',
            name='room',
            field=models.CharField(blank=True, max_length=30, verbose_name='Room number'),
        ),
    ]
