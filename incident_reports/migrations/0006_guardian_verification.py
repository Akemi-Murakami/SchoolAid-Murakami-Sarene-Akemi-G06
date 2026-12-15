                                               

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_guardian_verification'),
        ('incident_reports', '0005_shared_sos_delivery'),
    ]

    operations = [
        migrations.AddField(
            model_name='notification',
            name='link_event',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='accounts.guardianlinkevent'),
        ),
        migrations.AlterField(
            model_name='notification',
            name='kind',
            field=models.CharField(choices=[('new', 'New emergency report'), ('status', 'Report status changed'), ('access', 'Responder access approved'), ('news', 'School announcement'), ('link', 'Student-guardian relationship')], max_length=10),
        ),
    ]
