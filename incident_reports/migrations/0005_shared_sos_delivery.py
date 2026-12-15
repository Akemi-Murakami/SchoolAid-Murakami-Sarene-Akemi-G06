                                               

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('campus_safety', '0004_building_directory'),
        ('incident_reports', '0004_incident_location'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='report',
            name='priority',
            field=models.CharField(choices=[('standard', 'Standard'), ('sos', 'Urgent SOS')], default='standard', max_length=8),
        ),
        migrations.AddField(
            model_name='report',
            name='received_at',
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
        migrations.AlterField(
            model_name='report',
            name='building',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='campus_safety.building'),
        ),
        migrations.AlterField(
            model_name='report',
            name='description',
            field=models.TextField(blank=True, max_length=2000),
        ),
        migrations.AddConstraint(
            model_name='report',
            constraint=models.CheckConstraint(condition=models.Q(('priority', 'sos'), models.Q(('building__isnull', False), ('priority', 'standard')), _connector='OR'), name='report_priority_location'),
        ),
    ]
